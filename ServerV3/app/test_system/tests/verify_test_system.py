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
        assert r.status_code == 200 and ("Smart Cart" in r.text or "السلال الذكية" in r.text or "root" in r.text), "Dashboard not served"
        print("2. /test HTML -> 200 OK")

        # 3. Check /api/test/devices
        r = await client.get("/api/test/devices")
        data = r.json()
        assert r.status_code == 200 and data.get("simulator_mode") is False
        print("3. /api/test/devices -> 200 OK (real hardware mode confirmed)")

        # 4. Check wizard target
        r = await client.post("/api/test/wizard/target", json={"switch": "door1_open"})
        assert r.status_code == 200 and r.json().get("ok") is True
        print("4. /api/test/wizard/target -> 200 OK")

        # 5. Check report download
        r = await client.get("/api/test/report/download/markdown")
        assert r.status_code == 200 and "# Smart Cart" in r.text
        print("5. /api/test/report/download/markdown -> 200 OK")

        # 6. Check report json download
        r = await client.get("/api/test/report/download/json")
        assert r.status_code == 200
        print("6. /api/test/report/download/json -> 200 OK")

        print("\nAll Hardware Test API route baseline checks PASSED.")

if __name__ == "__main__":
    asyncio.run(run_tests())
