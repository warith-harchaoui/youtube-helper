"""resolve_direct_url without the network: _run_ytdlp is replaced by a stand-in.

The integration tests in test_streaming.py reach YouTube; these pin the two
keyword-level promises podcast-helper builds on, the extractor name in the
result and the per-call cookies_from_browser.
"""

from __future__ import annotations

import pytest

import youtube_helper.streaming as s
from youtube_helper import resolve_direct_url


def _fake_run_ytdlp(info: dict, calls: list):
    def fake(options, action, *, on_attempt_start=None, cookies_from_browser=None):
        calls.append({"options": options, "cookies_from_browser": cookies_from_browser})
        return info

    return fake


def test_the_result_names_the_extractor(monkeypatch: pytest.MonkeyPatch):
    calls: list = []
    info = {
        "extractor": "SoundCloud",
        "url": "https://cf-media.example.com/track.mp3",
        "ext": "mp3",
        "acodec": "mp3",
        "http_headers": {"User-Agent": "UA"},
    }
    monkeypatch.setattr(s, "_run_ytdlp", _fake_run_ytdlp(info, calls))

    out = resolve_direct_url("https://soundcloud.com/a/b")

    assert out["extractor"] == "soundcloud"
    assert out["url"] == info["url"]
    assert out["headers"] == {"User-Agent": "UA"}


def test_a_direct_media_link_reports_the_generic_extractor(monkeypatch: pytest.MonkeyPatch):
    calls: list = []
    info = {"extractor": "generic", "url": "https://cdn.example.com/ep.mp3", "ext": "mp3"}
    monkeypatch.setattr(s, "_run_ytdlp", _fake_run_ytdlp(info, calls))

    assert resolve_direct_url("https://cdn.example.com/ep.mp3")["extractor"] == "generic"


def test_cookies_from_browser_reaches_the_retry_chain(monkeypatch: pytest.MonkeyPatch):
    calls: list = []
    info = {"extractor": "youtube", "url": "https://rr1.example.com/a", "ext": "webm"}
    monkeypatch.setattr(s, "_run_ytdlp", _fake_run_ytdlp(info, calls))

    resolve_direct_url("https://www.youtube.com/watch?v=x", cookies_from_browser="firefox")
    resolve_direct_url("https://www.youtube.com/watch?v=x")

    assert calls[0]["cookies_from_browser"] == "firefox"
    # Left out, the keyword defers to YOUTUBE_HELPER_COOKIES_FROM_BROWSER as before.
    assert calls[1]["cookies_from_browser"] is None
