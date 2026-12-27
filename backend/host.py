"""Windows UI test host. Only own the foreground Funnel child we create."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import uvicorn

from backend.playtest import build

stop_file = Path(".runtime/stop-web")
ts = (
    Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tailscale/tailscale.exe"
)


def status(*args):
    return json.loads(subprocess.check_output([ts, *args], timeout=10))


async def serve(public):
    app = build()
    if public:
        state = status("status", "--json")
        expected = "https://" + state["Self"]["DNSName"].rstrip(".")
        if (
            state["BackendState"] != "Running"
            or f"PUBLIC_BASE_URL={expected}"
            not in Path(".env").read_text(encoding="utf-8-sig").splitlines()
        ):
            raise SystemExit("Check Tailscale login and PUBLIC_BASE_URL")
        if status("serve", "status", "--json"):
            raise SystemExit("Existing Serve configuration. Check manually.")
    if not Path("frontend/dist/index.html").is_file():
        raise SystemExit("Build frontend first")
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=8766,
            access_log=False,
            proxy_headers=False,
            ws_max_size=4096,
            log_level="critical",
            timeout_graceful_shutdown=4,
        )
    )
    child = None

    async def supervise():
        nonlocal child
        try:
            while not server.started:
                await asyncio.sleep(0.1)
            stop_file.unlink(missing_ok=True)
            if public:
                child = await asyncio.create_subprocess_exec(
                    ts,
                    "funnel",
                    "--https=443",
                    "http://127.0.0.1:8766",
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                print("Web test", expected, flush=True)
            while not stop_file.exists():
                if child and child.returncode is not None:
                    break
                await asyncio.sleep(0.3)
        finally:
            server.should_exit = True

    task = asyncio.create_task(supervise())
    try:
        await server.serve()
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        if child and child.returncode is None:
            child.terminate()
            await child.wait()


if __name__ == "__main__":
    asyncio.run(serve(sys.argv[1:] == ["--public"]))
