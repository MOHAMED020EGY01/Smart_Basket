"""Demo fleet data generator for SANAA Smart Cart Fleet Management.

Generates realistic seeded demo data into a separate database (default: data/demo_fleet.db).
Uses official db.process_sync code paths to ensure protocol integrity.
"""
from __future__ import annotations

import argparse
import logging
import os
import random
import sys
import time
from pathlib import Path

# Ensure ServerV3 root in sys.path
SERVER_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SERVER_ROOT))

# Target separate demo database
DEFAULT_DEMO_DB = SERVER_ROOT / "data" / "demo_fleet.db"
os.environ["FLEET_DB"] = os.getenv("FLEET_DB", str(DEFAULT_DEMO_DB))
os.environ["FLEET_MAX_BASKETS"] = "50"
os.environ["FLEET_AUTO_REGISTER"] = "1"

from app.fleet import db
from app.fleet.config import fleet_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SEED_DEMO")

BASKET_PROFILES = [
  {"id": "SC-101A01", "name": "المدخل الرئيسي", "location": "البوابة الشمالية - المدخل الرئيسي", "cap": (10, 10, 10)},
  {"id": "SC-102B02", "name": "الكافتيريا", "location": "مبنى الخدمات - بهو الكافتيريا", "cap": (8, 8, 8)},
  {"id": "SC-103C03", "name": "المكتبة", "location": "المكتبة العامة - الطابق الأول", "cap": (6, 6, 6)},
  {"id": "SC-104D04", "name": "المعمل الهندسي", "location": "كلية الهندسة - معمل الروبوتات", "cap": (8, 8, 8)},
  {"id": "SC-105E05", "name": "البوابة", "location": "البوابة الجنوبية للمجمع", "cap": (12, 12, 12)},
  {"id": "SC-106F06", "name": "مبنى الإدارة", "location": "الطابق الأرضي - بهو الاستقبال", "cap": (6, 6, 6)},
  {"id": "SC-107A07", "name": "الملعب", "location": "المجمع الرياضي - ممر اللاعبين", "cap": (15, 15, 15)},
  {"id": "SC-108B08", "name": "المعمل الكيميائي", "location": "مبنى العلوم - مدخل المختبرات", "cap": (8, 8, 8)},
]

# Daily activity distribution (24 hours: 00:00 to 23:00)
HOURLY_WEIGHTS = [
  0.01, 0.01, 0.01, 0.01, 0.02, 0.03,  # 00-05
  0.05, 0.08, 0.12, 0.15, 0.14, 0.12,  # 06-11 (peak morning)
  0.10, 0.08, 0.06, 0.05, 0.07, 0.10,  # 12-17 (peak evening)
  0.08, 0.06, 0.04, 0.03, 0.02, 0.01   # 18-23
]


def seed_database(reset: bool = True, seed: int = 42) -> None:
    random.seed(seed)
    db_file = Path(fleet_settings.DB_PATH)

    if reset and db_file.exists():
        logger.info(f"Wiping existing demo database at {db_file}")
        try:
            db_file.unlink()
        except Exception as e:
            logger.warning(f"Could not remove {db_file}: {e}")

    db.init_db()
    now = int(time.time())

    logger.info(f"Seeding 8 demo baskets into {db_file}...")

    # We will simulate sync history over the past 24 hours (86400 seconds)
    # Target total sorted items across 24 hours: ~550 items
    TOTAL_ITEMS = 550

    # Distribute items per basket
    basket_item_counts = {}
    for p in BASKET_PROFILES:
        basket_item_counts[p["id"]] = random.randint(45, 95)

    # 1. State targets for the 8 baskets:
    # 0: SC-101A01 (online normal ~45%)
    # 1: SC-102B02 (online normal ~60%)
    # 2: SC-103C03 (online normal ~25%)
    # 3: SC-104D04 (online normal ~50%)
    # 4: SC-105E05 (online high ~85%)
    # 5: SC-106F06 (FULL >=95%)
    # 6: SC-107A07 (offline, last seen ~40 mins ago)
    # 7: SC-108B08 (rebooted in last hour)

    sim_states = {}
    for p in BASKET_PROFILES:
        sim_states[p["id"]] = {
            "boot_id": f"{random.randint(0x10000000, 0xFFFFFFFF):08X}",
            "seq": 1,
            "boot_count": 1,
            "count_can": 0,
            "count_glass": 0,
            "count_plastic": 0,
            "count_reject": 0,
            "count_error": 0,
            "last_item_class": None,
            "last_item_at": None,
            "uptime_s": 3600,
            "profile": p,
        }

    # Generate historical timestamps and bucket counts
    hour_buckets = [[] for _ in range(24)]
    for _ in range(TOTAL_ITEMS):
        h = random.choices(range(24), weights=HOURLY_WEIGHTS)[0]
        # Random basket
        b_id = random.choice([p["id"] for p in BASKET_PROFILES])
        hour_buckets[h].append(b_id)

    # Execute syncs sequentially across the 24 hours
    for h in range(24):
        h_start = now - (23 - h) * 3600
        items_this_hour = hour_buckets[h]

        for item_idx, b_id in enumerate(items_this_hour):
            st = sim_states[b_id]
            ts = h_start + random.randint(0, 3500)
            st["seq"] += 1
            st["uptime_s"] += 60

            # Pick class (75% valid item, 2% reject, 1% error)
            r = random.random()
            if r < 0.35:
                st["count_can"] += 1
                st["last_item_class"] = "can"
            elif r < 0.65:
                st["count_glass"] += 1
                st["last_item_class"] = "glass"
            elif r < 0.95:
                st["count_plastic"] += 1
                st["last_item_class"] = "plastic"
            elif r < 0.98:
                st["count_reject"] += 1
                st["last_item_class"] = "reject"
            else:
                st["count_error"] += 1

            st["last_item_at"] = ts

            # Occasional special events
            reboot = False
            if b_id == "SC-108B08" and h == 23 and item_idx == 0:
                # Reboot in last hour
                st["boot_id"] = f"{random.randint(0x10000000, 0xFFFFFFFF):08X}"
                st["boot_count"] += 1
                st["seq"] = 1
                st["uptime_s"] = 120
                reboot = True

            payload = {
                "basket_id": b_id,
                "boot_id": st["boot_id"],
                "seq": st["seq"],
                "fw_version": "2.3.0",
                "uptime_s": st["uptime_s"],
                "total_runtime_s": st["uptime_s"] + 86400,
                "boot_count": st["boot_count"],
                "rssi": random.randint(-78, -52),
                "ip": f"192.168.1.{100 + BASKET_PROFILES.index(st['profile'])}",
                "counts": {
                    "can": st["count_can"],
                    "glass": st["count_glass"],
                    "plastic": st["count_plastic"],
                    "reject": st["count_reject"],
                    "error": st["count_error"],
                },
                "capacity": {
                    "can": st["profile"]["cap"][0],
                    "glass": st["profile"]["cap"][1],
                    "plastic": st["profile"]["cap"][2],
                },
                "last_item": {
                    "class": st["last_item_class"],
                    "timestamp": st["last_item_at"],
                } if st["last_item_class"] else None,
                "ts": ts,
            }
            db.process_sync(payload)

    # 2. Final sync pass to tune current states (online / high / full / offline)
    logger.info("Applying final state tuning for all 8 baskets...")

    # Desired fill states:
    # 4 normal (15-65%): SC-101A01 (40%), SC-102B02 (50%), SC-103C03 (33%), SC-104D04 (62%)
    # 1 high (85%): SC-105E05
    # 1 full (>=95%): SC-106F06 (100%)
    # 1 offline: SC-107A07 (40% fill, last seen 40m ago)
    # 1 recently rebooted: SC-108B08 (25% fill)
    fill_targets = {
        "SC-101A01": 0.40,
        "SC-102B02": 0.50,
        "SC-103C03": 0.33,
        "SC-104D04": 0.62,
        "SC-105E05": 0.85,
        "SC-106F06": 1.00,
        "SC-107A07": 0.40,
        "SC-108B08": 0.25,
    }

    for idx, p in enumerate(BASKET_PROFILES):
        b_id = p["id"]
        st = sim_states[b_id]
        st["seq"] += 1

        target_ratio = fill_targets.get(b_id, 0.5)
        st["count_can"] = int(p["cap"][0] * target_ratio)
        st["count_glass"] = max(0, int(p["cap"][1] * (target_ratio - 0.1)))
        st["count_plastic"] = max(0, int(p["cap"][2] * (target_ratio - 0.05)))
        if target_ratio >= 1.0:
            st["count_can"] = p["cap"][0]
            st["count_glass"] = p["cap"][1]
            st["count_plastic"] = p["cap"][2]

        final_ts = now - random.randint(5, 25)

        payload = {
            "basket_id": b_id,
            "boot_id": st["boot_id"],
            "seq": st["seq"],
            "fw_version": "2.3.0",
            "uptime_s": st["uptime_s"],
            "total_runtime_s": st["uptime_s"] + 86400,
            "boot_count": st["boot_count"],
            "rssi": random.randint(-75, -55),
            "ip": f"192.168.1.{100 + idx}",
            "counts": {
                "can": st["count_can"],
                "glass": st["count_glass"],
                "plastic": st["count_plastic"],
                "reject": st["count_reject"],
                "error": st["count_error"],
            },
            "capacity": {
                "can": p["cap"][0],
                "glass": p["cap"][1],
                "plastic": p["cap"][2],
            },
            "last_item": {
                "class": st["last_item_class"] or "can",
                "timestamp": final_ts,
            },
            "ts": final_ts,
        }
        db.process_sync(payload)

        # Set friendly name & location
        db.update_basket_metadata(b_id, name=p["name"], location=p["location"])

    # 3. Add one acknowledged reset command for realism
    cmd_id = db.queue_reset_command("SC-101A01", "all")
    # Acknowledge it on next sync
    st = sim_states["SC-101A01"]
    st["seq"] += 1
    ack_payload = {
        "basket_id": "SC-101A01",
        "boot_id": st["boot_id"],
        "seq": st["seq"],
        "fw_version": "2.3.0",
        "uptime_s": st["uptime_s"],
        "total_runtime_s": st["uptime_s"] + 86400,
        "boot_count": st["boot_count"],
        "rssi": -60,
        "ip": "192.168.1.100",
        "counts": {
            "can": st["count_can"],
            "glass": st["count_glass"],
            "plastic": st["count_plastic"],
            "reject": st["count_reject"],
            "error": st["count_error"],
        },
        "capacity": {"can": 10, "glass": 10, "plastic": 10},
        "acked_commands": [cmd_id],
        "ts": now - 15,
    }
    db.process_sync(ack_payload)

    # 4. Set offline basket SC-107A07 last_seen timestamp directly in SQLite
    offline_ts = now - 2400  # 40 mins ago
    with db.get_db_connection() as conn:
        conn.execute("UPDATE baskets SET last_seen = ? WHERE id = 'SC-107A07'", (offline_ts,))
        conn.commit()

    # Print summary of seeded fleet
    summary = db.list_baskets()
    logger.info(f"Seeding completed successfully!")
    logger.info(f"Total baskets: {len(summary['baskets'])}")
    logger.info(f"Summary stats: {summary['summary']}")
    for b in summary["baskets"]:
        logger.info(f" - {b['id']} | {b['name']} | Fill: {b['fill_pct']}% | Online: {b['online']}")


def run_live_loop() -> None:
    """Keeps running: every 2-5 s random online basket sorts an item."""
    logger.info("Entering live interactive demo loop (Press Ctrl+C to stop)...")
    while True:
        time.sleep(random.uniform(2.0, 5.0))
        try:
            baskets_data = db.list_baskets()
            baskets = baskets_data.get("baskets", [])
            online_baskets = [b for b in baskets if b.get("online") and b["id"] != "SC-106F06"]
            if not online_baskets:
                continue

            chosen = random.choice(online_baskets)
            b_id = chosen["id"]
            now = int(time.time())

            cls = random.choice(["can", "glass", "plastic"])
            c_can = chosen["count_can"] + (1 if cls == "can" else 0)
            c_glass = chosen["count_glass"] + (1 if cls == "glass" else 0)
            c_plastic = chosen["count_plastic"] + (1 if cls == "plastic" else 0)

            payload = {
                "basket_id": b_id,
                "boot_id": chosen["last_boot_id"],
                "seq": chosen["last_seq"] + 1,
                "fw_version": chosen.get("fw_version", "2.3.0"),
                "uptime_s": chosen["uptime_s"] + 10,
                "total_runtime_s": chosen["total_runtime_s"] + 10,
                "boot_count": chosen["boot_count"],
                "rssi": random.randint(-74, -58),
                "ip": chosen["ip"],
                "counts": {
                    "can": c_can,
                    "glass": c_glass,
                    "plastic": c_plastic,
                    "reject": chosen["count_reject"],
                    "error": chosen["count_error"],
                },
                "capacity": {
                    "can": chosen["capacity_can"],
                    "glass": chosen["capacity_glass"],
                    "plastic": chosen["capacity_plastic"],
                },
                "last_item": {
                    "class": cls,
                    "timestamp": now,
                },
                "ts": now,
            }
            db.process_sync(payload)
            logger.info(f"[LIVE] {b_id} ({chosen['name']}) sorted 1 {cls.upper()} -> Fill {round((max(c_can, c_glass, c_plastic)/chosen['capacity_can'])*100)}%")
        except Exception as e:
            logger.warning(f"[LIVE] loop tick error: {e}")


def main():
    parser = argparse.ArgumentParser(description="Seed demo fleet data.")
    parser.add_argument("--reset", action="store_true", default=True, help="Wipe demo db first")
    parser.add_argument("--live", action="store_true", help="Keep running with continuous live sorting")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for deterministic data")
    args = parser.parse_args()

    seed_database(reset=args.reset, seed=args.seed)

    if args.live:
        run_live_loop()


if __name__ == "__main__":
    main()
