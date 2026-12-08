"""
Verification script for Phase 3: Safety Alerts & Simulation Controls.
Verifies Simulation Controls panel UI, fault injection on EQ-LAB-02,
alert appearance and severity in the Alerts UI, and auto-resolution after 5 normal ticks.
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
USER_DATA_DIR = Path(__file__).resolve().parent / "chrome_dev_profile_phase3"

async def main():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

    chrome_proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        "--remote-debugging-port=9224",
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
                with urllib.request.urlopen("http://127.0.0.1:9224/json/list", timeout=2) as resp:
                    tabs = json.loads(resp.read().decode())
                    if tabs:
                        break
            except Exception:
                pass

        if not tabs:
            raise RuntimeError("Chrome CDP did not become ready on port 9224.")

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

            # Log in and open Digital Twin page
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
            print("Login and navigate to digital-twin:", login_eval)
            await asyncio.sleep(2)

            # Verify Simulation Controls panel elements
            sim_controls_eval = await send("Runtime.evaluate", {
                "expression": """
                    (() => {
                        const stationSel = document.getElementById('sim-target-station');
                        const faultSel = document.getElementById('sim-fault-type');
                        const btnInject = document.getElementById('btn-inject-fault');
                        const btnClear = document.getElementById('btn-clear-faults');
                        const btnStep = document.getElementById('btn-step-tick');
                        return {
                            hasStationSel: !!stationSel,
                            stationOptions: stationSel ? stationSel.options.length : 0,
                            hasFaultSel: !!faultSel,
                            faultOptions: faultSel ? faultSel.options.length : 0,
                            hasBtnInject: !!btnInject,
                            hasBtnClear: !!btnClear,
                            hasBtnStep: !!btnStep
                        };
                    })()
                """,
                "returnByValue": True
            })
            print("Simulation Controls Panel Status:", sim_controls_eval.get("value"))

            # Inject COMBINED_THERMAL_RUNAWAY on EQ-LAB-02 and advance tick
            inject_eval = await send("Runtime.evaluate", {
                "expression": """
                    (async () => {
                        const stationSel = document.getElementById('sim-target-station');
                        const faultSel = document.getElementById('sim-fault-type');
                        const btnInject = document.getElementById('btn-inject-fault');
                        const btnStep = document.getElementById('btn-step-tick');
                        
                        if (stationSel) stationSel.value = 'EQ-LAB-02';
                        if (faultSel) faultSel.value = 'COMBINED_THERMAL_RUNAWAY';
                        if (btnInject) btnInject.click();
                        await new Promise(r => setTimeout(r, 600));
                        if (btnStep) btnStep.click();
                        await new Promise(r => setTimeout(r, 1000));
                        return { injected: true };
                    })()
                """,
                "awaitPromise": True,
                "returnByValue": True
            })
            print("Inject fault & step tick result:", inject_eval.get("value"))
            await asyncio.sleep(1.5)

            # Navigate to Alerts page to inspect the triggered alert
            await send("Runtime.evaluate", {
                "expression": """
                    (() => {
                        if (typeof window.showPage === 'function') {
                            window.showPage('alerts');
                        }
                    })()
                """
            })
            await asyncio.sleep(2)

            # Check alerts list
            alerts_eval = await send("Runtime.evaluate", {
                "expression": """
                    (() => {
                        const rows = Array.from(document.querySelectorAll('#alerts-table-body tr, .alert-card, #alerts-container tr'));
                        const texts = rows.map(r => r.innerText.trim());
                        const eq2Alerts = texts.filter(t => t.includes('EQ-LAB-02'));
                        return {
                            totalRows: rows.length,
                            eq2Alerts: eq2Alerts.slice(0, 3)
                        };
                    })()
                """,
                "returnByValue": True
            })
            print("Alerts UI status:", alerts_eval.get("value"))

            # Capture screenshot of Alerts page showing active escalated alert
            screenshot_res = await send("Page.captureScreenshot", {"format": "png"})
            png_bytes = base64.b64decode(screenshot_res["data"])
            shot_path = REPORTS_DIR / "phase3_alert_escalation_and_autoresolve.png"
            with open(shot_path, "wb") as f:
                f.write(png_bytes)
            print(f"Captured screenshot to: {shot_path}")

            # Now clear faults and advance 5 ticks to test auto-resolution
            autoresolve_eval = await send("Runtime.evaluate", {
                "expression": """
                    (async () => {
                        await window.SmartChemAPI.laboratory.clearFaults();
                        for (let i = 0; i < 5; i++) {
                            await window.SmartChemAPI.laboratory.advanceTick();
                            await new Promise(r => setTimeout(r, 200));
                        }
                        // Refresh alerts view
                        if (typeof window.loadAlerts === 'function') {
                            await window.loadAlerts();
                        }
                        const alerts = await window.SmartChemAPI.alerts.list({ limit: 10 });
                        const eq2Resolved = alerts.filter(a => a.equipment_id === 'EQ-LAB-02' && a.status === 'Resolved');
                        return {
                            resolvedCount: eq2Resolved.length,
                            sampleResolved: eq2Resolved.slice(0, 2)
                        };
                    })()
                """,
                "awaitPromise": True,
                "returnByValue": True
            })
            print("Auto-resolution evaluation result:", autoresolve_eval.get("value"))

    finally:
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=3)
        except Exception:
            chrome_proc.kill()

if __name__ == "__main__":
    asyncio.run(main())
