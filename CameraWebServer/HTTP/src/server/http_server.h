#pragma once

#include <esp_http_server.h>

namespace HTTP_Servo
{
    esp_err_t registerRoutes(httpd_handle_t server);
}