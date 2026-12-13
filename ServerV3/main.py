"""FastAPI AI Server matching the Smart Cart hardware contract.

Structured with clean separation between production inference (/scan, /health)
and isolated hardware diagnostics (/test, /api/test/*).
"""
from __future__ import annotations

import asyncio
import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import core_settings
from app.core.model import load_model
from app.core.routes import router as core_router
from app.fleet.config import fleet_settings
from app.fleet.db import init_db as init_fleet_db, prune_old_events
from app.fleet.router import (
    auth_router as fleet_auth_router,
    bins_router,
    models_router,
    router as fleet_router,
)
from app.test_system.config import test_settings
from app.test_system.router import router as test_router

# Setup unified logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger("SERVER")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context to manage model lifecycle and fleet DB at server startup."""
    load_model()
    init_fleet_db()
    logger.info(f"[INIT] Smart Cart Server ready on http://{core_settings.HOST}:{core_settings.PORT}")

    # Start periodic event pruner (runs every 6 hours in background)
    async def _periodic_pruner():
        while True:
            await asyncio.sleep(6 * 3600)
            try:
                prune_old_events()
                logger.info("[PRUNE] Periodic event pruning completed.")
            except Exception as prune_err:
                logger.warning(f"[PRUNE] Pruner error: {prune_err}")

    pruner_task = asyncio.create_task(_periodic_pruner())
    logger.info("[INIT] Periodic event pruner started (interval: 6h)")

    # ── Hardware Banner (always printed) ──────────────────────────────────────
    logger.info("=" * 60)
    logger.info("[MODE] *** HARDWARE DIAGNOSTIC MODE ***")
    logger.info(f"[MODE]   WROOM host : {test_settings.WROOM_HOST}")
    logger.info(f"[MODE]   CAM host   : {test_settings.CAM_HOST}")
    logger.info("[MODE] Override via env: TEST_WROOM_HOST=<IP>  TEST_CAM_HOST=<IP>")
    logger.info("=" * 60)

    yield
    pruner_task.cancel()
    logger.info("[SHUTDOWN] Smart Cart Server shutting down.")


app = FastAPI(
    title="Smart Cart AI Server",
    description="Production inference server with modular hardware diagnostics and multi-basket fleet management",
    version="2.3.0",
    lifespan=lifespan,
)

# 1. Mount Production Routes (/scan, /health)
app.include_router(core_router)

# 2. Mount Hardware Test System Routes (/api/test/*)
app.include_router(test_router)

# 3. Mount Fleet Management Routes (/api/baskets/*, /api/bins/*, /api/fleet/auth/*, /api/models)
app.include_router(fleet_router)
app.include_router(bins_router)
app.include_router(fleet_auth_router)
app.include_router(models_router)

# 4. Mount React Build Assets & Public Files
react_dist_dir = core_settings.BASE_DIR / "web" / "dist"
react_assets_dir = react_dist_dir / "assets"
if react_assets_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=str(react_assets_dir)), name="react_assets")

react_fonts_dir = react_dist_dir / "fonts"
if react_fonts_dir.is_dir():
    app.mount("/fonts", StaticFiles(directory=str(react_fonts_dir)), name="react_fonts")

react_img_dir = react_dist_dir / "img"
if react_img_dir.is_dir():
    app.mount("/img", StaticFiles(directory=str(react_img_dir)), name="react_img")


@app.get("/", response_class=HTMLResponse)
@app.get("/dashboard", response_class=HTMLResponse)
@app.get("/test", response_class=HTMLResponse)
async def serve_unified_react_app():
    """Serves the Complete React TypeScript Application for all frontend routes (/dashboard, /test, /)."""
    react_index = react_dist_dir / "index.html"
    if react_index.exists():
        return FileResponse(react_index)
    return HTMLResponse("<h1>React TypeScript build not found. Run 'npm run build' in ServerV3/web.</h1>", status_code=404)



if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host=core_settings.HOST, port=core_settings.PORT, reload=False)