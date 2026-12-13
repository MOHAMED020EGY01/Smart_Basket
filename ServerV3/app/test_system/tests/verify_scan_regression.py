import asyncio
import sys
from pathlib import Path

# Add ServerV3 root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import httpx
from main import app

async def test_scan_contract():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Dummy jpeg image (1x1 red pixel)
        jpeg_bytes = (
            b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00"
            b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08"
            b"\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e"
            b"\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342"
            b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x1f"
            b"\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00"
            b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff\xda\x00\x08\x01\x01"
            b"\x00\x00?\x00\xbf\x00\xff\xd9"
        )
        r = await client.post("/scan", content=jpeg_bytes, headers={"Content-Type": "image/jpeg"})
        assert r.status_code == 200
        data = r.json()
        assert "class" in data and "confidence" in data
        print(f"POST /scan regression verified! class={data['class']} conf={data['confidence']}")

if __name__ == "__main__":
    asyncio.run(test_scan_contract())
