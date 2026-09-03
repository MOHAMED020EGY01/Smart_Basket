#include "ai_client.h"
#include "ai_config.h"

#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <cJSON.h>

#include "../../WIFI/src/wifi.h"

namespace AIClient
{

// =====================================================
// =====================================================
// JSON Response Parser (Using ESP-IDF cJSON)
// =====================================================
static DecisionResult parseResponse(const String& payload)
{
    DecisionResult decision;
    decision.status = AIResponseStatus::ERROR;
    decision.targetClass = TargetClass::OTHER;
    decision.direction = Direction::NONE;

    cJSON* root = cJSON_Parse(payload.c_str());
    if (root == nullptr)
    {
        Serial.println("[AI Client] JSON parse failed");
        return decision;
    }

    cJSON* successItem = cJSON_GetObjectItemCaseSensitive(root, "success");
    cJSON* statusItem = cJSON_GetObjectItemCaseSensitive(root, "status");
    cJSON* classItem = cJSON_GetObjectItemCaseSensitive(root, "class");
    cJSON* directionItem = cJSON_GetObjectItemCaseSensitive(root, "direction");

    // Check if server indicated an internal error or failure
    if (cJSON_IsBool(successItem) && !cJSON_IsTrue(successItem))
    {
        Serial.println("[AI Client] Server returned success=false -> Status: ERROR");
        cJSON_Delete(root);
        return decision;
    }

    // Parse class if available
    if (cJSON_IsString(classItem) && (classItem->valuestring != nullptr))
    {
        if (strcasecmp(classItem->valuestring, "can") == 0)
        {
            decision.targetClass = TargetClass::CAN;
        }
        else if (strcasecmp(classItem->valuestring, "glass") == 0)
        {
            decision.targetClass = TargetClass::GLASS;
        }
        else
        {
            decision.targetClass = TargetClass::OTHER;
        }
    }

    if (cJSON_IsString(statusItem) && (statusItem->valuestring != nullptr))
    {
        if (strcasecmp(statusItem->valuestring, "ACCEPTED") == 0)
        {
            decision.status = AIResponseStatus::ACCEPTED;
        }
        else if (strcasecmp(statusItem->valuestring, "REJECT") == 0)
        {
            decision.status = AIResponseStatus::REJECT;
        }
        else
        {
            decision.status = AIResponseStatus::ERROR;
        }
    }
    else
    {
        decision.status = AIResponseStatus::ERROR;
    }

    // Direction & Class Validation for ACCEPTED decisions
    if (decision.status == AIResponseStatus::ACCEPTED)
    {
        if (cJSON_IsString(directionItem) && (directionItem->valuestring != nullptr))
        {
            if (strcasecmp(directionItem->valuestring, "right") == 0)
            {
                decision.direction = Direction::RIGHT;
            }
            else if (strcasecmp(directionItem->valuestring, "left") == 0)
            {
                decision.direction = Direction::LEFT;
            }
            else
            {
                decision.direction = Direction::NONE;
            }
        }

        // Fallback matching between targetClass and direction
        if (decision.targetClass == TargetClass::CAN && decision.direction == Direction::NONE)
        {
            decision.direction = Direction::RIGHT;
        }
        else if (decision.targetClass == TargetClass::GLASS && decision.direction == Direction::NONE)
        {
            decision.direction = Direction::LEFT;
        }

        if (decision.direction == Direction::RIGHT && decision.targetClass == TargetClass::OTHER)
        {
            decision.targetClass = TargetClass::CAN;
        }
        else if (decision.direction == Direction::LEFT && decision.targetClass == TargetClass::OTHER)
        {
            decision.targetClass = TargetClass::GLASS;
        }

        // If ACCEPTED but targetClass is OTHER or direction is NONE, treat as safe ERROR
        if (decision.targetClass == TargetClass::OTHER || decision.direction == Direction::NONE)
        {
            Serial.println("[AI Client] Warning: ACCEPTED response without valid Can/Glass class -> Fallback to ERROR");
            decision.status = AIResponseStatus::ERROR;
            decision.direction = Direction::NONE;
        }
    }

    cJSON_Delete(root);
    return decision;
}

// =====================================================
// HTTP Client: Request AI Decision from FastAPI
// =====================================================
DecisionResult requestDecision()
{
    DecisionResult decision;
    decision.status = AIResponseStatus::ERROR;
    decision.direction = Direction::NONE;

    if (!WiFiModule::isConnected())
    {
        Serial.println("[AI Client] WiFi is disconnected, cannot query FastAPI -> ERROR");
        return decision;
    }

    HTTPClient http;
    http.setTimeout(AIConfig::HTTP_TIMEOUT_MS);

    char url[128];
    snprintf(url, sizeof(url), "http://%s:%u%s",
             AIConfig::SERVER_HOST,
             AIConfig::SERVER_PORT,
             AIConfig::SCAN_ENDPOINT);

    Serial.printf("[AI Client] Sending inference request to: %s\n", url);

    if (!http.begin(url))
    {
        Serial.println("[AI Client] Unable to connect to host -> ERROR");
        return decision;
    }

    http.addHeader("Content-Type", "application/json");
    const int httpCode = http.POST((uint8_t*)nullptr, 0);

    if (httpCode == HTTP_CODE_OK)
    {
        const String responsePayload = http.getString();
        Serial.printf("[AI Client] Response payload: %s\n", responsePayload.c_str());
        decision = parseResponse(responsePayload);
    }
    else
    {
        Serial.printf("[AI Client] HTTP request failed with code: %d (%s) -> ERROR\n",
                      httpCode,
                      http.errorToString(httpCode).c_str());
        decision.status = AIResponseStatus::ERROR;
    }

    http.end();
    return decision;
}

// =====================================================
// HTTP Client: Send Single JPEG Frame to FastAPI
// =====================================================
DecisionResult sendSingleFrame(const uint8_t* jpegData, size_t jpegSize)
{
    DecisionResult decision;
    decision.status = AIResponseStatus::ERROR;
    decision.direction = Direction::NONE;

    if (jpegData == nullptr || jpegSize == 0)
    {
        Serial.println("[AI Client] Invalid JPEG data buffer -> ERROR");
        return decision;
    }

    if (!WiFiModule::isConnected())
    {
        Serial.println("[AI Client] WiFi is disconnected, cannot upload image -> ERROR");
        return decision;
    }

    HTTPClient http;
    http.setTimeout(AIConfig::HTTP_TIMEOUT_MS);

    char url[128];
    snprintf(url, sizeof(url), "http://%s:%u%s",
             AIConfig::SERVER_HOST,
             AIConfig::SERVER_PORT,
             AIConfig::SCAN_ENDPOINT);

    Serial.printf("[AI Client] Uploading single JPEG frame (%u bytes) to: %s\n",
                  static_cast<unsigned int>(jpegSize), url);

    if (!http.begin(url))
    {
        Serial.println("[AI Client] Unable to connect to host -> ERROR");
        return decision;
    }

    http.addHeader("Content-Type", "image/jpeg");
    const int httpCode = http.POST(const_cast<uint8_t*>(jpegData), jpegSize);

    if (httpCode == HTTP_CODE_OK)
    {
        const String responsePayload = http.getString();
        Serial.printf("[AI Client] Response payload: %s\n", responsePayload.c_str());
        decision = parseResponse(responsePayload);
    }
    else
    {
        Serial.printf("[AI Client] HTTP POST failed with code: %d (%s) -> ERROR\n",
                      httpCode,
                      http.errorToString(httpCode).c_str());
        decision.status = AIResponseStatus::ERROR;
    }

    http.end();
    return decision;
}

} // namespace AIClient

