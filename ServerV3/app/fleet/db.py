"""SQLite Database Manager for Fleet Management (Hardened)."""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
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
                    capacity_can INTEGER NOT NULL DEFAULT 5,
                    capacity_glass INTEGER NOT NULL DEFAULT 5,
                    capacity_bottle INTEGER NOT NULL DEFAULT 5,
                    count_can INTEGER NOT NULL DEFAULT 0,
                    count_glass INTEGER NOT NULL DEFAULT 0,
                    count_bottle INTEGER NOT NULL DEFAULT 0,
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

    counts = sync_data["counts"]
    capacity = sync_data["capacity"]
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
                ("can", "item_can"),
                ("glass", "item_glass"),
                ("bottle", "item_bottle"),
                ("reject", "reject"),
                ("error", "error"),
            ]

            if existing is None:
                # First time registration
                outcome = "applied"
                cursor.execute(
                    """
                    INSERT INTO baskets (
                        id, name, location, created_at, last_seen, fw_version, ip, rssi,
                        boot_count, last_boot_id, last_seq, total_runtime_s, uptime_s,
                        capacity_can, capacity_glass, capacity_bottle,
                        count_can, count_glass, count_bottle, count_reject, count_error,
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
                        capacity.get("can", 5),
                        capacity.get("glass", 5),
                        capacity.get("bottle", 5),
                        counts.get("can", 0),
                        counts.get("glass", 0),
                        counts.get("bottle", 0),
                        counts.get("reject", 0),
                        counts.get("error", 0),
                        last_item_class,
                        last_item_at,
                    ),
                )
                events_to_insert.append((basket_id, now, "boot", boot_count))
                for k, evt_kind in counter_keys:
                    c = counts.get(k, 0)
                    if c > 0:
                        events_to_insert.append((basket_id, now, evt_kind, c))
            else:
                last_boot_id = existing["last_boot_id"]
                last_seq = existing["last_seq"]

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
                        # NEW SNAPSHOT (seq > last_seq): compute deltas
                        has_reset = False
                        for k, evt_kind in counter_keys:
                            old_val = existing[f"count_{k}"]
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
                                capacity_can = ?,
                                capacity_glass = ?,
                                capacity_bottle = ?,
                                count_can = ?,
                                count_glass = ?,
                                count_bottle = ?,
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
                                capacity.get("can", existing["capacity_can"]),
                                capacity.get("glass", existing["capacity_glass"]),
                                capacity.get("bottle", existing["capacity_bottle"]),
                                counts.get("can", existing["count_can"]),
                                counts.get("glass", existing["count_glass"]),
                                counts.get("bottle", existing["count_bottle"]),
                                counts.get("reject", existing["count_reject"]),
                                counts.get("error", existing["count_error"]),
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
                    for k, evt_kind in counter_keys:
                        old_val = existing[f"count_{k}"]
                        new_val = counts.get(k, 0)
                        if new_val < old_val:
                            has_reset = True
                        elif new_val > old_val:
                            delta = new_val - old_val
                            events_to_insert.append((basket_id, now, evt_kind, delta))

                    if has_reset:
                        events_to_insert.append((basket_id, now, "reset", 1))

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
                            capacity_can = ?,
                            capacity_glass = ?,
                            capacity_bottle = ?,
                            count_can = ?,
                            count_glass = ?,
                            count_bottle = ?,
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
                            capacity.get("can", existing["capacity_can"]),
                            capacity.get("glass", existing["capacity_glass"]),
                            capacity.get("bottle", existing["capacity_bottle"]),
                            counts.get("can", existing["count_can"]),
                            counts.get("glass", existing["count_glass"]),
                            counts.get("bottle", existing["count_bottle"]),
                            counts.get("reject", existing["count_reject"]),
                            counts.get("error", existing["count_error"]),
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


def list_baskets() -> dict[str, Any]:
    """Returns list of baskets with server-computed online flag, last_seen_at, and seconds_since_seen."""
    now = get_current_time()
    offline_threshold = fleet_settings.SYNC_INTERVAL_S * fleet_settings.OFFLINE_MULTIPLIER

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM baskets ORDER BY last_seen DESC")
        rows = cursor.fetchall()

        # Compute items today
        today_start = int(time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1)))
        cursor.execute(
            """
            SELECT COALESCE(SUM(value), 0) as items_today
            FROM basket_events
            WHERE ts >= ? AND kind IN ('item_can', 'item_glass', 'item_bottle')
            """,
            (today_start,),
        )
        items_today = cursor.fetchone()["items_today"]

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

        cap_can = max(1, b["capacity_can"])
        cap_glass = max(1, b["capacity_glass"])
        cap_bottle = max(1, b["capacity_bottle"])

        fill_can = min(100.0, round((b["count_can"] / cap_can) * 100.0, 1))
        fill_glass = min(100.0, round((b["count_glass"] / cap_glass) * 100.0, 1))
        fill_bottle = min(100.0, round((b["count_bottle"] / cap_bottle) * 100.0, 1))
        basket_fill = max(fill_can, fill_glass, fill_bottle)

        status = "FULL" if basket_fill >= 100.0 else ("WARNING" if basket_fill >= 80.0 else "OK")
        if status in ("WARNING", "FULL"):
            warning_full_count += 1

        b.update(
            {
                "online": is_online,
                "is_online": is_online,  # backwards compatibility
                "last_seen_at": b["last_seen"],
                "seconds_since_seen": seconds_since_seen,
                "status": status,
                "fill_pct": basket_fill,
                "fill_can": fill_can,
                "fill_glass": fill_glass,
                "fill_bottle": fill_bottle,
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

        cap_can = max(1, b["capacity_can"])
        cap_glass = max(1, b["capacity_glass"])
        cap_bottle = max(1, b["capacity_bottle"])

        fill_can = min(100.0, round((b["count_can"] / cap_can) * 100.0, 1))
        fill_glass = min(100.0, round((b["count_glass"] / cap_glass) * 100.0, 1))
        fill_bottle = min(100.0, round((b["count_bottle"] / cap_bottle) * 100.0, 1))
        basket_fill = max(fill_can, fill_glass, fill_bottle)

        status = "FULL" if basket_fill >= 100.0 else ("WARNING" if basket_fill >= 80.0 else "OK")

        cursor.execute(
            "SELECT COUNT(*) as pending FROM commands WHERE basket_id = ? AND status IN ('pending', 'delivered')",
            (basket_id,),
        )
        pending_commands = cursor.fetchone()["pending"]

        b.update(
            {
                "online": is_online,
                "is_online": is_online,
                "last_seen_at": b["last_seen"],
                "seconds_since_seen": seconds_since_seen,
                "status": status,
                "fill_pct": basket_fill,
                "fill_can": fill_can,
                "fill_glass": fill_glass,
                "fill_bottle": fill_bottle,
                "age_s": seconds_since_seen,
                "pending_commands": pending_commands,
            }
        )
        return b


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
    if time_range == "7d":
        seconds = 7 * 86400
        bucket_size = 86400
    elif time_range == "30d":
        seconds = 30 * 86400
        bucket_size = 86400
    else:
        seconds = 24 * 3600
        bucket_size = 3600

    since = now - seconds
    buckets_count = (seconds // bucket_size) + 1
    start_aligned = (since // bucket_size) * bucket_size

    timeline: dict[int, dict[str, int]] = {}
    for i in range(buckets_count):
        t = start_aligned + (i * bucket_size)
        timeline[t] = {"can": 0, "glass": 0, "bottle": 0, "reject": 0, "error": 0}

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
                if kind == "item_can":
                    timeline[b]["can"] += val
                elif kind == "item_glass":
                    timeline[b]["glass"] += val
                elif kind == "item_bottle":
                    timeline[b]["bottle"] += val
                elif kind == "reject":
                    timeline[b]["reject"] += val
                elif kind == "error":
                    timeline[b]["error"] += val

    data_points = []
    for t in sorted(timeline.keys()):
        data_points.append(
            {
                "timestamp": t,
                "can": timeline[t]["can"],
                "glass": timeline[t]["glass"],
                "bottle": timeline[t]["bottle"],
                "reject": timeline[t]["reject"],
                "error": timeline[t]["error"],
                "total": timeline[t]["can"] + timeline[t]["glass"] + timeline[t]["bottle"],
            }
        )

    return {
        "basket_id": basket_id,
        "range": time_range,
        "bucket_size_s": bucket_size,
        "points": data_points,
    }
