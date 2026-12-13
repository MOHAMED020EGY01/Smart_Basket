"""Fleet authentication and session utilities (Hardened)."""
from __future__ import annotations

import hashlib
import hmac
import time
from fastapi import Cookie, HTTPException, Header, Request, Response, status

from app.fleet.config import fleet_settings

# In-memory rate limiters: key -> list of float timestamps
_login_attempts: dict[str, list[float]] = {}
_sync_attempts_ip: dict[str, list[float]] = {}
_sync_attempts_basket: dict[str, list[float]] = {}
_device_auth_failures: dict[str, list[float]] = {}

MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 60.0

MAX_DEVICE_AUTH_FAILURES = 10
AUTH_FAILURE_WINDOW_SECONDS = 60.0

SYNC_WINDOW_SECONDS = 60.0


def verify_device_key(
    request: Request,
    x_device_key: str | None = Header(None, alias="X-Device-Key"),
) -> None:
    """Verifies that the incoming device request provides the expected X-Device-Key.
    Strictly uses hmac.compare_digest on encoded bytes.
    Enforces rate-limiting on failed attempts.
    """
    client_ip = request.client.host if request.client else "127.0.0.1"

    # Check device auth failures rate limit
    now = time.time()
    failures = _device_auth_failures.get(client_ip, [])
    failures = [t for t in failures if now - t < AUTH_FAILURE_WINDOW_SECONDS]
    if len(failures) >= MAX_DEVICE_AUTH_FAILURES:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed device authentications. Blocked for 60 seconds.",
            headers={"Retry-After": "60"},
        )

    expected_key = fleet_settings.DEVICE_KEY
    if not expected_key:
        return  # Auth disabled if empty

    is_valid = False
    if x_device_key is not None:
        # Compare encoded bytes using hmac.compare_digest
        is_valid = hmac.compare_digest(x_device_key.encode("utf-8"), expected_key.encode("utf-8"))

    if not is_valid:
        failures.append(now)
        _device_auth_failures[client_ip] = failures
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: Missing or invalid X-Device-Key",
        )


def check_sync_rate_limit(client_ip: str, basket_id: str) -> None:
    """Rate limits /sync requests per IP and per basket_id."""
    max_reqs = fleet_settings.RATE_LIMIT_SYNC
    now = time.time()

    # 1. Check IP rate limit
    ip_reqs = [t for t in _sync_attempts_ip.get(client_ip, []) if now - t < SYNC_WINDOW_SECONDS]
    if len(ip_reqs) >= max_reqs:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded for IP {client_ip}. Max {max_reqs} req/min.",
            headers={"Retry-After": "60"},
        )
    ip_reqs.append(now)
    _sync_attempts_ip[client_ip] = ip_reqs

    # 2. Check Basket ID rate limit
    b_reqs = [t for t in _sync_attempts_basket.get(basket_id, []) if now - t < SYNC_WINDOW_SECONDS]
    if len(b_reqs) >= max_reqs:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded for basket {basket_id}. Max {max_reqs} req/min.",
            headers={"Retry-After": "60"},
        )
    b_reqs.append(now)
    _sync_attempts_basket[basket_id] = b_reqs


def reset_rate_limiters() -> None:
    """Helper to reset all rate limiters for testing."""
    _login_attempts.clear()
    _sync_attempts_ip.clear()
    _sync_attempts_basket.clear()
    _device_auth_failures.clear()


def _generate_session_token() -> str:
    """Generates an HMAC-signed timestamp token."""
    ts = str(int(time.time()))
    sig = hmac.new(
        fleet_settings.SECRET_KEY.encode(),
        ts.encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"{ts}.{sig}"


def _verify_session_token(token: str | None) -> bool:
    """Verifies session token authenticity and freshness (7 days validity)."""
    if not token or "." not in token:
        return False
    try:
        ts_str, sig = token.split(".", 1)
        ts = int(ts_str)
        if time.time() - ts > 7 * 86400:
            return False
        expected_sig = hmac.new(
            fleet_settings.SECRET_KEY.encode(),
            ts_str.encode(),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(sig.encode("utf-8"), expected_sig.encode("utf-8"))
    except Exception:
        return False


def verify_dashboard_auth(
    request: Request,
    smartcart_fleet_session: str | None = Cookie(None, alias="smartcart_fleet_session"),
) -> None:
    """Checks whether the dashboard session is authenticated if DASH_PASSWORD is set."""
    if not fleet_settings.DASH_PASSWORD:
        return

    if not _verify_session_token(smartcart_fleet_session):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required for dashboard access",
        )


def check_rate_limit(client_ip: str) -> None:
    """Checks login rate limiting."""
    now = time.time()
    attempts = _login_attempts.get(client_ip, [])
    attempts = [t for t in attempts if now - t < LOGIN_WINDOW_SECONDS]
    if len(attempts) >= MAX_LOGIN_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait 1 minute.",
            headers={"Retry-After": "60"},
        )
    _login_attempts[client_ip] = attempts


def record_failed_login(client_ip: str) -> None:
    now = time.time()
    attempts = _login_attempts.get(client_ip, [])
    attempts.append(now)
    _login_attempts[client_ip] = attempts


def clear_failed_logins(client_ip: str) -> None:
    _login_attempts.pop(client_ip, None)


def set_session_cookie(response: Response) -> None:
    token = _generate_session_token()
    response.set_cookie(
        key=fleet_settings.SESSION_COOKIE_NAME,
        value=token,
        max_age=7 * 86400,
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=fleet_settings.SESSION_COOKIE_NAME,
        httponly=True,
        samesite="lax",
    )
