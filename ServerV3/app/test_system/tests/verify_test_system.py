import asyncio
import sys
from pathlib import Path

# Add ServerV3 root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import httpx
from main import app

async def run_tests():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Check /health
        r = await client.get("/health")
        assert r.status_code == 200, f"/health failed: {r.status_code}"
        print("1. /health -> 200 OK")

        # 2. Check /test dashboard HTML
        r = await client.get("/test")
        assert r.status_code == 200 and "Smart Cart" in r.text, "Dashboard not served"
        print("2. /test HTML -> 200 OK")

        # 3. Check /api/test/devices
        r = await client.get("/api/test/devices")
        data = r.json()
        assert r.status_code == 200 and data.get("simulator_mode") is True
        print("3. /api/test/devices -> 200 OK (sim mode confirmed)")

        # 4. Check /api/test/switches
        r = await client.get("/api/test/switches")
        assert r.status_code == 200 and "switches" in r.json().get("details", {})
        print("4. /api/test/switches -> 200 OK")

        # 5. Check /api/test/mode/enter
        r = await client.post("/api/test/mode/enter")
        assert r.status_code == 200 and r.json().get("ok") is True
        print("5. /api/test/mode/enter -> 200 OK")

        # 6. Check /api/test/run/servo
        r = await client.post("/api/test/run/servo", json={"door": "can", "action": "open", "max_ms": 2000})
        assert r.status_code == 200 and r.json().get("ok") is True
        print("6. /api/test/run/servo -> 200 OK (limit reached)")

        # 7. Check /api/test/run/servo without force when already pressed -> refused
        r = await client.post("/api/test/run/servo", json={"door": "can", "action": "open", "force": False})
        data = r.json()
        assert data.get("ok") is False
        print(f"7. /api/test/run/servo (refused test): ok={data.get('ok')} msg={data.get('message')}")

        # 8. Check /api/test/stop
        r = await client.post("/api/test/stop")
        assert r.status_code == 200 and r.json().get("ok") is True
        print("8. /api/test/stop -> 200 OK")

        # 9. Check camera frame proxy
        r = await client.get("/api/test/camera/frame")
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and len(r.content) > 1000
        print(f"9. /api/test/camera/frame -> 200 OK (JPEG captured, len={len(r.content)})")

        # 10. Check run-all
        r = await client.post("/api/test/run-all")
        data = r.json()
        assert r.status_code == 200 and data.get("ok") is True
        print(f"10. /api/test/run-all -> 200 OK ({data.get('passed')}/{data.get('total_tests')} passed)")

        # 11. Check report download
        r = await client.get("/api/test/report/download/markdown")
        assert r.status_code == 200 and "# Smart Cart" in r.text
        print("11. /api/test/report/download/markdown -> 200 OK")

        # 12. Check report json download
        r = await client.get("/api/test/report/download/json")
        assert r.status_code == 200
        print("12. /api/test/report/download/json -> 200 OK")

if __name__ == "__main__":
    asyncio.run(run_tests())
