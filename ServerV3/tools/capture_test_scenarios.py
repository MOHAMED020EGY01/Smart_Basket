"""Capture the 6 specific /test scenarios at 1440px and 390px:
1. initial (nothing run yet)
2. running (while run-all is executing)
3. all_passed (after successful run-all)
4. some_failed (when one or more tests fail)
5. device_unreachable (when ESP32 is offline)
6. invalid_token (when X-Test-Token is rejected)
"""
from __future__ import annotations

import logging
from pathlib import Path
from playwright.sync_api import sync_playwright

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("TEST_SCENARIOS")

OUT_DIR = Path("ServerV3/ui_shots/scenarios_test")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def capture_test_scenarios():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)

        for w in [1440, 390]:
            h = 900 if w == 1440 else 844
            logger.info(f"\n==========================================")
            logger.info(f" Capturing Test Scenarios at {w}px")
            logger.info(f"==========================================")

            # 1. INITIAL STATE
            ctx = browser.new_context(viewport={"width": w, "height": h}, locale="ar")
            page = ctx.new_page()
            page.goto("http://localhost:8000/test", wait_until="networkidle")
            page.wait_for_timeout(500)
            page.evaluate("""() => {
                testResults = {};
                updateSummaryUI();
                renderAllTestRows();
            }""")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT_DIR / f"test_initial_{w}.png"), full_page=True)
            logger.info(f"Saved test_initial_{w}.png")

            # 2. RUNNING STATE
            page.evaluate("""() => {
                TEST_NAMES.forEach(n => renderTestStatus(n, { running: true }));
                document.getElementById('hl-overall-result').textContent = 'جاري تنفيذ الفحوصات...';
                document.getElementById('hl-overall-result').style.color = 'var(--gold)';
            }""")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT_DIR / f"test_running_{w}.png"), full_page=True)
            logger.info(f"Saved test_running_{w}.png")

            # 3. ALL PASSED STATE
            page.locator("#btn-run-all").click()
            page.wait_for_timeout(6000)
            page.screenshot(path=str(OUT_DIR / f"test_all_passed_{w}.png"), full_page=True)
            logger.info(f"Saved test_all_passed_{w}.png")

            # 4. SOME FAILED STATE (simulate 2 failures with error blocks)
            page.evaluate("""() => {
                testResults['cam_status'] = { ok: false, message: 'ESP32-CAM frame timeout: No sync frame received after 1500ms', duration_ms: 1520 };
                testResults['distance'] = { ok: false, message: 'HC-SR04 timeout on ECHO pin 14: Sensor out of range (>400cm)', duration_ms: 200 };
                updateSummaryUI();
                renderAllTestRows();
            }""")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT_DIR / f"test_some_failed_{w}.png"), full_page=True)
            logger.info(f"Saved test_some_failed_{w}.png")

            # 5. DEVICE UNREACHABLE
            page.evaluate("""() => {
                document.getElementById('telemetry-table-box').style.display = 'none';
                document.getElementById('device-unreachable-box').style.display = 'block';
                document.getElementById('hl-system-mode').textContent = 'UNREACHABLE';
                document.getElementById('hl-system-mode').style.color = 'var(--danger)';
            }""")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT_DIR / f"test_device_unreachable_{w}.png"), full_page=True)
            logger.info(f"Saved test_device_unreachable_{w}.png")

            # 6. INVALID TOKEN
            page.evaluate("""() => {
                document.getElementById('telemetry-table-box').style.display = 'block';
                document.getElementById('device-unreachable-box').style.display = 'none';
                document.getElementById('input-test-token').value = 'invalid-secret-key-123';
                document.getElementById('token-error-msg').textContent = 'خطأ: المفتاح الأمني X-Test-Token غير صالح أو مفقود (401 Unauthorized)';
                document.getElementById('token-error-msg').style.display = 'block';
            }""")
            page.wait_for_timeout(300)
            page.screenshot(path=str(OUT_DIR / f"test_invalid_token_{w}.png"), full_page=True)
            logger.info(f"Saved test_invalid_token_{w}.png")

            ctx.close()

        browser.close()
    logger.info("All 6 test scenario states captured successfully.")


if __name__ == "__main__":
    capture_test_scenarios()
