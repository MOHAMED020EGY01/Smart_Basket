# Firmware Main (ESP32-WROOM-32U)

Located at `firmware_main/`. Compiles under environment `[env:esp32dev]`.

## Key Modules
* **`WORKFLOW/workflow.cpp`**: Central Finite State Machine (`HOMING`, `READY`, `CAPTURE`, `PROCESS`, `ACCEPTED`, `DOOR_OPENING`, `DOOR_WAIT_OPEN`, `DOOR_CLOSING`, `THANK_YOU`, `REJECT_DISPLAY`, `ERROR_DISPLAY`, `COOLDOWN`, `TEST`).
* **`HC-SR04/hc.cpp`**: Non-blocking ultrasonic driver using hardware interrupts on `ECHO_PIN` (GPIO 15). Eliminates CPU-blocking `pulseIn`. Implements 150µs-25000µs noise rejection and 35ms watchdog.
* **`SERVO/servo.cpp`**: LEDC-based PWM driver for continuous/positional door servos.
* **`SWITCHES/switches.cpp`**: Debounced reading of the 6 door limit switches.
* **`LCD/lcd.cpp`**: LiquidCrystal_I2C driver (PCF8574 at `0x27`).
* **`MP3/mp3.cpp`**: DFRobot DFPlayer Mini driver using HardwareSerial(1) on pins 33/32.
* **`UART/uart_link.cpp`**: HardwareSerial(2) link to ESP32-CAM on pins 16(RX) & 17(TX).
* **`UART/test_handler.cpp`**: Dispatcher for `TEST:*` commands executed during Test Mode.
