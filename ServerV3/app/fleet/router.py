"""FastAPI Routes for Smart Cart Fleet Management (Hardened)."""
from __future__ import annotations

import hmac
import json
import logging
import urllib.request
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from app.fleet import db
import os

from app.fleet.auth import (
    check_rate_limit,
    check_sync_rate_limit,
    clear_failed_logins,
    clear_session_cookie,
    record_failed_login,
    set_session_cookie,
    verify_dashboard_auth,
    verify_device_key,
    _verify_session_token,
)
from app.fleet.config import fleet_settings
from app.fleet.schemas import (
    BasketCreateRequest,
    BasketPatchRequest,
    BinConfigModel,
    BinConfigUpdateRequest,
    LoginRequest,
    ResetCommandRequest,
    SyncRequest,
    SyncResponse,
)

logger = logging.getLogger("FLEET_ROUTER")

router = APIRouter(prefix="/api/baskets", tags=["fleet"])
bins_router = APIRouter(prefix="/api/bins", tags=["bins"])
auth_router = APIRouter(prefix="/api/fleet/auth", tags=["fleet_auth"])
models_router = APIRouter(prefix="/api/models", tags=["models"])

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


@router.post("")
async def create_new_basket(payload: BasketCreateRequest) -> Any:
    """Manually registers a new basket record and initializes its configuration."""
    try:
        basket = db.create_basket(payload.basket_id, payload.name, payload.location)
        return {
            "ok": True,
            "message": f"Basket '{payload.basket_id}' created successfully",
            "basket": basket,
        }
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(ve))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create basket: {exc}",
        )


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
    range: str = Query("24h", pattern="^(1h|24h|7d|30d)$"),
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
    """Update basket name, location note, or rename ID."""
    try:
        final_id = basket_id.upper()
        if payload.new_basket_id and payload.new_basket_id != final_id:
            db.rename_basket(final_id, payload.new_basket_id)
            final_id = payload.new_basket_id

        if payload.name is not None or payload.location is not None:
            db.update_basket_metadata(final_id, payload.name, payload.location)

        detail = db.get_basket_detail(final_id)
        return {
            "ok": True,
            "message": "Basket updated successfully",
            "basket_id": final_id,
            "basket": detail,
        }
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(ve))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update basket: {exc}",
        )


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


_EMPTY_BIN_COLUMNS = {
    "door1": "count_door1",
    "door2": "count_door2",
    "door3": "count_door3",
    "1": "count_door1",
    "2": "count_door2",
    "3": "count_door3",
}


@router.post("/{basket_id}/empty")
async def mark_basket_empty(
    basket_id: str,
    bin_type: str | None = Query(None, description="Optional compartment: door1, door2, or door3"),
) -> Any:
    """Resets counts to zero for a single compartment (if bin_type is given) or all compartments."""
    normalized = bin_type.strip().lower() if bin_type is not None else None
    if normalized is not None:
        col = _EMPTY_BIN_COLUMNS.get(normalized)
        if not col:
            raise HTTPException(status_code=400, detail="Invalid bin_type; expected door1, door2, or door3")
        sql = f"UPDATE baskets SET {col} = 0 WHERE id = ?"
        msg = f"Compartment {normalized} of basket {basket_id} emptied successfully"
    else:
        sql = "UPDATE baskets SET count_door1 = 0, count_door2 = 0, count_door3 = 0 WHERE id = ?"
        msg = f"Basket {basket_id} emptied successfully"

    now = db.get_current_time()
    event_kind = f"empty_{normalized}" if bin_type is not None else "empty_all"
    with db._db_write_lock:
        with db.get_db_connection() as conn:
            conn.execute(sql, (basket_id.upper(),))
            # Audit trail: record every empty operation in basket_events
            conn.execute(
                "INSERT INTO basket_events (basket_id, ts, kind, value) VALUES (?, ?, ?, 1)",
                (basket_id.upper(), now, event_kind),
            )
            conn.commit()
    return {"ok": True, "message": msg, "bin_type": bin_type}


@router.post("/{basket_id}/locate")
async def locate_basket(basket_id: str, request: Request) -> Any:
    """Triggers camera flash LED blink on a specific basket to help locate it visually in crowded areas."""
    detail = db.get_basket_detail(basket_id.upper())
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Basket '{basket_id}' not found",
        )

    action = "blink"
    try:
        body = await request.body()
        if body:
            payload = json.loads(body)
            action = payload.get("action", "blink")
    except Exception:
        pass

    # Forward to CAM if reachable or simulated
    try:
        from app.test_system.client import DEVICE_CLIENT
        await DEVICE_CLIENT.cam_post("/api/locate", payload={"action": action})
    except Exception as e:
        logger.warning(f"Could not dispatch locate blink to CAM for {basket_id}: {e}")

    return {
        "ok": True,
        "basket_id": basket_id.upper(),
        "action": action,
        "message": f"تم إرسال وميض الفلاش لتحديد موقع السلة {basket_id}",
        "flashed": True,
    }


# ── 2.5 Dynamic Bin Configuration Endpoints (Server Decision Engine) ──────────

@router.get("/{basket_id}/config", response_model=BinConfigModel)
@bins_router.get("/{basket_id}/config", response_model=BinConfigModel)
async def get_basket_config_endpoint(basket_id: str) -> Any:
    """Returns dynamic waste sorting and confidence rules for the given basket."""
    return db.get_bin_config(basket_id)


@router.put("/{basket_id}/config", response_model=BinConfigModel)
@bins_router.put("/{basket_id}/config", response_model=BinConfigModel)
async def update_basket_config_endpoint(
    basket_id: str,
    payload: BinConfigUpdateRequest,
) -> Any:
    """Updates dynamic waste sorting rules, model selection, and confidence thresholds for the basket."""
    for cls_name, th in payload.confidence_thresholds.items():
        if not (0.0 <= th <= 1.0):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Confidence threshold for '{cls_name}' must be between 0.0 and 1.0",
            )
    if not (0.0 <= payload.default_threshold <= 1.0):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Default confidence threshold must be between 0.0 and 1.0",
        )

    # #region debug-point B:config-put
    try:
        urllib.request.urlopen(
            urllib.request.Request(
                "http://127.0.0.1:7777/event",
                data=json.dumps(
                    {
                        "sessionId": "class-config-not-saved",
                        "runId": "pre-fix",
                        "hypothesisId": "B",
                        "location": "fleet.router.update_basket_config_endpoint",
                        "msg": "[DEBUG] Config PUT received",
                        "data": {
                            "basketId": basket_id,
                            "doorMapping": payload.door_mapping,
                            "dbPath": str(fleet_settings.DB_PATH),
                        },
                    }
                ).encode(),
                headers={"Content-Type": "application/json"},
            ),
            timeout=0.25,
        ).read()
    except Exception:
        pass
    # #endregion
    updated = db.upsert_bin_config(
        basket_id=basket_id,
        door_mapping=payload.door_mapping,
        confidence_thresholds=payload.confidence_thresholds,
        default_threshold=payload.default_threshold,
        model_name=payload.model_name,
    )
    # #region debug-point B:config-put-result
    try:
        urllib.request.urlopen(
            urllib.request.Request(
                "http://127.0.0.1:7777/event",
                data=json.dumps(
                    {
                        "sessionId": "class-config-not-saved",
                        "runId": "pre-fix",
                        "hypothesisId": "B",
                        "location": "fleet.router.update_basket_config_endpoint",
                        "msg": "[DEBUG] Config PUT persisted",
                        "data": {
                            "basketId": basket_id,
                            "doorMapping": updated.get("door_mapping"),
                            "allowedClasses": updated.get("allowed_classes"),
                        },
                    }
                ).encode(),
                headers={"Content-Type": "application/json"},
            ),
            timeout=0.25,
        ).read()
    except Exception:
        pass
    # #endregion
    return updated


# ── 2.6 AI Model Discovery Endpoints ──────────────────────────────────────────

@models_router.get("")
async def list_available_models_endpoint() -> Any:
    """Discovers all available YOLO model weights (.pt) inside Ai/Model."""
    from app.core.model import get_available_models
    return {
        "ok": True,
        "models": get_available_models(),
    }


# ── 3. Auth Endpoints ─────────────────────────────────────────────────────────

@auth_router.get("/status")
async def get_auth_status(request: Request) -> Any:
    """Returns whether dashboard password protection is active and if current session is authenticated."""
    pwd_enabled = bool(fleet_settings.DASH_PASSWORD)
    is_authed = True
    if pwd_enabled:
        session_cookie = request.cookies.get(fleet_settings.SESSION_COOKIE_NAME)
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
