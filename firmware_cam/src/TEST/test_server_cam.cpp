// =============================================================================
// firmware_cam/src/TEST/test_server_cam.cpp
//
// HTTP Test API server for ESP32-CAM.
// Endpoints per DOC/Test/Test_System.md §3 (CAM side):
//
//   GET  /test/status            — device info, mode, heap, IP, RSSI
//   GET  /test/distance          — HC-SR04 multi-sample distance measurement
//   GET  /test/camera/frame      — capture JPEG and stream it back
//   POST /test/server            — capture + upload to FastAPI AI + return result
//   POST /test/uart/ping         — respond to WROOM→CAM HTTP ping test
//   POST /test/mode/enter        — enter test mode (suppresses HC trigger)
//   POST /test/mode/exit         — exit test mode (re-enables HC trigger)
//
// Authentication: every mutating POST requires "X-Test-Token" header.
//
// IMPORTANT: Serial (UART0) is the physical WROOM link. NO Serial.printf/println
// debug prints are allowed in this file — they would corrupt the UART bus.
// =============================================================================

#include "test_server_cam.h"

#include "../CONFIG/secrets.h"
#include "../CONFIG/system_config.h"
#include "../WIFI/wifi.h"
#include "../CAMERA/camera.h"
#include "../AI/ai_client.h"
#include "../UART/uart_link.h"
#include "uart_protocol.h"
#include <cJSON.h>

#include <WebServer.h>
#include <WiFi.h>

namespace TestServerCam
{
    static constexpr uint16_t HTTP_PORT          = 80;
    static constexpr unsigned long IDLE_TIMEOUT_MS = 300000UL; // 5 minutes

    // Hardcoded token — must match firmware_main Secrets::TEST_API_TOKEN
    // and ServerV3 test_settings.TOKEN
    static constexpr const char* TEST_TOKEN = "smartcart-test-token-change-me";

    static WebServer server(HTTP_PORT);
    static bool inTestMode         = false;
    static unsigned long lastActivity = 0;
    static bool serverStarted = false;

    // Camera Flash LED (GPIO 4 on AI-Thinker ESP32-CAM)
    static constexpr uint8_t FLASH_LED_PIN = 4;
    static bool flashLedState = false;
    static uint8_t flashBlinkCount = 0;
    static unsigned long nextFlashToggle = 0;
    static constexpr unsigned long BLINK_INTERVAL_MS = 250;

    // ── Helpers ───────────────────────────────────────────────────────────────

    static void touchActivity()
    {
        lastActivity = millis();
    }

    static bool isAuthorized()
    {
        if (!server.hasHeader("X-Test-Token"))
        {
            return false;
        }
        return server.header("X-Test-Token") == TEST_TOKEN;
    }

    static void sendJson(int code, const String& json)
    {
        server.sendHeader("Access-Control-Allow-Origin", "*");
        server.send(code, "application/json", json);
        // NOTE: No Serial.printf here — Serial (UART0) is the WROOM link, debug prints corrupt it.
    }

    static void sendUnauthorized()
    {
        sendJson(401,
            "{\"ok\":false,\"message\":\"Unauthorized: Missing or invalid X-Test-Token\","
            "\"duration_ms\":0}");
    }

    // ── Route: GET /test/status ───────────────────────────────────────────────

    static void handleStatus()
    {
        const unsigned long t0 = millis();
        touchActivity();

        const char* modeStr = inTestMode ? "test" : "normal";
        const bool camOk = Camera::isInitialized();
        const int camErrCode = Camera::getInitErrorCode();
        const char* camErrMsg = Camera::getInitErrorMsg();
        const bool hasPsram = psramFound();

        char buf[768];
        snprintf(buf, sizeof(buf),
            "{\"ok\":true,\"test\":\"status\",\"message\":\"CAM operational\","
            "\"details\":{"
                "\"device\":\"cam\","
                "\"mode\":\"%s\","
                "\"camera_ok\":%s,"
                "\"camera_init_error_hex\":\"0x%02X\","
                "\"camera_init_error_msg\":\"%s\","
                "\"reset_reason\":\"%s\","
                "\"reset_reason_code\":%d,"
                "\"psram_found\":%s,"
                "\"psram_free_bytes\":%u,"
                "\"uptime_s\":%lu,"
                "\"firmware_version\":\"2.2.0-cam\","
                "\"heap_free_bytes\":%u,"
                "\"wifi_rssi_dbm\":%d,"
                "\"wifi_ip\":\"%s\""
            "},\"duration_ms\":%lu}",
            modeStr,
            camOk ? "true" : "false",
            camErrCode,
            camErrMsg,
            Camera::getResetReasonStr(),
            Camera::getResetReasonCode(),
            hasPsram ? "true" : "false",
            hasPsram ? ESP.getFreePsram() : 0,
            millis() / 1000,
            ESP.getFreeHeap(),
            (int)WiFi.RSSI(),
            WiFi.localIP().toString().c_str(),
            millis() - t0
        );
        sendJson(200, buf);
    }

    // ── Route: GET /test/distance ─────────────────────────────────────────────
    // In Normal Mode: return latest piggybacked telemetry without querying UART
    // In Test Mode: proxy real-time query to WROOM

    static void handleDistance()
    {
        touchActivity();
        if (!inTestMode)
        {
            // Return latest telemetry without disturbing UART
            const char* telem = UARTLink::getLatestTelemetry();
            char buf[384];
            snprintf(buf, sizeof(buf),
                "{\"ok\":true,\"test\":\"distance\",\"message\":\"Distance from live telemetry cache (Normal Mode)\",\"details\":%s}",
                (telem && strlen(telem) > 0) ? telem : "{\"dist\":-1.0}"
            );
            sendJson(200, buf);
            return;
        }

        String wroomResp = UARTLink::queryWroom(UART_CMD_TEST_DISTANCE, 2000);
        if (wroomResp.length() > 0)
        {
            sendJson(200, wroomResp);
            return;
        }
        sendJson(504, "{\"ok\":false,\"test\":\"distance\",\"message\":\"WROOM UART timeout while reading HC-SR04\",\"details\":{\"error\":\"TIMEOUT\"}}");
    }

    // ── Route: GET /test/camera/frame ─────────────────────────────────────────

    static void handleCameraFrame()
    {
        touchActivity();
        const unsigned long t0 = millis();

        if (!Camera::isInitialized())
        {
            char errBuf[256];
            snprintf(errBuf, sizeof(errBuf),
                "{\"ok\":false,\"test\":\"camera\",\"message\":\"Camera not initialized (0x%02X: %s). Check ribbon cable.\",\"duration_ms\":%lu}",
                Camera::getInitErrorCode(), Camera::getInitErrorMsg(), millis() - t0);
            sendJson(503, errBuf);
            return;
        }

        Camera::CameraFrame frame;
        if (!Camera::capture(frame))
        {
            sendJson(503,
                "{\"ok\":false,\"test\":\"camera\",\"message\":\"Camera capture returned NULL frame (brownout or timeout)\","
                "\"duration_ms\":1}");
            return;
        }

        if (frame.data == nullptr || frame.size == 0)
        {
            Camera::release(frame);
            sendJson(503,
                "{\"ok\":false,\"test\":\"camera\",\"message\":\"Empty frame received\","
                "\"duration_ms\":1}");
            return;
        }

        server.setContentLength(frame.size);
        server.sendHeader("Access-Control-Allow-Origin", "*");
        server.sendHeader("Cache-Control", "no-store, no-cache, must-revalidate");
        server.sendHeader("X-Duration-Ms", String(millis() - t0));
        server.sendHeader("X-Frame-Width",  String(frame.width));
        server.sendHeader("X-Frame-Height", String(frame.height));

        server.send(200, "image/jpeg", "");

        WiFiClient client = server.client();
        client.write(frame.data, frame.size);

        Camera::release(frame);
    }

    // ── Route: POST /test/server ──────────────────────────────────────────────
    // Capture → Upload to FastAPI /scan → Return AI result

    static void handleServerAI()
    {
        const unsigned long t0 = millis();
        touchActivity();
        if (!isAuthorized()) { sendUnauthorized(); return; }

        Camera::CameraFrame frame;
        if (!Camera::capture(frame))
        {
            sendJson(503, "{\"ok\":false,\"test\":\"server_ai\",\"message\":\"Camera capture failed\",\"duration_ms\":1}");
            return;
        }

        AIResult res = AIClient::uploadFrame(frame.data, frame.size);
        Camera::release(frame);

        const char* decisionStr = "UNKNOWN";
        switch (res.decision)
        {
            case DecisionClass::DOOR1:  decisionStr = "DOOR1";  break;
            case DecisionClass::DOOR2:  decisionStr = "DOOR2";  break;
            case DecisionClass::DOOR3:  decisionStr = "DOOR3";  break;
            case DecisionClass::REJECT: decisionStr = "REJECT"; break;
            default: break;
        }

        char buf[512];
        snprintf(buf, sizeof(buf),
            "{\"ok\":true,\"test\":\"server_ai\","
            "\"message\":\"AI scan complete\","
            "\"details\":{"
                "\"decision\":\"%s\","
                "\"confidence\":%.3f"
            "},\"duration_ms\":%lu}",
            decisionStr,
            res.confidence,
            millis() - t0
        );
        sendJson(200, buf);
    }

    // ── Route: POST /test/uart/ping ───────────────────────────────────────────

    static void handleUartPing()
    {
        touchActivity();
        if (!isAuthorized()) { sendUnauthorized(); return; }

        const uint32_t t0 = millis();
        const bool pongReceived = UARTLink::pingWroom(1000);
        const uint32_t duration = millis() - t0;

        char buf[256];
        if (pongReceived)
        {
            snprintf(buf, sizeof(buf),
                "{\"ok\":true,\"test\":\"uart_ping\","
                "\"message\":\"UART link verified (PING sent -> PONG received)\","
                "\"details\":{\"device\":\"wroom\",\"roundtrip_ms\":%lu},\"duration_ms\":%lu}",
                duration, duration
            );
            sendJson(200, buf);
        }
        else
        {
            snprintf(buf, sizeof(buf),
                "{\"ok\":false,\"test\":\"uart_ping\","
                "\"message\":\"UART timeout: No PONG received from WROOM\","
                "\"details\":{\"device\":\"wroom\",\"error\":\"TIMEOUT\"},\"duration_ms\":%lu}",
                duration
            );
            sendJson(504, buf);
        }
    }

    // ── Route: POST /test/mode/enter ──────────────────────────────────────────

    static void handleModeEnter()
    {
        const unsigned long t0 = millis();
        touchActivity();
        if (!isAuthorized()) { sendUnauthorized(); return; }

        inTestMode = true;
        // Proxy TEST:ENTER to WROOM to pause its workflow FSM
        UARTLink::queryWroom(UART_CMD_TEST_ENTER, 1000);

        char buf[256];
        snprintf(buf, sizeof(buf),
            "{\"ok\":true,\"test\":\"mode_enter\","
            "\"message\":\"System entered test mode - Workflow & HC trigger paused\","
            "\"details\":{\"mode\":\"test\",\"idle_timeout_ms\":%lu},"
            "\"duration_ms\":%lu}",
            IDLE_TIMEOUT_MS, millis() - t0
        );
        sendJson(200, buf);
    }

    // ── Route: POST /test/mode/exit ───────────────────────────────────────────

    static void handleModeExit()
    {
        const unsigned long t0 = millis();
        if (!isAuthorized()) { sendUnauthorized(); return; }

        inTestMode = false;
        // Proxy TEST:EXIT to WROOM to resume its workflow and re-enable HC-SR04
        UARTLink::queryWroom(UART_CMD_TEST_EXIT, 1000);

        char buf[256];
        snprintf(buf, sizeof(buf),
            "{\"ok\":true,\"test\":\"mode_exit\","
            "\"message\":\"System exited test mode - Workflow & HC trigger restored\","
            "\"details\":{\"mode\":\"normal\"},"
            "\"duration_ms\":%lu}",
            millis() - t0
        );
        sendJson(200, buf);
    }

    // ── Route: GET /test/wroom/status ─────────────────────────────────────────

    static void handleWroomStatus()
    {
        touchActivity();
        const String resp = UARTLink::queryWroom(UART_CMD_TEST_STATUS, 1500);
        if (resp.length() > 0) sendJson(200, resp);
        else sendJson(504, "{\"ok\":false,\"test\":\"wroom_status\",\"message\":\"WROOM UART timeout\"}");
    }

    // ── Route: GET /test/switches ─────────────────────────────────────────────

    static void handleWroomSwitches()
    {
        touchActivity();
        if (!inTestMode)
        {
            // Normal Mode: serve cached microbus telemetry directly, zero UART contention!
            const char* telem = UARTLink::getLatestTelemetry();
            char buf[384];
            snprintf(buf, sizeof(buf),
                "{\"ok\":true,\"test\":\"switches\",\"message\":\"Switches from live telemetry cache (Normal Mode)\",\"details\":%s}",
                (telem && strlen(telem) > 0) ? telem : "{\"sw\":{}}"
            );
            sendJson(200, buf);
            return;
        }

        const String resp = UARTLink::queryWroom(UART_CMD_TEST_SWITCHES, 1500);
        if (resp.length() > 0) sendJson(200, resp);
        else sendJson(504, "{\"ok\":false,\"test\":\"switches\",\"message\":\"WROOM UART timeout\"}");
    }

    // ── Route: GET /test/i2c ──────────────────────────────────────────────────

    static void handleWroomI2C()
    {
        touchActivity();
        const String resp = UARTLink::queryWroom(UART_CMD_TEST_I2C, 1500);
        if (resp.length() > 0) sendJson(200, resp);
        else sendJson(504, "{\"ok\":false,\"test\":\"i2c\",\"message\":\"WROOM UART timeout\"}");
    }

    // ── Route: POST /test/lcd ─────────────────────────────────────────────────

    static void handleWroomLcd()
    {
        touchActivity();
        String preset = "PROCESS";
        if (server.hasArg("plain"))
        {
            cJSON* root = cJSON_Parse(server.arg("plain").c_str());
            if (root)
            {
                cJSON* p = cJSON_GetObjectItem(root, "preset");
                if (p && p->valuestring) preset = p->valuestring;
                cJSON_Delete(root);
            }
        }
        String cmd = String(UART_CMD_TEST_LCD_PREFIX) + preset;
        const String resp = UARTLink::queryWroom(cmd.c_str(), 1500);
        if (resp.length() > 0) sendJson(200, resp);
        else sendJson(504, "{\"ok\":false,\"test\":\"lcd\",\"message\":\"WROOM UART timeout\"}");
    }

    // ── Route: POST /test/mp3 ─────────────────────────────────────────────────

    static void handleWroomMp3()
    {
        touchActivity();
        int track = 1;
        int volume = 18;
        if (server.hasArg("plain"))
        {
            cJSON* root = cJSON_Parse(server.arg("plain").c_str());
            if (root)
            {
                cJSON* t = cJSON_GetObjectItem(root, "track");
                cJSON* v = cJSON_GetObjectItem(root, "volume");
                if (t && cJSON_IsNumber(t)) track = t->valueint;
                if (v && cJSON_IsNumber(v)) volume = v->valueint;
                cJSON_Delete(root);
            }
        }
        char cmdBuf[64];
        snprintf(cmdBuf, sizeof(cmdBuf), "%s%d:%d", UART_CMD_TEST_MP3_PREFIX, track, volume);
        const String resp = UARTLink::queryWroom(cmdBuf, 1500);
        if (resp.length() > 0) sendJson(200, resp);
        else sendJson(504, "{\"ok\":false,\"test\":\"mp3\",\"message\":\"WROOM UART timeout\"}");
    }

    // ── Route: POST /test/servo ───────────────────────────────────────────────

    static void handleWroomServo()
    {
        touchActivity();
        String door = "door1";
        String action = "open";
        if (server.hasArg("plain"))
        {
            cJSON* root = cJSON_Parse(server.arg("plain").c_str());
            if (root)
            {
                cJSON* d = cJSON_GetObjectItem(root, "door");
                cJSON* a = cJSON_GetObjectItem(root, "action");
                if (d && d->valuestring) door = d->valuestring;
                if (a && a->valuestring) action = a->valuestring;
                cJSON_Delete(root);
            }
        }
        char cmdBuf[64];
        snprintf(cmdBuf, sizeof(cmdBuf), "%s%s:%s", UART_CMD_TEST_SERVO_PREFIX, door.c_str(), action.c_str());
        const String resp = UARTLink::queryWroom(cmdBuf, 3500);
        if (resp.length() > 0) sendJson(200, resp);
        else sendJson(504, "{\"ok\":false,\"test\":\"servo\",\"message\":\"WROOM UART timeout\"}");
    }

    // ── Route: POST /test/stop ────────────────────────────────────────────────

    static void handleWroomStop()
    {
        touchActivity();
        UARTLink::queryWroom(UART_CMD_TEST_STOP, 800);
        sendJson(200, "{\"ok\":true,\"test\":\"stop\",\"message\":\"Stop broadcasted via CAM\"}");
    }

    // ── Route: POST /test/flash & /api/locate ─────────────────────────────────

    void triggerFlash(const char* action)
    {
        if (strcmp(action, "on") == 0)
        {
            flashBlinkCount = 0;
            flashLedState = true;
            digitalWrite(FLASH_LED_PIN, HIGH);
        }
        else if (strcmp(action, "off") == 0)
        {
            flashBlinkCount = 0;
            flashLedState = false;
            digitalWrite(FLASH_LED_PIN, LOW);
        }
        else // "blink"
        {
            // 8 state toggles = 4 full blinks
            flashBlinkCount = 8;
            flashLedState = true;
            digitalWrite(FLASH_LED_PIN, HIGH);
            nextFlashToggle = millis() + BLINK_INTERVAL_MS;
        }
    }

    static void handleFlash()
    {
        touchActivity();
        String action = "blink";
        if (server.hasArg("plain"))
        {
            cJSON* root = cJSON_Parse(server.arg("plain").c_str());
            if (root)
            {
                cJSON* a = cJSON_GetObjectItem(root, "action");
                if (a && a->valuestring) action = a->valuestring;
                cJSON_Delete(root);
            }
        }
        else if (server.hasArg("action"))
        {
            action = server.arg("action");
        }

        triggerFlash(action.c_str());
        sendJson(200, "{\"ok\":true,\"test\":\"flash\",\"action\":\"" + action + "\",\"message\":\"Flash LED action applied\"}");
    }

    // ── Init ──────────────────────────────────────────────────────────────────

    void init()
    {
        const char* headerKeys[] = {"X-Test-Token"};
        server.collectHeaders(headerKeys, 1);

        server.on("/test/status",       HTTP_GET,  handleStatus);
        server.on("/test/distance",     HTTP_GET,  handleDistance);
        server.on("/test/camera/frame", HTTP_GET,  handleCameraFrame);
        server.on("/test/capture",      HTTP_GET,  handleCameraFrame);
        server.on("/test/frame",        HTTP_GET,  handleCameraFrame);
        server.on("/test/server",       HTTP_POST, handleServerAI);
        server.on("/test/uart/ping",    HTTP_POST, handleUartPing);
        server.on("/test/mode/enter",   HTTP_POST, handleModeEnter);
        server.on("/test/mode/exit",    HTTP_POST, handleModeExit);
        server.on("/test/wroom/status", HTTP_GET,  handleWroomStatus);
        server.on("/test/switches",     HTTP_GET,  handleWroomSwitches);
        server.on("/test/i2c",          HTTP_GET,  handleWroomI2C);
        server.on("/test/lcd",          HTTP_POST, handleWroomLcd);
        server.on("/test/mp3",          HTTP_POST, handleWroomMp3);
        server.on("/test/servo",        HTTP_POST, handleWroomServo);
        server.on("/test/stop",         HTTP_POST, handleWroomStop);
        server.on("/test/flash",        HTTP_POST, handleFlash);
        server.on("/api/flash",         HTTP_POST, handleFlash);
        server.on("/api/locate",        HTTP_POST, handleFlash);

        pinMode(FLASH_LED_PIN, OUTPUT);
        digitalWrite(FLASH_LED_PIN, LOW);

        server.begin();
        lastActivity = millis();
        // No Serial prints here — UART0 is the WROOM link
    }

    // ── Update (call from main loop) ──────────────────────────────────────────

    void update()
    {
        // Service non-blocking flash blinking
        if (flashBlinkCount > 0 && millis() >= nextFlashToggle)
        {
            flashLedState = !flashLedState;
            digitalWrite(FLASH_LED_PIN, flashLedState ? HIGH : LOW);
            flashBlinkCount--;
            nextFlashToggle = millis() + BLINK_INTERVAL_MS;
            if (flashBlinkCount == 0)
            {
                flashLedState = false;
                digitalWrite(FLASH_LED_PIN, LOW);
            }
        }

        if (WiFi.status() == WL_CONNECTED)
        {
            if (!serverStarted)
            {
                server.begin();
                serverStarted = true;
                // No Serial prints — UART0 is the WROOM link
            }
            server.handleClient();
        }
        else
        {
            serverStarted = false;
        }

        // Auto-exit test mode after 5 minutes of HTTP inactivity
        if (inTestMode && (millis() - lastActivity >= IDLE_TIMEOUT_MS))
        {
            inTestMode = false;
            UARTLink::queryWroom(UART_CMD_TEST_EXIT, 1000);
        }
    }

    bool isInTestMode()
    {
        return inTestMode;
    }

} // namespace TestServerCam
