from pathlib import Path

from fastapi.responses import HTMLResponse

from backend.oauth import create_app


def build():
    env = dict(
        line.split("=", 1)
        for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
        if "=" in line and not line.startswith("#")
    )
    app = create_app({k: v.strip().strip("'\"") for k, v in env.items()})

    @app.get("/", response_class=HTMLResponse)
    async def index():
        return Path("frontend/login.html").read_text(encoding="utf-8")

    return app
