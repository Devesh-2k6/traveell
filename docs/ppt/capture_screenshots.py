"""Capture real screenshots of the running VoyageGuard web app using headless Edge/Chrome CDP."""

import asyncio
import base64
import json
import subprocess
import tempfile
import time
from pathlib import Path

import httpx
import websockets

OUT_DIR = Path("docs/ppt/screenshots")
BASE_URL = "http://127.0.0.1:8000"


def find_browser() -> str:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    raise FileNotFoundError("Neither Edge nor Chrome found")


async def cdp_call(ws, msg_id: int, method: str, params: dict | None = None) -> dict:
    await ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
    while True:
        raw = await ws.recv()
        data = json.loads(raw)
        if data.get("id") == msg_id:
            return data.get("result", {})


async def capture_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    browser_exe = find_browser()
    user_data = tempfile.mkdtemp(prefix="vg_cdp_")
    port = 9229

    proc = subprocess.Popen(
        [
            browser_exe,
            "--headless=new",
            f"--remote-debugging-port={port}",
            f"--user-data-dir={user_data}",
            "--window-size=1280,800",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        # Wait for CDP endpoint
        client = httpx.Client(trust_env=False, timeout=5.0)
        ws_url = None
        for _ in range(30):
            try:
                tabs = client.get(f"http://127.0.0.1:{port}/json").json()
                if tabs:
                    ws_url = tabs[0]["webSocketDebuggerUrl"]
                    break
            except Exception:
                await asyncio.sleep(0.3)
        if not ws_url:
            raise RuntimeError("Could not connect to headless browser CDP")

        async with websockets.connect(ws_url, max_size=50_000_000, proxy=None) as ws:
            print("Connected to CDP:", ws_url, flush=True)
            mid = 1
            await cdp_call(ws, mid, "Page.enable"); mid += 1
            await cdp_call(ws, mid, "Network.enable"); mid += 1
            await cdp_call(ws, mid, "Emulation.setDeviceMetricsOverride", {
                "width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False
            }); mid += 1

            async def snap(url_path: str, filename: str, wait_sec: float = 1.2) -> None:
                nonlocal mid
                await cdp_call(ws, mid, "Page.navigate", {"url": f"{BASE_URL}{url_path}"}); mid += 1
                await asyncio.sleep(wait_sec)
                res = await cdp_call(ws, mid, "Page.captureScreenshot", {"format": "png"}); mid += 1
                (OUT_DIR / filename).write_bytes(base64.b64decode(res["data"]))
                print(f"Captured {filename}")

            async def login_via_api(email: str, password: str) -> None:
                nonlocal mid
                resp = client.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password})
                token = resp.json()["access_token"]
                await cdp_call(ws, mid, "Network.setCookie", {
                    "name": "access_token",
                    "value": token,
                    "domain": "127.0.0.1",
                    "path": "/",
                    "httpOnly": True,
                }); mid += 1

            # 1. Public pages
            await snap("/login", "01_login.png")
            await snap("/destinations", "02_destinations.png", 1.5)
            await snap("/destinations/1", "03_destination_detail.png", 1.2)

            # 2. Traveller pages (Alice)
            await login_via_api("alice@example.com", "password123")
            await snap("/dashboard", "04_dashboard.png", 1.2)
            await snap("/trips/1", "05_trip_itinerary.png", 1.2)
            await snap("/bookings", "06_bookings.png", 1.2)
            await snap("/alerts", "07_alerts.png", 1.2)
            await snap("/expenses?trip_id=1", "08_expenses.png", 1.5)

            # 3. Admin page
            await login_via_api("admin@voyageguard.com", "admin123")
            await snap("/admin", "09_admin.png", 1.5)
    finally:
        proc.terminate()


if __name__ == "__main__":
    asyncio.run(capture_all())
