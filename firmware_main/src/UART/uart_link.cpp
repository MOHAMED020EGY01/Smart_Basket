#include "uart_link.h"
#include "test_handler.h"
#include "../CONFIG/pins.h"
#include "../CONFIG/timing_config.h"
#include "../SWITCHES/switches.h"
#include <cstring>

namespace UARTLink
{
    static HardwareSerial CamSerial(2);
    static char lineBuffer[UART_MAX_LINE_LEN];
    static size_t lineIndex = 0;

    void init()
    {
        CamSerial.begin(TimingConfig::UART_LINK_BAUD, SERIAL_8N1, Pins::UART_CAM_RX, Pins::UART_CAM_TX);
        lineIndex = 0;
        lineBuffer[0] = '\0';
    }

    static IncomingEvent parseLine(const char* line)
    {
        // First check if it is a Diagnostic Command from CAM
        if (TestHandler::handleCommand(line))
        {
            return IncomingEvent::NONE;
        }

        if (strcmp(line, UART_MSG_PROCESS) == 0)       return IncomingEvent::PROCESS;
        if (strcmp(line, UART_MSG_RESULT_CAN) == 0)    return IncomingEvent::RESULT_CAN;
        if (strcmp(line, UART_MSG_RESULT_GLASS) == 0)  return IncomingEvent::RESULT_GLASS;
        if (strcmp(line, UART_MSG_RESULT_BOTTLE) == 0) return IncomingEvent::RESULT_BOTTLE;
        if (strcmp(line, UART_MSG_RESULT_REJECT) == 0) return IncomingEvent::RESULT_REJECT;
        if (strcmp(line, UART_MSG_PING) == 0)          return IncomingEvent::PING;
        if (strcmp(line, UART_MSG_PONG) == 0)          return IncomingEvent::PONG;

        constexpr size_t prefixLen = sizeof(UART_MSG_ERROR_PREFIX) - 1;
        if (strncmp(line, UART_MSG_ERROR_PREFIX, prefixLen) == 0)
        {
            const char* errCode = line + prefixLen;
            if (strcmp(errCode, UART_ERR_WIFI) == 0)           return IncomingEvent::ERROR_WIFI;
            if (strcmp(errCode, UART_ERR_CAM_FAIL) == 0)       return IncomingEvent::ERROR_CAM_FAIL;
            if (strcmp(errCode, UART_ERR_SERVER_TIMEOUT) == 0) return IncomingEvent::ERROR_SERVER_TIMEOUT;
            if (strcmp(errCode, UART_ERR_BAD_RESPONSE) == 0)   return IncomingEvent::ERROR_BAD_RESPONSE;
        }
        return IncomingEvent::NONE;
    }

    IncomingEvent update()
    {
        while (CamSerial.available() > 0)
        {
            const char c = static_cast<char>(CamSerial.read());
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

    void sendMicrobus(const char* eventType, const char* stateStr, float distCm)
    {
        Switches::update();
        const bool co = Switches::isPressed(SwitchId::SERVO_CAN_OPEN);
        const bool cc = Switches::isPressed(SwitchId::SERVO_CAN_CLOSE);
        const bool go = Switches::isPressed(SwitchId::SERVO_GLASS_OPEN);
        const bool gc = Switches::isPressed(SwitchId::SERVO_GLASS_CLOSE);
        const bool bo = Switches::isPressed(SwitchId::SERVO_BOTTLE_OPEN);
        const bool bc = Switches::isPressed(SwitchId::SERVO_BOTTLE_CLOSE);

        char payload[256];
        snprintf(payload, sizeof(payload),
            "EVENT:%s:{\"st\":\"%s\",\"dist\":%.1f,\"sw\":{\"co\":%d,\"cc\":%d,\"go\":%d,\"gc\":%d,\"bo\":%d,\"bc\":%d}}",
            eventType ? eventType : "INFO",
            stateStr ? stateStr : "IDLE",
            distCm,
            co ? 1 : 0, cc ? 1 : 0,
            go ? 1 : 0, gc ? 1 : 0,
            bo ? 1 : 0, bc ? 1 : 0
        );

        CamSerial.print(payload);
        CamSerial.print('\n');
    }

    void sendCapture(float distCm) { sendMicrobus(UART_MSG_CAPTURE, "CAPTURE", distCm); }
    void sendBusy(const char* doorName)    { sendMicrobus(UART_MSG_BUSY, doorName ? doorName : "BUSY"); }
    void sendReady()               { sendMicrobus(UART_MSG_READY, "READY"); }
    void sendErrorEvent(const char* errorCode) { sendMicrobus("ERROR", errorCode ? errorCode : "UNKNOWN"); }
    void sendPing()    { CamSerial.print(UART_MSG_PING); CamSerial.print('\n'); }
    void sendPong()    { CamSerial.print(UART_MSG_PONG); CamSerial.print('\n'); }
    void sendRawLine(const char* line) { CamSerial.print(line); CamSerial.print('\n'); }
}
