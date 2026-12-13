#include "workflow.h"
#include "workflow_doors.h"
#include "../UART/uart_link.h"
#include "../UART/test_handler.h"
#include "../SERVO/servo.h"
#include "../SWITCHES/switches.h"
#include "../LCD/lcd.h"
#include "../MP3/mp3.h"
#include "../HC-SR04/hc.h"
#include "../CONFIG/timing_config.h"
#include <cstring>

namespace Workflow
{
    static State currentState = State::HOMING;
    static unsigned long stateEntryTime = 0;
    static DoorContext doorCtx = { DoorId::DOOR1, SwitchId::SERVO_DOOR1_OPEN, SwitchId::SERVO_DOOR1_CLOSE };
    static char activeErrorCode[16] = "";
    static uint8_t homingDoorIndex = 0;

    void transitionTo(State newState) { currentState = newState; stateEntryTime = millis(); }
    State getState() { return currentState; }

    void triggerError(const char* code)
    {
        ServoModule::stopAll();
        strncpy(activeErrorCode, code ? code : "UNKNOWN", sizeof(activeErrorCode) - 1);
        activeErrorCode[sizeof(activeErrorCode) - 1] = '\0';
        LCD::showError(activeErrorCode);
        MP3Module::playError();
        UARTLink::sendErrorEvent(activeErrorCode);
        transitionTo(State::ERROR_DISPLAY);
    }

    bool init()
    {
        UARTLink::init(); Switches::init(); ServoModule::init(); LCD::init(); MP3Module::init(); HCModule::init();
        LCD::show("Smart Basket", "Homing Doors...");
        homingDoorIndex = 0;
        transitionTo(State::HOMING);
        return true;
    }

    static void handleAccepted(DoorId id, const char* name)
    {
        setupDoorSwitches(id, doorCtx);
        LCD::showAccepted(name);
        MP3Module::playAccepted();
        UARTLink::sendBusy();
        transitionTo(State::ACCEPTED);
    }

    static bool camProcessReceived = false;

    static inline bool isResultEvent(UARTLink::IncomingEvent evt)
    {
        return (evt == UARTLink::IncomingEvent::RESULT_DOOR1 ||
                evt == UARTLink::IncomingEvent::RESULT_DOOR2 ||
                evt == UARTLink::IncomingEvent::RESULT_DOOR3 ||
                evt == UARTLink::IncomingEvent::RESULT_REJECT);
    }

    // Pending result buffering: hold PROCESS display for RESULT_HOLD_MS after result arrives
    static UARTLink::IncomingEvent pendingResult   = UARTLink::IncomingEvent::NONE;
    static unsigned long           resultReceivedAt = 0;

    void update()
    {
        Switches::update();
        const UARTLink::IncomingEvent evt = UARTLink::update();
        const unsigned long elapsed = millis() - stateEntryTime;

        switch (currentState)
        {
            case State::HOMING: handleDoorHoming(homingDoorIndex, stateEntryTime, doorCtx); break;

            case State::READY:
                if (evt == UARTLink::IncomingEvent::PING) UARTLink::sendPong();
                if (HCModule::wasTriggered())
                {
                    const float d = HCModule::readDistanceCm();
                    HCModule::disable(); 
                    LCD::showScan(); 
                    MP3Module::playScan();
                    UARTLink::sendCapture(d); 
                    camProcessReceived = false;
                    pendingResult      = UARTLink::IncomingEvent::NONE;
                    resultReceivedAt   = 0;
                    transitionTo(State::CAPTURE);
                }
                break;

            case State::CAPTURE:
                if (evt == UARTLink::IncomingEvent::PROCESS) 
                {
                    camProcessReceived = true;
                }
                else if (isResultEvent(evt))
                {
                    camProcessReceived = true;
                    pendingResult      = evt;
                }
                else if (evt == UARTLink::IncomingEvent::ERROR_WIFI)           triggerError(UART_ERR_WIFI);
                else if (evt == UARTLink::IncomingEvent::ERROR_SERVER_TIMEOUT) triggerError(UART_ERR_SERVER_TIMEOUT);
                else if (evt == UARTLink::IncomingEvent::ERROR_CAM_FAIL)       triggerError("CAM_FAIL");
                
                // Keep SCAN display & audio visible for at least 700ms before showing PROCESS
                if (camProcessReceived && elapsed >= 700)
                {
                    LCD::showProcess();
                    if (pendingResult != UARTLink::IncomingEvent::NONE)
                    {
                        resultReceivedAt = millis();
                    }
                    transitionTo(State::PROCESS);
                }
                else if (elapsed >= 5000) triggerError("CAM_TIMEOUT");
                break;

            case State::PROCESS:
                // Step 1: Receive result once and buffer it (keep showing PROCESS... screen)
                if (pendingResult == UARTLink::IncomingEvent::NONE)
                {
                    if      (evt == UARTLink::IncomingEvent::RESULT_DOOR1)   { pendingResult = evt; resultReceivedAt = millis(); }
                    else if (evt == UARTLink::IncomingEvent::RESULT_DOOR2)   { pendingResult = evt; resultReceivedAt = millis(); }
                    else if (evt == UARTLink::IncomingEvent::RESULT_DOOR3)   { pendingResult = evt; resultReceivedAt = millis(); }
                    else if (evt == UARTLink::IncomingEvent::RESULT_REJECT)  { pendingResult = evt; resultReceivedAt = millis(); }
                    else if (evt == UARTLink::IncomingEvent::ERROR_WIFI)           triggerError(UART_ERR_WIFI);
                    else if (evt == UARTLink::IncomingEvent::ERROR_SERVER_TIMEOUT) triggerError(UART_ERR_SERVER_TIMEOUT);
                    else if (elapsed >= TimingConfig::PROCESS_UART_TIMEOUT_MS)     triggerError("TIMEOUT");
                }

                // Step 2: After RESULT_HOLD_MS delay, act on the buffered result
                if (pendingResult != UARTLink::IncomingEvent::NONE &&
                    millis() - resultReceivedAt >= TimingConfig::RESULT_HOLD_MS)
                {
                    const UARTLink::IncomingEvent r = pendingResult;
                    pendingResult = UARTLink::IncomingEvent::NONE;

                    if      (r == UARTLink::IncomingEvent::RESULT_DOOR1)   handleAccepted(DoorId::DOOR1, "DOOR 1");
                    else if (r == UARTLink::IncomingEvent::RESULT_DOOR2)   handleAccepted(DoorId::DOOR2, "DOOR 2");
                    else if (r == UARTLink::IncomingEvent::RESULT_DOOR3)   handleAccepted(DoorId::DOOR3, "DOOR 3");
                    else if (r == UARTLink::IncomingEvent::RESULT_REJECT) { LCD::showReject(); MP3Module::playReject(); transitionTo(State::REJECT_DISPLAY); }
                }
                break;

            case State::ACCEPTED: ServoModule::open(doorCtx.activeDoor); transitionTo(State::DOOR_OPENING); break;
            case State::DOOR_OPENING: handleDoorOpening(elapsed, doorCtx); break;
            case State::DOOR_WAIT_OPEN:
                if (elapsed >= TimingConfig::DOOR_WAIT_OPEN_MS) { ServoModule::close(doorCtx.activeDoor); transitionTo(State::DOOR_CLOSING); }
                break;
            case State::DOOR_CLOSING: handleDoorClosing(elapsed, doorCtx); break;
            case State::THANK_YOU: if (elapsed >= TimingConfig::THANKS_DISPLAY_MS) transitionTo(State::COOLDOWN); break;
            case State::REJECT_DISPLAY: if (elapsed >= TimingConfig::REJECT_DISPLAY_MS) transitionTo(State::COOLDOWN); break;
            case State::ERROR_DISPLAY: if (elapsed >= TimingConfig::ERROR_DISPLAY_MS) transitionTo(State::COOLDOWN); break;
            case State::COOLDOWN:
                if (elapsed >= TimingConfig::COOLDOWN_MS)
                {
                    UARTLink::sendReady(); LCD::showReady(); HCModule::enable(); transitionTo(State::READY);
                }
                break;
            case State::TEST:
                if (evt == UARTLink::IncomingEvent::PING) UARTLink::sendPong();
                TestHandler::update();
                break;
        }
    }

    bool enterTestMode() { ServoModule::stopAll(); transitionTo(State::TEST); return true; }
    void exitTestMode() { transitionTo(State::HOMING); }
}
