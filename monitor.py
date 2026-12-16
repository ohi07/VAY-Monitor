from concurrent.futures import ThreadPoolExecutor
import asyncio
import logging
import os
import platform
import sqlite3
import sys
import webbrowser
import time
from pathlib import Path

import psutil
from aiohttp import web

import history
import sensors

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1:8765"


def rate(current, previous, elapsed):
    return max(0, current - previous) / elapsed if elapsed > 0 else 0


def io_rates(previous, current, elapsed):
    if previous is None or current is None or elapsed <= 0:
        return None, None
    return (rate(current.read_bytes, previous.read_bytes, elapsed),
            rate(current.write_bytes, previous.write_bytes, elapsed))


def sample(previous):
    now = time.monotonic()
    net = psutil.net_io_counters()
    try:
        io = psutil.disk_io_counters()
    except (OSError, psutil.Error, RuntimeError):
        io = None
    start, old_net, old_io = previous or (now, None, None)
    read, write = io_rates(old_io, io, now - start)
    connected = net is not None and old_net is not None
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage(ROOT.anchor)
    tasks = []
    for proc in psutil.process_iter(["name", "memory_info"]):
        info = proc.info
        if info["memory_info"]:
            tasks.append([info["name"] or "Unknown", proc.pid, info["memory_info"].rss])
    return (now, net, io), dict(
        per_cpu=psutil.cpu_percent(percpu=True), read=read, write=write,
        host=platform.node(), os=platform.system(), cores=psutil.cpu_count(),
        uptime=int(time.time() - psutil.boot_time()), cpu=psutil.cpu_percent(),
        ram=ram.percent, memory=ram.total, available=ram.available,
        disk=disk.percent, storage=disk.total, free=disk.free,
        down=rate(net.bytes_recv, old_net.bytes_recv, now - start) if connected else 0,
        up=rate(net.bytes_sent, old_net.bytes_sent, now - start) if connected else 0,
        tasks=sorted(tasks, key=lambda row: -row[2])[:50],
    )


clients = web.AppKey("clients", set)
database = web.AppKey("database", Path)
hardware = web.AppKey("hardware", dict)
recording = web.AppKey("recording", dict)


async def poll_hardware(app):
    while True:
        try:
            devices, temp = await asyncio.gather(
                asyncio.to_thread(sensors.nvidia), asyncio.to_thread(sensors.cpu_temperature))
            app[hardware].update(gpus=devices, cpu_temp=temp)
        except Exception:
            logging.exception("Hardware sensors unavailable")
            app[hardware].update(gpus=[], cpu_temp=None)
        await asyncio.sleep(3)


async def poll_drives(app):
    while True:
        try:
            app[hardware]["drives"] = await asyncio.to_thread(sensors.drive_health)
        except Exception:
            logging.exception("Drive status unavailable")
            app[hardware]["drives"] = []
        await asyncio.sleep(60)


async def collect(app, pool):
    previous = None
    last_slot = None
    while True:
        try:
            previous, data = await asyncio.get_running_loop().run_in_executor(pool, sample, previous)
        except (OSError, psutil.Error):
            logging.exception("Skipping sample")
            await asyncio.sleep(1)
            continue
        data.update(app[hardware])
        data["ts"] = int(time.time())
        for field, key in (("gpu", "load"), ("gpu_temp", "temp"),
                           ("gpu_watts", "watts"), ("gpu_fan", "fan")):
            data[field] = max((g[key] for g in data["gpus"] if g.get(key) is not None), default=None)
        slot = data["ts"] // 5
        if slot != last_slot:
            try:
                # Drain any pending write when the sampler pool shuts down.
                await asyncio.get_running_loop().run_in_executor(
                    pool, history.save, app[database], data
                )
                app[recording]["ok"] = True
            except sqlite3.Error:
                logging.exception("History unavailable")
                app[recording]["ok"] = False
            last_slot = slot
        data["recording"] = app[recording]["ok"]
        for queue in tuple(app[clients]):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(data)
        await asyncio.sleep(1)


async def lifetime(app):
    with ThreadPoolExecutor(max_workers=1) as pool:
        workers = [asyncio.create_task(task) for task in
                   (poll_hardware(app), poll_drives(app), collect(app, pool))]
        yield
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        await asyncio.to_thread(pool.shutdown)


async def timeline(request):
    if request.host != HOST or request.headers.get("X-VAY") != "history":
        raise web.HTTPForbidden()
    window = request.query.get("seconds")
    if window not in ("900", "86400"):
        raise web.HTTPBadRequest()
    try:
        rows = await asyncio.to_thread(history.read, request.app[database], int(window), int(time.time()))
    except sqlite3.Error:
        raise web.HTTPServiceUnavailable()
    return web.json_response(rows, headers={"Cache-Control": "no-store"})


async def stream(request):
    if request.host != HOST or request.headers.get("Origin") != "http://" + HOST:
        raise web.HTTPForbidden()
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    queue = asyncio.Queue(maxsize=1)
    request.app[clients].add(queue)

    async def send():
        while not ws.closed:
            try:
                await ws.send_json(await asyncio.wait_for(queue.get(), 10))
            except asyncio.TimeoutError:
                await ws.close()
                return

    sender = asyncio.create_task(send())
    try:
        async for message in ws:
            break
    finally:
        sender.cancel()
        await asyncio.gather(sender, return_exceptions=True)
        request.app[clients].discard(queue)
    return ws


def app(path=ROOT / "metrics.sqlite3"):
    server = web.Application()
    server[clients] = set()
    server[database] = path
    server[hardware] = {"gpus": [], "cpu_temp": None, "drives": []}
    server[recording] = {"ok": False}
    server.router.add_get("/history", timeline)
    server.cleanup_ctx.append(lifetime)
    server.router.add_get("/live", stream)
    files = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
    for lib in ("react", "react-dom"):
        files[f"/{lib}.js"] = f"node_modules/{lib}/umd/{lib}.production.min.js"

    async def asset(request):
        return web.FileResponse(ROOT / files[request.path])

    for path in files:
        server.router.add_get(path, asset)
    return server


def main():
    path = ROOT / "metrics.sqlite3"
    packaged = getattr(sys, "frozen", False)
    if packaged:
        directory = Path(os.environ["LOCALAPPDATA"]) / "VAY Monitor Data"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "metrics.sqlite3"

    def ready(message):
        print(message, flush=True)
        if packaged and "--no-browser" not in sys.argv:
            webbrowser.open("http://" + HOST)

    web.run_app(app(path), host="127.0.0.1", port=8765, handler_cancellation=True, print=ready)


if __name__ == "__main__":
    main()
