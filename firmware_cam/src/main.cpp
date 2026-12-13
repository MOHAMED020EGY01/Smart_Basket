#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

#include "WORKFLOW/workflow.h"
#include "TEST/test_server_cam.h"
#include "WIFI/wifi.h"
#include "CONFIG/system_config.h"

// =============================================================================
// firmware_cam/src/main.cpp
//
// Dual-core task pinning:
//   Core 0 (PRO_CPU) → vNetworkTask   : Wi-Fi STA + on-demand SoftAP portal
//   Core 1 (APP_CPU) → vVisionTask    : Camera capture + UART + AI upload
//
// RULES:
//   - Zero Serial.print* anywhere (UART0 is the WROOM link).
//   - AP starts only when STA fails, stops when STA is stable.
//   - setup() and loop() are intentionally left minimal; real work is in tasks.
// =============================================================================

// ── Core 0 — Network / Provisioning task ─────────────────────────────────────
static void vNetworkTask(void* /*pvParameters*/)
{
    // Initial STA attempt; if it fails, bring up the provisioning AP.
    if (!WiFiModule::init())
    {
        WiFiModule::startPortal();
    }

    uint32_t connectedSinceMs    = 0;   // 0 = STA not stably connected
    uint32_t disconnectedSinceMs = 0;   // 0 = STA not stably disconnected

    for (;;)
    {
        const uint32_t now = millis();

        if (WiFiModule::isPortalActive())
        {
            WiFiModule::handlePortalClients();   // DNS + WebServer + restart بعد الحفظ

            // STA stable for 10 s with no AP clients → shut the portal down.
            if (WiFiModule::isConnected())
            {
                if (connectedSinceMs == 0) connectedSinceMs = now;
                if (WiFiModule::getApClients() == 0 &&
                    (now - connectedSinceMs) >= 10000)
                {
                    WiFiModule::stopPortal();
                    connectedSinceMs = 0;
                }
            }
            else
            {
                connectedSinceMs = 0;
            }
        }
        else
        {
            // No portal active: start it if STA has been down for 10 s straight.
            if (!WiFiModule::isConnected())
            {
                if (disconnectedSinceMs == 0) disconnectedSinceMs = now;
                if ((now - disconnectedSinceMs) >= 10000)
                {
                    WiFiModule::startPortal();
                    disconnectedSinceMs = 0;
                }
            }
            else
            {
                disconnectedSinceMs = 0;
            }
        }

        WiFiModule::checkReconnect();        // STA reconnect (بيتجاهل لو فيه حد على الـ AP)
        vTaskDelay(pdMS_TO_TICKS(5));        // 5ms بدل 100ms عشان الصفحة ماتتعلقش
    }
}

// ── Core 1 — Vision / UART task ──────────────────────────────────────────────
static void vVisionTask(void* /*pvParameters*/)
{
    // Wait for network task to finish its first connect attempt (max 15 s × retries).
    // A simple guard: spin until WiFi is up OR 20 s elapses.
    const uint32_t waitDeadline = millis() + 20000;
    while (!WiFiModule::isConnected() && millis() < waitDeadline)
    {
        vTaskDelay(pdMS_TO_TICKS(200));
    }

    // Initialise workflow state machine (camera + UART + AI).
    Workflow::init();
    TestServerCam::init();

    for (;;)
    {
        Workflow::update();
        TestServerCam::update();
        vTaskDelay(pdMS_TO_TICKS(1));   // 1 ms yield keeps FreeRTOS scheduler happy
    }
}

// ── Arduino entry points ──────────────────────────────────────────────────────
void setup()
{
    // Pin tasks to cores and set stack sizes from system_config.h.
    xTaskCreatePinnedToCore(
        vNetworkTask,                       // Task function
        "NetTask",                          // Name (debug only)
        SystemConfig::NET_TASK_STACK,       // Stack bytes
        nullptr,                            // Parameters
        1,                                  // Priority (lower = background)
        nullptr,                            // Task handle (not needed)
        0                                   // Core 0 (PRO_CPU)
    );

    xTaskCreatePinnedToCore(
        vVisionTask,                        // Task function
        "VisionTask",                       // Name (debug only)
        SystemConfig::VISION_TASK_STACK,    // Stack bytes
        nullptr,                            // Parameters
        3,                                  // Priority (higher = real-time)
        nullptr,                            // Task handle (not needed)
        1                                   // Core 1 (APP_CPU)
    );

    // setup() returns; the Arduino loop task on Core 1 is now unused.
    // vTaskDelete(nullptr) cleanly removes the setup/loop task.
    vTaskDelete(nullptr);
}

void loop()
{
    // Intentionally empty — all work is done inside the pinned FreeRTOS tasks.
    // This function is never called after vTaskDelete(nullptr) in setup().
}

