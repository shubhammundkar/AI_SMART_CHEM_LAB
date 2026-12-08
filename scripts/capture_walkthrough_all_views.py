"""
Final Full Walkthrough Verification Script.
Navigates across all 7 views of AI Smart Chem Lab:
1. Dashboard (aggregated live sensors & real telemetry trend)
2. 3D Digital Twin (WebGL canvas, 8 procedural stations, simulation controls)
3. Experiments (new recipe parameters, pre-run causal prediction, actual outcome evaluation)
4. Equipment (8 equipment stations, health scores, maintenance records)
5. AI Predictions (verified metrics, feature attribution, model metadata)
6. Safety Alerts (escalated and auto-resolved alert entries)
7. Reports (experiment, equipment, and compliance PDF/CSV generation)
Captures screenshots to reports/walkthrough_*.png.
"""
import asyncio
import base64
import json
import os
import subprocess
import time
import urllib.request
import websockets
from pathlib import Path

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
USER_DATA_DIR = Path(__file__).resolve().parent / "chrome_dev_profile_walkthrough"

PAGES = [
    ("dashboard", "walkthrough_dashboard.png"),
    ("digital-twin", "walkthrough_digital_twin_3d.png"),
    ("experiments", "walkthrough_experiments.png"),
    ("equipment", "walkthrough_equipment.png"),
    ("predictions", "walkthrough_ai_predictions.png"),
    ("alerts", "walkthrough_safety_alerts.png"),
    ("reports", "walkthrough_reports.png")
]

async def main():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

    chrome_proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        "--remote-debugging-port=9226",
        f"--user-data-dir={USER_DATA_DIR}",
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--use-gl=angle",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1440,900",
        "http://127.0.0.1:8000"
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    try:
        tabs = None
        for _ in range(25):
            try:
                time.sleep(0.5)
                with urllib.request.urlopen("http://127.0.0.1:9226/json/list", timeout=2) as resp:
                    tabs = json.loads(resp.read().decode())
                    if tabs:
                        break
            except Exception:
                pass

        if not tabs:
            raise RuntimeError("Chrome CDP did not become ready on port 9226.")

        target = [t for t in tabs if t.get("type") == "page"][0]
        ws_url = target["webSocketDebuggerUrl"]
        print("Connected to Chrome CDP:", ws_url)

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

            # Ensure login
            await send("Runtime.evaluate", {
                "expression": """
                    (async () => {
                        const token = localStorage.getItem('smartchem_token');
                        if (!token) {
                            await window.SmartChemAPI.auth.login({
                                username: 'admin',
                                password: 'Password@123'
                            });
                        }
                        return { ok: true };
                    })()
                """,
                "awaitPromise": True
            })

            # Walk through each page, wait for render, and capture screenshot
            for page_id, filename in PAGES:
                print(f"Navigating to page: {page_id}...")
                await send("Runtime.evaluate", {
                    "expression": f"""
                        (() => {{
                            if (typeof window.showPage === 'function') {{
                                window.showPage('{page_id}');
                            }}
                        }})()
                    """
                })
                # Allow DOM and 3D / charts to settle
                await asyncio.sleep(2.0)

                # Special action for digital twin: select EQ-LAB-02 to show live detail panel
                if page_id == "digital-twin":
                    await send("Runtime.evaluate", {
                        "expression": """
                            (() => {
                                if (window.DigitalTwinModule && window.DigitalTwinModule.selectObject) {
                                    window.DigitalTwinModule.selectObject('EQ-LAB-02');
                                }
                            })()
                        """
                    })
                    await asyncio.sleep(1.0)

                # Capture screenshot
                shot_res = await send("Page.captureScreenshot", {"format": "png"})
                png_bytes = base64.b64decode(shot_res["data"])
                out_path = REPORTS_DIR / filename
                with open(out_path, "wb") as f:
                    f.write(png_bytes)
                print(f"  -> Captured {out_path} ({len(png_bytes):,} bytes)")

        print("Full walkthrough screenshot capture completed successfully!")

    finally:
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=3)
        except Exception:
            chrome_proc.kill()

if __name__ == "__main__":
    asyncio.run(main())
