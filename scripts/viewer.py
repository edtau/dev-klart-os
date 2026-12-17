"""Small, origin-checked binary WebSocket bridge to the VM's Unix socket."""
import asyncio
from pathlib import Path


def trusted_origin(origin, public_url, port):
    return origin in {public_url, f"http://127.0.0.1:{port}", f"http://localhost:{port}"}


async def serve(proc, vnc, port, public_url, ready):
    from aiohttp import web, WSMsgType

    async def index(request):
        return web.FileResponse(Path(__file__).resolve().parents[1] / "cloud/index.html",
                                headers={"Cache-Control": "no-store",
                                         "X-Frame-Options": "DENY",
                                         "Referrer-Policy": "no-referrer"})

    async def bridge(request):
        if not trusted_origin(request.headers.get("Origin"), public_url, port):
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(protocols=("binary",), compress=False)
        await ws.prepare(request)
        reader, writer = await asyncio.open_unix_connection(str(vnc))

        async def receive():
            async for message in ws:
                if message.type != WSMsgType.BINARY:
                    return
                writer.write(message.data)
                await writer.drain()

        async def transmit():
            while data := await reader.read(65536):
                await ws.send_bytes(data)

        tasks = [asyncio.create_task(receive()), asyncio.create_task(transmit())]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            writer.close()
            await ws.close()
        return ws

    site = web.Application()
    site.router.add_get("/", index)
    site.router.add_get("/display", bridge)
    site.router.add_static("/novnc", "/usr/share/novnc", show_index=False)
    runner = web.AppRunner(site, access_log=None, shutdown_timeout=2)
    await runner.setup()
    try:
        await web.TCPSite(runner, "127.0.0.1", port).start()
        ready.touch()
        while proc.poll() is None:
            await asyncio.sleep(.4)
    finally:
        ready.unlink(missing_ok=True)
        await runner.cleanup()
