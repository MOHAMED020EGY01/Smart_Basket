#include "camera.h"
#include "camera_init.h"
#include <Arduino.h>
#include <esp_camera.h>
#include <esp_system.h>

namespace Camera
{
    static bool cameraInitialized = false;
    static esp_err_t lastInitErr = ESP_FAIL;

    const char* getResetReasonStr()
    {
        switch (esp_reset_reason())
        {
            case ESP_RST_POWERON:   return "POWERON";
            case ESP_RST_BROWNOUT:  return "BROWNOUT";
            case ESP_RST_PANIC:     return "PANIC";
            case ESP_RST_SW:        return "SW";
            default:                return "OTHER";
        }
    }

    int getResetReasonCode() { return static_cast<int>(esp_reset_reason()); }
    bool isInitialized() { return cameraInitialized; }
    int getInitErrorCode() { return static_cast<int>(lastInitErr); }
    const char* getInitErrorMsg() { return esp_err_to_name(lastInitErr); }

    bool init()
    {
        camera_config_t config = buildConfig(20000000);
        cameraInitialized = executeSensorInit(config, lastInitErr);
        return cameraInitialized;
    }

    bool capture(CameraFrame& frame)
    {
        if (frame.handle != nullptr) release(frame);
        if (!cameraInitialized) return false;

        camera_fb_t* fb = esp_camera_fb_get();
        if (fb == nullptr) return false;

        frame.data   = fb->buf;
        frame.size   = fb->len;
        frame.width  = fb->width;
        frame.height = fb->height;
        frame.handle = static_cast<void*>(fb);
        return true;
    }

    void release(CameraFrame& frame)
    {
        if (frame.handle != nullptr)
        {
            esp_camera_fb_return(static_cast<camera_fb_t*>(frame.handle));
            frame.data   = nullptr;
            frame.size   = 0;
            frame.width  = 0;
            frame.height = 0;
            frame.handle = nullptr;
        }
    }
}
