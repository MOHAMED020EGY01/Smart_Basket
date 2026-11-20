"""FastAPI Routes for Smart Cart Fleet Management (Hardened)."""
from __future__ import annotations

import hmac
import json
import logging
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from app.fleet import db
from app.fleet.auth import (
    check_rate_limit,
    check_sync_rate_limit,
    clear_failed_logins,
    clear_session_cookie,
    record_failed_login,
    set_session_cookie,
    verify_dashboard_auth,
    verify_device_key,
)
from app.fleet.config import fleet_settings
from app.fleet.schemas import (
    BasketPatchRequest,
    LoginRequest,
    ResetCommandRequest,
    SyncRequest,
    SyncResponse,
)

logger = logging.getLogger("FLEET_ROUTER")

router = APIRouter(prefix="/api/baskets", tags=["fleet"])
auth_router = APIRouter(prefix="/api/fleet/auth", tags=["fleet_auth"])

MAX_BODY_SIZE = 8192  # 8 KB limit


# ── 1. Device Sync Endpoint ───────────────────────────────────────────────────

@router.post("/sync", response_model=SyncResponse, dependencies=[Depends(verify_device_key)])
async def basket_sync(request: Request) -> Any:
    """Device push endpoint:
    - Enforces max body size of 8 KB -> 413
    - Parses and strictly validates JSON with boot_id and seq
    - Enforces sync rate limiting per IP and basket_id
    - Executes atomic idempotent synchronization
    """
    body_bytes = await request.body()
    if len(body_bytes) > MAX_BODY_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Request body exceeds maximum allowed size of {MAX_BODY_SIZE} bytes.",
        )

    try:
        data_raw = json.loads(body_bytes)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Malformed JSON: {exc}",
        )

    # Validate against strict Pydantic model (extra='forbid')
    try:
        payload = SyncRequest.model_validate(data_raw)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )

    client_ip = request.client.host if request.client else "127.0.0.1"
    check_sync_rate_limit(client_ip, payload.basket_id)

    data_dict = payload.model_dump(by_alias=True)
    res = db.process_sync(data_dict)
    return res


# ── 2. Dashboard Endpoints (Protected if DASH_PASSWORD is set) ───────────────

@router.get("", dependencies=[Depends(verify_dashboard_auth)])
async def list_all_baskets() -> Any:
    """Returns all registered baskets with computed fill levels, status, and summary counts."""
    return db.list_baskets()


@router.get("/{basket_id}", dependencies=[Depends(verify_dashboard_auth)])
async def get_basket(basket_id: str) -> Any:
    """Returns single basket details."""
    detail = db.get_basket_detail(basket_id.upper())
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Basket '{basket_id}' not found",
        )
    return detail


@router.get("/{basket_id}/history", dependencies=[Depends(verify_dashboard_auth)])
async def get_basket_history(
    basket_id: str,
    range: str = Query("24h", pattern="^(24h|7d|30d)$"),
) -> Any:
    """Returns time-bucketed counts for charts."""
    detail = db.get_basket_detail(basket_id.upper())
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Basket '{basket_id}' not found",
        )
    return db.get_basket_history(basket_id.upper(), time_range=range)


@router.get("/{basket_id}/events", dependencies=[Depends(verify_dashboard_auth)])
async def get_basket_events(
    basket_id: str,
    limit: int = Query(50, ge=1, le=200),
) -> Any:
    """Returns recent events audit log."""
    detail = db.get_basket_detail(basket_id.upper())
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Basket '{basket_id}' not found",
        )
    return {
        "basket_id": basket_id.upper(),
        "events": db.get_basket_events(basket_id.upper(), limit=limit),
    }


@router.patch("/{basket_id}", dependencies=[Depends(verify_dashboard_auth)])
async def patch_basket_metadata(
    basket_id: str,
    payload: BasketPatchRequest,
) -> Any:
    """Update basket name or location note."""
    success = db.update_basket_metadata(basket_id.upper(), payload.name, payload.location)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Basket '{basket_id}' not found or no changes provided",
        )
    return {"ok": True, "message": "Basket updated successfully"}


@router.delete("/{basket_id}", dependencies=[Depends(verify_dashboard_auth)])
async def delete_basket(basket_id: str) -> Any:
    """Removes a basket record and its events from the database."""
    success = db.delete_basket(basket_id.upper())
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Basket '{basket_id}' not found",
        )
    return {"ok": True, "message": f"Basket '{basket_id}' deleted"}


@router.post("/{basket_id}/commands/reset-counts", dependencies=[Depends(verify_dashboard_auth)])
async def queue_reset_counts(
    basket_id: str,
    payload: ResetCommandRequest,
) -> Any:
    """Queues a reset-counts command for the basket."""
    detail = db.get_basket_detail(basket_id.upper())
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Basket '{basket_id}' not found",
        )
    cmd_id = db.queue_reset_command(basket_id.upper(), payload.classes)
    return {
        "ok": True,
        "command_id": cmd_id,
        "message": f"Reset command #{cmd_id} queued for {basket_id}",
    }


@router.post("/{basket_id}/empty")
async def mark_basket_empty(basket_id: str) -> Any:
    """Instantly resets counts to zero for the basket (Mark Emptied)."""
    with db._db_write_lock:
        with db.get_db_connection() as conn:
            conn.execute(
                "UPDATE baskets SET count_can = 0, count_glass = 0, count_bottle = 0 WHERE id = ?",
                (basket_id.upper(),)
            )
            conn.commit()
    return {"ok": True, "message": f"Basket {basket_id} emptied successfully"}


# ── 3. Auth Endpoints ─────────────────────────────────────────────────────────

@auth_router.get("/status")
async def get_auth_status(request: Request) -> Any:
    """Returns whether dashboard password protection is active and if current session is authenticated."""
    import os
    pwd_enabled = bool(fleet_settings.DASH_PASSWORD)
    is_authed = True
    if pwd_enabled:
        session_cookie = request.cookies.get(fleet_settings.SESSION_COOKIE_NAME)
        from app.fleet.auth import _verify_session_token
        is_authed = _verify_session_token(session_cookie)
    return {
        "auth_required": pwd_enabled,
        "authenticated": is_authed,
        "demo_badge": os.getenv("DEMO_BADGE", "0") in ("1", "true", "True"),
    }


@auth_router.post("/login")
async def login(
    req: LoginRequest,
    request: Request,
    response: Response,
) -> Any:
    """Authenticates dashboard admin using constant-time password comparison."""
    if not fleet_settings.DASH_PASSWORD:
        return {"ok": True, "message": "Password authentication not enabled"}

    client_ip = request.client.host if request.client else "127.0.0.1"
    check_rate_limit(client_ip)

    if hmac.compare_digest(req.password.encode("utf-8"), fleet_settings.DASH_PASSWORD.encode("utf-8")):
        clear_failed_logins(client_ip)
        set_session_cookie(response)
        return {"ok": True, "message": "Login successful"}
    else:
        record_failed_login(client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="كلمة المرور غير صحيحة (Invalid password)",
        )


@auth_router.post("/logout")
async def logout(response: Response) -> Any:
    """Clears dashboard session."""
    clear_session_cookie(response)
    return {"ok": True, "message": "Logged out"}
