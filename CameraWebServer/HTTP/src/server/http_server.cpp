#include "http_server.h"

#include <Arduino.h>
#include <esp_http_server.h>

#include "../camera/http_camera.h"


namespace HTTP
{

static constexpr uint16_t SERVER_PORT = 81;

static constexpr uint8_t MAX_URI_HANDLERS = 4;

static httpd_handle_t server = nullptr;


bool start()
{
    if (server != nullptr)
    {
        Serial.println(
            "[HTTP Core] Server already running"
        );

        return true;
    }


    httpd_config_t config =
        HTTPD_DEFAULT_CONFIG();


    config.server_port =
        SERVER_PORT;


    config.max_uri_handlers =
        MAX_URI_HANDLERS;


    Serial.printf(
        "[HTTP Core] Starting server on port %u...\n",
        config.server_port
    );


    if (
        httpd_start(
            &server,
            &config
        ) != ESP_OK
    )
    {
        Serial.println(
            "[HTTP Core] Failed to start server"
        );

        server = nullptr;

        return false;
    }


    // =================================================
    // Camera
    // =================================================

    if (
        HTTP_Camera::registerRoutes(
            server
        ) != ESP_OK
    )
    {
        Serial.println(
            "[HTTP Core] Camera routes failed"
        );

        httpd_stop(server);

        server = nullptr;

        return false;
    }


    // =================================================
    // Ready
    // =================================================

    Serial.println(
        "[HTTP Core] Server started"
    );

    Serial.printf(
        "[HTTP Core] Port: %u\n",
        SERVER_PORT
    );


    return true;
}

}