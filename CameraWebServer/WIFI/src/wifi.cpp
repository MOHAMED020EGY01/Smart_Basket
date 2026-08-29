#include "wifi.h"
#include "wifi_config.h"

#include <Arduino.h>
#include <WiFi.h>

namespace WiFiModule
{

    bool init()
    {
        WiFi.mode(WIFI_STA);
        WiFi.setSleep(false);
        WiFi.setAutoReconnect(true);

        if constexpr (WiFiConfig::USE_STATIC_IP)
        {
            if (!WiFi.config(
                    WiFiConfig::LOCAL_IP,
                    WiFiConfig::GATEWAY,
                    WiFiConfig::SUBNET,
                    WiFiConfig::PRIMARY_DNS,
                    WiFiConfig::SECONDARY_DNS))
            {
                Serial.println("[WiFi] ERROR: Static IP configuration failed");
            }
            else
            {
                Serial.printf("[WiFi] Mode: STATIC IP (%s)\n", WiFiConfig::LOCAL_IP.toString().c_str());
            }
        }
        else
        {
            Serial.println("[WiFi] Mode: DHCP (Automatic IP)");
        }

        WiFi.begin(WiFiConfig::SSID, WiFiConfig::PASSWORD);

        Serial.print("[WiFi] Connecting");

        const uint32_t startTime = millis();

        while (WiFi.status() != WL_CONNECTED)
        {
            if (millis() - startTime >= WiFiConfig::CONNECT_TIMEOUT_MS)
            {
                Serial.println();
                Serial.println("[WiFi] Connection timeout");
                return false;
            }

            delay(WiFiConfig::RETRY_DELAY_MS);
            Serial.print(".");
        }

        Serial.println();
        Serial.println("[WiFi] Connected successfully");
        Serial.print("[WiFi] IP Address: ");
        Serial.println(WiFi.localIP());
        Serial.print("[WiFi] Gateway: ");
        Serial.println(WiFi.gatewayIP());
        Serial.print("[WiFi] Subnet: ");
        Serial.println(WiFi.subnetMask());
        Serial.print("[WiFi] DNS: ");
        Serial.println(WiFi.dnsIP());

        return true;
    }

    bool isConnected()
    {
        return (WiFi.status() == WL_CONNECTED);
    }

    void disconnect()
    {
        WiFi.disconnect(true);
    }

} // namespace WiFiModule