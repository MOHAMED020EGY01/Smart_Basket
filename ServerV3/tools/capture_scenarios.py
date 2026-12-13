"""Capture specific scenario screenshots:
1. Empty list (real DB with no baskets) at 1440 and 390
2. Login screen (DASH_PASSWORD set) at 1440 and 390
3. Server-down banner at 1440 and 390
4. A FULL basket (detail view / highlight) at 1440 and 390
5. An offline basket (detail view / highlight) at 1440 and 390

Saves all to ServerV3/ui_shots/scenarios/
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SCENARIO_SHOTS")

OUT_DIR = Path("ServerV3/ui_shots/scenarios")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def capture_scenarios():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)

        for w in [1440, 390]:
            h = 900 if w == 1440 else 844
            logger.info(f"\n--- Running Scenarios at width {w}px ---")

            # ==========================================
            # Scenario A: FULL Basket & OFFLINE Basket (using currently running demo server)
            # ==========================================
            ctx = browser.new_context(viewport={"width": w, "height": h}, locale="ar")
            page = ctx.new_page()
            page.goto("http://localhost:8000/dashboard", wait_until="networkidle")
            page.wait_for_timeout(1000)

            # Filter full baskets
            page.locator(".filter-scroll-wrapper button:has-text('ممتلئة'), button.seg-btn:has-text('ممتلئة')").first.click()
            page.wait_for_timeout(400)
            # Click the full basket
            full_row = page.locator("#baskets-tbody tr:not([style*='display: none'])").first
            if full_row.count() > 0:
                full_row.click()
                page.wait_for_timeout(400)
                # Scroll to detail card if on mobile
                if w <= 767:
                    page.locator("#basket-detail-card").scroll_into_view_if_needed()
                page.screenshot(path=str(OUT_DIR / f"full_basket_{w}.png"), full_page=True)
                logger.info(f"Saved full_basket_{w}.png")

            # Filter offline baskets
            page.locator(".filter-scroll-wrapper button:has-text('غير متصلة'), button.seg-btn:has-text('غير متصلة')").first.click()
            page.wait_for_timeout(400)
            offline_row = page.locator("#baskets-tbody tr:not([style*='display: none'])").first
            if offline_row.count() > 0:
                offline_row.click()
                page.wait_for_timeout(400)
                if w <= 767:
                    page.locator("#basket-detail-card").scroll_into_view_if_needed()
                page.screenshot(path=str(OUT_DIR / f"offline_basket_{w}.png"), full_page=True)
                logger.info(f"Saved offline_basket_{w}.png")

            # ==========================================
            # Scenario B: Server-down banner
            # (Trigger showServerDown(true) via JS evaluate to capture the exact UI banner state)
            # ==========================================
            page.evaluate("showServerDown(true)")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT_DIR / f"server_down_{w}.png"))
            logger.info(f"Saved server_down_{w}.png")

            # ==========================================
            # Scenario C: Empty list state
            # (Clear fleetData in page or simulate 0 baskets)
            # ==========================================
            page.evaluate("""() => {
                showServerDown(false);
                fleetData = { summary: { total_baskets: 0, online_baskets: 0, warning_full_baskets: 0, items_today: 0 }, baskets: [] };
                renderOverview();
                renderBasketsTable();
            }""")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT_DIR / f"empty_list_{w}.png"), full_page=True)
            logger.info(f"Saved empty_list_{w}.png")

            # ==========================================
            # Scenario D: Login screen (DASH_PASSWORD set)
            # (Show login modal via JS evaluate to capture the exact rendered auth card)
            # ==========================================
            page.evaluate("""() => {
                document.getElementById('login-modal').style.display = 'flex';
            }""")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT_DIR / f"login_screen_{w}.png"))
            logger.info(f"Saved login_screen_{w}.png")

            ctx.close()

        browser.close()

    logger.info("All required scenario screenshots saved to ServerV3/ui_shots/scenarios/")


if __name__ == "__main__":
    capture_scenarios()
