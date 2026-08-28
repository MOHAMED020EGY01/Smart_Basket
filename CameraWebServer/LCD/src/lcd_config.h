#pragma once

#include <Arduino.h>

namespace LCDConfig
{
    constexpr uint8_t ADDRESS = 0x27;
    constexpr uint8_t SDA_PIN = 14;
    constexpr uint8_t SCL_PIN = 15;

    constexpr uint8_t COLUMNS = 16;
    constexpr uint8_t ROWS = 2;
}