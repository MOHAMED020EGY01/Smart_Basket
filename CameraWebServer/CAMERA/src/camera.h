#pragma once

#include <cstddef>
#include <cstdint>

namespace Camera
{
    enum class PixelFormat
    {
        JPEG,
        RGB,
        RGB565,
        GRAYSCALE,
        UNKNOWN
    };

    struct CameraFrame
    {
        const uint8_t* data = nullptr;
        size_t size = 0;

        PixelFormat format = PixelFormat::UNKNOWN;

        uint32_t width = 0;
        uint32_t height = 0;

        // Internal camera frame handle.
        // Do not use this outside Camera module.
        void* handle = nullptr;
    };

    bool init();

    bool capture(CameraFrame& frame);

    void release(CameraFrame& frame);
}