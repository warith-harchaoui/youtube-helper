"""Shared fixtures: no real pause between fallback rungs while testing."""

import pytest

from youtube_helper import main


@pytest.fixture(autouse=True)
def _no_fallback_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "_FALLBACK_PAUSE_S", (0.0, 0.0))
