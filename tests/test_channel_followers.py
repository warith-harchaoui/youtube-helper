"""channel_info finds the subscriber count on a watch page when the channel page drops it.

Since December 2026 YouTube's channel page, as yt-dlp reads it, has no
``channel_follower_count``; a watch page still has one. These tests replace
yt-dlp with canned answers, so they run without the network.
"""

from youtube_helper import branding

CHANNEL = "https://www.youtube.com/@SomeChannel"


def _fake_ytdlp(answers, calls):
    """A stand-in for ``_run_ytdlp`` that answers by the URL it is asked for."""

    class FakeYDL:
        def extract_info(self, url, download=False):
            calls.append(url)
            return answers[url]

    def run(options, action):
        return action(FakeYDL())

    return run


def test_the_count_comes_from_the_latest_video(monkeypatch):
    calls = []
    answers = {
        CHANNEL: {"channel": "Some Channel", "entries": []},
        CHANNEL + "/videos": {"entries": [{"url": "https://www.youtube.com/watch?v=abc"}]},
        "https://www.youtube.com/watch?v=abc": {"channel_follower_count": 1234},
    }
    monkeypatch.setattr(branding, "_run_ytdlp", _fake_ytdlp(answers, calls))
    assert branding.channel_info(CHANNEL)["follower_count"] == 1234
    assert calls == [CHANNEL, CHANNEL + "/videos", "https://www.youtube.com/watch?v=abc"]


def test_a_channel_page_with_its_count_costs_one_request(monkeypatch):
    calls = []
    answers = {CHANNEL: {"channel": "Some Channel", "channel_follower_count": 99}}
    monkeypatch.setattr(branding, "_run_ytdlp", _fake_ytdlp(answers, calls))
    assert branding.channel_info(CHANNEL)["follower_count"] == 99
    assert calls == [CHANNEL]


def test_a_non_youtube_page_is_not_walked(monkeypatch):
    calls = []
    url = "https://vimeo.com/someone"
    monkeypatch.setattr(branding, "_run_ytdlp", _fake_ytdlp({url: {"uploader": "x"}}, calls))
    assert branding.channel_info(url)["follower_count"] == 0
    assert calls == [url]
