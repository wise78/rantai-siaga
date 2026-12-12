"""The reverse proxy decides how long browsers keep the frontend. Hashed bundles never change, so they may be
cached for a year; everything else (index.html, the service worker, SPA routes) must be revalidated, or a
browser can keep showing last week's build after a deploy."""

from pathlib import Path

CADDYFILE = Path(__file__).resolve().parents[2] / "deploy" / "Caddyfile"


def block(opening: str) -> str:
    """Body of the first Caddyfile block whose opening line is exactly `opening`."""
    text = CADDYFILE.read_text(encoding="utf-8")
    start = text.index(opening + " {") + len(opening) + 2
    depth, i = 1, start
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[start : i - 1]


def test_hashed_assets_are_cached_for_a_year():
    assert 'Cache-Control "public, max-age=31536000, immutable"' in block("handle /assets/*")


def test_a_missing_asset_is_a_404_not_the_app_shell():
    assert "try_files" not in block("handle /assets/*")


def test_the_app_shell_and_service_worker_are_always_revalidated():
    assert 'Cache-Control "no-cache"' in block("handle")
