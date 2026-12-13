"""SQLite Database Manager for Fleet Management (Hardened)."""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from app.fleet.config import fleet_settings

logger = logging.getLogger("FLEET_DB")

# Mutex write lock around all mutating operations across threads
_db_write_lock = threading.Lock()

# Injectable clock for unit tests
_mock_time: float | None = None


def get_current_time() -> int:
    global _mock_time
    if _mock_time is not None:
        return int(_mock_time)
    return int(time.time())


def set_mock_time(ts: float | None) -> None:
    global _mock_time
    _mock_time = ts


def get_db_connection() -> sqlite3.Connection:
    """Creates an isolated connection with WAL mode, busy_timeout=5000, and foreign keys."""
    db_path = fleet_settings.DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path), timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> None:
    """Initializes tables, schema migrations, indexes, and prunes stale events."""
    with _db_write_lock:
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # 1. Baskets Table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS baskets (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    location TEXT NOT NULL DEFAULT '',
                    created_at INTEGER NOT NULL,
                    last_seen INTEGER NOT NULL,
                    fw_version TEXT NOT NULL,
                    ip TEXT NOT NULL,
                    rssi INTEGER NOT NULL,
                    boot_count INTEGER NOT NULL DEFAULT 1,
                    last_boot_id TEXT DEFAULT NULL,
                    last_seq INTEGER NOT NULL DEFAULT 0,
                    total_runtime_s INTEGER NOT NULL DEFAULT 0,
                    uptime_s INTEGER NOT NULL DEFAULT 0,
                    capacity_door1 INTEGER NOT NULL DEFAULT 5,
                    capacity_door2 INTEGER NOT NULL DEFAULT 5,
                    capacity_door3 INTEGER NOT NULL DEFAULT 5,
                    count_door1 INTEGER NOT NULL DEFAULT 0,
                    count_door2 INTEGER NOT NULL DEFAULT 0,
                    count_door3 INTEGER NOT NULL DEFAULT 0,
                    count_reject INTEGER NOT NULL DEFAULT 0,
                    count_error INTEGER NOT NULL DEFAULT 0,
                    last_item_class TEXT DEFAULT NULL,
                    last_item_at INTEGER DEFAULT NULL
                );
                """
            )

            # Migration check for existing databases
            cursor.execute("PRAGMA table_info(baskets);")
            columns = [row["name"] for row in cursor.fetchall()]
            if "last_boot_id" not in columns:
                cursor.execute("ALTER TABLE baskets ADD COLUMN last_boot_id TEXT DEFAULT NULL;")
            if "last_seq" not in columns:
                cursor.execute("ALTER TABLE baskets ADD COLUMN last_seq INTEGER NOT NULL DEFAULT 0;")
            for col in ("count_door1", "count_door2", "count_door3"):
                if col not in columns:
                    cursor.execute(f"ALTER TABLE baskets ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0;")
            for col in ("capacity_door1", "capacity_door2", "capacity_door3"):
                if col not in columns:
                    cursor.execute(f"ALTER TABLE baskets ADD COLUMN {col} INTEGER NOT NULL DEFAULT 5;")

            # 2. Basket Events Table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS basket_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    basket_id TEXT NOT NULL,
                    ts INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    value INTEGER DEFAULT 1,
                    FOREIGN KEY(basket_id) REFERENCES baskets(id) ON DELETE CASCADE
                );
                """
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_basket_ts ON basket_events(basket_id, ts);"
            )

            # 3. Commands Queue Table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS commands (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    basket_id TEXT NOT NULL,
                    type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at INTEGER NOT NULL,
                    delivered_at INTEGER DEFAULT NULL,
                    acked_at INTEGER DEFAULT NULL,
                    expires_at INTEGER NOT NULL,
                    FOREIGN KEY(basket_id) REFERENCES baskets(id) ON DELETE CASCADE
                );
                """
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_commands_status ON commands(basket_id, status);"
            )

            # Migration for commands table
            cursor.execute("PRAGMA table_info(commands);")
            cmd_cols = [row["name"] for row in cursor.fetchall()]
            if "status" not in cmd_cols:
                cursor.execute("ALTER TABLE commands ADD COLUMN status TEXT NOT NULL DEFAULT 'pending';")
            if "expires_at" not in cmd_cols:
                cursor.execute("ALTER TABLE commands ADD COLUMN expires_at INTEGER NOT NULL DEFAULT 0;")
            if "delivered_at" not in cmd_cols:
                cursor.execute("ALTER TABLE commands ADD COLUMN delivered_at INTEGER DEFAULT NULL;")

            # 4. Sync Log Table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS sync_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    basket_id TEXT NOT NULL,
                    boot_id TEXT NOT NULL DEFAULT '',
                    seq INTEGER NOT NULL DEFAULT 0,
                    ts INTEGER NOT NULL,
                    rssi INTEGER NOT NULL,
                    uptime_s INTEGER NOT NULL,
                    outcome TEXT NOT NULL
                );
                """
            )
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_sync_log_ts ON sync_log(ts);")

            # Migration for sync_log
            cursor.execute("PRAGMA table_info(sync_log);")
            log_cols = [row["name"] for row in cursor.fetchall()]
            if "boot_id" not in log_cols:
                cursor.execute("ALTER TABLE sync_log ADD COLUMN boot_id TEXT NOT NULL DEFAULT '';")
            if "seq" not in log_cols:
                cursor.execute("ALTER TABLE sync_log ADD COLUMN seq INTEGER NOT NULL DEFAULT 0;")
            if "outcome" not in log_cols:
                cursor.execute("ALTER TABLE sync_log ADD COLUMN outcome TEXT NOT NULL DEFAULT 'applied';")

            # 5. Bin Configurations Table (Dynamic Server-Side Rules)
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS bin_configs (
                    basket_id TEXT PRIMARY KEY,
                    allowed_classes TEXT NOT NULL,
                    door_mapping TEXT NOT NULL,
                    confidence_thresholds TEXT NOT NULL,
                    default_threshold REAL NOT NULL DEFAULT 0.75,
                    updated_at INTEGER NOT NULL,
                    model_name TEXT NOT NULL DEFAULT 'best.pt'
                );
                """
            )

            # Migration for bin_configs
            cursor.execute("PRAGMA table_info(bin_configs);")
            cfg_cols = [row["name"] for row in cursor.fetchall()]
            if "model_name" not in cfg_cols:
                cursor.execute("ALTER TABLE bin_configs ADD COLUMN model_name TEXT NOT NULL DEFAULT 'best.pt';")

            conn.commit()

    prune_old_events()
    logger.info(f"[DB] Initialized Fleet database at {fleet_settings.DB_PATH}")


def prune_old_events() -> int:
    """Removes events older than EVENTS_RETENTION_DAYS in batches of 1000."""
    now = get_current_time()
    cutoff = now - (fleet_settings.EVENTS_RETENTION_DAYS * 86400)
    total_pruned = 0

    with _db_write_lock:
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # Mark expired commands
            cursor.execute(
                "UPDATE commands SET status = 'expired' WHERE status IN ('pending', 'delivered') AND expires_at < ?",
                (now,),
            )

            # Delete old events in batches
            while True:
                cursor.execute(
                    "DELETE FROM basket_events WHERE id IN (SELECT id FROM basket_events WHERE ts < ? LIMIT 1000)",
                    (cutoff,),
                )
                count = cursor.rowcount
                total_pruned += count
                conn.commit()
                if count < 1000:
                    break
                time.sleep(0.02)  # Short pause between batches

            # Cap sync_log to 10,000 entries
            cursor.execute(
                "DELETE FROM sync_log WHERE id NOT IN (SELECT id FROM sync_log ORDER BY id DESC LIMIT 10000)"
            )
            conn.commit()

    if total_pruned > 0:
        logger.info(f"[DB] Pruned {total_pruned} stale events older than {fleet_settings.EVENTS_RETENTION_DAYS} days.")
    return total_pruned


def process_sync(sync_data: dict[str, Any]) -> dict[str, Any]:
    """Processes an incoming basket sync payload atomically under a write lock:
    - Enforces AUTO_REGISTER and MAX_BASKETS
    - Evaluates boot_id and seq decision table (duplicate, stale, applied, counter_reset, reboot)
    - Delivers commands (at-least-once) and processes ACKs idempotently
    """
    now = get_current_time()
    basket_id = sync_data["basket_id"]
    boot_id = sync_data["boot_id"]
    seq = sync_data["seq"]
    fw_version = sync_data["fw_version"]
    uptime_s = sync_data["uptime_s"]
    total_runtime_s = sync_data.get("total_runtime_s", 0)
    boot_count = sync_data.get("boot_count", 1)
    rssi = sync_data.get("rssi", 0)
    ip = sync_data.get("ip", "0.0.0.0")

    counts = sync_data.get("counts")
    capacity = sync_data.get("capacity")
    last_item = sync_data.get("last_item")
    acked_commands = sync_data.get("acked_commands", [])

    last_item_class = last_item.get("class") if last_item else None
    last_item_at = None
    if last_item and last_item.get("age_s") is not None:
        last_item_at = max(0, now - int(last_item["age_s"]))

    with _db_write_lock:
        with get_db_connection() as conn:
            cursor = conn.cursor()

            # 1. Fetch existing basket
            cursor.execute("SELECT * FROM baskets WHERE id = ?", (basket_id,))
            existing = cursor.fetchone()

            # 2. Check registration rules & quotas
            if existing is None:
                if not fleet_settings.AUTO_REGISTER:
                    cursor.execute(
                        "INSERT INTO sync_log (basket_id, boot_id, seq, ts, rssi, uptime_s, outcome) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (basket_id, boot_id, seq, now, rssi, uptime_s, "rejected"),
                    )
                    conn.commit()
                    from fastapi import HTTPException
                    raise HTTPException(status_code=403, detail=f"Basket '{basket_id}' auto-registration is disabled.")

                cursor.execute("SELECT COUNT(*) as total FROM baskets")
                total_baskets = cursor.fetchone()["total"]
                if total_baskets >= fleet_settings.MAX_BASKETS:
                    cursor.execute(
                        "INSERT INTO sync_log (basket_id, boot_id, seq, ts, rssi, uptime_s, outcome) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (basket_id, boot_id, seq, now, rssi, uptime_s, "rejected"),
                    )
                    conn.commit()
                    from fastapi import HTTPException
                    raise HTTPException(
                        status_code=403,
                        detail=f"Quota exceeded: Maximum allowed baskets ({fleet_settings.MAX_BASKETS}) reached.",
                    )

            # 3. Handle ACKs idempotently
            ignored_acks: list[int] = []
            for cmd_id in acked_commands:
                cursor.execute(
                    "SELECT id, status, expires_at FROM commands WHERE id = ? AND basket_id = ?",
                    (cmd_id, basket_id),
                )
                cmd_row = cursor.fetchone()
                if cmd_row is None or cmd_row["status"] == "acked" or cmd_row["status"] == "expired":
                    ignored_acks.append(cmd_id)
                else:
                    cursor.execute(
                        "UPDATE commands SET status = 'acked', acked_at = ? WHERE id = ?",
                        (now, cmd_id),
                    )

            # 4. Expire stale pending/delivered commands
            cursor.execute(
                "UPDATE commands SET status = 'expired' WHERE basket_id = ? AND status IN ('pending', 'delivered') AND expires_at < ?",
                (basket_id, now),
            )

            # 5. Synchronization Decision Table
            outcome = "applied"
            events_to_insert: list[tuple[str, int, str, int]] = []

            counter_keys = [
                ("door1", "item_door1"),
                ("door2", "item_door2"),
                ("door3", "item_door3"),
                ("reject", "reject"),
                ("error", "error"),
            ]

            def _cnt(d: dict | None, key: str, default: int = 0) -> int:
                if not d:
                    return default
                return d.get(key, default)

            if existing is None:
                # First time registration
                counts_init = counts or {}
                capacity_init = capacity or {}
                outcome = "applied"
                c_d1 = _cnt(counts_init, "door1", 0)
                c_d2 = _cnt(counts_init, "door2", 0)
                c_d3 = _cnt(counts_init, "door3", 0)
                cap_d1 = _cnt(capacity_init, "door1", 5)
                cap_d2 = _cnt(capacity_init, "door2", 5)
                cap_d3 = _cnt(capacity_init, "door3", 5)

                cursor.execute(
                    """
                    INSERT INTO baskets (
                        id, name, location, created_at, last_seen, fw_version, ip, rssi,
                        boot_count, last_boot_id, last_seq, total_runtime_s, uptime_s,
                        capacity_door1, capacity_door2, capacity_door3,
                        count_door1, count_door2, count_door3,
                        count_reject, count_error,
                        last_item_class, last_item_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        basket_id,
                        basket_id,
                        "",
                        now,
                        now,
                        fw_version,
                        ip,
                        rssi,
                        boot_count,
                        boot_id,
                        seq,
                        total_runtime_s,
                        uptime_s,
                        cap_d1,
                        cap_d2,
                        cap_d3,
                        c_d1,
                        c_d2,
                        c_d3,
                        counts_init.get("reject", 0),
                        counts_init.get("error", 0),
                        last_item_class,
                        last_item_at,
                    ),
                )
                events_to_insert.append((basket_id, now, "boot", boot_count))
                if counts:
                    for k, evt_kind in counter_keys:
                        c = counts.get(k, 0)
                        if c > 0:
                            events_to_insert.append((basket_id, now, evt_kind, c))
            else:
                exist_dict = dict(existing)
                last_boot_id = exist_dict["last_boot_id"]
                last_seq = exist_dict["last_seq"]

                if boot_id == last_boot_id:
                    if seq == last_seq:
                        # DUPLICATE packet: do NOT apply deltas or events
                        outcome = "duplicate"
                        # Only refresh heartbeat and network metrics
                        cursor.execute(
                            "UPDATE baskets SET last_seen = ?, ip = ?, rssi = ? WHERE id = ?",
                            (now, ip, rssi, basket_id),
                        )
                    elif seq < last_seq:
                        # STALE / OUT-OF-ORDER packet: ignore data completely
                        outcome = "stale"
                        cursor.execute(
                            "UPDATE baskets SET last_seen = ?, ip = ?, rssi = ? WHERE id = ?",
                            (now, ip, rssi, basket_id),
                        )
                    else:
                        # NEW SNAPSHOT (seq > last_seq): compute deltas only if counts explicitly provided
                        has_reset = False
                        if counts is not None:
                            for k, evt_kind in counter_keys:
                                old_val = exist_dict.get(f"count_{k}", 0) or 0
                                new_val = counts.get(k, 0)
                                if new_val < old_val:
                                    has_reset = True
                                elif new_val > old_val:
                                    delta = new_val - old_val
                                    events_to_insert.append((basket_id, now, evt_kind, delta))

                            if has_reset:
                                outcome = "counter_reset"
                                events_to_insert.append((basket_id, now, "reset", 1))
                            else:
                                outcome = "applied"
                        else:
                            outcome = "applied"

                        # Resolve capacities and counts: keep existing when not provided
                        c_d1 = _cnt(counts, "door1", exist_dict.get("count_door1") or 0)
                        c_d2 = _cnt(counts, "door2", exist_dict.get("count_door2") or 0)
                        c_d3 = _cnt(counts, "door3", exist_dict.get("count_door3") or 0)
                        c_reject = counts.get("reject", exist_dict["count_reject"]) if counts else exist_dict["count_reject"]
                        c_error = counts.get("error", exist_dict["count_error"]) if counts else exist_dict["count_error"]

                        cap_d1 = _cnt(capacity, "door1", exist_dict.get("capacity_door1") or 5)
                        cap_d2 = _cnt(capacity, "door2", exist_dict.get("capacity_door2") or 5)
                        cap_d3 = _cnt(capacity, "door3", exist_dict.get("capacity_door3") or 5)

                        cursor.execute(
                            """
                            UPDATE baskets SET
                                last_seen = ?,
                                fw_version = ?,
                                ip = ?,
                                rssi = ?,
                                boot_count = ?,
                                last_seq = ?,
                                total_runtime_s = ?,
                                uptime_s = ?,
                                capacity_door1 = ?,
                                capacity_door2 = ?,
                                capacity_door3 = ?,
                                count_door1 = ?,
                                count_door2 = ?,
                                count_door3 = ?,
                                count_reject = ?,
                                count_error = ?,
                                last_item_class = coalesce(?, last_item_class),
                                last_item_at = coalesce(?, last_item_at)
                            WHERE id = ?
                            """,
                            (
                                now,
                                fw_version,
                                ip,
                                rssi,
                                boot_count,
                                seq,
                                total_runtime_s,
                                uptime_s,
                                cap_d1,
                                cap_d2,
                                cap_d3,
                                c_d1,
                                c_d2,
                                c_d3,
                                c_reject,
                                c_error,
                                last_item_class,
                                last_item_at,
                                basket_id,
                            ),
                        )
                else:
                    # REBOOT: Different boot_id detected!
                    outcome = "reboot"
                    events_to_insert.append((basket_id, now, "boot", boot_count))

                    has_reset = False
                    if counts is not None:
                        for k, evt_kind in counter_keys:
                            old_val = exist_dict.get(f"count_{k}", 0) or 0
                            new_val = counts.get(k, 0)
                            if new_val < old_val:
                                has_reset = True
                            elif new_val > old_val:
                                delta = new_val - old_val
                                events_to_insert.append((basket_id, now, evt_kind, delta))

                        if has_reset:
                            events_to_insert.append((basket_id, now, "reset", 1))

                    c_d1 = _cnt(counts, "door1", exist_dict.get("count_door1") or 0)
                    c_d2 = _cnt(counts, "door2", exist_dict.get("count_door2") or 0)
                    c_d3 = _cnt(counts, "door3", exist_dict.get("count_door3") or 0)
                    c_reject = counts.get("reject", exist_dict["count_reject"]) if counts else exist_dict["count_reject"]
                    c_error = counts.get("error", exist_dict["count_error"]) if counts else exist_dict["count_error"]

                    cap_d1 = _cnt(capacity, "door1", exist_dict.get("capacity_door1") or 5)
                    cap_d2 = _cnt(capacity, "door2", exist_dict.get("capacity_door2") or 5)
                    cap_d3 = _cnt(capacity, "door3", exist_dict.get("capacity_door3") or 5)

                    cursor.execute(
                        """
                        UPDATE baskets SET
                            last_seen = ?,
                            fw_version = ?,
                            ip = ?,
                            rssi = ?,
                            boot_count = ?,
                            last_boot_id = ?,
                            last_seq = ?,
                            total_runtime_s = ?,
                            uptime_s = ?,
                            capacity_door1 = ?,
                            capacity_door2 = ?,
                            capacity_door3 = ?,
                            count_door1 = ?,
                            count_door2 = ?,
                            count_door3 = ?,
                            count_reject = ?,
                            count_error = ?,
                            last_item_class = coalesce(?, last_item_class),
                            last_item_at = coalesce(?, last_item_at)
                        WHERE id = ?
                        """,
                        (
                            now,
                            fw_version,
                            ip,
                            rssi,
                            boot_count,
                            boot_id,
                            seq,
                            total_runtime_s,
                            uptime_s,
                            cap_d1,
                            cap_d2,
                            cap_d3,
                            c_d1,
                            c_d2,
                            c_d3,
                            c_reject,
                            c_error,
                            last_item_class,
                            last_item_at,
                            basket_id,
                        ),
                    )

            # Insert generated events
            if events_to_insert:
                cursor.executemany(
                    "INSERT INTO basket_events (basket_id, ts, kind, value) VALUES (?, ?, ?, ?)",
                    events_to_insert,
                )

            # 6. Fetch pending / re-deliver unacked commands (at-least-once)
            cursor.execute(
                """
                SELECT id, type, payload FROM commands
                WHERE basket_id = ? AND status IN ('pending', 'delivered') AND expires_at >= ?
                ORDER BY id ASC
                """,
                (basket_id, now),
            )
            command_rows = cursor.fetchall()
            commands_out = []
            for row in command_rows:
                try:
                    p = json.loads(row["payload"])
                except Exception:
                    p = row["payload"]
                commands_out.append({"id": row["id"], "type": row["type"], "payload": p})

            # Mark fetched pending commands as 'delivered'
            if commands_out:
                cmd_ids = [c["id"] for c in commands_out]
                placeholders = ",".join("?" for _ in cmd_ids)
                cursor.execute(
                    f"UPDATE commands SET status = 'delivered', delivered_at = ? WHERE id IN ({placeholders}) AND status = 'pending'",
                    [now, *cmd_ids],
                )

            # 7. Record sync log
            cursor.execute(
                "INSERT INTO sync_log (basket_id, boot_id, seq, ts, rssi, uptime_s, outcome) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (basket_id, boot_id, seq, now, rssi, uptime_s, outcome),
            )

            conn.commit()

    return {
        "server_time": now,
        "interval_s": fleet_settings.SYNC_INTERVAL_S,
        "commands": commands_out,
        "ignored_acks": ignored_acks,
    }


# ── Helper: compute per-compartment fill percentages ───────────────────────────

def _compute_fill_pct(b: dict) -> tuple[float, float, float, float]:
    """Returns (fill_door1, fill_door2, fill_door3, basket_fill) as percentages 0-100."""
    cap1 = max(1, b.get("capacity_door1") or 5)
    cap2 = max(1, b.get("capacity_door2") or 5)
    cap3 = max(1, b.get("capacity_door3") or 5)

    c1 = b.get("count_door1") or 0
    c2 = b.get("count_door2") or 0
    c3 = b.get("count_door3") or 0

    fill1 = min(100.0, round((c1 / cap1) * 100.0, 1))
    fill2 = min(100.0, round((c2 / cap2) * 100.0, 1))
    fill3 = min(100.0, round((c3 / cap3) * 100.0, 1))
    basket_fill = max(fill1, fill2, fill3)
    return fill1, fill2, fill3, basket_fill


def list_baskets() -> dict[str, Any]:
    """Returns list of baskets with server-computed online flag, last_seen_at, and seconds_since_seen."""
    now = get_current_time()
    offline_threshold = fleet_settings.SYNC_INTERVAL_S * fleet_settings.OFFLINE_MULTIPLIER

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM baskets ORDER BY last_seen DESC")
        rows = cursor.fetchall()

        cursor.execute("SELECT basket_id, door_mapping FROM bin_configs")
        config_rows = cursor.fetchall()

        # Compute items today
        today_start = int(time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1)))
        cursor.execute(
            """
            SELECT COALESCE(SUM(value), 0) as items_today
            FROM basket_events
            WHERE ts >= ? AND kind IN ('item_door1', 'item_door2', 'item_door3')
            """,
            (today_start,),
        )
        items_today = cursor.fetchone()["items_today"]

    door_mappings: dict[str, dict[str, str | None]] = {}
    for config_row in config_rows:
        try:
            door_mappings[config_row["basket_id"]] = _normalize_door_mapping(
                json.loads(config_row["door_mapping"])
            )
        except Exception as parse_err:
            logger.warning(
                "[DB] Error parsing door mapping for %s: %s",
                config_row["basket_id"],
                parse_err,
            )

    # #region debug-point C:list-configs
    try:
        urllib.request.urlopen(
            urllib.request.Request(
                "http://127.0.0.1:7777/event",
                data=json.dumps(
                    {
                        "sessionId": "class-config-not-saved",
                        "runId": "pre-fix",
                        "hypothesisId": "C",
                        "location": "fleet.db.list_baskets",
                        "msg": "[DEBUG] Fleet list mappings read",
                        "data": {
                            "dbPath": str(fleet_settings.DB_PATH),
                            "doorMappings": door_mappings,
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

    baskets = []
    total_count = len(rows)
    online_count = 0
    warning_full_count = 0

    for r in rows:
        b = dict(r)
        seconds_since_seen = max(0, now - b["last_seen"])
        is_online = seconds_since_seen <= offline_threshold
        if is_online:
            online_count += 1

        fill_d1, fill_d2, fill_d3, basket_fill = _compute_fill_pct(b)

        status = "FULL" if basket_fill >= 100.0 else ("WARNING" if basket_fill >= 80.0 else "OK")
        if status in ("WARNING", "FULL"):
            warning_full_count += 1

        c1 = b.get("count_door1") or 0
        c2 = b.get("count_door2") or 0
        c3 = b.get("count_door3") or 0

        b.update(
            {
                "online": is_online,
                "is_online": is_online,  # backwards compatibility
                "last_seen_at": b["last_seen"],
                "seconds_since_seen": seconds_since_seen,
                "status": status,
                "fill_pct": basket_fill,
                "count_door1": c1,
                "count_door2": c2,
                "count_door3": c3,
                "fill_door1": fill_d1,
                "fill_door2": fill_d2,
                "fill_door3": fill_d3,
                "door_mapping": door_mappings.get(
                    b["id"], {door: None for door in _PHYSICAL_DOORS}
                ),
                "age_s": seconds_since_seen,
            }
        )
        baskets.append(b)

    return {
        "summary": {
            "total_baskets": total_count,
            "online_baskets": online_count,
            "warning_full_baskets": warning_full_count,
            "items_today": items_today,
            "server_time": now,
        },
        "baskets": baskets,
    }


def get_basket_detail(basket_id: str) -> dict[str, Any] | None:
    """Returns single basket detail including server-computed online status."""
    now = get_current_time()
    offline_threshold = fleet_settings.SYNC_INTERVAL_S * fleet_settings.OFFLINE_MULTIPLIER

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM baskets WHERE id = ?", (basket_id,))
        row = cursor.fetchone()
        if not row:
            return None

        b = dict(row)
        seconds_since_seen = max(0, now - b["last_seen"])
        is_online = seconds_since_seen <= offline_threshold

        fill_d1, fill_d2, fill_d3, basket_fill = _compute_fill_pct(b)

        status = "FULL" if basket_fill >= 100.0 else ("WARNING" if basket_fill >= 80.0 else "OK")

        cursor.execute(
            "SELECT COUNT(*) as pending FROM commands WHERE basket_id = ? AND status IN ('pending', 'delivered')",
            (basket_id,),
        )
        pending_commands = cursor.fetchone()["pending"]

        c1 = b.get("count_door1") or 0
        c2 = b.get("count_door2") or 0
        c3 = b.get("count_door3") or 0

        b.update(
            {
                "online": is_online,
                "is_online": is_online,
                "last_seen_at": b["last_seen"],
                "seconds_since_seen": seconds_since_seen,
                "status": status,
                "fill_pct": basket_fill,
                "count_door1": c1,
                "count_door2": c2,
                "count_door3": c3,
                "fill_door1": fill_d1,
                "fill_door2": fill_d2,
                "fill_door3": fill_d3,
                "age_s": seconds_since_seen,
                "pending_commands": pending_commands,
            }
        )
        return b


def create_basket(basket_id: str, name: str, location: str) -> dict[str, Any]:
    """Manually registers a new basket in the database and initializes default bin_config."""
    clean_id = basket_id.strip().upper()
    now = get_current_time()
    clean_name = (name or f"Basket {clean_id}").strip()
    clean_loc = (location or "").strip()

    with _db_write_lock:
        with get_db_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id FROM baskets WHERE id = ?", (clean_id,))
            if cur.fetchone():
                raise ValueError(f"Basket '{clean_id}' already exists")

            cur.execute(
                """
                INSERT INTO baskets (
                    id, name, location, created_at, last_seen,
                    fw_version, ip, rssi, boot_count, total_runtime_s, uptime_s,
                    capacity_door1, capacity_door2, capacity_door3,
                    count_door1, count_door2, count_door3,
                    count_reject, count_error
                ) VALUES (?, ?, ?, ?, ?, '3.0.0', '0.0.0.0', -60, 1, 0, 0, 5, 5, 5, 0, 0, 0, 0, 0)
                """,
                (clean_id, clean_name, clean_loc, now, now),
            )
            cur.execute(
                "INSERT INTO basket_events (basket_id, ts, kind, value) VALUES (?, ?, 'register_manual', 1)",
                (clean_id, now),
            )
            conn.commit()

    # Initialize default bin config for new basket
    upsert_bin_config(
        basket_id=clean_id,
        door_mapping={"door1": None, "door2": None, "door3": None},
        confidence_thresholds={},
        default_threshold=0.75,
        model_name="best.pt",
    )
    return get_basket_detail(clean_id) or {}


def update_basket_metadata(basket_id: str, name: str | None, location: str | None) -> bool:
    """Updates display name and location notes for a basket."""
    with _db_write_lock:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            updates = []
            params = []
            if name is not None:
                updates.append("name = ?")
                params.append(name.strip())
            if location is not None:
                updates.append("location = ?")
                params.append(location.strip())

            if not updates:
                return False

            params.append(basket_id)
            cursor.execute(f"UPDATE baskets SET {', '.join(updates)} WHERE id = ?", params)
            conn.commit()
            return cursor.rowcount > 0


def rename_basket(old_id: str, new_id: str) -> bool:
    """Safely updates a basket's primary key ID across all relational tables."""
    old_clean = old_id.strip().upper()
    new_clean = new_id.strip().upper()
    if old_clean == new_clean:
        return True

    with _db_write_lock:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM baskets WHERE id = ?", (new_clean,))
            if cursor.fetchone():
                raise ValueError(f"Basket ID '{new_clean}' already exists")

            # Temporarily turn off foreign keys on this connection to allow safe atomic primary key update
            cursor.execute("PRAGMA foreign_keys = OFF")
            cursor.execute("UPDATE baskets SET id = ? WHERE id = ?", (new_clean, old_clean))
            cursor.execute("UPDATE basket_events SET basket_id = ? WHERE basket_id = ?", (new_clean, old_clean))
            cursor.execute("UPDATE commands SET basket_id = ? WHERE basket_id = ?", (new_clean, old_clean))
            cursor.execute("UPDATE bin_configs SET basket_id = ? WHERE basket_id = ?", (new_clean, old_clean))
            cursor.execute("UPDATE sync_log SET basket_id = ? WHERE basket_id = ?", (new_clean, old_clean))
            conn.commit()
            cursor.execute("PRAGMA foreign_keys = ON")
            return True


def delete_basket(basket_id: str) -> bool:
    """Deletes a basket and cascades to its events and commands."""
    with _db_write_lock:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM baskets WHERE id = ?", (basket_id,))
            conn.commit()
            return cursor.rowcount > 0


def queue_reset_command(basket_id: str, classes: list[str] | str) -> int:
    """Queues a reset-counts command with status='pending' and expires_at."""
    now = get_current_time()
    expires_at = now + fleet_settings.COMMAND_TTL_S
    payload = json.dumps({"classes": classes if isinstance(classes, list) else [classes]})

    with _db_write_lock:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO commands (basket_id, type, payload, status, created_at, expires_at)
                VALUES (?, ?, ?, 'pending', ?, ?)
                """,
                (basket_id, "reset-counts", payload, now, expires_at),
            )
            conn.commit()
            return cursor.lastrowid


def get_basket_events(basket_id: str, limit: int = 50) -> list[dict[str, Any]]:
    """Returns recent events for a basket."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, ts, kind, value FROM basket_events WHERE basket_id = ? ORDER BY ts DESC, id DESC LIMIT ?",
            (basket_id, limit),
        )
        return [dict(r) for r in cursor.fetchall()]


def get_basket_history(basket_id: str, time_range: str = "24h") -> dict[str, Any]:
    """Returns aggregated item counts bucketed by time."""
    now = get_current_time()
    if time_range == "1h":
        seconds = 3600
        bucket_size = 300  # 5-minute buckets for real-time view
    elif time_range == "7d":
        seconds = 7 * 86400
        bucket_size = 86400
    elif time_range == "30d":
        seconds = 30 * 86400
        bucket_size = 86400
    else:  # 24h default
        seconds = 24 * 3600
        bucket_size = 3600

    since = now - seconds
    buckets_count = (seconds // bucket_size) + 1
    start_aligned = (since // bucket_size) * bucket_size

    timeline: dict[int, dict[str, int]] = {}
    for i in range(buckets_count):
        t = start_aligned + (i * bucket_size)
        timeline[t] = {"door1": 0, "door2": 0, "door3": 0, "reject": 0, "error": 0}

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT (ts / ?) * ? as bucket, kind, SUM(value) as total
            FROM basket_events
            WHERE basket_id = ? AND ts >= ?
            GROUP BY bucket, kind
            ORDER BY bucket ASC
            """,
            (bucket_size, bucket_size, basket_id, since),
        )
        for row in cursor.fetchall():
            b = row["bucket"]
            kind = row["kind"]
            val = row["total"]
            if b in timeline:
                if kind == "item_door1":
                    timeline[b]["door1"] += val
                elif kind == "item_door2":
                    timeline[b]["door2"] += val
                elif kind == "item_door3":
                    timeline[b]["door3"] += val
                elif kind == "reject":
                    timeline[b]["reject"] += val
                elif kind == "error":
                    timeline[b]["error"] += val

    data_points = []
    for t in sorted(timeline.keys()):
        data_points.append(
            {
                "timestamp": t,
                "door1": timeline[t]["door1"],
                "door2": timeline[t]["door2"],
                "door3": timeline[t]["door3"],
                "reject": timeline[t]["reject"],
                "error": timeline[t]["error"],
                "total": timeline[t]["door1"] + timeline[t]["door2"] + timeline[t]["door3"],
            }
        )

    return {
        "basket_id": basket_id,
        "range": time_range,
        "bucket_size_s": bucket_size,
        "points": data_points,
    }


# ── 12. Bin Configuration Functions (Server-Side Decision Authority) ───────────

_PHYSICAL_DOORS = ("door1", "door2", "door3")


def _normalize_door_mapping(value: Any) -> dict[str, str | None]:
    """Converts legacy class->door maps to one-class-per-door form."""
    if not isinstance(value, dict):
        return {door: None for door in _PHYSICAL_DOORS}

    if set(value).issubset(_PHYSICAL_DOORS):
        return {
            door: str(value[door]).strip() if value.get(door) else None
            for door in _PHYSICAL_DOORS
        }

    normalized: dict[str, str | None] = {door: None for door in _PHYSICAL_DOORS}
    ambiguous: set[str] = set()
    for class_name, raw_door in value.items():
        door = str(raw_door).strip().lower()
        class_key = str(class_name).strip()
        if door not in _PHYSICAL_DOORS or not class_key:
            continue
        if door in ambiguous:
            continue
        if normalized[door] is not None and normalized[door] != class_key:
            normalized[door] = None
            ambiguous.add(door)
            logger.debug(
                "[DB] Legacy config maps multiple classes to %s; clearing assignment for operator review",
                door,
            )
        else:
            normalized[door] = class_key
    return normalized


def get_door_fill_ratios(basket_id: str) -> dict[str, float]:
    """Returns current per-door fill ratios, defaulting to 0 for an unknown basket."""
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT count_door1, count_door2, count_door3,
                   capacity_door1, capacity_door2, capacity_door3
            FROM baskets WHERE id = ?
            """,
            (basket_id.strip().upper(),),
        ).fetchone()
    if row is None:
        return {door: 0.0 for door in _PHYSICAL_DOORS}

    return {
        door: max(0, row[f"count_{door}"] or 0) / max(1, row[f"capacity_{door}"] or 5)
        for door in _PHYSICAL_DOORS
    }


DEFAULT_BIN_CONFIG: dict[str, Any] = {
    "allowed_classes": [],
    "door_mapping": {door: None for door in _PHYSICAL_DOORS},
    "confidence_thresholds": {},
    "default_threshold": 0.75,
    "model_name": "best.pt",
}


def get_bin_config(basket_id: str) -> dict[str, Any]:
    """Retrieves the configuration for a basket. Falls back to DEFAULT_BIN_CONFIG if not set."""
    clean_id = basket_id.strip().upper()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM bin_configs WHERE basket_id = ?", (clean_id,))
        row = cursor.fetchone()
        if row:
            try:
                door_mapping = _normalize_door_mapping(json.loads(row["door_mapping"]))
                confidence_thresholds = json.loads(row["confidence_thresholds"])
                row_dict = dict(row)
                model_name = str(row_dict.get("model_name") or "best.pt")
                return {
                    "basket_id": clean_id,
                    "allowed_classes": sorted({name for name in door_mapping.values() if name}),
                    "door_mapping": door_mapping,
                    "confidence_thresholds": confidence_thresholds,
                    "default_threshold": float(row["default_threshold"]),
                    "model_name": model_name,
                    "updated_at": int(row["updated_at"]),
                }
            except Exception as parse_err:
                logger.warning(f"[DB] Error parsing bin_config for {clean_id}: {parse_err}, using defaults")

    # Return default fallback
    return {
        "basket_id": clean_id,
        "allowed_classes": list(DEFAULT_BIN_CONFIG["allowed_classes"]),
        "door_mapping": dict(DEFAULT_BIN_CONFIG["door_mapping"]),
        "confidence_thresholds": dict(DEFAULT_BIN_CONFIG["confidence_thresholds"]),
        "default_threshold": float(DEFAULT_BIN_CONFIG["default_threshold"]),
        "model_name": str(DEFAULT_BIN_CONFIG["model_name"]),
        "updated_at": None,  # None = never saved; frontend shows "Default"
    }


def upsert_bin_config(
    basket_id: str,
    door_mapping: dict[str, str | None],
    confidence_thresholds: dict[str, float],
    default_threshold: float = 0.75,
    model_name: str = "best.pt",
) -> dict[str, Any]:
    """Persists one model class per physical door and confidence thresholds."""
    clean_id = basket_id.strip().upper()
    now = get_current_time()

    normalized_mapping = _normalize_door_mapping(door_mapping)
    allowed_classes = sorted({name for name in normalized_mapping.values() if name})
    allowed_json = json.dumps(allowed_classes)
    door_json = json.dumps(normalized_mapping)
    conf_json = json.dumps(confidence_thresholds)
    clean_model_name = (model_name or "best.pt").strip()

    with _db_write_lock:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO bin_configs (basket_id, allowed_classes, door_mapping, confidence_thresholds, default_threshold, updated_at, model_name)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(basket_id) DO UPDATE SET
                    allowed_classes = excluded.allowed_classes,
                    door_mapping = excluded.door_mapping,
                    confidence_thresholds = excluded.confidence_thresholds,
                    default_threshold = excluded.default_threshold,
                    updated_at = excluded.updated_at,
                    model_name = excluded.model_name;
                """,
                (clean_id, allowed_json, door_json, conf_json, float(default_threshold), now, clean_model_name),
            )
            conn.commit()

    logger.info(f"[DB] Updated bin_config for {clean_id} (model: {clean_model_name})")
    return get_bin_config(clean_id)
