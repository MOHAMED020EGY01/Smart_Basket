#include "lcd.h"
#include "lcd_config.h"

#include <Arduino.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>


namespace LCD
{

static LiquidCrystal_I2C display(
    LCDConfig::ADDRESS,
    LCDConfig::COLUMNS,
    LCDConfig::ROWS
);


bool init()
{
    Wire.begin(
        LCDConfig::SDA_PIN,
        LCDConfig::SCL_PIN
    );

    display.init();
    display.backlight();
    display.clear();

    Serial.println("[LCD] Initialized");

    return true;
}


void clear()
{
    display.clear();
}


void setCursor(uint8_t column, uint8_t row)
{
    display.setCursor(
        column,
        row
    );
}


void print(const char* text)
{
    if (text == nullptr)
        return;

    display.print(text);
}


void print(int value)
{
    display.print(value);
}


void backlight(bool enabled)
{
    if (enabled)
        display.backlight();
    else
        display.noBacklight();
}

} // namespace LCD