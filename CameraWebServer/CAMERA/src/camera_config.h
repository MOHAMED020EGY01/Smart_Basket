#pragma once

#include <esp_camera.h>

// =====================================================
// Camera Configuration
// =====================================================

namespace CameraConfig
{
    constexpr uint32_t XCLK_FREQUENCY_HZ = 20000000;

    constexpr pixformat_t PIXEL_FORMAT =
        PIXFORMAT_JPEG;

    constexpr framesize_t FRAME_SIZE =
        FRAMESIZE_VGA;

    constexpr int JPEG_QUALITY = 10;

    constexpr size_t FRAME_BUFFER_COUNT_PSRAM = 2;

    constexpr size_t FRAME_BUFFER_COUNT_DRAM = 1;

    constexpr camera_grab_mode_t GRAB_MODE_PSRAM =
        CAMERA_GRAB_LATEST;

    constexpr camera_grab_mode_t GRAB_MODE_DRAM =
        CAMERA_GRAB_WHEN_EMPTY;

    constexpr camera_fb_location_t FRAME_BUFFER_LOCATION_PSRAM =
        CAMERA_FB_IN_PSRAM;

    constexpr camera_fb_location_t FRAME_BUFFER_LOCATION_DRAM =
        CAMERA_FB_IN_DRAM;
}