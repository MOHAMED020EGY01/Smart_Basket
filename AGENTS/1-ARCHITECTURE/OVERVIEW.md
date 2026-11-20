# System Overview & Architecture Split

## Philosophy & Core Separation
The Smart Cart uses a dual-microcontroller design to guarantee safety, responsiveness, and deterministic physical control:

1. **ESP32-WROOM-32U ("The Body & Physical Brain"):**
   * **Air-gapped by design**: No Wi-Fi or Bluetooth radios enabled.
   * Completely immune to network lag, disconnections, or cloud attacks.
   * Directly drives physical actuators: 3 Servos, 6 Limit Switches, 16x2 I2C LCD, DFPlayer MP3 module, and HC-SR04 ultrasonic sensor.
   * Communicates with the outside world exclusively through hardware UART2.

2. **ESP32-CAM ("The Eye & Network Gateway"):**
   * Connects to local 2.4 GHz Wi-Fi and the FastAPI server.
   * Responsible for image capture (OV2640), HTTP payload transfers, and telemetry relaying.
   * Acts as a transparent proxy for diagnostics during Test Mode.
   * Communicates with WROOM via UART0 (Serial).

3. **FastAPI AI Server (ServerV3):**
   * Runs centrally (e.g., local workstation / edge PC).
   * Runs YOLOv8 Instance Segmentation for material classification (`can`, `glass`, `bottle`).
   * Hosts the Web Dashboard and Diagnostics API.
