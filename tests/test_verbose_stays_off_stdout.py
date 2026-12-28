"""
``--verbose`` sends yt-dlp's chatter to stderr, never into the JSON.

``--verbose`` turned ``quiet`` off, and yt-dlp then prints its progress on
stdout: ``youtube-helper channel-info URL --verbose | jq`` read
``[youtube] Extracting URL`` before the JSON and refused the lot. yt-dlp's
``logtostderr`` option moves that output to stderr. The test builds the
options as the CLI does and lets a real ``YoutubeDL`` print through them, so
no network is needed.

Author
------
Warith HARCHAOUI — https://linkedin.com/in/warith-harchaoui
"""

from __future__ import annotations

from typing import Any

import pytest
import yt_dlp

from youtube_helper import streaming
from youtube_helper.branding import _minimal_options


def _speak(options: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> tuple[str, str]:
    """Print one screen line through yt-dlp with these options."""
    with yt_dlp.YoutubeDL(options) as ydl:
        ydl.to_screen("[youtube] Extracting URL")
    captured = capsys.readouterr()
    return captured.out, captured.err


def test_metadata_options_print_on_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    """The branding commands (channel-info, engagement) keep stdout clean."""
    out, err = _speak(_minimal_options(verbose=True), capsys)
    assert out == ""
    assert "Extracting URL" in err


def test_catalog_options_print_on_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The catalogue extraction keeps stdout clean too."""
    seen: dict[str, Any] = {}

    def fake_run(options: dict[str, Any], _action: Any) -> dict[str, Any]:
        seen.update(options)
        return {"id": "x"}

    monkeypatch.setattr(streaming, "_run_ytdlp", fake_run)
    streaming._extract_info_for_catalog("https://example.invalid/v", None, verbose=True)
    out, err = _speak(seen, capsys)
    assert out == ""
    assert "Extracting URL" in err
