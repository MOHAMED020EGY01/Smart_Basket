#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_cam/src/AI/ai_client.h
// HTTP Client for uploading raw JPEG frames to FastAPI AI server.
// Contract:
//   Request:  POST /scan (Content-Type: image/jpeg)
//   Response: {"class_id": 0|1|2|-1, "class": "...", "confidence": 0.0-1.0}
// =============================================================================

enum class DecisionClass : uint8_t
{
    CAN,
    GLASS,
    BOTTLE,
    REJECT,
    ERROR_RESPONSE
};

struct AIResult
{
    DecisionClass decision = DecisionClass::ERROR_RESPONSE;
    float confidence = 0.0f;
    const char* errorCode = nullptr;
};

namespace AIClient
{
    AIResult uploadFrame(const uint8_t* jpegData, size_t jpegSize, const char* telemetryJson = nullptr);
    bool sendHeartbeat(uint32_t seq, uint32_t uptimeS, int8_t rssi);
}
