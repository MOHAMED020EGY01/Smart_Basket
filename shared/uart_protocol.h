#pragma once

// =============================================================================
// shared/uart_protocol.h
// Single source-of-truth for all UART messages exchanged between the
// ESP32-CAM ("eye") and the ESP32-WROOM ("body").
// Protocol: text lines, '\n'-terminated, 115200 baud, 3.3 V.
// =============================================================================

// ── WROOM → CAM (The Microbus Forward Telemetry Events) ──────────────────────
#define UART_MSG_EVENT_PREFIX    "EVENT:"
/// Trigger camera capture with telemetry payload (switches, distance, counts)
#define UART_MSG_CAPTURE         "CAPTURE"

/// Door cycle in progress; CAM must ignore triggers
#define UART_MSG_BUSY            "BUSY"

/// Door cycle finished; system is ready for the next cycle
#define UART_MSG_READY           "READY"

// ── CAM → WROOM ──────────────────────────────────────────────────────────────
/// Frame captured; upload to AI server in progress
#define UART_MSG_PROCESS         "PROCESS"

/// AI classification results (YOLO26 native classes)
#define UART_MSG_RESULT_CAN      "RESULT:CAN"
#define UART_MSG_RESULT_GLASS    "RESULT:GLASS"
#define UART_MSG_RESULT_BOTTLE   "RESULT:BOTTLE"
#define UART_MSG_RESULT_REJECT   "RESULT:REJECT"

/// Error codes
#define UART_MSG_ERROR_PREFIX    "ERROR:"
#define UART_ERR_WIFI            "WIFI"
#define UART_ERR_CAM_FAIL        "CAM_FAIL"
#define UART_ERR_SERVER_TIMEOUT  "SERVER_TIMEOUT"
#define UART_ERR_BAD_RESPONSE    "BAD_RESPONSE"

// ── Test & Diagnostics (Bidirectional / CAM Gateway Proxy) ───────────────────
#define UART_MSG_PING            "PING"
#define UART_MSG_PONG            "PONG"

// Diagnostic Commands (CAM -> WROOM)
#define UART_CMD_TEST_STATUS     "TEST:STATUS"
#define UART_CMD_TEST_SWITCHES   "TEST:SWITCHES"
#define UART_CMD_TEST_I2C        "TEST:I2C"
#define UART_CMD_TEST_LCD_PREFIX "TEST:LCD:"
#define UART_CMD_TEST_MP3_PREFIX "TEST:MP3:"
#define UART_CMD_TEST_SERVO_PREFIX "TEST:SERVO:"
#define UART_CMD_TEST_DISTANCE   "TEST:DISTANCE"
#define UART_CMD_TEST_STOP       "TEST:STOP"
#define UART_CMD_TEST_ENTER      "TEST:ENTER"
#define UART_CMD_TEST_EXIT       "TEST:EXIT"

// Diagnostic Responses (WROOM -> CAM)
#define UART_RESP_PREFIX         "RESP:"

// ── Limits ───────────────────────────────────────────────────────────────────
#define UART_MAX_LINE_LEN        256
