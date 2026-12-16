"""Install into a temporary directory and exercise the packaged app, then uninstall."""
import asyncio
import os
from pathlib import Path
import subprocess
import tempfile

import aiohttp

URL = "http://127.0.0.1:8765"
FLAGS = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]


async def verify(process):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
        for _ in range(60):
            if process.poll() is not None:
                raise RuntimeError(f"Monitor exited early with {process.returncode}")
            try:
                async with session.get(URL) as response:
                    assert "VAY Monitor" in await response.text()
                break
            except aiohttp.ClientConnectionError:
                await asyncio.sleep(0.5)
        else:
            raise TimeoutError("Dashboard did not start")
        for asset in ("app.js", "style.css", "react.js", "react-dom.js"):
            async with session.get(f"{URL}/{asset}") as response:
                response.raise_for_status()
                assert await response.read()
        async with session.ws_connect(URL + "/live", origin=URL) as socket:
            data = await socket.receive_json(timeout=10)
            assert data["recording"] and data["per_cpu"]
        async with session.get(URL + "/history?seconds=900", headers={"X-VAY": "history"}) as response:
            assert await response.json()


def smoke():
    installer = Path("dist/VAY-Monitor-0.3.0-Setup-x64.exe").resolve()
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp) / "VAY Monitor"
        subprocess.run([installer, *FLAGS, f"/DIR={folder}"], check=True, timeout=90)
        exe = folder / "VAYMonitor.exe"
        try:
            env = dict(os.environ, LOCALAPPDATA=temp)
            process = subprocess.Popen([exe, "--no-browser"], cwd=temp, env=env)
            try:
                asyncio.run(verify(process))
                assert (Path(temp) / "VAY Monitor Data" / "metrics.sqlite3").exists()
            finally:
                process.terminate()
                process.wait(timeout=20)
        finally:
            subprocess.run([folder / "unins000.exe", *FLAGS], check=True, timeout=90)
        assert not exe.exists()
        print("Install, assets, stream, history and uninstall passed")


if __name__ == "__main__":
    smoke()
