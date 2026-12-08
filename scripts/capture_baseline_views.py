"""
Script to launch Chrome headless, log in, navigate all 7 views, and capture baseline screenshots.
"""
import asyncio
import json
import os
import subprocess
import time
import urllib.request
import websockets
import base64
from pathlib import Path

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
USER_DATA_DIR = Path(__file__).resolve().parent / "chrome_dev_profile"

async def main():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Launch Chrome headless with remote debugging
    chrome_proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        "--remote-debugging-port=9222",
        f"--user-data-dir={USER_DATA_DIR}",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1400,900",
        "http://127.0.0.1:8000"
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    try:
        # Wait for CDP to become ready
        tabs = None
        for _ in range(20):
            try:
                time.sleep(0.5)
                with urllib.request.urlopen("http://127.0.0.1:9222/json/list", timeout=2) as resp:
                    tabs = json.loads(resp.read().decode())
                    if tabs:
                        break
            except Exception:
                pass

        if not tabs:
            raise RuntimeError("Chrome CDP did not become ready.")

        target = [t for t in tabs if t.get("type") == "page"][0]
        ws_url = target["webSocketDebuggerUrl"]
        print("Connected to Chrome:", ws_url)

        async with websockets.connect(ws_url) as ws:
            msg_id = 1
            async def send(method, params=None):
                nonlocal msg_id
                m = {"id": msg_id, "method": method, "params": params or {}}
                msg_id += 1
                await ws.send(json.dumps(m))
                while True:
                    r = json.loads(await ws.recv())
                    if r.get("id") == m["id"]:
                        return r.get("result", {})

            await asyncio.sleep(2)

            # Login via SmartChemAPI
            res = await send("Runtime.evaluate", {
                "expression": """
                    (async () => {
                        const loginRes = await window.SmartChemAPI.auth.login({
                            username: 'admin',
                            password: 'Password@123'
                        });
                        return { loginRes, token: localStorage.getItem('smartchem_token') };
                    })()
                """,
                "awaitPromise": True,
                "returnByValue": True
            })
            print("Login response:", res.get("result", {}).get("value"))

            # Click through each page and screenshot
            pages = ["dashboard", "digital-twin", "experiments", "equipment", "predictions", "alerts", "reports"]
            for page in pages:
                await send("Runtime.evaluate", {"expression": f'window.showPage("{page}");'})
                await asyncio.sleep(1.2)
                shot = await send("Page.captureScreenshot", {"format": "png"})
                data = base64.b64decode(shot["data"])
                out_file = REPORTS_DIR / f"baseline_{page}.png"
                with open(out_file, "wb") as f:
                    f.write(data)
                print(f"Captured {out_file.name} ({len(data)} bytes)")

    finally:
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=3)
        except Exception:
            chrome_proc.kill()

if __name__ == "__main__":
    asyncio.run(main())
