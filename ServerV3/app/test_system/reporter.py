"""Result manager for persisting and generating Markdown/JSON test reports."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

from app.test_system.config import test_settings

logger = logging.getLogger("TEST_REPORTER")


class ResultStore:
    def __init__(self, file_path: Path | None = None) -> None:
        self.file_path = file_path or test_settings.RESULTS_FILE
        self.results: dict[str, dict[str, Any]] = {}
        self.load()

    def load(self) -> None:
        if self.file_path.exists():
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    self.results = json.load(f)
            except Exception as exc:
                logger.warning(f"Could not load results from {self.file_path}: {exc}")
                self.results = {}
        else:
            self.results = {}

    def save(self) -> None:
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(self.results, f, indent=2, ensure_ascii=False)
        except Exception as exc:
            logger.error(f"Failed to save results to {self.file_path}: {exc}")

    def update_result(self, test_id: str, payload: dict[str, Any]) -> None:
        payload["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self.results[test_id] = payload
        self.save()

    def get_all(self) -> dict[str, dict[str, Any]]:
        return self.results

    def clear(self) -> None:
        self.results = {}
        self.save()

    def generate_markdown(self) -> str:
        date_str = time.strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            "# Smart Cart — Hardware Test Report",
            f"**Generated:** {date_str}  ",
            f"**Server Mode:** {'SIMULATOR (TEST_SIM=1)' if test_settings.SIM else 'REAL HARDWARE'}  ",
            "",
            "## 1. Test Results Summary",
            "",
            "| Component / Test | Status | Message | Duration | Last Checked |",
            "|---|---|---|---|---|",
        ]

        for test_id, res in sorted(self.results.items()):
            ok = res.get("ok", False)
            status_badge = "✅ PASS" if ok else "❌ FAIL"
            msg = res.get("message", "").replace("|", "-")
            duration = f"{res.get('duration_ms', 0)} ms"
            ts = res.get("timestamp", "-")
            lines.append(f"| `{test_id}` | {status_badge} | {msg} | {duration} | {ts} |")

        lines.extend([
            "",
            "## 2. Detailed Technical Breakdown",
            "```json",
            json.dumps(self.results, indent=2, ensure_ascii=False),
            "```",
            "",
            "---",
            "*Report generated automatically by Smart Cart Test System (ServerV3)*",
        ])
        return "\n".join(lines)


RESULT_STORE = ResultStore()
