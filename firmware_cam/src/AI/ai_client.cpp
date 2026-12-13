#include "ai_client.h"
#include "../CONFIG/system_config.h"
#include "../CONFIG/secrets.h"
#include "../WIFI/wifi.h"
#include "uart_protocol.h"
#include <HTTPClient.h>
#include <WiFiClient.h>
#include <cJSON.h>

namespace AIClient
{
    static AIResult parseResponse(const String& payload)
    {
        AIResult res;
        res.decision = DecisionClass::ERROR_RESPONSE;
        res.errorCode = UART_ERR_BAD_RESPONSE;

        cJSON* root = cJSON_Parse(payload.c_str());
        if (!root) return res;

        cJSON* idItem   = cJSON_GetObjectItemCaseSensitive(root, "class_id");
        cJSON* confItem = cJSON_GetObjectItemCaseSensitive(root, "confidence");

        if (!cJSON_IsNumber(idItem) || !cJSON_IsNumber(confItem))
        {
            cJSON_Delete(root);
            return res;
        }

        const int classId = idItem->valueint;
        res.confidence = static_cast<float>(confItem->valuedouble);
        cJSON_Delete(root);

        if (res.confidence < SystemConfig::AI_CONFIDENCE_THRESHOLD)
        {
            res.decision = DecisionClass::REJECT;
            res.errorCode = nullptr;
            return res;
        }

        switch (classId)
        {
            case 0:  res.decision = DecisionClass::CAN;    res.errorCode = nullptr; break;
            case 1:  res.decision = DecisionClass::GLASS;  res.errorCode = nullptr; break;
            case 2:  res.decision = DecisionClass::BOTTLE; res.errorCode = nullptr; break;
            case -1: res.decision = DecisionClass::REJECT; res.errorCode = nullptr; break;
            default: res.decision = DecisionClass::ERROR_RESPONSE; res.errorCode = UART_ERR_BAD_RESPONSE; break;
        }
        return res;
    }

    AIResult uploadFrame(const uint8_t* jpegData, size_t jpegSize, const char* telemetryJson)
    {
        AIResult result;
        result.decision = DecisionClass::ERROR_RESPONSE;
        result.errorCode = UART_ERR_SERVER_TIMEOUT;

        if (!jpegData || jpegSize == 0) { result.errorCode = UART_ERR_CAM_FAIL; return result; }
        if (!WiFiModule::isConnected()) { result.errorCode = UART_ERR_WIFI; return result; }

        const String url = String(Secrets::SERVER_URL) + SystemConfig::AI_ENDPOINT;
        for (uint8_t attempt = 1; attempt <= SystemConfig::AI_RETRY_COUNT; ++attempt)
        {
            WiFiClient client;
            HTTPClient http;
            if (!http.begin(client, url)) { result.errorCode = UART_ERR_SERVER_TIMEOUT; continue; }

            http.setTimeout(SystemConfig::AI_HTTP_TIMEOUT_MS);
            http.addHeader("Content-Type", "image/jpeg");
            http.addHeader("Connection", "close");
            if (telemetryJson && strlen(telemetryJson) > 0)
            {
                http.addHeader("X-Basket-Telemetry", telemetryJson);
            }

            const int httpCode = http.POST(const_cast<uint8_t*>(jpegData), jpegSize);
            if (httpCode == HTTP_CODE_OK)
            {
                result = parseResponse(http.getString());
                http.end();
                return result;
            }
            http.end();
            delay(100);
        }
        return result;
    }

    bool sendHeartbeat(uint32_t seq, uint32_t uptimeS, int8_t rssi)
    {
        if (!WiFiModule::isConnected()) return false;

        const String url = String(Secrets::SERVER_URL) + "/api/baskets/sync";
        WiFiClient client;
        HTTPClient http;
        if (!http.begin(client, url)) return false;

        http.setTimeout(3000);
        http.addHeader("Content-Type", "application/json");
        http.addHeader("X-Device-Key", "smartcart-fleet-device-key");
        http.addHeader("Connection", "close");

        char payload[192];
        snprintf(payload, sizeof(payload),
            "{\"basket_id\":\"SC-5368F0\",\"boot_id\":\"b1\",\"seq\":%u,\"uptime_s\":%u,\"rssi\":%d}",
            seq, uptimeS, (int)rssi);

        const int code = http.POST(payload);
        http.end();
        return (code == HTTP_CODE_OK);
    }
}
