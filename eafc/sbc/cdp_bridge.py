"""Hold one CDP websocket to Adam's Helium and relay JSON-line requests from 127.0.0.1:9333.

  python cdp_bridge.py ws://127.0.0.1:9222/devtools/browser/<uuid>

Helium shows an Allow prompt for every new websocket, so this keeps the single allowed connection
open (no handshake timeout) and lets cdp.py send {"method", "params", "sessionId", "timeout"} lines.
Read-only use only: pages are read, nothing is bought, listed or submitted.
"""
import asyncio
import itertools
import json
import sys

import websockets

PORT = 9333


async def main(url):
    pending, ids = {}, itertools.count(1)
    ws = None

    async def reader():
        # If Helium drops the socket, reconnect (Adam has to click Allow again) instead of exiting.
        nonlocal ws
        while True:
            print(f"connecting {url} (waiting for Allow)", flush=True)
            try:
                ws = await websockets.connect(url, open_timeout=900, max_size=None, ping_interval=20, ping_timeout=120)
            except Exception as e:  # noqa: BLE001  a refused or half-open handshake: retry instead of exiting
                print(f"connect failed ({e.__class__.__name__}); retrying in 5s", flush=True)
                await asyncio.sleep(5)
                continue
            print("connected", flush=True)
            try:
                async for raw in ws:
                    msg = json.loads(raw)
                    fut = pending.pop(msg.get("id"), None)
                    if fut and not fut.done():
                        fut.set_result(msg)
            except websockets.exceptions.ConnectionClosed as e:
                print(f"connection lost ({e}); reconnecting", flush=True)
            for fut in pending.values():
                if not fut.done():
                    fut.set_result({"error": "connection lost"})
            pending.clear()

    async def handle(r, w):
        try:
            req = json.loads(await r.readline())
            i = next(ids)
            out = {"id": i, "method": req["method"], "params": req.get("params", {})}
            if req.get("sessionId"):
                out["sessionId"] = req["sessionId"]
            fut = asyncio.get_running_loop().create_future()
            pending[i] = fut
            await ws.send(json.dumps(out))
            try:
                res = await asyncio.wait_for(fut, req.get("timeout", 90))
            except asyncio.TimeoutError:
                pending.pop(i, None)
                res = {"error": "timeout"}
            w.write((json.dumps({k: res[k] for k in ("result", "error") if k in res}) + "\n").encode())
            await w.drain()
        except Exception as e:  # noqa: BLE001  report to the caller, keep serving
            w.write((json.dumps({"error": str(e)}) + "\n").encode())
        finally:
            w.close()

    server = await asyncio.start_server(handle, "127.0.0.1", PORT)
    print(f"listening on {PORT}", flush=True)
    async with server:
        await asyncio.gather(reader(), server.serve_forever())


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
