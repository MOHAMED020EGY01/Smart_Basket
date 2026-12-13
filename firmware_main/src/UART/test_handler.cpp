#include "test_handler.h"
#include "uart_link.h"
#include "uart_protocol.h"
#include "../SWITCHES/switches.h"
#include "../SERVO/servo.h"
#include "../LCD/lcd.h"
#include "../MP3/mp3.h"
#include "../WORKFLOW/workflow.h"
#include "../HC-SR04/hc.h"
#include <Wire.h>
#include <cstring>

namespace TestHandler
{
    static bool inTestMode = false;
    static bool isServoMoving = false;
    static DoorId activeServoDoor = DoorId::DOOR1;
    static SwitchId activeLimitSwitch = SwitchId::SERVO_DOOR1_OPEN;
    static unsigned long servoStartTime = 0;
    constexpr unsigned long TEST_SERVO_TIMEOUT_MS = 4000;

    static void sendResponse(const char* json)
    {
        UARTLink::sendRawLine((String(UART_RESP_PREFIX) + json).c_str());
    }

    static const char* getStateStr(Workflow::State s)
    {
        switch (s)
        {
            case Workflow::State::HOMING:         return "HOMING";
            case Workflow::State::READY:          return "READY";
            case Workflow::State::CAPTURE:        return "CAPTURE";
            case Workflow::State::PROCESS:        return "PROCESS";
            case Workflow::State::ACCEPTED:       return "ACCEPTED";
            case Workflow::State::DOOR_OPENING:   return "DOOR_OPENING";
            case Workflow::State::DOOR_WAIT_OPEN: return "DOOR_WAIT_OPEN";
            case Workflow::State::DOOR_CLOSING:   return "DOOR_CLOSING";
            case Workflow::State::THANK_YOU:      return "THANK_YOU";
            case Workflow::State::REJECT_DISPLAY: return "REJECT_DISPLAY";
            case Workflow::State::ERROR_DISPLAY:  return "ERROR_DISPLAY";
            case Workflow::State::COOLDOWN:       return "COOLDOWN";
            case Workflow::State::TEST:           return "TEST";
            default:                              return "UNKNOWN";
        }
    }

    bool handleCommand(const char* line)
    {
        if (!line || strncmp(line, "TEST:", 5) != 0)
        {
            return false;
        }

        // 1. TEST:STATUS
        if (strcmp(line, UART_CMD_TEST_STATUS) == 0)
        {
            char buf[256];
            snprintf(buf, sizeof(buf),
                "{\"ok\":true,\"test\":\"wroom_status\",\"message\":\"WROOM operational (Hardware via UART)\","
                "\"details\":{\"device\":\"wroom\",\"mode\":\"%s\",\"fsm_state\":\"%s\",\"uptime_s\":%lu,\"heap_free\":%u}}",
                inTestMode ? "test" : "normal",
                getStateStr(Workflow::getState()),
                millis() / 1000,
                ESP.getFreeHeap()
            );
            sendResponse(buf);
            return true;
        }

        // 2. TEST:SWITCHES
        if (strcmp(line, UART_CMD_TEST_SWITCHES) == 0)
        {
            Switches::update();
            const bool d1Open  = Switches::isPressed(SwitchId::SERVO_DOOR1_OPEN);
            const bool d1Close = Switches::isPressed(SwitchId::SERVO_DOOR1_CLOSE);
            const bool d2Open  = Switches::isPressed(SwitchId::SERVO_DOOR2_OPEN);
            const bool d2Close = Switches::isPressed(SwitchId::SERVO_DOOR2_CLOSE);
            const bool d3Open  = Switches::isPressed(SwitchId::SERVO_DOOR3_OPEN);
            const bool d3Close = Switches::isPressed(SwitchId::SERVO_DOOR3_CLOSE);

            char buf[600];
            snprintf(buf, sizeof(buf),
                "{\"ok\":true,\"test\":\"switches\",\"message\":\"Switches read successfully (Real GPIO)\","
                "\"details\":{\"switches\":{"
                    "\"door1_open\":{\"pin\":18,\"pressed\":%s},"
                    "\"door1_close\":{\"pin\":19,\"pressed\":%s},"
                    "\"door2_open\":{\"pin\":23,\"pressed\":%s},"
                    "\"door2_close\":{\"pin\":4,\"pressed\":%s},"
                    "\"door3_open\":{\"pin\":13,\"pressed\":%s},"
                    "\"door3_close\":{\"pin\":14,\"pressed\":%s}"
                "}}}",
                d1Open ? "true" : "false", d1Close ? "true" : "false",
                d2Open ? "true" : "false", d2Close ? "true" : "false",
                d3Open ? "true" : "false", d3Close ? "true" : "false"
            );
            sendResponse(buf);
            return true;
        }

        // 3. TEST:DISTANCE
        if (strncmp(line, UART_CMD_TEST_DISTANCE, strlen(UART_CMD_TEST_DISTANCE)) == 0)
        {
            float sumCm = 0.0f;
            float minCm = 9999.0f;
            float maxCm = -1.0f;
            uint8_t good = 0;
            uint8_t timeouts = 0;
            const uint8_t samples = 3;

            for (uint8_t i = 0; i < samples; ++i)
            {
                const float d = HCModule::readDistanceCm();
                if (d > 0.0f)
                {
                    sumCm += d;
                    if (d < minCm) minCm = d;
                    if (d > maxCm) maxCm = d;
                    good++;
                }
                else
                {
                    timeouts++;
                }
                delay(15);
            }

            const float avgCm = (good > 0) ? (sumCm / static_cast<float>(good)) : -1.0f;
            char buf[384];
            snprintf(buf, sizeof(buf),
                "{\"ok\":true,\"test\":\"distance\",\"message\":\"Distance measurement complete (WROOM Hardware)\","
                "\"details\":{\"samples_requested\":%u,\"samples_valid\":%u,\"avg_cm\":%.1f,\"min_cm\":%.1f,\"max_cm\":%.1f,\"timeouts\":%u,\"trigger_state\":\"%s\",\"threshold_cm\":50.0}}",
                samples, good, avgCm, (minCm < 9990.0f) ? minCm : -1.0f, maxCm, timeouts,
                (avgCm > 0.0f && avgCm <= 50.0f) ? "TRIGGERED" : "OUT_OF_RANGE"
            );
            sendResponse(buf);
            return true;
        }

        // 4. TEST:I2C
        if (strcmp(line, UART_CMD_TEST_I2C) == 0)
        {
            Wire.beginTransmission(0x27);
            const int err = Wire.endTransmission();
            const bool lcdFound = (err == 0);

            char buf[256];
            snprintf(buf, sizeof(buf),
                "{\"ok\":%s,\"test\":\"i2c\",\"message\":\"%s\","
                "\"details\":{\"addresses_found_hex\":[%s],\"expected_lcd_hex\":\"0x27\",\"lcd_detected\":%s}}",
                lcdFound ? "true" : "false",
                lcdFound ? "I2C scan complete: LCD 0x27 detected" : "I2C error: LCD 0x27 not found",
                lcdFound ? "\"0x27\"" : "",
                lcdFound ? "true" : "false"
            );
            sendResponse(buf);
            return true;
        }

        // 4. TEST:LCD:<preset_or_text>
        if (strncmp(line, UART_CMD_TEST_LCD_PREFIX, strlen(UART_CMD_TEST_LCD_PREFIX)) == 0)
        {
            if (!inTestMode)
            {
                sendResponse("{\"ok\":false,\"test\":\"lcd\",\"message\":\"Must enter test mode first (call TEST:ENTER)\",\"details\":{\"error\":\"NOT_IN_TEST_MODE\"}}");
                return true;
            }
            const char* arg = line + strlen(UART_CMD_TEST_LCD_PREFIX);
            if (strcmp(arg, "PROCESS") == 0) LCD::showProcess();
            else if (strcmp(arg, "READY") == 0) LCD::showReady();
            else if (strcmp(arg, "FULL") == 0) LCD::show("Smart Basket", "Bin Full!");
            else if (strcmp(arg, "CLEAR") == 0) LCD::show("", "");
            else LCD::show("TEST DISPLAY", arg);

            sendResponse("{\"ok\":true,\"test\":\"lcd\",\"message\":\"LCD updated successfully (Hardware)\"}");
            return true;
        }

        // 5. TEST:MP3:<track>:<vol>
        if (strncmp(line, UART_CMD_TEST_MP3_PREFIX, strlen(UART_CMD_TEST_MP3_PREFIX)) == 0)
        {
            if (!inTestMode)
            {
                sendResponse("{\"ok\":false,\"test\":\"mp3\",\"message\":\"Must enter test mode first (call TEST:ENTER)\",\"details\":{\"error\":\"NOT_IN_TEST_MODE\"}}");
                return true;
            }
            const char* arg = line + strlen(UART_CMD_TEST_MP3_PREFIX);
            int track = 1;
            int vol = 18;
            sscanf(arg, "%d:%d", &track, &vol);

            MP3Module::setVolume((uint8_t)vol);
            MP3Module::playTrack((uint8_t)track);

            char buf[256];
            snprintf(buf, sizeof(buf),
                "{\"ok\":true,\"test\":\"mp3\",\"message\":\"MP3 command executed (Hardware)\","
                "\"details\":{\"track\":%d,\"volume\":%d,\"player_online\":true}}",
                track, vol
            );
            sendResponse(buf);
            return true;
        }

        // 6. TEST:SERVO:<door>:<action>
        if (strncmp(line, UART_CMD_TEST_SERVO_PREFIX, strlen(UART_CMD_TEST_SERVO_PREFIX)) == 0)
        {
            if (!inTestMode)
            {
                sendResponse("{\"ok\":false,\"test\":\"servo\",\"message\":\"Must enter test mode first (call TEST:ENTER)\",\"details\":{\"error\":\"NOT_IN_TEST_MODE\"}}");
                return true;
            }
            const char* arg = line + strlen(UART_CMD_TEST_SERVO_PREFIX);
            char doorStr[16] = "";
            char actionStr[16] = "";
            sscanf(arg, "%15[^:]:%15s", doorStr, actionStr);

            DoorId door = DoorId::DOOR1;
            SwitchId targetSwitch = SwitchId::SERVO_DOOR1_OPEN;
            const bool isOpenAction = (strcmp(actionStr, "open") == 0);

            if (strcmp(doorStr, "door2") == 0 || strcmp(doorStr, "2") == 0)
            {
                door = DoorId::DOOR2;
                targetSwitch = isOpenAction ? SwitchId::SERVO_DOOR2_OPEN : SwitchId::SERVO_DOOR2_CLOSE;
            }
            else if (strcmp(doorStr, "door3") == 0 || strcmp(doorStr, "3") == 0)
            {
                door = DoorId::DOOR3;
                targetSwitch = isOpenAction ? SwitchId::SERVO_DOOR3_OPEN : SwitchId::SERVO_DOOR3_CLOSE;
            }
            else // door1 / 1
            {
                door = DoorId::DOOR1;
                targetSwitch = isOpenAction ? SwitchId::SERVO_DOOR1_OPEN : SwitchId::SERVO_DOOR1_CLOSE;
            }

            Switches::update();

            // Safety: if limit switch is already pressed, don't move and report
            if (Switches::isPressed(targetSwitch))
            {
                ServoModule::stop(door);
                isServoMoving = false;
                char buf[256];
                snprintf(buf, sizeof(buf),
                    "{\"ok\":true,\"test\":\"servo\",\"message\":\"Servo %s already at limit switch\","
                    "\"details\":{\"door\":\"%s\",\"action\":\"%s\",\"result\":\"already_at_limit\"}}",
                    doorStr, doorStr, actionStr
                );
                sendResponse(buf);
                return true;
            }

            if (isOpenAction)
            {
                ServoModule::open(door);
            }
            else
            {
                ServoModule::close(door);
            }

            isServoMoving = true;
            activeServoDoor = door;
            activeLimitSwitch = targetSwitch;
            servoStartTime = millis();

            char buf[256];
            snprintf(buf, sizeof(buf),
                "{\"ok\":true,\"test\":\"servo\",\"message\":\"Servo %s %s initiated\","
                "\"details\":{\"door\":\"%s\",\"action\":\"%s\",\"result\":\"command_dispatched\"}}",
                doorStr, actionStr, doorStr, actionStr
            );
            sendResponse(buf);
            return true;
        }

        // 7. TEST:STOP
        if (strcmp(line, UART_CMD_TEST_STOP) == 0)
        {
            ServoModule::stopAll();
            isServoMoving = false;
            sendResponse("{\"ok\":true,\"test\":\"stop\",\"message\":\"All actuators stopped immediately (WROOM Hardware)\"}");
            return true;
        }

        // 8. TEST:ENTER / EXIT
        if (strcmp(line, UART_CMD_TEST_ENTER) == 0)
        {
            inTestMode = true;
            isServoMoving = false;
            Workflow::enterTestMode();
            sendResponse("{\"ok\":true,\"test\":\"enter\",\"message\":\"WROOM entered test mode (Workflow Paused)\"}");
            return true;
        }
        if (strcmp(line, UART_CMD_TEST_EXIT) == 0)
        {
            inTestMode = false;
            isServoMoving = false;
            Workflow::exitTestMode();
            sendResponse("{\"ok\":true,\"test\":\"exit\",\"message\":\"WROOM exited test mode (Workflow Resumed)\"}");
            return true;
        }

        return false;
    }

    void update()
    {
        if (!isServoMoving) return;

        Switches::update();

        // 1. Target limit switch reached -> stop servo immediately
        if (Switches::isPressed(activeLimitSwitch))
        {
            ServoModule::stop(activeServoDoor);
            isServoMoving = false;
            return;
        }

        // 2. Safety timeout -> stop servo to prevent motor stall
        if (millis() - servoStartTime >= TEST_SERVO_TIMEOUT_MS)
        {
            ServoModule::stop(activeServoDoor);
            isServoMoving = false;
            return;
        }
    }
}
