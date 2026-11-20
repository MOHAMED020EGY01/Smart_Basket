# Test & Diagnostic Mode

Test Mode provides a sandboxed environment for hardware validation without triggering unintended sorting cycles.

## 1. Entering Test Mode
* **Trigger:** Explicit user action on Web Dashboard button ("دخول وضع الاختبار").
* **Endpoint:** `POST /api/test/mode/enter`
* **Flow:**
  1. FastAPI invokes CAM endpoint `POST /test/mode/enter`.
  2. CAM dispatches `TEST:ENTER` over UART to WROOM.
  3. WROOM pauses FSM in `State::TEST` and disables HC-SR04 automatic triggering.
  4. Web UI unlocks actuator buttons (Servos, LCD, MP3, AI Scan).

## 2. Test Execution
During Test Mode, the UART line is exclusively dedicated to diagnostic request/response pairs:

* **Distance:** `TEST:DISTANCE` -> `RESP:{"samples_valid":3, "avg_cm":24.5}`
* **Switches:** `TEST:SWITCHES` -> `RESP:{"switches":{...}}`
* **Servo Move:** `TEST:SERVO:can:open` -> `RESP:{"ok":true}`
* **LCD Display:** `TEST:LCD:READY` -> `RESP:{"ok":true}`
* **Audio Track:** `TEST:MP3:1:18` -> `RESP:{"ok":true}`
* **I2C Bus:** `TEST:I2C` -> `RESP:{"lcd_detected":true}`

## 3. Exiting Test Mode
* **Trigger:** User clicks "خروج من وضع الاختبار" or 5-minute inactivity watchdog expires.
* **Endpoint:** `POST /api/test/mode/exit`
* **Action:**
  1. CAM sends `TEST:EXIT` to WROOM.
  2. WROOM enters `State::HOMING` to verify all doors are fully closed against limit switches.
  3. Once homing completes, WROOM enables HC-SR04 and transitions to `State::READY`.
