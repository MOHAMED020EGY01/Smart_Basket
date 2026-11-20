#include "workflow.h"
#include "workflow_config.h"

#include <Arduino.h>

#include "../../CONFIG/src/system_config.h"
#include "../../AI/src/ai_client.h"
#include "../../AI/src/ai_config.h"
#include "../../CAMERA/src/camera.h"
#include "../../CAMERA/src/camera_config.h"
#include "../../HC-SR04/src/hc.h"
#include "../../SERVO/src/servo.h"
#include "../../LCD/src/lcd.h"

namespace Workflow
{

// =====================================================
// Internal State Variables
// =====================================================
static SystemState currentState = SystemState::READY;
static unsigned long stateStartTime = 0;
static DecisionResult lastDecision;

// =====================================================
// LCD Helper Functions
// =====================================================
static void displayReady()
{
    LCD::clear();
    LCD::setCursor(0, 0);
    LCD::print("Smart Basket");
    LCD::setCursor(0, 1);
    LCD::print("Ready");
}

static void displayScan()
{
    LCD::clear();
    LCD::setCursor(0, 0);
    LCD::print("SCAN...");
}

static void displayProcess()
{
    LCD::clear();
    LCD::setCursor(0, 0);
    LCD::print("PROCESS...");
}

static void displayAccepted()
{
    LCD::clear();
    LCD::setCursor(0, 0);
    LCD::print("ACCEPTED");
}

static void displayReject()
{
    LCD::clear();
    LCD::setCursor(0, 0);
    LCD::print("REJECT");
}

static void displayError()
{
    LCD::clear();
    LCD::setCursor(0, 0);
    LCD::print("ERROR");
    LCD::setCursor(0, 1);
    LCD::print("System Failure");
}

// =====================================================
// Safe Servo Movement Helpers (OPEN -> Reverse, CLOSE -> Forward)
// =====================================================
static void moveServo1Open()
{
    ServoModule::reverse(1);
}

static void moveServo1Close()
{
    ServoModule::forward(1);
}

static void moveServo2Open()
{
    ServoModule::reverse(2);
}

static void moveServo2Close()
{
    ServoModule::forward(2);
}

static void stopAllServos()
{
    ServoModule::stop(1);
    ServoModule::stop(2);
}

// =====================================================
// State Transition Helper
// =====================================================
static void transitionTo(SystemState newState)
{
    currentState = newState;
    stateStartTime = millis();

    if (newState == SystemState::READY)
    {
        HCModule::enable();
    }
    else
    {
        HCModule::disable();
    }
}

// =====================================================
// Workflow Public API
// =====================================================
void init()
{
    displayReady();
    transitionTo(SystemState::READY);
}

SystemState getState()
{
    return currentState;
}

void update()
{
    const unsigned long now = millis();

    switch (currentState)
    {
        // -------------------------------------------------
        // STATE 1: READY / IDLE
        // -------------------------------------------------
        case SystemState::READY:
        {
            if (HCModule::wasTriggered())
            {
                Serial.println("[WORKFLOW] Trigger detected -> Starting workflow");
                displayScan();
                transitionTo(SystemState::SCAN);
            }
            break;
        }

        // -------------------------------------------------
        // STATE 2: SCAN
        // -------------------------------------------------
        case SystemState::SCAN:
        {
            if (now - stateStartTime >= SystemConfig::SCAN_DISPLAY_MS)
            {
                displayProcess();
                transitionTo(SystemState::PROCESS);
            }
            break;
        }

        // -------------------------------------------------
        // STATE 3: PROCESS & AI DECISION
        // -------------------------------------------------
        case SystemState::PROCESS:
        {
            if constexpr (CameraConfig::CAMERA_SINGLE_CAPTURE)
            {
                Serial.println("[WORKFLOW] Mode: SINGLE CAPTURE -> Capturing 1 JPEG frame");
                Camera::CameraFrame frame;

                if (!Camera::capture(frame))
                {
                    Serial.println("[WORKFLOW] Camera capture failed -> ERROR");
                    lastDecision.status = AIResponseStatus::ERROR;
                    lastDecision.direction = Direction::NONE;
                }
                else
                {
                    if (frame.format != Camera::PixelFormat::JPEG || frame.data == nullptr || frame.size == 0)
                    {
                        Serial.println("[WORKFLOW] Invalid frame format or buffer -> ERROR");
                        Camera::release(frame);
                        lastDecision.status = AIResponseStatus::ERROR;
                        lastDecision.direction = Direction::NONE;
                    }
                    else
                    {
                        Serial.printf("[WORKFLOW] Captured JPEG frame: %u bytes -> Uploading to FastAPI\n",
                                      static_cast<unsigned int>(frame.size));
                        lastDecision = AIClient::sendSingleFrame(frame.data, frame.size);
                        // Release camera frame buffer immediately after server response
                        Camera::release(frame);
                    }
                }
            }
            else
            {
                Serial.println("[WORKFLOW] Mode: STREAM -> Querying FastAPI /scan");
                lastDecision = AIClient::requestDecision();
            }

            if (lastDecision.status == AIResponseStatus::ACCEPTED)
            {
                displayAccepted();

                if (lastDecision.targetClass == TargetClass::CAN || lastDecision.direction == Direction::RIGHT)
                {
                    Serial.println("[WORKFLOW] Item: CAN -> Running SERVO 1 ONLY (OPEN)");
                    moveServo1Open();
                    transitionTo(SystemState::SERVO_1_FORWARD);
                }
                else if (lastDecision.targetClass == TargetClass::GLASS || lastDecision.direction == Direction::LEFT)
                {
                    Serial.println("[WORKFLOW] Item: GLASS -> Running SERVO 2 ONLY (OPEN)");
                    moveServo2Open();
                    transitionTo(SystemState::SERVO_2_MOVE);
                }
                else
                {
                    Serial.println("[WORKFLOW] Unknown ACCEPTED item -> No servo movement (REJECT fallback)");
                    stopAllServos();
                    displayReject();
                    transitionTo(SystemState::REJECT_DISPLAY);
                }
            }
            else if (lastDecision.status == AIResponseStatus::REJECT)
            {
                Serial.println("[WORKFLOW] AI Decision: REJECT (Item not accepted) -> NO SERVO MOVEMENT");
                stopAllServos();
                displayReject();
                transitionTo(SystemState::REJECT_DISPLAY);
            }
            else // AIResponseStatus::ERROR
            {
                Serial.println("[WORKFLOW] AI Decision: ERROR (Network, Camera, Timeout, or Server Failure) -> NO SERVO MOVEMENT");
                stopAllServos();
                displayError();
                transitionTo(SystemState::ERROR_DISPLAY);
            }
            break;
        }

        // -------------------------------------------------
        // STATE 4: SERVO 1 OPEN (5.0s) - CAN ONLY
        // -------------------------------------------------
        case SystemState::SERVO_1_FORWARD:
        {
            if (now - stateStartTime >= WorkflowConfig::SERVO1_FORWARD_MS)
            {
                ServoModule::stop(1);
                transitionTo(SystemState::SERVO_1_PAUSE);
            }
            break;
        }

        // -------------------------------------------------
        // STATE 5: SERVO 1 PAUSE / STOP (3.0s) - CAN ONLY
        // -------------------------------------------------
        case SystemState::SERVO_1_PAUSE:
        {
            if (now - stateStartTime >= WorkflowConfig::SERVO1_PAUSE_MS)
            {
                moveServo1Close();
                transitionTo(SystemState::SERVO_1_REVERSE);
            }
            break;
        }

        // -------------------------------------------------
        // STATE 6: SERVO 1 CLOSE (5.0s) - CAN ONLY
        // -------------------------------------------------
        case SystemState::SERVO_1_REVERSE:
        {
            if (now - stateStartTime >= WorkflowConfig::SERVO1_REVERSE_MS)
            {
                ServoModule::stop(1);
                displayReady();
                transitionTo(SystemState::READY);
                Serial.println("[WORKFLOW] Servo 1 (Can) finished -> Ready for next item");
            }
            break;
        }

        // -------------------------------------------------
        // STATE 7: SERVO 2 OPEN (5.0s) - GLASS ONLY
        // -------------------------------------------------
        case SystemState::SERVO_2_MOVE:
        {
            if (now - stateStartTime >= WorkflowConfig::SERVO2_MOVE_MS)
            {
                ServoModule::stop(2);
                transitionTo(SystemState::SERVO_2_PAUSE);
            }
            break;
        }

        // -------------------------------------------------
        // STATE 8: SERVO 2 PAUSE / STOP (3.0s) - GLASS ONLY
        // -------------------------------------------------
        case SystemState::SERVO_2_PAUSE:
        {
            if (now - stateStartTime >= WorkflowConfig::SERVO2_PAUSE_MS)
            {
                moveServo2Close();
                transitionTo(SystemState::SERVO_2_REVERSE);
            }
            break;
        }

        // -------------------------------------------------
        // STATE 9: SERVO 2 CLOSE (5.0s) - GLASS ONLY
        // -------------------------------------------------
        case SystemState::SERVO_2_REVERSE:
        {
            if (now - stateStartTime >= WorkflowConfig::SERVO2_REVERSE_MS)
            {
                ServoModule::stop(2);
                displayReady();
                transitionTo(SystemState::READY);
                Serial.println("[WORKFLOW] Servo 2 (Glass) finished -> Ready for next item");
            }
            break;
        }

        // -------------------------------------------------
        // STATE 10: REJECT DISPLAY (2.0s)
        // -------------------------------------------------
        case SystemState::REJECT_DISPLAY:
        {
            if (now - stateStartTime >= SystemConfig::REJECT_DISPLAY_MS)
            {
                displayReady();
                transitionTo(SystemState::READY);
                Serial.println("[WORKFLOW] Reject cycle finished -> Ready for next item");
            }
            break;
        }

        // -------------------------------------------------
        // STATE 11: ERROR DISPLAY (2.5s)
        // -------------------------------------------------
        case SystemState::ERROR_DISPLAY:
        {
            if (now - stateStartTime >= SystemConfig::ERROR_DISPLAY_MS)
            {
                displayReady();
                transitionTo(SystemState::READY);
                Serial.println("[WORKFLOW] Error recovery finished -> Ready for next item");
            }
            break;
        }
    }
}

} // namespace Workflow
