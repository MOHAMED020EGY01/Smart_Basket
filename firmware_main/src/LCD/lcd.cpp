#include "lcd.h"
#include "../CONFIG/pins.h"

#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <cstring>
#include <cstdio>

namespace LCD
{
    static LiquidCrystal_I2C display(Pins::LCD_I2C_ADDR, 16, 2);

    static char currentLine0[17] = "";
    static char currentLine1[17] = "";

    bool init()
    {
        Wire.begin(Pins::LCD_SDA_PIN, Pins::LCD_SCL_PIN);
        display.init();
        display.backlight();
        display.clear();

        currentLine0[0] = '\0';
        currentLine1[0] = '\0';

        return true;
    }

    void show(const char* line0, const char* line1)
    {
        const char* l0 = line0 ? line0 : "";
        const char* l1 = line1 ? line1 : "";

        // Flicker prevention: only update if changed
        if (strncmp(currentLine0, l0, 16) == 0 && strncmp(currentLine1, l1, 16) == 0)
        {
            return;
        }

        strncpy(currentLine0, l0, 16);
        currentLine0[16] = '\0';
        strncpy(currentLine1, l1, 16);
        currentLine1[16] = '\0';

        display.clear();
        display.setCursor(0, 0);
        display.print(currentLine0);
        display.setCursor(0, 1);
        display.print(currentLine1);
    }

    void showReady()
    {
        show("Smart Basket", "Ready");
    }

    void showScan()
    {
        show("SCAN...", "");
    }

    void showProcess()
    {
        show("PROCESS...", "");
    }

    void showAccepted(const char* className)
    {
        char buf[17];
        snprintf(buf, sizeof(buf), "ACCEPTED: %s", className ? className : "");
        show("ACCEPTED", buf);
    }

    void showReject()
    {
        show("REJECT", "Item Rejected");
    }

    void showError(const char* errorCode)
    {
        char buf[17];
        snprintf(buf, sizeof(buf), "ERR: %s", errorCode ? errorCode : "SYS");
        show("ERROR", buf);
    }

    void showThanks()
    {
        show("THANK YOU!", "Recycle Success");
    }

    void setBacklight(bool enable)
    {
        if (enable)
        {
            display.backlight();
        }
        else
        {
            display.noBacklight();
        }
    }
}
