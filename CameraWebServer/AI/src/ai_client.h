#pragma once

#include <Arduino.h>

// =====================================================
// AI Client Types & Models
// =====================================================

enum class AIResponseStatus
{
    ACCEPTED, // Valid AI Decision: Accepted (Can / Glass)
    REJECT,   // Valid AI Decision: Rejected (Other / No target / <3 frames)
    ERROR     // Network, timeout, camera, server 5xx, or JSON parse failure
};

enum class TargetClass
{
    CAN,
    GLASS,
    OTHER
};

enum class Direction
{
    RIGHT, // Can (Servo 1)
    LEFT,  // Glass (Servo 2)
    NONE   // Other / No target / Reject / Error
};

struct DecisionResult
{
    AIResponseStatus status = AIResponseStatus::ERROR;
    TargetClass targetClass = TargetClass::OTHER;
    Direction direction = Direction::NONE;
};

namespace AIClient
{
    // Requests AI decision from the FastAPI Python server (Stream mode trigger)
    DecisionResult requestDecision();

    // Sends raw JPEG frame bytes via HTTP POST to FastAPI /scan (Single frame mode)
    DecisionResult sendSingleFrame(const uint8_t* jpegData, size_t jpegSize);
}
