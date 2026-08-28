#include <Arduino.h>
#include <WiFi.h>

// =====================================================
// System & Module Inclusions
// =====================================================
#include "../CONFIG/src/system_config.h"

#include "../WIFI/src/wifi.h"
#include "../WIFI/src/wifi.cpp"

#include "../CAMERA/src/camera.h"
#include "../CAMERA/src/camera.cpp"

#include "../HC-SR04/src/hc.h"
#include "../HC-SR04/src/hc.cpp"

#include "../SERVO/src/servo.h"
#include "../SERVO/src/servo.cpp"

#include "../LCD/src/lcd.h"
#include "../LCD/src/lcd.cpp"

#include "../HTTP/src/camera/http_camera.h"
#include "../HTTP/src/camera/http_camera.cpp"

#include "../HTTP/src/server/http_server.h"
#include "../HTTP/src/server/http_server.cpp"

#include "../AI/src/ai_client.h"
#include "../AI/src/ai_client.cpp"

#include "../WORKFLOW/src/workflow.h"
#include "../WORKFLOW/src/workflow.cpp"

// =====================================================
// Setup (System Bootstrap & Hardware Initialization)
// =====================================================
void setup()
{
    Serial.begin(SystemConfig::SERIAL_BAUDRATE);
    delay(SystemConfig::SERIAL_BOOT_DELAY_MS);

    Serial.println();
    Serial.println("========================================");
    Serial.println("      SMART BASKET ORCHESTRATOR");
    Serial.println("========================================");

    // 1. WiFi Module
    Serial.println("[MAIN] Initializing WiFi...");
    if (!WiFiModule::init())
    {
        Serial.println("[MAIN] CRITICAL: WiFi initialization failed");
        return;
    }

    // 2. Camera Module
    Serial.println("[MAIN] Initializing Camera...");
    if (!Camera::init())
    {
        Serial.println("[MAIN] CRITICAL: Camera initialization failed");
        return;
    }

    // 3. HC-SR04 / Trigger Button Module
    Serial.println("[MAIN] Initializing HC / Trigger module...");
    if (!HCModule::init())
    {
        Serial.println("[MAIN] CRITICAL: HC module initialization failed");
        return;
    }

    // 4. Servo Module
    Serial.println("[MAIN] Initializing Servos...");
    if (!ServoModule::init())
    {
        Serial.println("[MAIN] CRITICAL: Servo initialization failed");
        return;
    }

    // 5. LCD Module
    Serial.println("[MAIN] Initializing LCD...");
    if (!LCD::init())
    {
        Serial.println("[MAIN] CRITICAL: LCD initialization failed");
        return;
    }

    // 6. HTTP Server Module
    Serial.println("[MAIN] Starting HTTP Server...");
    if (!HTTP::start())
    {
        Serial.println("[MAIN] CRITICAL: HTTP server failed to start");
        return;
    }

    // 7. Workflow State Machine Initialization
    Serial.println("[MAIN] Initializing Workflow State Machine...");
    Workflow::init();

    Serial.println("========================================");
    Serial.println("[MAIN] System is fully initialized & Ready");
    Serial.printf("[MAIN] Camera MJPEG Stream: http://%s:81/stream\n", WiFi.localIP().toString().c_str());
    Serial.println("========================================");
}

// =====================================================
// Main Loop (Workflow Tick Execution)
// =====================================================
void loop()
{
    Workflow::update();
}