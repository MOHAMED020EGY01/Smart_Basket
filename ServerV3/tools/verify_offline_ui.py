"""Offline UI & Asset Verification Script for SANAA Smart Cart System.

Tests the dashboard and test pages using Playwright with all external network traffic blocked.
Verifies:
1. Exactly 0 external network requests
2. Exactly 0 failed internal requests
3. Exactly 0 unhandled console errors
4. Cairo and IBM Plex Mono fonts are actively loaded (document.fonts.check)
5. Logo and SVG icons are visible and rendered
6. Strict Western numerals (0-9) used across all UI elements (no Eastern Arabic digits)
7. Exit code 0 if all checks pass, exit code 1 on any failure.
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("VERIFY_OFFLINE")

EASTERN_ARABIC_DIGITS_RE = re.compile(r"[\u0660-\u0669\u06F0-\u06F9]")


def run_offline_verification():
    logger.info("==================================================")
    logger.info(" Starting SANAA UI Offline Verification")
    logger.info("==================================================")

    failures = []
    external_requests = []
    failed_requests = []
    console_errors = []

    with sync_playwright() as p:
        logger.info("Launching local Chrome browser...")
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
        except Exception as e:
            logger.warning(f"Could not launch Chrome channel: {e}. Falling back to default chromium.")
            browser = p.chromium.launch(headless=True)

        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            locale="ar",
        )

        # Network interceptor: Strictly block external requests
        def route_handler(route, request):
            url = request.url
            parsed = urlparse(url)
            # Allowed hosts: localhost, 127.0.0.1
            if parsed.hostname in ("localhost", "127.0.0.1"):
                route.continue_()
            else:
                logger.error(f"[BLOCKED EXTERNAL REQUEST] Attempted access to: {url}")
                external_requests.append(url)
                route.abort()

        context.route("**/*", route_handler)

        page = context.new_page()

        # Listen to console errors & failed requests
        def on_console(msg):
            if msg.type in ("error",):
                logger.error(f"[BROWSER CONSOLE ERROR] {msg.text}")
                console_errors.append(msg.text)

        def on_request_failed(req):
            parsed = urlparse(req.url)
            if parsed.hostname in ("localhost", "127.0.0.1"):
                logger.error(f"[REQUEST FAILED] {req.url} - {req.failure}")
                failed_requests.append((req.url, req.failure))

        page.on("console", on_console)
        page.on("requestfailed", on_request_failed)

        pages_to_check = [
            ("Dashboard", "http://localhost:8000/dashboard"),
            ("Hardware Test", "http://localhost:8000/test"),
        ]

        for name, url in pages_to_check:
            logger.info(f"\n--- Testing {name} ({url}) ---")
            try:
                resp = page.goto(url, wait_until="networkidle", timeout=15000)
                if not resp or resp.status != 200:
                    failures.append(f"{name} returned HTTP status {resp.status if resp else 'None'}")
                    continue
            except Exception as e:
                failures.append(f"{name} failed to load: {e}")
                continue

            page.wait_for_timeout(2000)  # Wait for initial data fetches & animations

            # Check fonts loaded
            cairo_loaded = page.evaluate("document.fonts.check('16px Cairo')")
            mono_loaded = page.evaluate("document.fonts.check('14px \"IBM Plex Mono\"')")
            logger.info(f" - Font check '16px Cairo': {cairo_loaded}")
            logger.info(f" - Font check '14px IBM Plex Mono': {mono_loaded}")
            if not cairo_loaded:
                failures.append(f"{name}: Cairo font failed to load via document.fonts.check()")
            if not mono_loaded:
                failures.append(f"{name}: IBM Plex Mono font failed to load via document.fonts.check()")

            # Check logo visible
            logo_visible = page.is_visible("img[src*='sanaa-logo.png']")
            logger.info(f" - Logo visibility: {logo_visible}")
            if not logo_visible:
                # Fallback text check
                logo_text = page.locator("text='صَنْعَة | SANAA'")
                if logo_text.count() == 0:
                    failures.append(f"{name}: Neither logo image nor fallback text is visible")

            # Check SVG icons count
            icons_count = page.locator("svg use").count()
            logger.info(f" - Rendered SVG icons (<use>): {icons_count}")
            if icons_count == 0:
                failures.append(f"{name}: No SVG icons rendered (<use> tags missing)")

            # Check for Eastern Arabic digits in body text
            body_text = page.locator("body").inner_text()
            eastern_digits_matches = EASTERN_ARABIC_DIGITS_RE.findall(body_text)
            if eastern_digits_matches:
                failures.append(f"{name}: Found Eastern Arabic numerals in rendered text: {set(eastern_digits_matches)}")
            else:
                logger.info(" - Numerals check: Passed (100% Western digits 0-9)")

        browser.close()

    logger.info("\n==================================================")
    logger.info(" Verification Summary")
    logger.info("==================================================")
    logger.info(f"External requests: {len(external_requests)}")
    logger.info(f"Failed internal requests: {len(failed_requests)}")
    logger.info(f"Console errors: {len(console_errors)}")
    logger.info(f"Logical failures: {len(failures)}")

    if external_requests or failed_requests or console_errors or failures:
        logger.error("OFFLINE VERIFICATION FAILED!")
        if external_requests:
            logger.error(f"External requests detected: {external_requests}")
        if failed_requests:
            logger.error(f"Failed internal requests: {failed_requests}")
        if console_errors:
            logger.error(f"Console errors: {console_errors}")
        if failures:
            logger.error(f"Failures: {failures}")
        return False

    logger.info("ALL OFFLINE & ASSET CHECKS PASSED PERFECTLY!")
    return True


if __name__ == "__main__":
    success = run_offline_verification()
    sys.exit(0 if success else 1)
