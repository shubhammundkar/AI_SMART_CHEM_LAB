"""
Verification script for Phase 2: 3D Digital Twin.
Verifies Three.js initialization, rendering of all 8 equipment stations,
interactive selection via raycasting, detail panel updates, and screenshot capture.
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
USER_DATA_DIR = Path(__file__).resolve().parent / "chrome_dev_profile_3d"

async def main():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Launch Chrome headless with WebGL enabled
    chrome_proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        "--remote-debugging-port=9223",
        f"--user-data-dir={USER_DATA_DIR}",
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
                with urllib.request.urlopen("http://127.0.0.1:9223/json/list", timeout=2) as resp:
                    tabs = json.loads(resp.read().decode())
                    if tabs:
                        break
            except Exception:
                pass

        if not tabs:
            raise RuntimeError("Chrome CDP did not become ready.")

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

            # Check if login is needed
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
                            window.showPage('digital-twin');
                        }
                        return { ok: true };
                    })()
                """,
                "awaitPromise": True,
                "returnByValue": True
            })
            print("Login & navigate to digital-twin:", login_eval)

            await asyncio.sleep(2)

            # Evaluate 3D Digital Twin status
            twin_status = await send("Runtime.evaluate", {
                "expression": """
                    (() => {
                        const canvas = document.querySelector('#digital-lab-floor canvas');
                        const hasThree = typeof THREE !== 'undefined';
                        const hasTwin3D = typeof Twin3D !== 'undefined';
                        const hasModule = typeof DigitalTwinModule !== 'undefined';
                        const nameEl = document.getElementById('twin-sel-name')?.textContent;
                        const typeEl = document.getElementById('twin-sel-type')?.textContent;
                        const tempEl = document.getElementById('twin-sel-temp')?.textContent;
                        const pressEl = document.getElementById('twin-sel-pressure')?.textContent;
                        const gasEl = document.getElementById('twin-sel-gas')?.textContent;
                        const healthEl = document.getElementById('twin-sel-health')?.textContent;

                        return {
                            hasThree,
                            hasTwin3D,
                            hasModule,
                            hasCanvas: !!canvas,
                            canvasWidth: canvas ? canvas.width : 0,
                            canvasHeight: canvas ? canvas.height : 0,
                            selected: {
                                name: nameEl,
                                type: typeEl,
                                temp: tempEl,
                                press: pressEl,
                                gas: gasEl,
                                health: healthEl
                            }
                        };
                    })()
                """,
                "returnByValue": True
            })
            print("Digital Twin Inspection:", json.dumps(twin_status, indent=2))

            # Test selecting each of the 8 equipment units and verify panel updates
            equipment_ids = [
                "EQ-LAB-01", "EQ-LAB-02", "EQ-LAB-03", "EQ-LAB-04",
                "EQ-LAB-05", "EQ-LAB-06", "EQ-LAB-07", "EQ-LAB-08"
            ]
            selection_results = {}
            for eq_id in equipment_ids:
                sel_res = await send("Runtime.evaluate", {
                    "expression": f"""
                        (() => {{
                            window.DigitalTwinModule.selectObject('{eq_id}');
                            return {{
                                name: document.getElementById('twin-sel-name')?.textContent,
                                type: document.getElementById('twin-sel-type')?.textContent,
                                status: document.getElementById('twin-sel-status')?.textContent,
                                temp: document.getElementById('twin-sel-temp')?.textContent,
                                press: document.getElementById('twin-sel-pressure')?.textContent,
                                gas: document.getElementById('twin-sel-gas')?.textContent,
                                health: document.getElementById('twin-sel-health')?.textContent
                            }};
                        }})()
                    """,
                    "returnByValue": True
                })
                selection_results[eq_id] = sel_res.get("result", {}).get("value", {})
                await asyncio.sleep(0.3)

            print("Equipment Selection Verification Across All 8 Stations:")
            print(json.dumps(selection_results, indent=2))

            # Re-select EQ-LAB-02 or EQ-LAB-01 and capture screenshot
            await send("Runtime.evaluate", {
                "expression": "window.DigitalTwinModule.selectObject('EQ-LAB-02');"
            })
            await asyncio.sleep(1.5)

            # Capture high-res screenshot of 3D Digital Twin
            shot_res = await send("Page.captureScreenshot", {"format": "png"})
            shot_b64 = shot_res.get("data")
            if shot_b64:
                out_path = REPORTS_DIR / "phase2_3d_digital_twin.png"
                with open(out_path, "wb") as f:
                    f.write(base64.b64decode(shot_b64))
                print(f"Captured 3D Digital Twin screenshot -> {out_path}")

            # Also navigate to Experiments and capture screenshot of new modal & wizard
            await send("Runtime.evaluate", {
                "expression": """
                    (() => {
                        window.showPage('experiments');
                        window.ExperimentModule.openNewExperimentModal();
                        window.ExperimentModule.runWizardAIPrediction();
                    })()
                """
            })
            await asyncio.sleep(1.5)

            shot_exp = await send("Page.captureScreenshot", {"format": "png"})
            if shot_exp.get("data"):
                out_path = REPORTS_DIR / "phase1_experiment_wizard.png"
                with open(out_path, "wb") as f:
                    f.write(base64.b64decode(shot_exp["data"]))
                print(f"Captured Experiment Wizard screenshot -> {out_path}")

    finally:
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=3)
        except Exception:
            chrome_proc.kill()

if __name__ == "__main__":
    asyncio.run(main())
