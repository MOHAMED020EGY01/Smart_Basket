#pragma once

#include <esp_camera.h>

// =============================================================================
// firmware_cam/src/CAMERA/camera_config.h
//
// Target resolution: 640x480 (FRAMESIZE_VGA) JPEG per Workflow.md §5 & §7.
// =============================================================================

    namespace CameraConfig
{
    constexpr uint32_t XCLK_FREQUENCY_HZ = 20000000;

    constexpr pixformat_t PIXEL_FORMAT = PIXFORMAT_JPEG;
    constexpr framesize_t FRAME_SIZE   = FRAMESIZE_FHD; //1920x1080  //FRAMESIZE_VGA; // 640x480
    constexpr int JPEG_QUALITY         = 12; // 0..63 (lower = better quality)

    constexpr size_t FRAME_BUFFER_COUNT_PSRAM = 2;
    constexpr size_t FRAME_BUFFER_COUNT_DRAM  = 1;
}
