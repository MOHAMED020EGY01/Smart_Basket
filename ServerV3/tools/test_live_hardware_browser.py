import asyncio
from playwright.async_api import async_playwright

async def inspect():
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome", headless=True)
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        
        errors = []
        page.on("console", lambda msg: errors.append(f"[{msg.type}] {msg.text}") if msg.type in ["error", "warning"] else None)
        page.on("pageerror", lambda err: errors.append(f"[PAGE ERROR] {err}"))
        
        await page.goto("http://localhost:8000/test", wait_until="networkidle")
        await page.wait_for_timeout(2000)
        
        print("CONSOLE ERROR COUNT:", len(errors))
        for err in errors:
            print("  ", err)
            
        print("Clicking Run All button...")
        await page.locator("#btn-run-all").click()
        await page.wait_for_timeout(7000)
        
        passed_text = await page.locator("#kpi-tests-passed").inner_text()
        failed_text = await page.locator("#kpi-tests-failed").inner_text()
        total_text = await page.locator("#kpi-total-tests").inner_text()
        dur_text = await page.locator("#kpi-total-duration").inner_text()
        print(f"RUN ALL RESULTS: Passed={passed_text}, Failed={failed_text}, Total={total_text}, Duration={dur_text}")
        
        print("Clicking Camera capture button...")
        await page.locator("button:has-text('test/image')").click()
        await page.wait_for_timeout(3000)
        cam_feedback = await page.locator("#cam-save-feedback").inner_text()
        print("CAMERA FEEDBACK:", cam_feedback.encode("ascii", "replace").decode("ascii"))
        
        print("Clicking Ultrasonic button...")
        await page.locator("button:has-text('5')").first.click()
        await page.wait_for_timeout(3000)
        dist_val = await page.locator("#ultrasonic-distance-val").inner_text()
        print("DISTANCE VALUE:", dist_val)
        
        # Check switches in UI
        switches_pressed = await page.evaluate('''() => {
            return {
                door1_open: document.getElementById('sw-dot-door1_open')?.style.background,
                door1_close: document.getElementById('sw-dot-door1_close')?.style.background,
                door2_close: document.getElementById('sw-dot-door2_close')?.style.background
            };
        }''')
        print("SWITCHES UI COLORS:", switches_pressed)
        
        await page.screenshot(path="ServerV3/ui_shots/live_hardware_test_verified.png", full_page=True)
        print("Screenshot saved to ServerV3/ui_shots/live_hardware_test_verified.png")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(inspect())
