"""Replay transport: serves recorded MAGMA responses from data/fixtures/magma (development and tests).

The committee allowed local snapshots; this lets the laptop run without touching the live API,
so the laptop and the VPS never compete for the once-per-hour login.
"""

import re
from pathlib import Path

import httpx


def fixture_slug(path: str, params: dict | None) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", path.strip("/"))
    if params:
        query = "_".join(f"{k}-{params[k]}" for k in sorted(params))
        slug += "__" + re.sub(r"[^A-Za-z0-9._=-]+", "_", query)
    return slug


class ReplayTransport(httpx.AsyncBaseTransport):
    def __init__(self, fixtures_dir: Path) -> None:
        self.fixtures_dir = Path(fixtures_dir)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        prefix = "/data"
        path = request.url.path
        if path.startswith(prefix):
            path = path[len(prefix):]
        params = dict(request.url.params)
        slug = fixture_slug(path, params)
        for ext, content_type in ((".json", "application/json"), (".xml", "application/xml")):
            candidate = self.fixtures_dir / f"{slug}{ext}"
            if candidate.exists():
                return httpx.Response(
                    200, content=candidate.read_bytes(), headers={"Content-Type": content_type}
                )
        return httpx.Response(404, json={"message": f"no fixture {slug}"})
