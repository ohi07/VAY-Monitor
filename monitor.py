from concurrent.futures import ThreadPoolExecutor
import asyncio
import platform
import time
from pathlib import Path

import psutil
from aiohttp import web

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1:8765"


def rate(current, previous, elapsed):
    return max(0, current - previous) / elapsed if elapsed > 0 else 0


def sample(previous):
    now = time.monotonic()
    net = psutil.net_io_counters()
    counters = (now, net.bytes_recv, net.bytes_sent)
    start, rx, tx = previous or counters
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage(ROOT.anchor)
    tasks = []
    for proc in psutil.process_iter(["name", "memory_info"]):
        info = proc.info
        if info["memory_info"]:
            tasks.append([info["name"] or "Unknown", proc.pid, info["memory_info"].rss])
    return counters, dict(
        host=platform.node(), os=platform.system(), cores=psutil.cpu_count(),
        uptime=int(time.time() - psutil.boot_time()), cpu=psutil.cpu_percent(),
        ram=ram.percent, memory=ram.total, available=ram.available,
        disk=disk.percent, storage=disk.total, free=disk.free,
        down=rate(counters[1], rx, now - start),
        up=rate(counters[2], tx, now - start),
        tasks=sorted(tasks, key=lambda row: -row[2])[:50],
    )


async def collect(app, pool):
    previous = None
    while True:
        previous, data = await asyncio.get_running_loop().run_in_executor(pool, sample, previous)
        for queue in tuple(app[clients]):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(data)
        await asyncio.sleep(1)


clients = web.AppKey("clients", set)


async def lifetime(app):
    pool = ThreadPoolExecutor(max_workers=1)
    worker = asyncio.create_task(collect(app, pool))
    yield
    worker.cancel()
    await asyncio.gather(worker, return_exceptions=True)
    pool.shutdown()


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


def app():
    server = web.Application()
    server[clients] = set()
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


if __name__ == "__main__":
    web.run_app(app(), host="127.0.0.1", port=8765, handler_cancellation=True)
