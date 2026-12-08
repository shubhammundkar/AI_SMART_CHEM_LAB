"""
Comprehensive real-browser verification for Phase 1 (Access and error handling)
using Google Chrome headless via Chrome DevTools Protocol (CDP).
Tests every mutating button across all views in both unauthenticated (401 error toasts)
and authenticated (success toasts) states.
"""

import asyncio
import json
import base64
import os
import subprocess
import time
from pathlib import Path
import httpx
import websockets

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
CHROME_PORT = 9222
USER_DATA_DIR = Path(r"C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB\temp_chrome_profile")
REPORTS_DIR = Path(r"C:\Users\yashh\OneDrive\Desktop\AI-SMART-CHEM-LAB\reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


class CDPBrowser:
    def __init__(self, port=9222):
        self.port = port
        self.process = None
        self.ws = None
        self.msg_id = 0

    def launch(self):
        USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
        cmd = [
            CHROME_PATH,
            f"--remote-debugging-port={self.port}",
            f"--user-data-dir={USER_DATA_DIR}",
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--window-size=1400,900"
        ]
        self.process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)

    async def connect(self):
        target_url = None
        for _ in range(25):
            try:
                async with httpx.AsyncClient() as client:
                    res = await client.get(f"http://127.0.0.1:{self.port}/json/list")
                    tabs = res.json()
                    if tabs:
                        target_url = tabs[0]["webSocketDebuggerUrl"]
                        break
            except Exception:
                await asyncio.sleep(0.5)

        if not target_url:
            raise RuntimeError("Could not connect to Chrome debugging target.")

        self.ws = await websockets.connect(target_url, max_size=100 * 1024 * 1024)
        await self.send("Page.enable")
        await self.send("Runtime.enable")
        await self.send("DOM.enable")

    async def send(self, method, params=None):
        self.msg_id += 1
        payload = {"id": self.msg_id, "method": method, "params": params or {}}
        await self.ws.send(json.dumps(payload))
        while True:
            raw = await self.ws.recv()
            resp = json.loads(raw)
            if resp.get("id") == self.msg_id:
                if "error" in resp:
                    raise RuntimeError(f"CDP error: {resp['error']}")
                return resp.get("result", {})

    async def evaluate(self, expression):
        res = await self.send("Runtime.evaluate", {
            "expression": expression,
            "returnByValue": True,
            "awaitPromise": True
        })
        val = res.get("result", {}).get("value")
        return val

    async def get_latest_toast(self):
        return await self.evaluate("""
            (() => {
                const toasts = Array.from(document.querySelectorAll('.toast:not(.toast-hiding) .toast-message'));
                if (toasts.length) return toasts[toasts.length - 1].textContent.trim();
                if (window.__toastHistory && window.__toastHistory.length) {
                    return window.__toastHistory[window.__toastHistory.length - 1].message;
                }
                return null;
            })()
        """)

    async def wait_for_toast(self, timeout=6.0):
        import time
        start = time.time()
        while time.time() - start < timeout:
            toast = await self.get_latest_toast()
            if toast:
                return toast
            await asyncio.sleep(0.3)
        return None

    async def clear_toasts(self):
        await self.evaluate("""
            document.querySelectorAll('.toast').forEach(t => t.remove());
            if (window.__toastHistory) window.__toastHistory = [];
        """)

    async def screenshot(self, filename):
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        data = base64.b64decode(res["data"])
        out_path = REPORTS_DIR / filename
        out_path.write_bytes(data)
        print(f"[Screenshot] Saved: {out_path}", flush=True)
        return out_path

    async def close(self):
        if self.ws:
            await self.ws.close()
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except Exception:
                self.process.kill()


async def run_phase1_verification():
    browser = CDPBrowser()
    browser.launch()
    results = {}

    try:
        await browser.connect()
        print("[CDP] Connected to headless Chrome.", flush=True)

        # 1. Navigate to frontend
        print("\n--- TEST 1: Initial Unauthenticated State ---", flush=True)
        await browser.send("Page.navigate", {"url": "http://127.0.0.1:8000/"})
        await asyncio.sleep(2)

        # Clear token to ensure clean unauthenticated baseline
        await browser.evaluate("localStorage.clear(); if(window.checkAuthState) window.checkAuthState();")
        await asyncio.sleep(1)

        topbar_signin_visible = await browser.evaluate("!!document.getElementById('topbar-login-btn')")
        print(f"Topbar Sign In button visible: {topbar_signin_visible}", flush=True)
        results["unauthenticated_signin_btn"] = topbar_signin_visible
        await browser.screenshot("phase1_01_unauthenticated_topbar.png")

        # 2. Mutating button: Digital Twin Inject Fault (Unauthenticated)
        print("\n--- TEST 2: Unauthenticated Digital Twin Inject Fault ---", flush=True)
        await browser.clear_toasts()
        await browser.evaluate("window.showPage('digital-twin');")
        await asyncio.sleep(1)
        await browser.evaluate("document.getElementById('sim-inject-fault-btn').click();")
        toast = await browser.wait_for_toast(5.0)
        login_modal_open = await browser.evaluate("""
            (() => {
                const m = document.getElementById('login-modal');
                return m ? window.getComputedStyle(m).display : 'none';
            })()
        """)
        print(f"Error toast: '{toast}'", flush=True)
        print(f"Login modal auto-opened: {login_modal_open}", flush=True)
        results["unauth_fault_inject_toast"] = toast
        results["unauth_login_modal_opened"] = (login_modal_open == "flex")
        await browser.screenshot("phase1_02_unauthenticated_fault_inject_toast.png")

        # Close login modal
        await browser.evaluate("window.closeLoginModal();")
        await asyncio.sleep(0.5)

        # 3. Mutating button: Digital Twin Step Tick (Unauthenticated)
        print("\n--- TEST 3: Unauthenticated Step Tick ---", flush=True)
        await browser.clear_toasts()
        await browser.evaluate("document.getElementById('sim-step-tick-btn').click();")
        toast = await browser.wait_for_toast(5.0)
        print(f"Step Tick error toast: '{toast}'", flush=True)
        results["unauth_step_tick_toast"] = toast
        await browser.evaluate("window.closeLoginModal();")
        await asyncio.sleep(0.5)

        # 4. Mutating button: Reports Generate Report (Unauthenticated)
        print("\n--- TEST 4: Unauthenticated Generate Report ---", flush=True)
        await browser.clear_toasts()
        await browser.evaluate("window.showPage('reports');")
        await asyncio.sleep(1)
        await browser.evaluate("document.getElementById('generate-report-btn').click();")
        toast = await browser.wait_for_toast(5.0)
        print(f"Generate Report error toast: '{toast}'", flush=True)
        results["unauth_report_generate_toast"] = toast
        await browser.screenshot("phase1_03_unauthenticated_report_generate_toast.png")
        await browser.evaluate("window.closeLoginModal();")
        await asyncio.sleep(0.5)

        # 5. Mutating button: Experiment Wizard Submit (Unauthenticated)
        print("\n--- TEST 5: Unauthenticated Create Experiment ---", flush=True)
        await browser.clear_toasts()
        await browser.evaluate("window.showPage('experiments');")
        await asyncio.sleep(1)
        await browser.evaluate("document.getElementById('new-experiment-btn').click();")
        await asyncio.sleep(0.5)
        # Run safety check to enable start button
        await browser.evaluate("document.getElementById('wizard-safety-check-btn').click();")
        await asyncio.sleep(0.5)
        await browser.evaluate("document.getElementById('wizard-start-btn').click();")
        toast = await browser.wait_for_toast(5.0)
        print(f"Create Experiment error toast: '{toast}'", flush=True)
        results["unauth_experiment_create_toast"] = toast
        await browser.screenshot("phase1_04_unauthenticated_experiment_create_toast.png")
        await browser.evaluate("document.getElementById('wizard-close-btn').click();")
        await asyncio.sleep(0.5)
        await browser.evaluate("window.closeLoginModal();")
        await asyncio.sleep(0.5)

        # 6. Test Login with Seeded Admin Credentials
        print("\n--- TEST 6: User Authentication (Login) ---", flush=True)
        await browser.clear_toasts()
        await browser.evaluate("window.showLoginModal();")
        await asyncio.sleep(0.5)
        login_res = await browser.evaluate("""
            (async () => {
                document.getElementById('login-username').value = 'admin';
                document.getElementById('login-password').value = 'Password@123';
                return await window.handleLoginSubmit();
            })()
        """)
        toast = await browser.wait_for_toast(5.0)
        token = await browser.evaluate("localStorage.getItem('smartchem_token');")
        current_username = await browser.evaluate("document.getElementById('topbar-username')?.textContent")
        current_role = await browser.evaluate("document.getElementById('topbar-user-role')?.textContent")
        logout_btn_visible = await browser.evaluate("!!document.getElementById('topbar-logout-btn')")

        print(f"Login toast: '{toast}'", flush=True)
        print(f"JWT Token stored: {bool(token and len(token) > 20)}", flush=True)
        print(f"Current User: {current_username} | Role: {current_role} | Logout button: {logout_btn_visible}", flush=True)
        results["login_toast"] = toast
        results["jwt_stored"] = bool(token and len(token) > 20)
        results["topbar_username"] = current_username
        results["topbar_role"] = current_role
        results["logout_btn_visible"] = logout_btn_visible
        await browser.screenshot("phase1_05_authenticated_topbar_dashboard.png")

        # 7. Authenticated Mutation: Generate Real Report
        print("\n--- TEST 7: Authenticated Report Generation ---", flush=True)
        await browser.clear_toasts()
        await browser.evaluate("window.showPage('reports');")
        await asyncio.sleep(1)
        await browser.evaluate("document.getElementById('generate-report-btn').click();")
        toast = await browser.wait_for_toast(6.0)
        await asyncio.sleep(1)

        preview_modal_open = await browser.evaluate("""
            (() => {
                const o = document.getElementById('report-preview-overlay');
                return o ? window.getComputedStyle(o).display : 'none';
            })()
        """)
        preview_report_id = await browser.evaluate("document.getElementById('preview-report-id')?.textContent")
        print(f"Report Generated toast: '{toast}'", flush=True)
        print(f"Preview modal open: {preview_modal_open} | Report ID: '{preview_report_id}'", flush=True)
        results["auth_report_generate_toast"] = toast
        results["report_preview_modal_open"] = (preview_modal_open == "flex")
        results["generated_report_id"] = preview_report_id
        await browser.screenshot("phase1_06_authenticated_report_preview.png")

        # Close report preview
        await browser.evaluate("document.getElementById('close-report-preview-btn')?.click();")
        await asyncio.sleep(0.5)

        # 8. Authenticated Mutation: Digital Twin Inject Fault & Clear Faults
        print("\n--- TEST 8: Authenticated Digital Twin Faults & Tick ---", flush=True)
        await browser.clear_toasts()
        await browser.evaluate("window.showPage('digital-twin');")
        await asyncio.sleep(1)
        await browser.evaluate("document.getElementById('sim-inject-fault-btn').click();")
        toast = await browser.wait_for_toast(5.0)
        print(f"Fault Injected toast: '{toast}'", flush=True)
        results["auth_inject_fault_toast"] = toast
        await browser.screenshot("phase1_07_authenticated_fault_inject.png")

        # Clear Faults
        await browser.clear_toasts()
        await browser.evaluate("document.getElementById('sim-clear-faults-btn').click();")
        toast = await browser.wait_for_toast(5.0)
        print(f"Faults Cleared toast: '{toast}'", flush=True)
        results["auth_clear_faults_toast"] = toast

        # Step Tick
        await browser.clear_toasts()
        await asyncio.sleep(1)
        await browser.evaluate("document.getElementById('sim-step-tick-btn').click();")
        toast = await browser.wait_for_toast(8.0)
        print(f"Step Tick toast: '{toast}'", flush=True)
        results["auth_step_tick_toast"] = toast

        # 9. Authenticated Mutation: Create Real Experiment
        print("\n--- TEST 9: Authenticated Experiment Creation ---", flush=True)
        await browser.clear_toasts()
        await browser.evaluate("window.showPage('experiments');")
        await asyncio.sleep(1)
        await browser.evaluate("document.getElementById('new-experiment-btn').click();")
        await asyncio.sleep(0.5)
        await browser.evaluate("""
            document.getElementById('wizard-exp-name').value = 'Phase 1 Integration Test Reaction';
            document.getElementById('wizard-safety-check-btn').click();
        """)
        await asyncio.sleep(0.5)
        submit_res = await browser.evaluate("""
            (async () => {
                try {
                    if (window.ExperimentModule && window.ExperimentModule.submitWizardExperiment) {
                        await window.ExperimentModule.submitWizardExperiment();
                        return { success: true };
                    } else {
                        document.getElementById('wizard-start-btn').click();
                        return { clicked: true };
                    }
                } catch (e) {
                    return { error: e.message };
                }
            })()
        """)
        print(f"Submit wizard result: {submit_res}", flush=True)
        toast = await browser.wait_for_toast(6.0)
        await asyncio.sleep(1)
        created_exp_id = await browser.evaluate("document.getElementById('exp-detail-id')?.textContent")
        created_exp_name = await browser.evaluate("document.getElementById('exp-detail-name')?.textContent")
        print(f"Experiment Created toast: '{toast}'", flush=True)
        print(f"Selected Experiment in UI: {created_exp_id} - '{created_exp_name}'", flush=True)
        results["auth_experiment_create_toast"] = toast
        results["created_experiment_id"] = created_exp_id
        results["created_experiment_name"] = created_exp_name
        await browser.screenshot("phase1_08_authenticated_experiment_created.png")

        # 10. Authenticated Mutation: Stop Experiment
        print("\n--- TEST 10: Authenticated Stop Experiment ---", flush=True)
        await browser.clear_toasts()
        await asyncio.sleep(1)
        stop_btn_exists = await browser.evaluate("!!document.getElementById('exp-stop-btn')")
        print(f"Stop button visible: {stop_btn_exists}", flush=True)
        if stop_btn_exists:
            await browser.evaluate("document.getElementById('exp-stop-btn').click();")
            toast = await browser.wait_for_toast(8.0)
            stopped_status = await browser.evaluate("document.getElementById('exp-detail-status')?.textContent?.trim()")
            print(f"Stop Experiment toast: '{toast}' | Status: '{stopped_status}'", flush=True)
            results["auth_stop_experiment_toast"] = toast
            results["stopped_experiment_status"] = stopped_status
        await browser.screenshot("phase1_08b_authenticated_experiment_stopped.png")

        # 11. Test Logout
        print("\n--- TEST 11: User Sign Out (Logout) ---", flush=True)
        await browser.clear_toasts()
        await browser.evaluate("window.handleLogout();")
        toast = await browser.wait_for_toast(5.0)
        token_after_logout = await browser.evaluate("localStorage.getItem('smartchem_token');")
        signin_after_logout = await browser.evaluate("!!document.getElementById('topbar-login-btn')")
        print(f"Token cleared: {token_after_logout is None}", flush=True)
        print(f"Sign In button restored: {signin_after_logout}", flush=True)
        print(f"Logout toast: '{toast}'", flush=True)
        results["token_cleared_on_logout"] = (token_after_logout is None)
        results["signin_restored_on_logout"] = signin_after_logout
        results["logout_toast"] = toast
        await browser.screenshot("phase1_09_logged_out.png")

        # Write results json
        summary_path = REPORTS_DIR / "phase1_verification_results.json"
        summary_path.write_text(json.dumps(results, indent=2))
        print(f"\n[Verification Summary] Saved to {summary_path}", flush=True)
        print(json.dumps(results, indent=2), flush=True)

    finally:
        await browser.close()
        print("[CDP] Browser session closed.", flush=True)


if __name__ == "__main__":
    asyncio.run(run_phase1_verification())
