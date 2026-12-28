"""
Every JSON the CLI prints is one envelope, and ``valid`` answers like grep.

The suite settled the contract on 2026-12-28 (see
:mod:`youtube_helper.envelope`). Each JSON command prints ``{"ok", "data",
"error"}``. ``valid`` exits 0 for a playable URL, 1 for one that is not and 2
when the check itself failed: an agent used to read "not a video" and "the
check crashed" from the same exit 1. ``subtitles`` with nothing written used
to print an empty list and then fail, two answers on one stdout. Nothing
here touches the network.
"""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

import youtube_helper.cli as cli_module
from youtube_helper.cli import cli

URL = "https://www.youtube.com/watch?v=example"


def _returning(value):
    return lambda *_args, **_kwargs: value


def _raising(exc: BaseException):
    def call(*_args, **_kwargs):
        raise exc

    return call


def test_metadata_is_wrapped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli_module, "video_url_meta_data", _returning({"title": "t"}))
    result = CliRunner().invoke(cli, ["metadata", "--url", URL])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {"ok": True, "data": {"title": "t"}, "error": None}


def test_a_failure_is_a_failed_envelope(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli_module, "video_url_meta_data", _raising(OSError("HTTP 429")))
    result = CliRunner().invoke(cli, ["metadata", "--url", URL])
    assert result.exit_code == 1
    assert json.loads(result.stdout) == {
        "ok": False,
        "data": None,
        "error": {"type": "OSError", "message": "HTTP 429"},
    }


@pytest.mark.parametrize(("answer", "code", "said"), [(True, 0, "true"), (False, 1, "false")])
def test_valid_says_yes_or_no(
    monkeypatch: pytest.MonkeyPatch, answer: bool, code: int, said: str
) -> None:
    monkeypatch.setattr(cli_module, "is_valid_video_url", _returning(answer))
    result = CliRunner().invoke(cli, ["valid", "--url", URL])
    assert (result.exit_code, result.stdout.strip()) == (code, said)


def test_a_failed_check_exits_2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli_module, "is_valid_video_url", _raising(OSError("no route to host")))
    result = CliRunner().invoke(cli, ["valid", "--url", URL])
    assert result.exit_code == 2
    assert result.stdout == ""


def test_no_subtitles_is_one_failed_envelope(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setattr(cli_module, "video_subtitles", _returning([]))
    result = CliRunner().invoke(cli, ["subtitles", "--url", URL, "--output-dir", str(tmp_path)])
    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    assert payload["ok"] is False
    assert "no subtitles" in payload["error"]["message"]
