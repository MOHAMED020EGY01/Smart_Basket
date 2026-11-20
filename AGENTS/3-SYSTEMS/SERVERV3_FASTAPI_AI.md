# ServerV3 (FastAPI & YOLO Engine)

Located at `ServerV3/`. Python 3.12 production server started via `powershell -File .\manage.ps1 -Action run-prod`.

## Core Responsibilities
* **AI Model Engine (`app/core/model.py`)**:
  * Loads YOLOv8 Instance Segmentation weights (`ServerV3/Ai/Model/best.pt`).
  * Runs inference on CUDA with warm-up at startup.
  * Native classes: `can` (0), `glass` (1), `bottle` (2).
* **Scan Ingestion Endpoint (`app/core/routes.py`)**:
  * `POST /scan`: Receives raw JPEG bytes from CAM.
  * Saves image timestamped to `ServerV3/data/scans/`.
  * Returns JSON `{class_id, class, confidence}`.
* **Fleet Management (`app/fleet/`)**:
  * `POST /api/baskets/sync`: CAM periodic heartbeat (records uptime, RSSI, fill levels).
  * `GET /api/baskets`: Summarizes connected baskets for the dashboard.
  * SQLite persistence at `ServerV3/data/fleet.db`.
* **Hardware Test Router (`app/test_system/router.py`)**:
  * Relays diagnostic requests directly to the CAM HTTP endpoint.
  * Automatically handles token verification and test mode state.
