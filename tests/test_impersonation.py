"""The yt-dlp guard says when curl_cffi is missing.

Without curl_cffi yt-dlp cannot impersonate a browser, and YouTube answers 429
to the very first subtitle request (seen on 2026-12-21). These tests swap
``importlib.util.find_spec``, so they run without the network.
"""

from youtube_helper.branding import ensure_recent_ytdlp


def test_ensure_recent_ytdlp_warns_without_curl_cffi(monkeypatch, caplog):
    """Without curl_cffi, the guard says YouTube will refuse subtitles."""
    import importlib.util

    real = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name, *a: None if name == "curl_cffi" else real(name, *a),
    )
    with caplog.at_level("WARNING"):
        ensure_recent_ytdlp()
    assert "curl_cffi" in caplog.text


def test_ensure_recent_ytdlp_quiet_with_curl_cffi(monkeypatch, caplog):
    """With curl_cffi present, the guard adds no impersonation warning."""
    import importlib.util

    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a: object())
    with caplog.at_level("WARNING"):
        ensure_recent_ytdlp()
    assert "curl_cffi" not in caplog.text
