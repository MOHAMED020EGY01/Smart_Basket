#pragma once

#include <esp_camera.h>

namespace Camera
{
    camera_config_t buildConfig(uint32_t xclkFreqHz);
    bool executeSensorInit(camera_config_t& config, esp_err_t& outErr);
}
