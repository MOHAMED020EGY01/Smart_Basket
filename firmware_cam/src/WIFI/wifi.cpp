#include "wifi.h"
#include "../CONFIG/system_config.h"
#include "../CONFIG/secrets.h"

#include <WiFi.h>
#include <ESPmDNS.h>

namespace WiFiModule
{
    static constexpr const char* HOSTNAME = "smartcart-cam";
    static unsigned long lastReconnectAttempt = 0;
    static bool isMdnsStarted = false;

    bool init()
    {
        WiFi.mode(WIFI_STA);
        WiFi.setSleep(false);
        WiFi.setAutoReconnect(true);
        WiFi.setHostname(HOSTNAME);

        for (uint8_t attempt = 1; attempt <= SystemConfig::WIFI_MAX_RETRIES; ++attempt)
        {
            WiFi.begin(Secrets::WIFI_SSID, Secrets::WIFI_PASSWORD);

            const uint32_t startTime = millis();
            while (WiFi.status() != WL_CONNECTED)
            {
                if (millis() - startTime >= SystemConfig::WIFI_CONNECT_TIMEOUT_MS)
                {
                    break;
                }
                delay(SystemConfig::WIFI_RETRY_DELAY_MS);
            }

            if (WiFi.status() == WL_CONNECTED)
            {
                if (MDNS.begin(HOSTNAME))
                {
                    MDNS.addService("http", "tcp", 80);
                    isMdnsStarted = true;
                }
                return true;
            }

            // Exponential backoff between retries (e.g. 500ms, 1000ms, 2000ms...)
            delay(SystemConfig::WIFI_RETRY_DELAY_MS * attempt);
        }

        // Return false on failure without freezing or blocking forever!
        return false;
    }

    bool isConnected()
    {
        return (WiFi.status() == WL_CONNECTED);
    }

    void checkReconnect()
    {
        if (!isConnected())
        {
            isMdnsStarted = false;
            const unsigned long now = millis();
            if (now - lastReconnectAttempt >= 5000)
            {
                lastReconnectAttempt = now;
                WiFi.reconnect();
            }
        }
        else if (!isMdnsStarted)
        {
            if (MDNS.begin(HOSTNAME))
            {
                MDNS.addService("http", "tcp", 80);
                isMdnsStarted = true;
            }
        }
    }
}
