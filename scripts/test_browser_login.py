import asyncio
import httpx
import websockets
import json
import subprocess
import time
from pathlib import Path

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
TEMP_DIR = Path("temp_p1")
TEMP_DIR.mkdir(exist_ok=True)

proc = subprocess.Popen([
    CHROME_PATH,
    "--remote-debugging-port=9224",
    "--headless=new",
    "--disable-gpu",
    f"--user-data-dir={TEMP_DIR}"
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

async def test():
    try:
        target_url = None
        for _ in range(20):
            try:
                async with httpx.AsyncClient() as client:
                    res = (await client.get("http://127.0.0.1:9224/json/list")).json()
                    if res:
                        target_url = res[0]["webSocketDebuggerUrl"]
                        break
            except Exception:
                await asyncio.sleep(0.5)

        if not target_url:
            print("Failed to get target url")
            return

        ws = await websockets.connect(target_url)
        
        # Navigate
        await ws.send(json.dumps({"id": 1, "method": "Page.navigate", "params": {"url": "http://127.0.0.1:8000/"}}))
        await asyncio.sleep(2)
        
        # Call login API directly
        expr = """
        (async () => {
            try {
                const res = await window.SmartChemAPI.auth.login({ username: "admin", password: "Password@123" });
                return { success: true, res: res, token: localStorage.getItem('smartchem_token') };
            } catch (err) {
                return { success: false, error: err.message };
            }
        })()
        """
        await ws.send(json.dumps({
            "id": 2,
            "method": "Runtime.evaluate",
            "params": {"expression": expr, "awaitPromise": True, "returnByValue": True}
        }))
        while True:
            m = json.loads(await ws.recv())
            if m.get("id") == 2:
                print("Direct Login eval result:", json.dumps(m, indent=2))
                break

        # Test submit via UI form
        expr_form = """
        (async () => {
            try {
                localStorage.clear();
                window.showLoginModal();
                document.getElementById('login-username').value = 'admin';
                document.getElementById('login-password').value = 'Password@123';
                const form = document.getElementById('login-form');
                form.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
                await new Promise(r => setTimeout(r, 1000));
                return {
                    token: localStorage.getItem('smartchem_token'),
                    userEl: document.getElementById('topbar-username')?.textContent,
                    modalDisplay: window.getComputedStyle(document.getElementById('login-modal')).display
                };
            } catch (e) {
                return { error: e.message };
            }
        })()
        """
        await ws.send(json.dumps({
            "id": 3,
            "method": "Runtime.evaluate",
            "params": {"expression": expr_form, "awaitPromise": True, "returnByValue": True}
        }))
        while True:
            m = json.loads(await ws.recv())
            if m.get("id") == 3:
                print("Form Submit eval result:", json.dumps(m, indent=2))
                break
                
        await ws.close()
    finally:
        proc.terminate()

asyncio.run(test())
