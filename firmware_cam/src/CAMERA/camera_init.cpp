#include "camera_init.h"
#include "board_config.h"
#include "camera_config.h"
#include <Arduino.h>

namespace Camera
{
    camera_config_t buildConfig(uint32_t xclkFreqHz)
    {
        camera_config_t config = {};
        config.pin_pwdn     = PWDN_GPIO_NUM;
        config.pin_reset    = RESET_GPIO_NUM;
        config.pin_xclk     = XCLK_GPIO_NUM;
        config.pin_sccb_sda = SIOD_GPIO_NUM;
        config.pin_sccb_scl = SIOC_GPIO_NUM;
        config.pin_d7       = Y9_GPIO_NUM;
        config.pin_d6       = Y8_GPIO_NUM;
        config.pin_d5       = Y7_GPIO_NUM;
        config.pin_d4       = Y6_GPIO_NUM;
        config.pin_d3       = Y5_GPIO_NUM;
        config.pin_d2       = Y4_GPIO_NUM;
        config.pin_d1       = Y3_GPIO_NUM;
        config.pin_d0       = Y2_GPIO_NUM;
        config.pin_vsync    = VSYNC_GPIO_NUM;
        config.pin_href     = HREF_GPIO_NUM;
        config.pin_pclk     = PCLK_GPIO_NUM;
        config.xclk_freq_hz = xclkFreqHz;
        config.pixel_format = CameraConfig::PIXEL_FORMAT;
        config.frame_size   = CameraConfig::FRAME_SIZE;
        config.jpeg_quality = CameraConfig::JPEG_QUALITY;

        if (psramFound())
        {
            config.fb_count    = CameraConfig::FRAME_BUFFER_COUNT_PSRAM;
            config.grab_mode   = CAMERA_GRAB_LATEST;
            config.fb_location = CAMERA_FB_IN_PSRAM;
        }
        else
        {
            config.fb_count    = CameraConfig::FRAME_BUFFER_COUNT_DRAM;
            config.grab_mode   = CAMERA_GRAB_LATEST;
            config.fb_location = CAMERA_FB_IN_DRAM;
        }
        return config;
    }

    bool executeSensorInit(camera_config_t& config, esp_err_t& outErr)
    {
        outErr = esp_camera_init(&config);
        if (outErr != ESP_OK)
        {
            delay(100);
            camera_config_t fallback = buildConfig(10000000);
            outErr = esp_camera_init(&fallback);
            if (outErr != ESP_OK) return false;
        }

        sensor_t* sensor = esp_camera_sensor_get();
        if (!sensor) { esp_camera_deinit(); outErr = ESP_FAIL; return false; }

        sensor->set_hmirror(sensor, 0);
        sensor->set_vflip(sensor, 0);

        for (int i = 0; i < 2; ++i)
        {
            camera_fb_t* stale = esp_camera_fb_get();
            if (stale) { esp_camera_fb_return(stale); }
            delay(30);
        }
        return true;
    }
}
