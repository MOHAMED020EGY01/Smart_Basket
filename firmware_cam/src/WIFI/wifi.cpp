#include "wifi.h"
#include "../CONFIG/system_config.h"
#include "../CONFIG/secrets.h"
#include "portal_html.h"   // AUTO-GENERATED from portal_page.html — DO NOT EDIT
#include <DNSServer.h>
#include <WiFi.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <WebServer.h>
#include <HTTPClient.h>
#include <cJSON.h>

// =============================================================================
// firmware_cam/src/WIFI/wifi.cpp
//
// NVS credential persistence + STA connection + on-demand SoftAP portal.
//
// RULES (HARDWARE_RULES + UART_RULES):
//   - Zero Serial.print* anywhere in this file (UART0 is wired to WROOM).
//   - AP runs only while STA is down; stopped when STA is stable and no AP clients are connected.
//   - AP channel is set to match STA channel after connect (shared radio).
// =============================================================================

namespace WiFiModule
{
    // ── Internal state ────────────────────────────────────────────────────────
    static constexpr const char* HOSTNAME = "smartcart-cam";

    static char s_ssid[64]       = {};
    static char s_password[64]   = {};
    static char s_serverUrl[128] = {};
    static char s_basketId[16]   = {};
    static char s_macAddress[20] = {};
    static bool s_idInitialized  = false;

    static DNSServer* s_dns = nullptr;

    static unsigned long s_lastReconnectAttempt = 0;
    static bool          s_mdnsStarted          = false;
    static bool          s_portalActive         = false;
    static bool          s_credentialsSaved     = false;

    static WebServer*    s_httpServer            = nullptr;

    // ── Portal v2 state (dynamic info + test connector) ──────────────────────
    static char          s_lastError[96]   = {};       // last STA/portal failure message
    static uint8_t       s_apChannel       = 1;        // saved AP channel, restored after test
    static bool          s_testBusy        = false;    // prevent concurrent /test-conn calls
    static unsigned long s_lastTestMs      = 0;        // cooldown between test probes
    static uint32_t      s_restartAtMs     = 0;        // 0 = no restart pending

    static void setLastError(const char* m)
    {
        strncpy(s_lastError, m, sizeof(s_lastError) - 1);
        s_lastError[sizeof(s_lastError) - 1] = '\0';
    }

    static void initIdentity()
    {
        if (s_idInitialized) return;
        uint8_t mac[6];
        WiFi.macAddress(mac);
        snprintf(s_basketId, sizeof(s_basketId), "SC-%02X%02X%02X", mac[3], mac[4], mac[5]);
        snprintf(s_macAddress, sizeof(s_macAddress), "%02X:%02X:%02X:%02X:%02X:%02X",
                 mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
        s_idInitialized = true;
    }

    const char* getBasketId()
    {
        initIdentity();
        return s_basketId;
    }

    const char* getMacAddress()
    {
        initIdentity();
        return s_macAddress;
    }

    // ── NVS helpers ───────────────────────────────────────────────────────────

    /// Load saved credentials from NVS; fall back to secrets.h if empty.
    static void loadCredentials()
    {
        Preferences prefs;
        prefs.begin(SystemConfig::NVS_NAMESPACE, /*readOnly=*/true);

        const String nvsSsid   = prefs.getString(SystemConfig::NVS_KEY_SSID,   "");
        const String nvsPass   = prefs.getString(SystemConfig::NVS_KEY_PASS,   "");
        const String nvsServer = prefs.getString(SystemConfig::NVS_KEY_SERVER, "");
        prefs.end();

        if (nvsSsid.length() > 0)
        {
            nvsSsid.toCharArray(s_ssid,      sizeof(s_ssid));
            nvsPass.toCharArray(s_password,  sizeof(s_password));
        }
        else
        {
            strncpy(s_ssid,     Secrets::WIFI_SSID,     sizeof(s_ssid)     - 1);
            strncpy(s_password, Secrets::WIFI_PASSWORD, sizeof(s_password) - 1);
        }

        if (nvsServer.length() > 0)
        {
            nvsServer.toCharArray(s_serverUrl, sizeof(s_serverUrl));
        }
        else
        {
            strncpy(s_serverUrl, Secrets::SERVER_URL, sizeof(s_serverUrl) - 1);
        }
    }

    /// Persist new credentials to NVS.
    static void saveCredentials(const char* ssid, const char* pass, const char* serverUrl)
    {
        Preferences prefs;
        prefs.begin(SystemConfig::NVS_NAMESPACE, /*readOnly=*/false);
        prefs.putString(SystemConfig::NVS_KEY_SSID,   ssid);
        prefs.putString(SystemConfig::NVS_KEY_PASS,   pass);
        prefs.putString(SystemConfig::NVS_KEY_SERVER, serverUrl);
        prefs.end();

        // Mirror into live buffers so getServerUrl() is immediately correct.
        strncpy(s_ssid,      ssid,      sizeof(s_ssid)      - 1);
        strncpy(s_password,  pass,      sizeof(s_password)  - 1);
        strncpy(s_serverUrl, serverUrl, sizeof(s_serverUrl) - 1);
    }

    // ── Portal HTML ───────────────────────────────────────────────────────────
    // Defined in portal_html.h (AUTO-GENERATED from portal_page.html).
    // The page itself fetches dynamic data from GET /info via JavaScript,
    // so no server-side template substitution is needed here.

    // ── Portal HTTP handlers ──────────────────────────────────────────────────

    static void handlePortalRoot()
    {
        if (s_httpServer)
        {
            s_httpServer->send(200, "text/html", FPSTR(PORTAL_HTML));
        }
    }

    static void handlePortalSave()
    {
        if (!s_httpServer) return;

        const String ssid   = s_httpServer->arg("ssid");
        const String pass   = s_httpServer->arg("pass");
        const String server = s_httpServer->arg("server");

        if (ssid.length() == 0 || server.length() == 0)
        {
            s_httpServer->send(400, "text/plain", "Missing ssid or server");
            return;
        }

        if (ssid.length() > 32 || pass.length() > 63 || server.length() > 127)
        {
            s_httpServer->send(400, "text/plain", "Invalid input");
            return;
        }

        saveCredentials(ssid.c_str(), pass.c_str(), server.c_str());
        s_credentialsSaved = true;
        s_restartAtMs = millis() + 1500;
        if (s_restartAtMs == 0) s_restartAtMs = 1;

        s_httpServer->send(200, "text/html",
            "<html><body style='font-family:sans-serif;text-align:center;"
            "background:#0f3f2c;color:#fff;padding:40px'>"
            "<h2>✓ تم الحفظ</h2>"
            "<p>جاري إعادة تشغيل الجهاز...</p>"
            "</body></html>");
    }

    // ── GET /info — dynamic device info for the portal page (cJSON, no injection)
    static void handlePortalInfo()
    {
        if (!s_httpServer) return;
        initIdentity();
        const bool up = (WiFi.status() == WL_CONNECTED);

        cJSON* root = cJSON_CreateObject();
        cJSON_AddStringToObject(root, "basket_id",      s_basketId);
        cJSON_AddStringToObject(root, "mac",            s_macAddress);
        cJSON_AddStringToObject(root, "current_ssid",   s_ssid);
        cJSON_AddStringToObject(root, "current_server", s_serverUrl);
        cJSON_AddBoolToObject  (root, "wifi_connected", up);
        cJSON_AddStringToObject(root, "ip",
            (up ? WiFi.localIP().toString() : WiFi.softAPIP().toString()).c_str());
        cJSON_AddStringToObject(root, "last_error",     s_lastError);

        char* buf = cJSON_PrintUnformatted(root);
        s_httpServer->sendHeader("Access-Control-Allow-Origin", "*");
        s_httpServer->send(200, "application/json", buf ? buf : "{}");
        cJSON_free(buf);
        cJSON_Delete(root);
    }

    // ── POST /test-conn — try user-supplied Wi-Fi + server, then restore state
    static void sendTestJson(bool ok, bool wifiOk, bool serverOk, int code, const char* err)
    {
        cJSON* root = cJSON_CreateObject();
        cJSON_AddBoolToObject  (root, "ok",        ok);
        cJSON_AddBoolToObject  (root, "wifi",      wifiOk);
        cJSON_AddBoolToObject  (root, "server",    serverOk);
        cJSON_AddNumberToObject(root, "http_code", code);
        cJSON_AddStringToObject(root, "error",     err ? err : "");
        char* buf = cJSON_PrintUnformatted(root);
        s_httpServer->sendHeader("Access-Control-Allow-Origin", "*");
        s_httpServer->send(200, "application/json", buf ? buf : "{}");
        cJSON_free(buf);
        cJSON_Delete(root);
    }

    static void handlePortalTestConn()
    {
        if (!s_httpServer) return;

        // Guard: one test at a time + short cooldown to avoid resource abuse.
        const unsigned long now = millis();
        if (s_testBusy)
        {
            sendTestJson(false, false, false, 0, "test in progress");
            return;
        }
        if (now - s_lastTestMs < 2000)
        {
            sendTestJson(false, false, false, 0, "slow down");
            return;
        }
        s_testBusy   = true;
        s_lastTestMs = now;

        const String ssid   = s_httpServer->arg("ssid");
        const String pass   = s_httpServer->arg("pass");
        const String server = s_httpServer->arg("server");

        bool wifiOk = false, serverOk = false;
        int  code   = 0;
        const char* err = "";

        // Input validation (length caps to prevent buffer overruns).
        if (ssid.length() == 0 || ssid.length() > 32)
        {
            err = "Invalid ssid";
        }
        else if (server.length() == 0 || server.length() > 127)
        {
            err = "Invalid server";
        }
        else
        {
            // 1) Temporarily join the user-supplied network.
            WiFi.begin(ssid.c_str(), pass.c_str(), s_apChannel);
            const uint32_t t0 = millis();
            while (WiFi.status() != WL_CONNECTED &&
                   (millis() - t0) < SystemConfig::AP_TEST_JOIN_TIMEOUT_MS)
            {
                delay(250);
            }
            wifiOk = (WiFi.status() == WL_CONNECTED);

            if (!wifiOk)
            {
                err = "Wi-Fi join failed";
                setLastError(err);
            }
            else
            {
                // 2) Probe the server via /health (200 = real SmartBasket server).
                String url = server;
                if (url.endsWith("/")) url += "health";
                else                   url += "/health";

                HTTPClient http;
                http.begin(url.c_str());
                http.setTimeout(SystemConfig::AP_TEST_HTTP_TIMEOUT_MS);
                code = http.GET();
                http.end();
                serverOk = (code == 200);
                if (!serverOk)
                {
                    err = (code > 0) ? "Server /health not 200" : "Server unreachable";
                    setLastError(err);
                }
            }

            // 3) Restore original state: STA back to saved creds, AP on saved channel.
            WiFi.disconnect(false, false);
            WiFi.begin(s_ssid, s_password, s_apChannel);
        }

        sendTestJson((wifiOk && serverOk), wifiOk, serverOk, code, err);
        s_testBusy = false;
    }

    static void handlePortalNotFound()
    {
        if (s_httpServer)
        {
            // Captive-portal redirect — any unknown URL → portal root on port 80.
            // (The portal now binds port 80 while the STA is down.)
            s_httpServer->sendHeader("Location", "http://192.168.4.1/", /*first=*/true);
            s_httpServer->send(302, "text/plain", "");
        }
    }

    // ── Public API ────────────────────────────────────────────────────────────
    bool init()
    {
        loadCredentials();

        WiFi.mode(WIFI_STA);
        WiFi.setSleep(false);
        WiFi.setAutoReconnect(true);
        WiFi.setHostname(HOSTNAME);

        for (uint8_t attempt = 1; attempt <= SystemConfig::WIFI_MAX_RETRIES; ++attempt)
        {
            WiFi.begin(s_ssid, s_password);

            const uint32_t startTime = millis();
            while (WiFi.status() != WL_CONNECTED)
            {
                if (millis() - startTime >= SystemConfig::WIFI_CONNECT_TIMEOUT_MS) break;
                delay(SystemConfig::WIFI_RETRY_DELAY_MS);
            }

            if (WiFi.status() == WL_CONNECTED)
            {
                if (MDNS.begin(HOSTNAME))
                {
                    MDNS.addService("http", "tcp", 80);
                    s_mdnsStarted = true;
                }
                return true;
            }

            delay(SystemConfig::WIFI_RETRY_DELAY_MS * attempt);
        }

        setLastError("STA connect failed (check SSID/password)");
        return false;   // Caller (workflow / net task) will decide to startPortal()
    }

    bool isConnected()
    {
        return (WiFi.status() == WL_CONNECTED);
    }

    bool isPortalActive()
    {
        return s_portalActive;
    }

    int getApClients()
    {
        return WiFi.softAPgetStationNum();
    }

    const char* getServerUrl()
    {
        return s_serverUrl;
    }

    const char* getLastError()
    {
        return s_lastError;
    }

    void checkReconnect()
    {
        if (WiFi.softAPgetStationNum() > 0) return;
        if (!isConnected())
        {
            s_mdnsStarted = false;
            const unsigned long now = millis();
            if (now - s_lastReconnectAttempt >= 5000)
            {
                s_lastReconnectAttempt = now;
                WiFi.reconnect();
            }
        }
        else if (!s_mdnsStarted)
        {
            if (MDNS.begin(HOSTNAME))
            {
                MDNS.addService("http", "tcp", 80);
                s_mdnsStarted = true;
            }
        }
    }

    void startPortal()
    {
        if (s_portalActive) return;

        // Shared radio: AP channel must match current STA channel.
        // If not connected yet, channel 1 is the safe default.
        const uint8_t channel = isConnected()
            ? static_cast<uint8_t>(WiFi.channel())
            : 1;

        initIdentity();
        char apSsid[36];
        snprintf(apSsid, sizeof(apSsid), "SmartBasket-Setup-%s", s_basketId + 3);

        s_apChannel = channel;   // save for restore after a /test-conn probe
        WiFi.setAutoReconnect(false);
        if (!isConnected()) WiFi.disconnect(false, false);
        WiFi.mode(WIFI_AP_STA);
        if (!WiFi.softAP(apSsid, SystemConfig::AP_PASSWORD, channel))
        {
            setLastError("softAP start failed (AP_PASSWORD must be 8+ chars)");
            WiFi.setAutoReconnect(true);
            return;
        }

        s_dns = new DNSServer();
        s_dns->setErrorReplyCode(DNSReplyCode::NoError);
        s_dns->start(53, "*", WiFi.softAPIP());

        s_httpServer = new WebServer(SystemConfig::AP_HTTP_PORT);
        s_httpServer->on("/",          HTTP_GET,  handlePortalRoot);
        s_httpServer->on("/info",      HTTP_GET,  handlePortalInfo);
        s_httpServer->on("/save",      HTTP_POST, handlePortalSave);
        s_httpServer->on("/test-conn", HTTP_POST, handlePortalTestConn);
        s_httpServer->onNotFound(handlePortalNotFound);
        s_httpServer->begin();

        s_portalActive     = true;
        s_credentialsSaved = false;
        s_restartAtMs      = 0;
    }

    void stopPortal()
    {
        if (!s_portalActive) return;

        if (s_dns) 
        { 
            s_dns->stop(); 
            delete s_dns; s_dns = nullptr; 
        }

        if (s_httpServer)
        {
            s_httpServer->stop();
            delete s_httpServer;
            s_httpServer = nullptr;
        }
        WiFi.setAutoReconnect(true);
        WiFi.softAPdisconnect(/*wifiOff=*/false);
        WiFi.mode(WIFI_STA);
        s_portalActive = false;
    }

    void handlePortalClients()
    {
        if (!s_portalActive) return;
        if (s_dns) s_dns->processNextRequest();
        if (s_httpServer) s_httpServer->handleClient();
        if (s_restartAtMs != 0 && (int32_t)(millis() - s_restartAtMs) >= 0)
        {
            esp_restart();
        }
    }
}

