# Web Dashboard (React + Vite)

Located at `ServerV3/web/`. Built via `npm run build` and statically served by FastAPI at `/dashboard`.

## Layout & Architecture
* **`App.tsx`**: Tab controller switching between Fleet Management overview and Hardware Diagnostics.
* **`components/DiagnosticTab.tsx`**: Comprehensive hardware testing workbench.
  * **Fluid Responsive Layout**: Scales smoothly to standard screen sizes with zero clipping.
  * **Unified `ActionBtn` Component**: Guarantees high-contrast, fully visible action controls across all browser themes.
  * **Live Widgets**:
    * **Limit Switches Matrix**: Real-time visualization of 6 limit switches.
    * **HC-SR04 Meter**: Visual gauge with continuous live polling (every 1.2s) or single-shot.
    * **Camera Feed**: Live frame preview and snapshot capture.
    * **Servo Door Controls**: Individual open/close actuators (locked unless in Test Mode).
    * **LCD & MP3 Sound Generators**: Test presets, custom text input, and track playback.
    * **AI Vision Test**: End-to-end optical capture, upload, and YOLO segmentation inference display.
    * **Diagnostic Console**: Color-coded log streaming.
