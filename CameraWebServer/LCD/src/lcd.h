#pragma once

namespace LCD
{
    bool init();

    void clear();

    void setCursor(uint8_t column, uint8_t row);

    void print(const char* text);

    void print(int value);

    void backlight(bool enabled);
}