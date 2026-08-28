#include "http_camera.h"

#include <Arduino.h>
#include <cstring>
#include <esp_http_server.h>

#include "../../../CAMERA/src/camera.h"


namespace HTTP_Camera
{

// =====================================================
// MJPEG Stream Configuration
// =====================================================

static constexpr char STREAM_CONTENT_TYPE[] =
    "multipart/x-mixed-replace;boundary=123456789000000000000987654321";

static constexpr char STREAM_BOUNDARY[] =
    "\r\n--123456789000000000000987654321\r\n";

static constexpr char STREAM_PART[] =
    "Content-Type: image/jpeg\r\n"
    "Content-Length: %u\r\n"
    "\r\n";


// =====================================================
// Stream Handler
// =====================================================

static esp_err_t streamHandler(
    httpd_req_t* request
)
{
    esp_err_t result =
        httpd_resp_set_type(
            request,
            STREAM_CONTENT_TYPE
        );


    if (result != ESP_OK)
        return result;


    // -------------------------------------------------
    // Response Headers
    // -------------------------------------------------

    httpd_resp_set_hdr(
        request,
        "Access-Control-Allow-Origin",
        "*"
    );

    httpd_resp_set_hdr(
        request,
        "Cache-Control",
        "no-cache"
    );

    httpd_resp_set_hdr(
        request,
        "Pragma",
        "no-cache"
    );


    char partBuffer[128];
    const unsigned long streamStartMs = millis();
    constexpr unsigned long MAX_STREAM_DURATION_MS = 2000UL;

    // -------------------------------------------------
    // Stream Loop
    // -------------------------------------------------

    while (true)
    {
        // -------------------------------------------------
        // Max Lifetime Check (Device-Enforced 2s Limit)
        // -------------------------------------------------
        if (millis() - streamStartMs >= MAX_STREAM_DURATION_MS)
        {
            Serial.println(
                "[HTTP Camera] Max stream duration (2s) reached -> Stopping stream"
            );
            break;
        }

        Camera::CameraFrame frame;


        // -------------------------------------------------
        // Capture Frame
        // -------------------------------------------------

        if (!Camera::capture(frame))
        {
            Serial.println(
                "[HTTP Camera] Capture failed"
            );

            result = ESP_FAIL;

            break;
        }


        // -------------------------------------------------
        // Validate Format
        // -------------------------------------------------

        if (
            frame.format !=
            Camera::PixelFormat::JPEG
        )
        {
            Serial.println(
                "[HTTP Camera] Unsupported frame format"
            );

            Camera::release(frame);

            result = ESP_FAIL;

            break;
        }


        // -------------------------------------------------
        // Send Boundary
        // -------------------------------------------------

        result = httpd_resp_send_chunk(
            request,
            STREAM_BOUNDARY,
            strlen(STREAM_BOUNDARY)
        );


        // -------------------------------------------------
        // Send Frame Header
        // -------------------------------------------------

        if (result == ESP_OK)
        {
            const int headerLength =
                snprintf(
                    partBuffer,
                    sizeof(partBuffer),
                    STREAM_PART,
                    static_cast<unsigned int>(
                        frame.size
                    )
                );


            if (headerLength <= 0)
            {
                Serial.println(
                    "[HTTP Camera] Failed to create frame header"
                );

                Camera::release(frame);

                result = ESP_FAIL;

                break;
            }


            result = httpd_resp_send_chunk(
                request,
                partBuffer,
                headerLength
            );
        }


        // -------------------------------------------------
        // Send JPEG Data
        // -------------------------------------------------

        if (result == ESP_OK)
        {
            result = httpd_resp_send_chunk(
                request,
                reinterpret_cast<const char*>(
                    frame.data
                ),
                frame.size
            );
        }


        // -------------------------------------------------
        // Release Camera Frame
        // -------------------------------------------------

        Camera::release(frame);


        // -------------------------------------------------
        // Client Disconnected / Error
        // -------------------------------------------------

        if (result != ESP_OK)
        {
            Serial.println(
                "[HTTP Camera] Stream stopped"
            );

            break;
        }
    }


    // =====================================================
    // End Chunked Response
    // =====================================================

    httpd_resp_send_chunk(
        request,
        nullptr,
        0
    );


    return (result == ESP_OK) ? ESP_OK : result;
}


// =====================================================
// Register Routes
// =====================================================

esp_err_t registerRoutes(
    httpd_handle_t server
)
{
    httpd_uri_t route = {};

    route.uri = "/stream";

    route.method = HTTP_GET;

    route.handler = streamHandler;

    route.user_ctx = nullptr;


    const esp_err_t result =
        httpd_register_uri_handler(
            server,
            &route
        );


    if (result == ESP_OK)
    {
        Serial.println(
            "[HTTP Camera] "
            "Route registered: GET /stream"
        );
    }
    else
    {
        Serial.printf(
            "[HTTP Camera] "
            "Failed to register /stream: %s\n",
            esp_err_to_name(result)
        );
    }


    return result;
}

}