#pragma once

#include <Arduino.h>
#include "uart_protocol.h"

namespace UARTLink
{
    enum class IncomingEvent : uint8_t
    {
        NONE = 0,
        CAPTURE,
        BUSY,
        READY,
        PING,
        PONG
    };

    void init();
    IncomingEvent update();

    // Returns latest microbus telemetry JSON payload received from WROOM
    const char* getLatestTelemetry();

    void sendProcess();
    void sendResult(const char* targetClass);
    void sendError(const char* errorCode);
    void sendPing();
    void sendPong();

    // Sends a diagnostic command to WROOM and waits for the RESP:<JSON> line
    String queryWroom(const char* cmd, uint32_t timeoutMs = 1500);
}
