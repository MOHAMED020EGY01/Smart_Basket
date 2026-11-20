# Hardware Pin Mapping

## 1. ESP32-WROOM-32U (38-pin Controller)
Defined in `firmware_main/src/CONFIG/pins.h`:

| Function | Pin / GPIO | Notes |
| :--- | :--- | :--- |
| **HC-SR04 TRIG** | GPIO 5 | Output (3.3V) |
| **HC-SR04 ECHO** | GPIO 15 | Input via divider + Hardware Interrupt |
| **UART2 RX (from CAM)** | GPIO 16 | HardwareSerial(2) RX2 |
| **UART2 TX (to CAM)** | GPIO 17 | HardwareSerial(2) TX2 |
| **Servo 1 (CAN)** | GPIO 25 | LEDC PWM -> 3.3V to 5V converter |
| **Servo 2 (GLASS)** | GPIO 26 | LEDC PWM -> 3.3V to 5V converter |
| **Servo 3 (BOTTLE)** | GPIO 27 | LEDC PWM -> 3.3V to 5V converter |
| **Switch CAN Open** | GPIO 18 | Internal Pullup, active LOW |
| **Switch CAN Close** | GPIO 19 | Internal Pullup, active LOW |
| **Switch GLASS Open** | GPIO 23 | Internal Pullup, active LOW |
| **Switch GLASS Close**| GPIO 4 | Internal Pullup, active LOW |
| **Switch BOTTLE Open**| GPIO 13 | Internal Pullup, active LOW |
| **Switch BOTTLE Close**| GPIO 14 | Internal Pullup, active LOW |
| **I2C LCD SDA** | GPIO 21 | PCF8574 (Address: `0x27`) |
| **I2C LCD SCL** | GPIO 22 | PCF8574 (Address: `0x27`) |
| **MP3 RX** | GPIO 33 | ESP32 RX <- DFPlayer TX |
| **MP3 TX** | GPIO 32 | ESP32 TX -> DFPlayer RX |

---

## 2. ESP32-CAM AI-Thinker
Defined in `firmware_cam/src/CONFIG/system_config.h` & `camera_pins.h`:

| Function | Pin / GPIO | Notes |
| :--- | :--- | :--- |
| **UART0 RX (U0RXD)** | GPIO 3 | Connected to WROOM GPIO 17 (TX2) |
| **UART0 TX (U0TXD)** | GPIO 1 | Connected to WROOM GPIO 16 (RX2) |
| **Camera D0 - D7** | GPIO 5, 18, 19, 21, 36, 39, 34, 35 | Parallel OV2640 interface |
| **Camera XCLK / PCLK**| GPIO 0 / GPIO 22 | Clock pins |
| **Camera VSYNC / HREF**| GPIO 25 / GPIO 23 | Synchronization signals |
| **Camera SIOD / SIOC**| GPIO 26 / GPIO 27 | SCCB I2C control bus |
| **Flash LED** | GPIO 4 | High-brightness flash (optional) |
| **Common Ground** | GND | WROOM & CAM must share common GND |
