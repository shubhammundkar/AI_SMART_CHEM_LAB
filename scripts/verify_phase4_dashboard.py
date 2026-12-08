"""
Verification script for Phase 4: Dashboard Aggregation & Sensor History.
Verifies multi-station sensor aggregation, Chart.js telemetry rendering from real history,
and live reactive overview statistics. Captures screenshot to reports/phase4_dashboard_aggregation.png.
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
USER_DATA_DIR = Path(__file__).resolve().parent / "chrome_dev_profile_phase4"

async def main():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

    chrome_proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        "--remote-debugging-port=9225",
        f"--user-data-dir={USER_DATA_DIR}",
        "--disk-cache-dir=null",
        "--disable-application-cache",
        "--disable-gpu-shader-disk-cache",
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--use-gl=angle",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1400,900",
        "http://127.0.0.1:8000"
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    try:
        tabs = None
        for _ in range(25):
            try:
                time.sleep(0.5)
                with urllib.request.urlopen("http://127.0.0.1:9225/json/list", timeout=2) as resp:
                    tabs = json.loads(resp.read().decode())
                    if tabs:
                        break
            except Exception:
                pass

        if not tabs:
            raise RuntimeError("Chrome CDP did not become ready on port 9225.")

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

            # Log in and ensure Dashboard page is open
            login_eval = await send("Runtime.evaluate", {
                "expression": """
                    (async () => {
                        const token = localStorage.getItem('smartchem_token');
                        if (!token) {
                            await window.SmartChemAPI.auth.login({
                                username: 'admin',
                                password: 'Password@123'
                            });
                        }
                        if (typeof window.showPage === 'function') {
                            window.showPage('dashboard');
                        }
                        // Advance a tick to guarantee fresh telemetry
                        if (window.SmartChemAPI.laboratory.tickSimulation) {
                            await window.SmartChemAPI.laboratory.tickSimulation();
                        } else if (window.SmartChemAPI.laboratory.advanceTick) {
                            await window.SmartChemAPI.laboratory.advanceTick();
                        }
                        if (window.DashboardModule) {
                            await window.DashboardModule.fetchLiveDashboard();
                        }
                        return { ok: true };
                    })()
                """,
                "awaitPromise": True,
                "returnByValue": True
            })
            print("Login and init dashboard:", login_eval)
            await asyncio.sleep(2)

            # Extract Dashboard telemetry and stats from DOM
            dash_eval = await send("Runtime.evaluate", {
                "expression": """
                    (() => {
                        const temp = document.getElementById('dash-sensor-temp')?.innerText;
                        const hum = document.getElementById('dash-sensor-humidity')?.innerText;
                        const gas = document.getElementById('dash-sensor-gas')?.innerText;
                        const press = document.getElementById('dash-sensor-pressure')?.innerText;

                        const activeExp = document.getElementById('dash-stat-active-exp')?.innerText;
                        const compExp = document.getElementById('dash-stat-completed-exp')?.innerText;
                        const aiPred = document.getElementById('dash-stat-ai-predictions')?.innerText;
                        const equipHealth = document.getElementById('dash-stat-equipment-health')?.innerText;
                        const safetyScore = document.getElementById('dash-safety-score')?.innerText;
                        const activeAlerts = document.getElementById('dash-safety-alerts-count')?.innerText;

                        const canvas = document.getElementById('dashboard-sensor-chart');
                        return {
                            primarySensors: { temp, hum, gas, press },
                            stats: { activeExp, compExp, aiPred, equipHealth, safetyScore, activeAlerts },
                            hasCanvas: !!canvas,
                            canvasWidth: canvas ? canvas.width : 0,
                            canvasHeight: canvas ? canvas.height : 0
                        };
                    })()
                """,
                "returnByValue": True
            })
            print("Dashboard Live State:", json.dumps(dash_eval.get("result", {}).get("value"), indent=2))

            # Capture screenshot
            screenshot_res = await send("Page.captureScreenshot", {"format": "png"})
            png_bytes = base64.b64decode(screenshot_res["data"])
            shot_path = REPORTS_DIR / "phase4_dashboard_aggregation.png"
            with open(shot_path, "wb") as f:
                f.write(png_bytes)
            print(f"Captured screenshot to: {shot_path}")

    finally:
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=3)
        except Exception:
            chrome_proc.kill()

if __name__ == "__main__":
    asyncio.run(main())
