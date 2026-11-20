# Normal Basket Lifecycle

The default operating sequence when a user deposits recyclable items:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant WROOM as ESP32-WROOM
    participant CAM as ESP32-CAM
    participant Server as FastAPI AI Server
    participant Actuator as Servos & Doors

    User->>WROOM: Approaches hand/item (< 50cm)
    Note over WROOM: HC-SR04 interrupt detects stable object
    WROOM->>WROOM: Displays "Scanning...", plays Scan sound
    WROOM->>CAM: UART: CAPTURE (with telemetry payload)
    CAM->>CAM: Captures OV2640 JPEG frame
    CAM->>WROOM: UART: PROCESS
    Note over WROOM: Keeps "Scanning..." visible for 700ms, then "Processing..."
    CAM->>Server: HTTP POST /scan (multipart JPEG)
    Note over Server: YOLOv8 Segmentation inferences item class
    Server-->>CAM: JSON {class: "can", confidence: 0.95}
    CAM->>WROOM: UART: RESULT:CAN
    WROOM->>Actuator: Drives CAN Servo to Open position
    Actuator-->>WROOM: Open Limit Switch triggered
    Note over WROOM: Waits door delay, plays thanks, closes door
    Actuator-->>WROOM: Close Limit Switch triggered
    WROOM->>CAM: UART: READY (resets state)
```

### Constraints:
* **Zero Reverse Polling:** During this cycle, neither CAM nor Dashboard sends diagnostic queries to WROOM.
* **Scan Display Guarantee:** WROOM maintains the "Scanning..." state on LCD for at least 700ms to guarantee visual and audio feedback.
