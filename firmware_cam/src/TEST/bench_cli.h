#include <Arduino.h>
#include "WIFI/wifi.h"
#include "CAMERA/camera.h"
#include "AI/ai_client.h"
#include "CONFIG/secrets.h"
#include "CONFIG/system_config.h"
#include <WiFi.h>

namespace BenchTest
{
    void printPrompt()
    {
        Serial.println("\n==================================================");
        Serial.println(" SMART CART - ESP32-CAM BENCH TEST CLI");
        Serial.println(" Commands: cap | post | wifi | help");
        Serial.println("==================================================");
        Serial.print("bench> ");
    }

    void cmdCap()
    {
        Camera::CameraFrame frame;
        if (!Camera::capture(frame)) { Serial.println("Capture failed!"); return; }
        Serial.printf("Frame size: %u bytes (%ux%u)\n", (unsigned)frame.size, frame.width, frame.height);
        Camera::release(frame);
    }

    void cmdPost()
    {
        Camera::CameraFrame frame;
        if (!Camera::capture(frame)) return;
        AIResult res = AIClient::uploadFrame(frame.data, frame.size);
        Camera::release(frame);
        Serial.printf("AI Result: decision=%d, conf=%.2f\n", (int)res.decision, res.confidence);
    }

    void cmdWifi()
    {
        Serial.printf("WiFi Status: %s, IP: %s\n", WiFiModule::isConnected() ? "OK" : "NO", WiFi.localIP().toString().c_str());
    }

    void handleCommand(const String& cmd)
    {
        if (cmd.equalsIgnoreCase("cap")) cmdCap();
        else if (cmd.equalsIgnoreCase("post")) cmdPost();
        else if (cmd.equalsIgnoreCase("wifi")) cmdWifi();
        else Serial.println("Commands: cap | post | wifi");
        printPrompt();
    }
}
