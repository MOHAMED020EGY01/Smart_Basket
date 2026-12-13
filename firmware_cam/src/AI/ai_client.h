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
    DOOR1,
    DOOR2,
    DOOR3,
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
    
    // Heartbeat with optional acknowledged command IDs
    bool sendHeartbeat(uint32_t seq, uint32_t uptimeS, int8_t rssi, const int* ackedIds = nullptr, uint8_t ackedCount = 0);
    
    // Returns count of pending acknowledged commands (for external tracking)
    uint8_t getPendingAckCount();
    
    // Returns pointer to internal acknowledged commands array (for passing to sendHeartbeat)
    const int* getAckedCommandsArray();
    
    // Clears the internal acknowledged commands array
    void clearAckedCommands();
}

