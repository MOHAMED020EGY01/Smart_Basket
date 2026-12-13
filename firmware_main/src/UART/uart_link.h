#pragma once

#include <Arduino.h>
#include "uart_protocol.h"

// =============================================================================
// firmware_main/src/UART/uart_link.h
// Non-blocking, line-buffered UART interface to the ESP32-CAM on UART2.
// =============================================================================

namespace UARTLink
{
    enum class IncomingEvent : uint8_t
    {
        NONE = 0,
        PROCESS,
        RESULT_DOOR1,
        RESULT_DOOR2,
        RESULT_DOOR3,
        RESULT_REJECT,
        ERROR_WIFI,
        ERROR_CAM_FAIL,
        ERROR_SERVER_TIMEOUT,
        ERROR_BAD_RESPONSE,
        PING,
        PONG
    };

    void init();
    IncomingEvent update();

    // Unified Microbus Dispatcher: sends EVENT:<type>:{payload}
    void sendMicrobus(const char* eventType, const char* stateStr, float distCm = -1.0f);

    void sendCapture(float distCm = -1.0f);
    void sendBusy(const char* doorName = "");
    void sendReady();
    void sendErrorEvent(const char* errorCode);
    void sendPing();
    void sendPong();
    void sendRawLine(const char* line);
}
