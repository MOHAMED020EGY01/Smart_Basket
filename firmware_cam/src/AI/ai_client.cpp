#include "ai_client.h"
#include "../CONFIG/system_config.h"
#include "../WIFI/wifi.h"
#include "../TEST/test_server_cam.h"
#include "uart_protocol.h"
#include <HTTPClient.h>
#include <WiFiClient.h>
#include <cJSON.h>

namespace AIClient
{
    // Static storage for acknowledged command IDs (max 10)
    static int s_ackedCommands[10];
    static uint8_t s_ackedCount = 0;

    static AIResult parseResponse(const String& payload)
    {
        AIResult res;
        res.decision = DecisionClass::ERROR_RESPONSE;
        res.errorCode = UART_ERR_BAD_RESPONSE;

        cJSON* root = cJSON_Parse(payload.c_str());
        if (!root) return res;

        cJSON* actionItem = cJSON_GetObjectItemCaseSensitive(root, "action");
        cJSON* doorItem   = cJSON_GetObjectItemCaseSensitive(root, "door");
        cJSON* idItem     = cJSON_GetObjectItemCaseSensitive(root, "class_id");
        cJSON* confItem   = cJSON_GetObjectItemCaseSensitive(root, "confidence");

        if (cJSON_IsNumber(confItem))
        {
            res.confidence = static_cast<float>(confItem->valuedouble);
        }

        // 1. Prioritize Server-Driven Action Decision
        if (cJSON_IsString(actionItem) && (actionItem->valuestring != nullptr))
        {
            const char* act = actionItem->valuestring;
            if (strcasecmp(act, "reject") == 0)
            {
                res.decision = DecisionClass::REJECT;
                res.errorCode = nullptr;
                cJSON_Delete(root);
                return res;
            }
            else if (strcasecmp(act, "open") == 0)
            {
                if (cJSON_IsString(doorItem) && (doorItem->valuestring != nullptr))
                {
                    const char* d = doorItem->valuestring;
                    // Strict numbered physical door dispatch
                    if      (strcasecmp(d, "door1") == 0)  res.decision = DecisionClass::DOOR1;
                    else if (strcasecmp(d, "door2") == 0)  res.decision = DecisionClass::DOOR2;
                    else if (strcasecmp(d, "door3") == 0)  res.decision = DecisionClass::DOOR3;
                    // Safety: unknown door value → REJECT
                    else                                   res.decision = DecisionClass::REJECT;
                    res.errorCode = nullptr;
                    cJSON_Delete(root);
                    return res;
                }
            }
        }

        // 2. Fallback to class_id if server did not include explicit action
        if (cJSON_IsNumber(idItem))
        {
            const int classId = idItem->valueint;
            switch (classId)
            {
                case 0:  res.decision = DecisionClass::DOOR1;  res.errorCode = nullptr; break;
                case 1:  res.decision = DecisionClass::DOOR2;  res.errorCode = nullptr; break;
                case 2:  res.decision = DecisionClass::DOOR3;  res.errorCode = nullptr; break;
                case -1: res.decision = DecisionClass::REJECT; res.errorCode = nullptr; break;
                default: res.decision = DecisionClass::ERROR_RESPONSE; res.errorCode = UART_ERR_BAD_RESPONSE; break;
            }
        }

        cJSON_Delete(root);
        return res;
    }

    AIResult uploadFrame(const uint8_t* jpegData, size_t jpegSize, const char* telemetryJson)
    {
        AIResult result;
        result.decision = DecisionClass::ERROR_RESPONSE;
        result.errorCode = UART_ERR_SERVER_TIMEOUT;

        if (!jpegData || jpegSize == 0) { result.errorCode = UART_ERR_CAM_FAIL; return result; }
        if (!WiFiModule::isConnected()) { result.errorCode = UART_ERR_WIFI; return result; }

        const String url = String(WiFiModule::getServerUrl()) + SystemConfig::AI_ENDPOINT;
        for (uint8_t attempt = 1; attempt <= SystemConfig::AI_RETRY_COUNT; ++attempt)
        {
            WiFiClient client;
            HTTPClient http;
            if (!http.begin(client, url)) { result.errorCode = UART_ERR_SERVER_TIMEOUT; continue; }

            http.setTimeout(SystemConfig::AI_HTTP_TIMEOUT_MS);
            http.addHeader("Content-Type", "image/jpeg");
            http.addHeader("Connection", "close");
            http.addHeader("X-Basket-ID", WiFiModule::getBasketId());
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

    bool sendHeartbeat(uint32_t seq, uint32_t uptimeS, int8_t rssi, const int* ackedIds, uint8_t ackedCount)
    {
        if (!WiFiModule::isConnected()) return false;

        const String url = String(WiFiModule::getServerUrl()) + "/api/baskets/sync";
        WiFiClient client;
        HTTPClient http;
        if (!http.begin(client, url)) return false;

        http.setTimeout(3000);
        http.addHeader("Content-Type", "application/json");
        http.addHeader("X-Device-Key", "smartcart-fleet-device-key");
        http.addHeader("Connection", "close");

        // Build acked_commands array string
        char ackedStr[128] = {0};
        if (ackedIds && ackedCount > 0)
        {
            char* ptr = ackedStr;
            for (uint8_t i = 0; i < ackedCount && i < 10; ++i)
            {
                if (i > 0) ptr += sprintf(ptr, ",");
                ptr += sprintf(ptr, "%d", ackedIds[i]);
            }
        }

        char payload[256];
        snprintf(payload, sizeof(payload),
            "{\"basket_id\":\"%s\",\"boot_id\":\"b1\",\"seq\":%u,\"uptime_s\":%u,\"rssi\":%d,\"acked_commands\":[%s]}",
            WiFiModule::getBasketId(), seq, uptimeS, (int)rssi, ackedStr);

        const int code = http.POST(payload);
        
        if (code == HTTP_CODE_OK)
        {
            // Parse response body to extract commands
            String responseBody = http.getString();
            http.end();

            cJSON* root = cJSON_Parse(responseBody.c_str());
            if (root)
            {
                cJSON* commandsArray = cJSON_GetObjectItemCaseSensitive(root, "commands");
                if (cJSON_IsArray(commandsArray))
                {
                    const int cmdCount = cJSON_GetArraySize(commandsArray);
                    for (int i = 0; i < cmdCount && i < 5; ++i)  // Max 5 commands per sync
                    {
                        cJSON* cmd = cJSON_GetArrayItem(commandsArray, i);
                        if (!cmd) continue;

                        cJSON* idItem = cJSON_GetObjectItemCaseSensitive(cmd, "id");
                        cJSON* typeItem = cJSON_GetObjectItemCaseSensitive(cmd, "type");
                        
                        if (!cJSON_IsNumber(idItem) || !cJSON_IsString(typeItem)) continue;

                        const int cmdId = idItem->valueint;
                        const char* cmdType = typeItem->valuestring;

                        // Execute command
                        if (strcmp(cmdType, "locate") == 0)
                        {
                            // Flash LED to help locate basket
                            TestServerCam::triggerFlash("blink");
                            
                            // Store ack
                            if (s_ackedCount < 10)
                            {
                                s_ackedCommands[s_ackedCount++] = cmdId;
                            }
                        }
                        else if (strcmp(cmdType, "reset-counts") == 0)
                        {
                            // CAM just acknowledges; actual reset happens on WROOM
                            if (s_ackedCount < 10)
                            {
                                s_ackedCommands[s_ackedCount++] = cmdId;
                            }
                        }
                        // Unknown commands are silently ignored
                    }
                }
                cJSON_Delete(root);
            }
            return true;
        }
        
        http.end();
        return false;
    }

    uint8_t getPendingAckCount()
    {
        return s_ackedCount;
    }

    const int* getAckedCommandsArray()
    {
        return s_ackedCommands;
    }

    void clearAckedCommands()
    {
        s_ackedCount = 0;
    }
}
