"""Browser screenshots and responsiveness verification for SANAA Web UI.

Takes full page screenshots across multiple viewport sizes for:
- /dashboard
- /test
- /static/fleet/_icons.html (icon audit page)

Checks:
- No horizontal scrollbars (document.documentElement.scrollWidth <= clientWidth)
- All requested viewport widths: 1440, 1024, 820, 600, 390, 360, 844x390 landscape
- Saves PNGs directly to ServerV3/ui_shots/
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("CAPTURE_SHOTS")

VIEWPORTS = [
    {"name": "1440", "width": 1440, "height": 900},
    {"name": "1024", "width": 1024, "height": 768},
    {"name": "820", "width": 820, "height": 1180},
    {"name": "600", "width": 600, "height": 960},
    {"name": "390", "width": 390, "height": 844},
    {"name": "360", "width": 360, "height": 740},
    {"name": "844x390_landscape", "width": 844, "height": 390},
]

OUTPUT_DIR = Path("ServerV3/ui_shots")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def capture_all():
    logger.info("Starting browser verification & screenshot capture...")
    overflow_errors = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True)

        pages = [
            ("dashboard", "http://localhost:8000/dashboard"),
            ("test", "http://localhost:8000/test"),
        ]

        for page_name, url in pages:
            logger.info(f"\nProcessing {page_name}...")
            for vp in VIEWPORTS:
                context = browser.new_context(
                    viewport={"width": vp["width"], "height": vp["height"]},
                    locale="ar",
                )
                page = context.new_page()
                page.goto(url, wait_until="networkidle", timeout=15000)
                page.wait_for_timeout(1000)

                # Check horizontal overflow
                overflow = page.evaluate("""() => {
                    return document.documentElement.scrollWidth > document.documentElement.clientWidth;
                }""")
                if overflow:
                    logger.warning(f"[OVERFLOW] {page_name} at width {vp['width']}px has horizontal scroll!")
                    overflow_errors.append(f"{page_name} @ {vp['name']}")
                else:
                    logger.info(f" - {page_name} @ {vp['name']}px: OK (no horizontal scroll)")

                # Save screenshot
                filename = OUTPUT_DIR / f"{page_name}_{vp['name']}.png"
                page.screenshot(path=str(filename), full_page=True)
                logger.info(f"   Saved {filename}")

                context.close()

        # Capture icon audit page
        logger.info("\nCapturing icon audit page...")
        context = browser.new_context(viewport={"width": 1200, "height": 800}, locale="ar")
        page = context.new_page()
        page.goto("http://localhost:8000/static/fleet/_icons.html", wait_until="networkidle")
        page.wait_for_timeout(500)
        icon_file = OUTPUT_DIR / "icons_audit.png"
        page.screenshot(path=str(icon_file), full_page=True)
        logger.info(f"Saved {icon_file}")
        context.close()

        browser.close()

    logger.info("\n==========================================")
    if overflow_errors:
        logger.warning(f"Overflow detected in: {overflow_errors}")
    else:
        logger.info("Zero layout overflows across all viewports!")
    logger.info("All screenshots captured in ServerV3/ui_shots/")


if __name__ == "__main__":
    capture_all()
