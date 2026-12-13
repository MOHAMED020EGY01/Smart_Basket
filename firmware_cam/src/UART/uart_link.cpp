#include "uart_link.h"
#include "../CONFIG/system_config.h"
#include <cstring>

namespace UARTLink
{
    static char lineBuffer[UART_MAX_LINE_LEN];
    static size_t lineIndex = 0;
    static char latestTelemetryBuffer[UART_MAX_LINE_LEN] = "{}";

    void init()
    {
        Serial.begin(SystemConfig::UART_BAUD);
        lineIndex = 0;
        lineBuffer[0] = '\0';
        latestTelemetryBuffer[0] = '{';
        latestTelemetryBuffer[1] = '}';
        latestTelemetryBuffer[2] = '\0';
    }

    const char* getLatestTelemetry()
    {
        return latestTelemetryBuffer;
    }

    static IncomingEvent parseLine(const char* line)
    {
        // 1. Check for Microbus format: EVENT:<TYPE>:<JSON>
        if (strncmp(line, UART_MSG_EVENT_PREFIX, strlen(UART_MSG_EVENT_PREFIX)) == 0)
        {
            const char* rest = line + strlen(UART_MSG_EVENT_PREFIX);
            const char* colon = strchr(rest, ':');
            if (colon != nullptr)
            {
                // Copy the JSON payload
                strncpy(latestTelemetryBuffer, colon + 1, sizeof(latestTelemetryBuffer) - 1);
                latestTelemetryBuffer[sizeof(latestTelemetryBuffer) - 1] = '\0';

                // Match event type
                const size_t typeLen = colon - rest;
                if (strncmp(rest, UART_MSG_CAPTURE, typeLen) == 0 && typeLen == strlen(UART_MSG_CAPTURE)) return IncomingEvent::CAPTURE;
                if (strncmp(rest, UART_MSG_BUSY, typeLen) == 0 && typeLen == strlen(UART_MSG_BUSY))       return IncomingEvent::BUSY;
                if (strncmp(rest, UART_MSG_READY, typeLen) == 0 && typeLen == strlen(UART_MSG_READY))     return IncomingEvent::READY;
                if (strncmp(rest, "ERROR", typeLen) == 0 && typeLen == 5)                                  return IncomingEvent::ERROR;
            }
        }

        // 2. Legacy fallback
        if (strcmp(line, UART_MSG_CAPTURE) == 0) return IncomingEvent::CAPTURE;
        if (strcmp(line, UART_MSG_BUSY) == 0)    return IncomingEvent::BUSY;
        if (strcmp(line, UART_MSG_READY) == 0)   return IncomingEvent::READY;
        if (strcmp(line, UART_MSG_PING) == 0)    return IncomingEvent::PING;
        if (strcmp(line, UART_MSG_PONG) == 0)    return IncomingEvent::PONG;
        return IncomingEvent::NONE;
    }

    IncomingEvent update()
    {
        while (Serial.available() > 0)
        {
            const char c = static_cast<char>(Serial.read());
            if (c == '\r') continue;
            if (c == '\n')
            {
                lineBuffer[lineIndex] = '\0';
                IncomingEvent event = IncomingEvent::NONE;
                if (lineIndex > 0) event = parseLine(lineBuffer);
                lineIndex = 0;
                lineBuffer[0] = '\0';
                if (event != IncomingEvent::NONE) return event;
            }
            else
            {
                if (lineIndex < (UART_MAX_LINE_LEN - 1)) lineBuffer[lineIndex++] = c;
                else { lineIndex = 0; lineBuffer[0] = '\0'; }
            }
        }
        return IncomingEvent::NONE;
    }

    void sendProcess() { Serial.print(UART_MSG_PROCESS); Serial.print('\n'); }
    void sendPing()    { Serial.print(UART_MSG_PING); Serial.print('\n'); }
    void sendPong()    { Serial.print(UART_MSG_PONG); Serial.print('\n'); }

    void sendResult(const char* targetClass)
    {
        if (targetClass != nullptr && strcmp(targetClass, "REJECT") == 0)
            Serial.print(UART_MSG_RESULT_REJECT);
        else if (targetClass != nullptr)
        {
            Serial.print("RESULT:");
            Serial.print(targetClass);
        }
        else Serial.print(UART_MSG_RESULT_REJECT);
        Serial.print('\n');
    }

    void sendError(const char* errorCode)
    {
        Serial.print(UART_MSG_ERROR_PREFIX);
        if (errorCode != nullptr) Serial.print(errorCode);
        Serial.print('\n');
    }

    String queryWroom(const char* cmd, uint32_t timeoutMs)
    {
        if (!cmd) return "";

        // Flush any stale incoming data
        while (Serial.available() > 0) Serial.read();

        // Send command with newline
        Serial.print(cmd);
        Serial.print('\n');

        const uint32_t t0 = millis();
        String responseLine = "";

        while (millis() - t0 < timeoutMs)
        {
            while (Serial.available() > 0)
            {
                const char c = static_cast<char>(Serial.read());
                if (c == '\r') continue;
                if (c == '\n')
                {
                    if (responseLine.startsWith(UART_RESP_PREFIX))
                    {
                        return responseLine.substring(strlen(UART_RESP_PREFIX));
                    }
                    responseLine = ""; // reset for next line
                }
                else
                {
                    if (responseLine.length() < 512)
                    {
                        responseLine += c;
                    }
                }
            }
            delay(5);
        }
        return ""; // Timed out
    }

    bool pingWroom(uint32_t timeoutMs)
    {
        while (Serial.available() > 0) Serial.read();
        sendPing();
        const uint32_t t0 = millis();
        String line = "";
        while (millis() - t0 < timeoutMs)
        {
            while (Serial.available() > 0)
            {
                const char c = static_cast<char>(Serial.read());
                if (c == '\r') continue;
                if (c == '\n')
                {
                    if (line.equals(UART_MSG_PONG)) return true;
                    line = "";
                }
                else if (line.length() < 32)
                {
                    line += c;
                }
            }
            delay(5);
        }
        return false;
    }
}
