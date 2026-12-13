#include "workflow.h"
#include <WiFi.h>
#include "../UART/uart_link.h"
#include "../WIFI/wifi.h"
#include "../CAMERA/camera.h"
#include "../AI/ai_client.h"
#include "../CONFIG/system_config.h"
#include "uart_protocol.h"

namespace Workflow
{
    static State currentState = State::BOOT;
    static unsigned long stateEntryTime = 0;
    static unsigned long lastHeartbeatTime = 0;
    static uint32_t syncSeq = 1;
    static Camera::CameraFrame activeFrame;
    static AIResult lastAiResult;

    static void transitionTo(State newState)
    {
        currentState = newState;
        stateEntryTime = millis();
    }

    bool init()
    {
        UARTLink::init();

        bool wifiOk = false;
        bool camOk = false;
        for (uint8_t attempt = 1; attempt <= SystemConfig::WIFI_MAX_RETRIES; ++attempt)
        {
            if (!wifiOk) wifiOk = WiFiModule::init();
            if (!camOk)  camOk = Camera::init();
            if (wifiOk && camOk) break;
            delay(500 * attempt);
        }

        if (!wifiOk || !camOk)
        {
            if (!wifiOk) UARTLink::sendError(UART_ERR_WIFI);
            else UARTLink::sendError(UART_ERR_CAM_FAIL);
            transitionTo(State::BOOT);
            return false;
        }

        transitionTo(State::IDLE);
        return true;
    }

    State getState() { return currentState; }

    void update()
    {
        WiFiModule::checkReconnect();
        const UARTLink::IncomingEvent uartEvent = UARTLink::update();
        const unsigned long elapsed = millis() - stateEntryTime;

        switch (currentState)
        {
            case State::BOOT:
                if (elapsed >= 5000) init();
                break;

            case State::IDLE:
                // Periodic Heartbeat to Server (every 15s) so Dashboard always shows ONLINE
                if (millis() - lastHeartbeatTime >= 15000)
                {
                    lastHeartbeatTime = millis();
                    AIClient::sendHeartbeat(syncSeq++, millis() / 1000, (int8_t)WiFi.RSSI());
                }

                if (uartEvent == UARTLink::IncomingEvent::BUSY) transitionTo(State::WAIT_READY);
                else if (uartEvent == UARTLink::IncomingEvent::CAPTURE)
                {
                    if (Camera::capture(activeFrame))
                    {
                        UARTLink::sendProcess();
                        transitionTo(State::UPLOAD);
                    }
                    else
                    {
                        UARTLink::sendError(UART_ERR_CAM_FAIL);
                        transitionTo(State::REPORT);
                    }
                }
                break;

            case State::UPLOAD:
                lastAiResult = AIClient::uploadFrame(activeFrame.data, activeFrame.size, UARTLink::getLatestTelemetry());
                Camera::release(activeFrame);
                transitionTo(State::REPORT);
                break;

            case State::REPORT:
                switch (lastAiResult.decision)
                {
                    case DecisionClass::CAN:    UARTLink::sendResult("CAN");    break;
                    case DecisionClass::GLASS:  UARTLink::sendResult("GLASS");  break;
                    case DecisionClass::BOTTLE: UARTLink::sendResult("BOTTLE"); break;
                    case DecisionClass::REJECT: UARTLink::sendResult("REJECT"); break;
                    default:
                        UARTLink::sendError(lastAiResult.errorCode ? lastAiResult.errorCode : UART_ERR_BAD_RESPONSE);
                        break;
                }
                transitionTo(State::WAIT_READY);
                break;

            case State::WAIT_READY:
                if (uartEvent == UARTLink::IncomingEvent::READY || elapsed >= SystemConfig::WAIT_READY_TIMEOUT_MS)
                {
                    transitionTo(State::IDLE);
                }
                break;
        }
    }
}
