"""Multi-basket Fleet Simulator for Smart Cart Server (Hardened).

Simulates N baskets posting realistic periodic sync payloads to /api/baskets/sync:
- Generates 8-hex-char boot_id and sequential seq per boot
- Configurable number of baskets
- Variable capacities and fill levels
- Simulates realistic sorting events (cans, glass, plastic)
- Simulates duplicate transmissions (--dup-rate)
- Simulates out-of-order/stale deliveries (--reorder-rate)
- Simulates periodic reboots (--reboot-every)
- Processes commands received from server (e.g. reset-counts) and acknowledges them
"""
from __future__ import annotations

import argparse
import random
import secrets
import sys
import time
import requests

DEFAULT_SERVER_URL = "http://127.0.0.1:8000"
DEFAULT_DEVICE_KEY = "smartcart-fleet-device-key"

BASKET_PROFILES = [
    {
        "id": "SC-112233",
        "name": "سلة المدخل الرئيسي",
        "location": "البوابة الشمالية - طابق 1",
        "capacity": {"can": 5, "glass": 5, "plastic": 5},
        "counts": {"can": 1, "glass": 2, "plastic": 1, "reject": 0, "error": 0},
        "behavior": "normal",
        "ip": "192.168.1.101",
    },
    {
        "id": "SC-A4B5C6",
        "name": "سلة الكافتيريا",
        "location": "منطقة الطعام - طابق 1",
        "capacity": {"can": 8, "glass": 4, "plastic": 10},
        "counts": {"can": 7, "glass": 2, "plastic": 8, "reject": 1, "error": 0},
        "behavior": "warning_full",
        "ip": "192.168.1.102",
    },
    {
        "id": "SC-D7E8F9",
        "name": "سلة المعامل الهندسية",
        "location": "المبنى B - المعمل 3",
        "capacity": {"can": 5, "glass": 5, "plastic": 5},
        "counts": {"can": 5, "glass": 5, "plastic": 5, "reject": 3, "error": 1},
        "behavior": "full",
        "ip": "192.168.1.103",
    },
    {
        "id": "SC-998877",
        "name": "سلة المكتبة",
        "location": "المكتبة المركزية - طابق 2",
        "capacity": {"can": 6, "glass": 3, "plastic": 6},
        "counts": {"can": 2, "glass": 0, "plastic": 3, "reject": 0, "error": 0},
        "behavior": "offline_sim",
        "ip": "192.168.1.104",
    },
    {
        "id": "SC-554433",
        "name": "سلة الساحة الخارجية",
        "location": "الممر الخارجي",
        "capacity": {"can": 10, "glass": 5, "plastic": 10},
        "counts": {"can": 3, "glass": 1, "plastic": 4, "reject": 2, "error": 0},
        "behavior": "rebooting",
        "ip": "192.168.1.105",
    },
]


def gen_boot_id() -> str:
    return secrets.token_hex(4).upper()


class SimulatedBasket:
    def __init__(self, profile: dict, server_url: str, device_key: str):
        self.profile = profile
        self.server_url = server_url
        self.device_key = device_key
        self.basket_id = profile["id"]
        self.counts = dict(profile["counts"])
        self.capacity = dict(profile["capacity"])
        self.boot_count = 1
        self.boot_id = gen_boot_id()
        self.seq = 0
        self.start_time = time.time()
        self.total_runtime_s = random.randint(10000, 50000)
        self.behavior = profile.get("behavior", "normal")
        self.ip = profile.get("ip", "192.168.1.50")
        self.last_item = None
        self.acked_commands: list[int] = []
        self.last_sent_payload: dict | None = None
        self.sync_count = 0

    def reboot(self):
        self.boot_count += 1
        self.boot_id = gen_boot_id()
        self.seq = 0
        self.start_time = time.time()
        print(f"[{self.basket_id}] *** REBOOT *** (boot_id={self.boot_id}, boot_count={self.boot_count})")

    def step(self, dup_rate: float = 0.0, reorder_rate: float = 0.0, reboot_every: int = 0) -> dict | None:
        self.sync_count += 1
        now = time.time()
        uptime_s = int(now - self.start_time)
        self.total_runtime_s += 10

        # Periodic reboot behavior
        if (reboot_every > 0 and self.sync_count % reboot_every == 0) or (
            self.behavior == "rebooting" and self.sync_count % 5 == 0
        ):
            self.reboot()
            uptime_s = 0

        # Offline simulation behavior
        if self.behavior == "offline_sim" and self.sync_count > 1:
            return None

        # Simulate duplicate transmission (reuse same seq and payload)
        if dup_rate > 0 and self.last_sent_payload is not None and random.random() < dup_rate:
            print(f"[{self.basket_id}] [SIM] Injecting DUPLICATE packet (seq={self.last_sent_payload['seq']})")
            return self.last_sent_payload

        # Simulate out-of-order / stale delivery (send an older seq)
        if reorder_rate > 0 and self.seq > 2 and random.random() < reorder_rate:
            stale_payload = dict(self.last_sent_payload)
            stale_payload["seq"] = max(1, self.seq - 1)
            print(f"[{self.basket_id}] [SIM] Injecting STALE packet (seq={stale_payload['seq']} < current={self.seq})")
            return stale_payload

        # New payload snapshot -> increment sequence
        self.seq += 1

        # Simulate sort action
        if self.behavior != "full" and random.random() < 0.6:
            chosen_class = random.choice(["can", "glass", "plastic"])
            if self.counts[chosen_class] < self.capacity[chosen_class]:
                self.counts[chosen_class] += 1
                self.last_item = {"class": chosen_class, "age_s": random.randint(1, 5)}
                print(
                    f"[{self.basket_id}] +1 Item: {chosen_class} (now {self.counts[chosen_class]}/{self.capacity[chosen_class]})"
                )

        payload = {
            "basket_id": self.basket_id,
            "boot_id": self.boot_id,
            "seq": self.seq,
            "fw_version": "2.3.0",
            "uptime_s": uptime_s,
            "total_runtime_s": self.total_runtime_s,
            "boot_count": self.boot_count,
            "rssi": random.randint(-72, -55),
            "ip": self.ip,
            "counts": dict(self.counts),
            "capacity": dict(self.capacity),
            "last_item": self.last_item,
            "acked_commands": list(self.acked_commands),
        }
        self.acked_commands.clear()
        self.last_sent_payload = payload
        return payload

    def handle_response(self, response_data: dict) -> None:
        commands = response_data.get("commands", [])
        for cmd in commands:
            cmd_id = cmd["id"]
            cmd_type = cmd["type"]
            payload = cmd.get("payload", {})
            print(f"[{self.basket_id}] Received command #{cmd_id}: {cmd_type} -> {payload}")

            if cmd_type == "reset-counts":
                classes = payload.get("classes", ["all"])
                if "all" in classes:
                    print(f"[{self.basket_id}] Resetting ALL bin counters to 0")
                    self.counts["can"] = 0
                    self.counts["glass"] = 0
                    self.counts["plastic"] = 0
                else:
                    for c in classes:
                        if c in self.counts:
                            print(f"[{self.basket_id}] Resetting {c} counter to 0")
                            self.counts[c] = 0

            self.acked_commands.append(cmd_id)


def run_simulator(
    server_url: str,
    device_key: str,
    interval: float,
    rounds: int,
    num_baskets: int,
    dup_rate: float,
    reorder_rate: float,
    reboot_every: int,
):
    selected_profiles = BASKET_PROFILES[:num_baskets]
    simulators = [SimulatedBasket(p, server_url, device_key) for p in selected_profiles]

    print("=" * 60)
    print(f"[*] Starting Hardened Fleet Simulator for {len(simulators)} baskets against {server_url}")
    print(f"[*] Device Key: {device_key}")
    print(f"[*] Interval: {interval}s | Dup Rate: {dup_rate} | Reorder Rate: {reorder_rate} | Reboot Every: {reboot_every}")
    print("=" * 60)

    round_idx = 0
    try:
        while True:
            round_idx += 1
            print(f"\n--- [Round {round_idx}] Syncing baskets ---")
            for sim in simulators:
                payload = sim.step(dup_rate=dup_rate, reorder_rate=reorder_rate, reboot_every=reboot_every)
                if payload is None:
                    print(f"[{sim.basket_id}] OFFLINE (Simulating dropped connection)")
                    continue

                try:
                    r = requests.post(
                        f"{server_url}/api/baskets/sync",
                        json=payload,
                        headers={"X-Device-Key": device_key},
                        timeout=5.0,
                    )
                    if r.status_code == 200:
                        data = r.json()
                        cmds_count = len(data.get("commands", []))
                        print(f"[{sim.basket_id}] Sync OK (200, seq={payload['seq']}) -> commands: {cmds_count}")
                        sim.handle_response(data)
                    else:
                        print(f"[{sim.basket_id}] Sync failed ({r.status_code}): {r.text}")
                except Exception as exc:
                    print(f"[{sim.basket_id}] Sync error connecting to server: {exc}")

            if rounds > 0 and round_idx >= rounds:
                print("\n[+] Simulator reached requested number of rounds. Done.")
                break

            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n[!] Simulator stopped by user.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Smart Cart Hardened Fleet Simulator")
    parser.add_argument("--server", default=DEFAULT_SERVER_URL, help="Server base URL")
    parser.add_argument("--key", default=DEFAULT_DEVICE_KEY, help="Device auth key")
    parser.add_argument("--interval", type=float, default=3.0, help="Interval between sync rounds in seconds")
    parser.add_argument("--rounds", type=int, default=0, help="Number of rounds (0 for infinite)")
    parser.add_argument("--count", type=int, default=5, help="Number of baskets to simulate (1 to 5)")
    parser.add_argument("--dup-rate", type=float, default=0.0, help="Probability of sending duplicate packets (0.0 to 1.0)")
    parser.add_argument("--reorder-rate", type=float, default=0.0, help="Probability of sending out-of-order packets")
    parser.add_argument("--reboot-every", type=int, default=0, help="Reboot baskets every N rounds")
    args = parser.parse_args()

    run_simulator(
        args.server,
        args.key,
        args.interval,
        args.rounds,
        min(5, max(1, args.count)),
        args.dup_rate,
        args.reorder_rate,
        args.reboot_every,
    )
