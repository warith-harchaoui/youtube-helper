"""Shared fixtures: no real pause between fallback rungs, a clean root logger."""

import logging
from collections.abc import Iterator

import pytest

from youtube_helper import main


@pytest.fixture(autouse=True)
def _no_fallback_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "_FALLBACK_PAUSE_S", (0.0, 0.0))


@pytest.fixture(autouse=True)
def _restore_root_logging() -> Iterator[None]:
    """Give back the root logger's handlers and level after each test.

    ``main()`` configures the root logger through ``osh.init_logging``, and
    that handler stays bound to the stream pytest captured for one test.
    """
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)
    logging.captureWarnings(False)
