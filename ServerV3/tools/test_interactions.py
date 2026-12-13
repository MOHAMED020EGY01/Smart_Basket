"""Interactivity and DOM change verification for SANAA Web UI.

Tests at viewports 1440, 820, 390 on http://localhost:8000:
1. Dashboard (/dashboard):
   - Click each filter ('all', 'online', 'full', 'offline'): count visible rows before & after
   - Click/change sort control ('last_seen', 'fill_desc'): check row order before & after
   - Click a basket row: verify detail card updates (detail-card-title, selected-row class)
   - Click 'تم التفريغ' (empty/reset counts button): verify action and DOM state
2. Test Diagnostics (/test):
   - Click 'تشغيل الكل (Run All)': count passed badges and console output before & after
"""
from __future__ import annotations

import json
import logging
import sys
from playwright.sync_api import sync_playwright

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("INTERACTION_TEST")

VIEWPORTS = [1440, 820, 390]


def run_interaction_tests():
    report = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)

        for width in VIEWPORTS:
            height = 900 if width == 1440 else (1180 if width == 820 else 844)
            vp_key = f"{width}px"
            logger.info(f"\n==========================================")
            logger.info(f" Running Interactivity Tests at Viewport: {vp_key}")
            logger.info(f"==========================================")

            report[vp_key] = {"dashboard": {}, "test": {}, "console_errors": []}
            context = browser.new_context(viewport={"width": width, "height": height}, locale="ar")
            page = context.new_page()

            def handle_console(msg):
                if msg.type in ("error",):
                    logger.error(f"[{vp_key}] Browser console error: {msg.text}")
                    report[vp_key]["console_errors"].append(msg.text)

            page.on("console", handle_console)

            # --- 1. /dashboard ---
            page.goto("http://localhost:8000/dashboard", wait_until="networkidle", timeout=15000)
            page.wait_for_timeout(1000)

            # Initial state
            init_rows = page.locator("#baskets-tbody tr").count()
            logger.info(f"[/dashboard {vp_key}] Initial rendered rows: {init_rows}")
            report[vp_key]["dashboard"]["initial_rows"] = init_rows

            # Test Filters
            filters_to_test = [
                ("online", "متصلة"),
                ("full", "ممتلئة"),
                ("offline", "غير متصلة"),
                ("all", "الكل"),
            ]
            filter_results = {}
            for f_key, f_label in filters_to_test:
                btn = page.locator(f".filter-scroll-wrapper button:has-text('{f_label}')")
                if btn.count() == 0:
                    btn = page.locator(f"button.seg-btn:has-text('{f_label}')")
                btn.first.click()
                page.wait_for_timeout(300)
                visible_rows = page.locator("#baskets-tbody tr:not([style*='display: none'])").count()
                logger.info(f"[/dashboard {vp_key}] Filter '{f_key}' -> visible rows: {visible_rows}")
                filter_results[f_key] = visible_rows

            report[vp_key]["dashboard"]["filters"] = filter_results

            # Test Sort
            first_before = page.locator("#baskets-tbody tr td strong").first.inner_text()
            if width <= 767:
                page.select_option("#sort-mobile-select", "fill_desc")
            else:
                sort_btn = page.locator(".sort-desktop button:has-text('الامتلاء')")
                if sort_btn.count() == 0:
                    sort_btn = page.locator("button.seg-btn:has-text('الامتلاء')")
                sort_btn.first.click()
            page.wait_for_timeout(400)
            first_after_fill = page.locator("#baskets-tbody tr td strong").first.inner_text()

            if width <= 767:
                page.select_option("#sort-mobile-select", "last_seen")
            else:
                sort_recent = page.locator(".sort-desktop button:has-text('الأحدث')")
                if sort_recent.count() == 0:
                    sort_recent = page.locator("button.seg-btn:has-text('الأحدث')")
                sort_recent.first.click()
            page.wait_for_timeout(400)
            first_after_recent = page.locator("#baskets-tbody tr td strong").first.inner_text()

            logger.info(f"[/dashboard {vp_key}] Sort: initial='{first_before}' -> fill_desc='{first_after_fill}' -> last_seen='{first_after_recent}'")
            report[vp_key]["dashboard"]["sort"] = {
                "before": first_before,
                "after_fill_desc": first_after_fill,
                "after_last_seen": first_after_recent,
            }

            # Test Basket Row Click
            detail_title_before = page.locator("#detail-card-title").inner_text()
            second_row = page.locator("#baskets-tbody tr").nth(1)
            second_row_name = second_row.locator("td strong").inner_text()
            second_row.click()
            page.wait_for_timeout(400)
            detail_title_after = page.locator("#detail-card-title").inner_text()
            has_selected_class = "selected-row" in (second_row.get_attribute("class") or "")
            logger.info(f"[/dashboard {vp_key}] Row click: target='{second_row_name}', detail title before='{detail_title_before}', after='{detail_title_after}', has selected-row: {has_selected_class}")
            report[vp_key]["dashboard"]["row_click"] = {
                "title_before": detail_title_before,
                "title_after": detail_title_after,
                "selected_class": has_selected_class,
            }

            # Test 'تم التفريغ' button
            empty_btn = page.locator("button:has-text('تم التفريغ')")
            empty_btn_found = empty_btn.count() > 0
            if empty_btn_found and empty_btn.first.is_visible():
                page.on("dialog", lambda d: d.accept())
                empty_btn.first.click()
                page.wait_for_timeout(600)
                logger.info(f"[/dashboard {vp_key}] Clicked 'تم التفريغ' (dialog accepted)")

            report[vp_key]["dashboard"]["empty_btn"] = {
                "found": empty_btn_found,
                "clicked": empty_btn_found,
            }

            # --- 2. /test ---
            page.goto("http://localhost:8000/test", wait_until="networkidle", timeout=15000)
            page.wait_for_timeout(1000)

            passed_before = page.locator(".test-badge.pass, .status-chip.online").count()
            run_btn = page.locator("#btn-run-all")
            run_btn_found = run_btn.count() > 0
            passed_after = passed_before
            has_logs = False
            if run_btn_found:
                logger.info(f"[/test {vp_key}] Clicking 'تشغيل الكل (Run All)'...")
                run_btn.first.click()
                page.wait_for_timeout(5000)
                passed_after = page.locator(".test-badge.pass, .status-chip.online").count()
                console_text = page.locator("#test-console-body").inner_text() if page.locator("#test-console-body").count() > 0 else ""
                has_logs = len(console_text.strip()) > 30
                logger.info(f"[/test {vp_key}] Badges: before={passed_before}, after={passed_after}, logs written={has_logs}")

            report[vp_key]["test"] = {
                "run_btn_found": run_btn_found,
                "passed_before": passed_before,
                "passed_after": passed_after,
                "has_logs": has_logs,
            }

            context.close()

        browser.close()

    with open("ServerV3/ui_shots/interaction_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("\n\n=== INTERACTION RESULTS SAVED TO ServerV3/ui_shots/interaction_report.json ===")


if __name__ == "__main__":
    run_interaction_tests()
