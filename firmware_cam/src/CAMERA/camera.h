#pragma once

#include <cstddef>
#include <cstdint>

// =============================================================================
// firmware_cam/src/CAMERA/camera.h
//
// OV2640 Camera module abstraction.
// Guarantees clean capture and buffer release on every path.
// =============================================================================

namespace Camera
{
    struct CameraFrame
    {
        const uint8_t* data = nullptr;
        size_t size = 0;
        uint32_t width = 0;
        uint32_t height = 0;
        void* handle = nullptr;
    };

    bool init();

    // Diagnostics & status
    bool isInitialized();
    int getInitErrorCode();
    const char* getInitErrorMsg();
    const char* getResetReasonStr();
    int getResetReasonCode();

    // Captures single JPEG frame into CameraFrame struct.
    // Call release() as soon as frame is processed/uploaded!
    bool capture(CameraFrame& frame);

    // Releases frame buffer back to esp_camera driver
    void release(CameraFrame& frame);
}
