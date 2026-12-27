"""Tests for the height cap and the non-HLS preference in ``youtube_helper.main``.

No network: these only exercise the yt-dlp option dictionary and the format selector
string, which is where the behaviour lives.
"""

from __future__ import annotations

import pytest

import youtube_helper.main as m


def test_capped_selector_prefers_non_hls_first():
    """HLS is the throttled path, so it must only ever be a fallback.

    Measured on one 1h42 episode: 75-300 KiB/s across 1507 HLS fragments, against ~2 MiB/s
    for the equivalent direct https format. ``protocol^=http`` matches ``https`` and
    ``http_dash_segments`` but not ``m3u8_native``.
    """
    rungs = m.height_capped_format(720).split("/")
    assert all("protocol^=http" in r for r in rungs[:2])
    assert not any("protocol^=http" in r for r in rungs[2:])


def test_capped_selector_degrades_to_best_available():
    """A video with no small format must still download, not fail 'format not available'."""
    assert m.height_capped_format(720).split("/")[-1] == "b"
    assert "bv*+ba" in m.height_capped_format(720)


def test_capped_selector_honours_the_requested_height():
    assert m.height_capped_format(480).count("height<=480") == 4
    assert "height<=720" not in m.height_capped_format(480)


def test_video_options_apply_the_cap():
    opts = m.default_ytdlp_options(video=True, max_height=720)
    assert opts["format"] == m.height_capped_format(720)


def test_audio_options_ignore_the_cap():
    """A height cap on an audio-only download is meaningless and must not mangle the format."""
    assert m.default_ytdlp_options(audio=True, max_height=720)["format"] == "bestaudio/best"


def test_defaults_are_unchanged_without_a_cap(monkeypatch: pytest.MonkeyPatch):
    """Existing callers keep best-available quality; the cap is strictly opt-in."""
    monkeypatch.setattr(m, "_MAX_HEIGHT", "")
    opts = m.default_ytdlp_options(video=True)
    assert opts["format"] == "bestvideo+bestaudio/best"
    assert opts.get("extractor_args") is None


def test_environment_supplies_the_cap_when_the_caller_does_not(monkeypatch: pytest.MonkeyPatch):
    """YOUTUBE_HELPER_MAX_HEIGHT lets a whole deployment cap downloads with no code change."""
    monkeypatch.setattr(m, "_MAX_HEIGHT", "480")
    assert m.default_ytdlp_options(video=True)["format"] == m.height_capped_format(480)


def test_an_explicit_cap_beats_the_environment(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(m, "_MAX_HEIGHT", "480")
    assert m.default_ytdlp_options(video=True, max_height=720)["format"] == m.height_capped_format(
        720
    )


def test_player_clients_reach_the_youtube_extractor_args():
    opts = m.default_ytdlp_options(video=True, player_clients=["web_embedded", "tv"])
    assert opts["extractor_args"]["youtube"]["player_client"] == ["web_embedded", "tv"]


def test_video_merges_straight_into_mp4():
    """Avoids the re-encode: merging to mp4 is a remux, converting afterwards is not.

    Without this, a video+audio pair merges into webm/mkv and download_video falls through
    to video_helper.video_converter, which re-encodes (measured at 290 % CPU on libx264 for
    tens of minutes once VideoToolbox declined).
    """
    assert m.default_ytdlp_options(video=True)["merge_output_format"] == "mp4"


def test_audio_does_not_ask_for_an_mp4_merge():
    assert "merge_output_format" not in m.default_ytdlp_options(audio=True)


# --- silent truncation ------------------------------------------------------------------
# Regression cover for the 2026 corpus incident: seven episodes transcribed and reported on
# partial video, one at 12 % of its runtime, with no warning anywhere.


def test_lossy_fragmented_downloads_fail_instead_of_shortening_the_file():
    """yt-dlp defaults to skipping fragments it cannot fetch; that is how the loss hid.

    After fragment_retries attempts it drops the fragment, carries on, and finalises the
    container normally. The result is a valid, playable mp4 whose moov honestly reports the
    short duration, so every downstream check passes and nothing raises.
    """
    assert m.default_ytdlp_options(video=True)["skip_unavailable_fragments"] is False
    assert m.default_ytdlp_options(audio=True)["skip_unavailable_fragments"] is False


def test_fragment_retries_are_more_patient_than_the_yt_dlp_default():
    """The observed failures were throttling, not missing data: the fragment was there."""
    assert m.default_ytdlp_options(video=True)["fragment_retries"] > 10


def test_lossy_fragments_can_be_re_enabled(monkeypatch: pytest.MonkeyPatch):
    """An escape hatch for callers who would rather have a partial file than nothing."""
    monkeypatch.setattr(m, "_ALLOW_LOSSY_FRAGMENTS", True)
    assert m.default_ytdlp_options(video=True)["skip_unavailable_fragments"] is True


# --- indefinite hangs -------------------------------------------------------------------
# Regression cover for the suite audit: a caption fetch sat at 0 % CPU for nine minutes with
# its sockets in CLOSE_WAIT, twice, and had to be killed. yt-dlp inherits Python's default
# socket timeout, which is no timeout at all.


def test_downloads_cannot_block_forever_on_a_half_closed_socket():
    """Every yt-dlp read must be bounded, or the remote decides how long we wait."""
    assert m.default_ytdlp_options(video=True)["socket_timeout"] > 0
    assert m.default_ytdlp_options(audio=True)["socket_timeout"] > 0


def test_metadata_calls_are_bounded_too():
    """The call that actually hung was metadata-only, not a download."""
    from youtube_helper import branding

    assert branding._minimal_options()["socket_timeout"] > 0


def test_socket_timeout_is_overridable(monkeypatch: pytest.MonkeyPatch):
    """A slow link may legitimately need longer than the default."""
    monkeypatch.setattr(m, "_SOCKET_TIMEOUT", 120.0)
    assert m.default_ytdlp_options(video=True)["socket_timeout"] == 120.0


def test_the_retry_ladder_is_reachable_at_all():
    """The browser-UA, Tor and player-client fallbacks only run once an attempt returns.

    An unbounded read is therefore not merely slow: it disables every recovery path this
    module provides, which is why the failure presented as a hang rather than an error.
    """
    opts = m.default_ytdlp_options(video=True)
    assert opts["socket_timeout"] > 0
    assert opts["fragment_retries"] > 10


def test_the_bound_reaches_hand_built_option_dicts():
    """streaming.py builds its own ydl_opts and does not call either builder.

    resolve_direct_url, list_video_streams and pick_video_stream construct their
    options literally and hand them to _run_ytdlp, so a socket_timeout set only
    in default_ytdlp_options / _minimal_options left all three unbounded. The
    bound belongs at the chokepoint every call passes through.
    """
    seen = {}

    def action(ydl):
        seen.update(ydl.params)
        return {"ok": True}

    m._run_ytdlp({"skip_download": True, "quiet": True}, action)
    assert seen["socket_timeout"] > 0


def test_an_explicit_socket_timeout_is_not_overridden():
    """A caller who chose a value deliberately keeps it."""
    seen = {}

    def action(ydl):
        seen.update(ydl.params)
        return {"ok": True}

    m._run_ytdlp({"socket_timeout": 7}, action)
    assert seen["socket_timeout"] == 7


def test_the_options_never_print_the_media_url():
    """yt-dlp printed the signed googlevideo URL, the caller's IP inside, on
    every download attempt (DX review, 2026-12-26)."""
    from youtube_helper.main import default_ytdlp_options

    assert default_ytdlp_options()["forceurl"] is False
