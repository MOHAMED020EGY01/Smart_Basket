#include "camera.h"

#include <Arduino.h>
#include <esp_camera.h>

#include "board_config.h"
#include "camera_config.h"
namespace Camera
{

    // =====================================================
    // Internal Helpers
    // =====================================================

    static PixelFormat convertPixelFormat(
        pixformat_t format)
    {
        switch (format)
        {
        case PIXFORMAT_JPEG:
            return PixelFormat::JPEG;

        case PIXFORMAT_RGB565:
            return PixelFormat::RGB565;

        case PIXFORMAT_GRAYSCALE:
            return PixelFormat::GRAYSCALE;

        case PIXFORMAT_RGB888:
            return PixelFormat::RGB;

        default:
            return PixelFormat::UNKNOWN;
        }
    }

    // =====================================================
    // Initialize Camera
    // =====================================================

    bool init()
    {
        camera_config_t config = {};

        // -------------------------------------------------
        // Camera Pins
        // -------------------------------------------------

        config.pin_pwdn =
            PWDN_GPIO_NUM;

        config.pin_reset =
            RESET_GPIO_NUM;

        config.pin_xclk =
            XCLK_GPIO_NUM;

        config.pin_sccb_sda =
            SIOD_GPIO_NUM;

        config.pin_sccb_scl =
            SIOC_GPIO_NUM;

        config.pin_d7 =
            Y9_GPIO_NUM;

        config.pin_d6 =
            Y8_GPIO_NUM;

        config.pin_d5 =
            Y7_GPIO_NUM;

        config.pin_d4 =
            Y6_GPIO_NUM;

        config.pin_d3 =
            Y5_GPIO_NUM;

        config.pin_d2 =
            Y4_GPIO_NUM;

        config.pin_d1 =
            Y3_GPIO_NUM;

        config.pin_d0 =
            Y2_GPIO_NUM;

        config.pin_vsync =
            VSYNC_GPIO_NUM;

        config.pin_href =
            HREF_GPIO_NUM;

        config.pin_pclk =
            PCLK_GPIO_NUM;

        // -------------------------------------------------
        // Clock
        // -------------------------------------------------

        config.xclk_freq_hz =
            CameraConfig::XCLK_FREQUENCY_HZ;

        // -------------------------------------------------
        // Image Format
        // -------------------------------------------------

        config.pixel_format =
            CameraConfig::PIXEL_FORMAT;

        // -------------------------------------------------
        // Frame Size
        // -------------------------------------------------

        config.frame_size =
            CameraConfig::FRAME_SIZE;

        // -------------------------------------------------
        // JPEG Quality
        // Lower = better quality / larger image
        // -------------------------------------------------

        config.jpeg_quality =
            CameraConfig::JPEG_QUALITY;

        // -------------------------------------------------
        // Frame Buffers
        // -------------------------------------------------

        if (psramFound())
        {
            config.fb_count =
                CameraConfig::FRAME_BUFFER_COUNT_PSRAM;

            config.grab_mode =
                CameraConfig::GRAB_MODE_PSRAM;

            config.fb_location =
                CameraConfig::FRAME_BUFFER_LOCATION_PSRAM;
        }
        else
        {
            config.fb_count =
                CameraConfig::FRAME_BUFFER_COUNT_DRAM;

            config.grab_mode =
                CameraConfig::GRAB_MODE_DRAM;

            config.fb_location =
                CameraConfig::FRAME_BUFFER_LOCATION_DRAM;
        }

        // -------------------------------------------------
        // Frame Buffer Location
        // -------------------------------------------------

        if (psramFound())
        {
            config.fb_location =
                CAMERA_FB_IN_PSRAM;
        }
        else
        {
            config.fb_location =
                CAMERA_FB_IN_DRAM;
        }

        // -------------------------------------------------
        // Initialize Driver
        // -------------------------------------------------

        esp_err_t result =
            esp_camera_init(&config);

        if (result != ESP_OK)
        {
            Serial.printf(
                "[Camera] Initialization failed: 0x%X\n",
                result);

            return false;
        }

        // -------------------------------------------------
        // Sensor Configuration
        // -------------------------------------------------

        sensor_t *sensor =
            esp_camera_sensor_get();

        if (sensor == nullptr)
        {
            Serial.println(
                "[Camera] Sensor not found");

            esp_camera_deinit();

            return false;
        }

        // -------------------------------------------------
        // AI-THINKER OV2640
        // Initial orientation
        // -------------------------------------------------

        sensor->set_hmirror(
            sensor,
            0);

        sensor->set_vflip(
            sensor,
            0);

        Serial.println(
            "[Camera] Initialized successfully");

        return true;
    }

    // =====================================================
    // Capture Frame
    // =====================================================

    bool capture(CameraFrame &frame)
    {
        // -------------------------------------------------
        // Make sure previous frame was released
        // -------------------------------------------------

        if (frame.handle != nullptr)
        {
            release(frame);
        }

        // -------------------------------------------------
        // Capture
        // -------------------------------------------------

        camera_fb_t *fb =
            esp_camera_fb_get();

        if (fb == nullptr)
        {
            Serial.println(
                "[Camera] Capture failed");

            return false;
        }

        // -------------------------------------------------
        // Fill abstraction
        // -------------------------------------------------

        frame.data =
            fb->buf;

        frame.size =
            fb->len;

        frame.width =
            fb->width;

        frame.height =
            fb->height;

        frame.format =
            convertPixelFormat(
                fb->format);

        frame.handle =
            static_cast<void *>(fb);

        return true;
    }

    // =====================================================
    // Release Frame
    // =====================================================

    void release(CameraFrame &frame)
    {
        if (frame.handle == nullptr)
        {
            return;
        }

        camera_fb_t *fb =
            static_cast<camera_fb_t *>(
                frame.handle);

        esp_camera_fb_return(fb);

        // -------------------------------------------------
        // Reset Frame
        // -------------------------------------------------

        frame.data =
            nullptr;

        frame.size =
            0;

        frame.width =
            0;

        frame.height =
            0;

        frame.format =
            PixelFormat::UNKNOWN;

        frame.handle =
            nullptr;
    }

} // namespace Camera