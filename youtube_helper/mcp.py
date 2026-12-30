"""youtube-helper: Model Context Protocol (MCP) surface.

A thin adapter that exposes the FastAPI app from :mod:`youtube_helper.api` as
MCP tools, so any MCP-aware host (an agent runtime, an IDE integration, a
custom shell) can call the yt-dlp-backed operations — resolving direct media
URLs, browsing stream catalogs, downloading video/audio/thumbnails/subtitles,
and pulling no-API engagement metadata (channel/video/comments) across
YouTube, Vimeo, DailyMotion, Twitch VOD, SoundCloud, and any yt-dlp-supported
source — as first-class tools. Uses `fastmcp`
(https://github.com/PrefectHQ/fastmcp): one wrapper publishes the whole
existing HTTP surface, so the routes are never duplicated.

Install the extra to pull in ``fastmcp``::

    pip install "youtube-helper[mcp]"

Then run the server (HTTP API + MCP endpoint at ``/mcp``)::

    youtube-helper-mcp                 # console entry point
    python -m youtube_helper.mcp       # equivalent

Author
------
Warith Harchaoui, Ph.D. — https://linkedin.com/in/warith-harchaoui/
"""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import os_helper as osh

try:
    from fastmcp import FastMCP
except ImportError as exc:  # pragma: no cover - exercised only without the extra
    _msg = 'The MCP surface needs the [mcp] extra: pip install "youtube-helper[mcp]"'
    # Run as the console script, a traceback would bury this one useful line;
    # a library import keeps the ImportError its callers catch.
    if os.path.basename(sys.argv[0]).startswith("youtube-helper-mcp"):
        raise SystemExit(_msg) from None
    raise ImportError(_msg) from exc

# Reuse the exact same FastAPI app: MCP is a thin wrapper on top, no new routes.
from youtube_helper.api import app

# Publish the HTTP endpoints (metadata / resolve / streams / downloads / engagement) as MCP tools.
mcp = FastMCP.from_fastapi(
    app=app,
    name="youtube-helper",
    instructions=(
        "youtube-helper MCP tools: a yt-dlp wrapper for downloading videos, "
        "audio, thumbnails and subtitles, resolving direct media URLs, "
        "browsing stream catalogs, and pulling no-API engagement metadata "
        "(channel / video / comments) on YouTube, Vimeo, DailyMotion, "
        "Twitch VOD, SoundCloud, and any yt-dlp-supported source."
    ),
)
_mcp_app = mcp.http_app(path="/mcp", json_response=True)
_orig_lifespan = app.router.lifespan_context


@asynccontextmanager
async def _mcp_lifespan(target_app: Any) -> AsyncIterator[None]:
    """Run the API's own lifespan and FastMCP's together, the MCP one inside.

    FastMCP's session manager only starts in its app's lifespan, which a mounted
    sub-app never gets: without this wrapper ``/mcp`` has no session manager
    to serve its requests.
    """
    async with _orig_lifespan(target_app), _mcp_app.lifespan(target_app):
        yield


app.router.lifespan_context = _mcp_lifespan
for _route in _mcp_app.routes:
    app.router.routes.append(_route)


def main(argv: list[str] | None = None) -> None:
    """Console entry point (``youtube-helper-mcp``): serve the API + MCP endpoint.

    Boots the FastAPI app (now serving both the ``/...`` HTTP routes and the
    ``/mcp`` MCP endpoint) with uvicorn in a single worker. Local-first: binds
    to loopback by default (override with ``--host`` / ``--port`` or
    ``YOUTUBE_HELPER_HOST`` / ``YOUTUBE_HELPER_PORT``). A click command, so ``--help``
    answers instead of starting the server.
    """
    import click

    @click.command(context_settings={"help_option_names": ["-h", "--help"]})
    @click.option("--host", envvar="YOUTUBE_HELPER_HOST", default="127.0.0.1", show_default=True)
    @click.option("--port", envvar="YOUTUBE_HELPER_PORT", default=8004, type=int, show_default=True)
    def serve(host: str, port: int) -> None:
        """Serve the YouTube Helper API and its MCP endpoint (/mcp)."""
        import uvicorn

        # Library warnings reach stderr with their logger name; uvicorn keeps
        # its own access and error loggers.
        osh.init_logging(level=logging.WARNING, stdout=False)
        print(f"YouTube Helper API + MCP -> http://{host}:{port}  (MCP at /mcp)")
        uvicorn.run(app, host=host, port=port, workers=1)

    serve.main(args=argv, prog_name="youtube-helper-mcp")


if __name__ == "__main__":  # pragma: no cover
    main()
