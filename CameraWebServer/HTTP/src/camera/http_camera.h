#pragma once

#include <esp_http_server.h>

namespace HTTP_Camera
{
    esp_err_t registerRoutes(httpd_handle_t server);
}