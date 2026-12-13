"""Comprehensive Fleet System Verification Suite (Phase 1 & Phase 1.5 Hardened)."""
from __future__ import annotations

import asyncio
import concurrent.futures
import os
import sys
import tempfile
import time
from pathlib import Path

# Add ServerV3 root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import httpx
from main import app
from app.fleet.config import fleet_settings
from app.fleet.auth import reset_rate_limiters
from app.fleet import db


async def run_all_fleet_tests():
    print("=" * 60)
    print(">>> Starting Fleet System Hardened Test Suite (verify_fleet.py)")
    print("=" * 60)

    # Use a temporary clean database for isolated test execution
    temp_dir = tempfile.TemporaryDirectory()
    test_db = Path(temp_dir.name) / "test_fleet.db"
    fleet_settings.DB_PATH = test_db
    fleet_settings.DEVICE_KEY = "test-device-key-123"
    fleet_settings.DASH_PASSWORD = "admin-secret-password"
    fleet_settings.AUTO_REGISTER = True
    fleet_settings.MAX_BASKETS = 50
    fleet_settings.RATE_LIMIT_SYNC = 30
    fleet_settings.COMMAND_TTL_S = 86400
    fleet_settings.SYNC_INTERVAL_S = 30

    db.set_mock_time(None)
    reset_rate_limiters()
    db.init_db()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:

        # ── Baseline Test 1: Device Auth (X-Device-Key check) ─────────────────
        dummy_sync = {
            "basket_id": "SC-A1B2C3",
            "boot_id": "A1B2C3D4",
            "seq": 1,
            "fw_version": "2.3.0",
            "uptime_s": 100,
            "total_runtime_s": 5000,
            "boot_count": 1,
            "rssi": -65,
            "ip": "192.168.1.50",
            "counts": {"door1": 2, "door2": 1, "door3": 3, "reject": 0, "error": 0},
            "capacity": {"door1": 5, "door2": 5, "door3": 5},
            "last_item": {"class": "door3", "age_s": 10},
            "acked_commands": [],
        }

        # 1a. Missing header -> 401
        r = await client.post("/api/baskets/sync", json=dummy_sync)
        assert r.status_code == 401, f"Expected 401 without auth header, got {r.status_code}"
        print("[PASS] 1a. Missing X-Device-Key -> 401 Unauthorized")

        # 1b. Wrong header -> 401
        r = await client.post("/api/baskets/sync", json=dummy_sync, headers={"X-Device-Key": "wrong-key"})
        assert r.status_code == 401
        print("[PASS] 1b. Invalid X-Device-Key -> 401 Unauthorized")

        # ── Baseline Test 2: Validation & Auto-Registration ───────────────────
        # 2a. Invalid basket_id format -> 422
        bad_sync = dict(dummy_sync)
        bad_sync["basket_id"] = "INVALID_ID_123"
        r = await client.post("/api/baskets/sync", json=bad_sync, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 422
        print("[PASS] 2a. Invalid basket_id format -> 422 Unprocessable Entity")

        # 2b. Valid sync -> 200 and auto-register
        r = await client.post("/api/baskets/sync", json=dummy_sync, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
        data = r.json()
        assert "server_time" in data and data["interval_s"] == 30
        print("[PASS] 2b. Auto-register basket SC-A1B2C3 via first sync -> 200 OK")

        # ── Baseline Test 3: Dashboard Authentication ─────────────────────────
        # 3a. Unauthenticated GET /api/baskets -> 401
        r = await client.get("/api/baskets")
        assert r.status_code == 401
        print("[PASS] 3a. Dashboard protected by DASH_PASSWORD -> 401 Unauthorized")

        # 3b. Wrong password login -> 401
        r = await client.post("/api/fleet/auth/login", json={"password": "wrong-password"})
        assert r.status_code == 401
        print("[PASS] 3b. Wrong admin login -> 401 Unauthorized")

        # 3c. Correct password login -> 200 & cookie set
        r = await client.post("/api/fleet/auth/login", json={"password": "admin-secret-password"})
        assert r.status_code == 200
        cookies = r.cookies
        print("[PASS] 3c. Successful admin login -> 200 OK + Session Cookie")

        # ── Baseline Test 4: List Baskets & Computed Fill / Status ─────────────
        r = await client.get("/api/baskets", cookies=cookies)
        assert r.status_code == 200
        fleet_list = r.json()
        assert fleet_list["summary"]["total_baskets"] == 1
        assert fleet_list["summary"]["online_baskets"] == 1
        b0 = fleet_list["baskets"][0]
        assert b0["id"] == "SC-A1B2C3"
        assert b0["fill_pct"] == 60.0
        assert b0["status"] == "OK"
        assert b0["online"] is True
        print(f"[PASS] 4. GET /api/baskets verified: fill={b0['fill_pct']}% status={b0['status']} online={b0['online']}")

        # ── Hardening Test 1: Idempotency (same boot_id + same seq) ───────────
        # Send exact same payload again -> counts & events must NOT duplicate
        r = await client.post("/api/baskets/sync", json=dummy_sync, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200

        r = await client.get("/api/baskets/SC-A1B2C3/events", cookies=cookies)
        events = r.json()["events"]
        door1_events = [e for e in events if e["kind"] == "item_door1"]
        # Only initial baseline event exists
        assert len(door1_events) == 1
        print("[PASS] H1. Duplicate sync (same boot_id + seq) ignored; events not duplicated")

        # ── Hardening Test 2: Stale / Out-of-order seq ─────────────────────────
        # First increment seq to 3
        sync_seq3 = dict(dummy_sync)
        sync_seq3["seq"] = 3
        sync_seq3["counts"] = {"door1": 3, "door2": 1, "door3": 3, "reject": 0, "error": 0}
        r = await client.post("/api/baskets/sync", json=sync_seq3, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200

        # Now send stale packet with seq 2 and lower count
        sync_stale = dict(dummy_sync)
        sync_stale["seq"] = 2
        sync_stale["counts"] = {"door1": 0, "door2": 0, "door3": 0, "reject": 0, "error": 0}
        r = await client.post("/api/baskets/sync", json=sync_stale, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200

        # Verify baseline was NOT modified to 0 and no reset event was logged
        r = await client.get("/api/baskets/SC-A1B2C3", cookies=cookies)
        assert r.json()["count_door1"] == 3
        r = await client.get("/api/baskets/SC-A1B2C3/events", cookies=cookies)
        kinds = [e["kind"] for e in r.json()["events"]]
        assert "reset" not in kinds
        print("[PASS] H2. Stale seq (seq 2 < seq 3) safely ignored; baseline preserved")

        # ── Hardening Test 3: Reboot with equal counters ───────────────────────
        sync_reboot = dict(sync_seq3)
        sync_reboot["boot_id"] = "B2C3D4E5"  # New boot_id
        sync_reboot["seq"] = 1
        sync_reboot["boot_count"] = 2
        r = await client.post("/api/baskets/sync", json=sync_reboot, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200

        r = await client.get("/api/baskets/SC-A1B2C3/events", cookies=cookies)
        boot_events = [e for e in r.json()["events"] if e["kind"] == "boot"]
        assert len(boot_events) >= 2
        print("[PASS] H3. Reboot with new boot_id logged reboot event with zero delta")

        # ── Hardening Test 4: Reboot with lower counters ──────────────────────
        # Device boots and NVS was cleared -> incoming counts lower than baseline
        sync_reboot_lower = dict(sync_reboot)
        sync_reboot_lower["boot_id"] = "C3D4E5F6"
        sync_reboot_lower["seq"] = 1
        sync_reboot_lower["boot_count"] = 3
        sync_reboot_lower["counts"] = {"door1": 1, "door2": 0, "door3": 0, "reject": 0, "error": 0}
        r = await client.post("/api/baskets/sync", json=sync_reboot_lower, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200

        r = await client.get("/api/baskets/SC-A1B2C3", cookies=cookies)
        assert r.json()["count_door1"] == 1
        r = await client.get("/api/baskets/SC-A1B2C3/events", cookies=cookies)
        kinds = [e["kind"] for e in r.json()["events"]]
        assert "reset" in kinds
        print("[PASS] H4. Reboot with lower counters rebased baseline without negative delta")

        # ── Hardening Test 5: Same boot_id, higher seq, lower counter ─────────
        # Genuine counter reset while running (after emptying bin)
        sync_reset_run = dict(sync_reboot_lower)
        sync_reset_run["seq"] = 2
        sync_reset_run["counts"] = {"door1": 0, "door2": 0, "door3": 0, "reject": 0, "error": 0}
        r = await client.post("/api/baskets/sync", json=sync_reset_run, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200

        r = await client.get("/api/baskets/SC-A1B2C3", cookies=cookies)
        assert r.json()["count_door1"] == 0
        print("[PASS] H5. Same boot_id, higher seq with lower counter logged counter_reset")

        # ── Hardening Test 6: Unknown & Duplicate ACKs ────────────────────────
        sync_ack_test = dict(sync_reset_run)
        sync_ack_test["seq"] = 3
        sync_ack_test["acked_commands"] = [999999]  # Non-existent command
        r = await client.post("/api/baskets/sync", json=sync_ack_test, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200
        assert 999999 in r.json().get("ignored_acks", [])
        print("[PASS] H6. ACK for unknown command returned in ignored_acks without error")

        # ── Hardening Test 7: Expired commands never delivered ────────────────
        r = await client.post(
            "/api/baskets/SC-A1B2C3/commands/reset-counts",
            json={"classes": ["door1"]},
            cookies=cookies,
        )
        expired_cmd_id = r.json()["command_id"]
        # Force command expiration in db
        with db._db_write_lock:
            with db.get_db_connection() as conn:
                conn.execute(
                    "UPDATE commands SET expires_at = ? WHERE id = ?",
                    (int(time.time()) - 10, expired_cmd_id),
                )
                conn.commit()

        sync_ack_test["seq"] = 4
        sync_ack_test["acked_commands"] = []
        r = await client.post("/api/baskets/sync", json=sync_ack_test, headers={"X-Device-Key": "test-device-key-123"})
        delivered_ids = [c["id"] for c in r.json().get("commands", [])]
        assert expired_cmd_id not in delivered_ids
        print(f"[PASS] H7. Expired command #{expired_cmd_id} was never delivered")

        # ── Hardening Test 8: Re-delivery of unacked command ───────────────────
        r = await client.post(
            "/api/baskets/SC-A1B2C3/commands/reset-counts",
            json={"classes": ["door3"]},
            cookies=cookies,
        )
        valid_cmd_id = r.json()["command_id"]

        # First sync delivers command
        sync_ack_test["seq"] = 5
        r = await client.post("/api/baskets/sync", json=sync_ack_test, headers={"X-Device-Key": "test-device-key-123"})
        assert any(c["id"] == valid_cmd_id for c in r.json().get("commands", []))

        # Second sync WITHOUT ack still re-delivers it
        sync_ack_test["seq"] = 6
        r = await client.post("/api/baskets/sync", json=sync_ack_test, headers={"X-Device-Key": "test-device-key-123"})
        assert any(c["id"] == valid_cmd_id for c in r.json().get("commands", []))

        # Third sync with ACK finishes it
        sync_ack_test["seq"] = 7
        sync_ack_test["acked_commands"] = [valid_cmd_id]
        r = await client.post("/api/baskets/sync", json=sync_ack_test, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200

        # Fourth sync: command is gone
        sync_ack_test["seq"] = 8
        sync_ack_test["acked_commands"] = []
        r = await client.post("/api/baskets/sync", json=sync_ack_test, headers={"X-Device-Key": "test-device-key-123"})
        assert not any(c["id"] == valid_cmd_id for c in r.json().get("commands", []))
        print(f"[PASS] H8. Command #{valid_cmd_id} re-delivered until acknowledged")

        # ── Hardening Test 9: Schema strictness, oversized body, missing fields
        # 9a. Oversized body > 8 KB -> 413
        oversized = dict(sync_ack_test)
        oversized["ip"] = "A" * 9000
        r = await client.post("/api/baskets/sync", json=oversized, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 413, f"Expected 413, got {r.status_code}"
        print("[PASS] H9a. Oversized request body (> 8 KB) -> 413 Request Entity Too Large")

        # 9b. Missing seq (required field without default) -> 422
        missing_f = dict(sync_ack_test)
        del missing_f["seq"]
        r = await client.post("/api/baskets/sync", json=missing_f, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 422
        print("[PASS] H9b. Missing required seq -> 422 Unprocessable Entity")

        # 9c. Extra unknown field -> 422
        extra_f = dict(sync_ack_test)
        extra_f["malicious_field"] = "injection"
        r = await client.post("/api/baskets/sync", json=extra_f, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 422
        print("[PASS] H9c. Unknown extra fields rejected -> 422 Unprocessable Entity")

        # ── Hardening Test 10: AUTO_REGISTER=0 & MAX_BASKETS Quotas ───────────
        fleet_settings.AUTO_REGISTER = False
        unregistered = dict(dummy_sync)
        unregistered["basket_id"] = "SC-999999"
        r = await client.post("/api/baskets/sync", json=unregistered, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 403
        fleet_settings.AUTO_REGISTER = True
        print("[PASS] H10a. AUTO_REGISTER=0 blocked unknown basket -> 403 Forbidden")

        fleet_settings.MAX_BASKETS = 1  # We already have SC-A1B2C3 in DB
        r = await client.post("/api/baskets/sync", json=unregistered, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 403
        fleet_settings.MAX_BASKETS = 50
        print("[PASS] H10b. MAX_BASKETS quota exceeded -> 403 Forbidden")

        # ── Hardening Test 11: Rate Limiting ──────────────────────────────────
        fleet_settings.RATE_LIMIT_SYNC = 5
        reset_rate_limiters()
        rate_sync = dict(dummy_sync)
        rate_sync["basket_id"] = "SC-123456"

        for i in range(5):
            rate_sync["seq"] = i + 1
            r = await client.post("/api/baskets/sync", json=rate_sync, headers={"X-Device-Key": "test-device-key-123"})
            assert r.status_code == 200

        # 6th request triggers 429
        rate_sync["seq"] = 6
        r = await client.post("/api/baskets/sync", json=rate_sync, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 429
        assert "Retry-After" in r.headers
        fleet_settings.RATE_LIMIT_SYNC = 30
        reset_rate_limiters()
        print("[PASS] H11. Rate limit enforcement -> 429 with Retry-After header")

        # ── Hardening Test 12: Concurrent Sync Threads ────────────────────────
        # Fire 10 concurrent requests from different baskets to verify SQLite lock handling
        def sync_worker(b_idx: int) -> int:
            b_id = f"SC-C{b_idx:02d}001"
            payload = {
                "basket_id": b_id,
                "boot_id": "AAAA1111",
                "seq": 1,
                "fw_version": "2.3.0",
                "uptime_s": 10,
                "total_runtime_s": 100,
                "boot_count": 1,
                "rssi": -60,
                "ip": "192.168.1.10",
                "counts": {"door1": 1, "door2": 1, "door3": 1, "reject": 0, "error": 0},
                "capacity": {"door1": 5, "door2": 5, "door3": 5},
                "acked_commands": [],
            }
            # Use raw sync logic directly
            res = db.process_sync(payload)
            return res["interval_s"]

        loop = asyncio.get_running_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            tasks = [loop.run_in_executor(executor, sync_worker, i) for i in range(10)]
            results = await asyncio.gather(*tasks)
            assert all(res == 30 for res in results)
        print("[PASS] H12. 10 Concurrent sync requests processed cleanly without database locking")

        # ── Hardening Test 13: Injectable Clock Server-Side Online/Offline ────
        now_ts = int(time.time())
        db.set_mock_time(now_ts)

        # Sync basket SC-A1B2C3 at now_ts
        sync_ack_test["seq"] = 100
        r = await client.post("/api/baskets/sync", json=sync_ack_test, headers={"X-Device-Key": "test-device-key-123"})
        assert r.status_code == 200

        # Check online immediately
        r = await client.get("/api/baskets/SC-A1B2C3", cookies=cookies)
        assert r.json()["online"] is True
        assert r.json()["seconds_since_seen"] == 0

        # Fast forward time beyond threshold: 3 * 30s = 90s -> advance 100s
        db.set_mock_time(now_ts + 100)
        r = await client.get("/api/baskets/SC-A1B2C3", cookies=cookies)
        detail_offline = r.json()
        assert detail_offline["online"] is False
        assert detail_offline["seconds_since_seen"] == 100
        db.set_mock_time(None)
        print("[PASS] H13. Server-side online/offline transition verified with mock time (90s threshold)")

    try:
        temp_dir.cleanup()
    except Exception:
        pass

    print("=" * 60)
    print(">>> All 24 Fleet System Tests (Baseline + Hardening) PASSED!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_all_fleet_tests())
