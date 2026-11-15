import json
from pathlib import Path

from ytlab.core import Ytlab

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text())


def test_real_video_renderer():
    row = Ytlab._video_from_renderer(load("search_video_renderer.json"))
    assert row["id"]
    assert row["title"]
    assert row["channelId"]
    assert row["viewCount"] > 0
    assert row["duration"] > 0
    assert row["publishedAt"]


def test_real_short_lockup():
    row = Ytlab._short_from_lockup(load("shorts_lockup.json"))
    assert row["id"]
    assert row["title"]
    assert row["viewCount"] > 0
    assert row["isShort"] is True


def test_real_watch_lockup(tmp_path):
    client = Ytlab(cache_dir=tmp_path)
    row = client._row_from_lockup(load("watch_lockup.json"))
    assert row["id"]
    assert row["title"]
    assert row["channelId"]


def test_real_channel_renderer():
    hit = Ytlab._channel_from_renderer(load("channel_renderer.json"))
    assert hit["id"]
    assert hit["snippet"]["title"]
    assert hit["statistics"]["subscribers"] is not None


def test_parse_search_rows_mixes_video_lockup_and_short():
    client = Ytlab(cache_dir="/tmp/ytlab-fixture-cache")
    data = {
        "videoRenderer": load("search_video_renderer.json"),
        "shortsLockupViewModel": load("shorts_lockup.json"),
    }
    rows = client._parse_search_rows(data)
    assert len(rows) == 2
    assert sum(1 for row in rows if row.get("isShort")) == 1


def test_channel_listing_requests_approximate_dates(tmp_path, monkeypatch):
    client = Ytlab(cache_dir=tmp_path)
    captured = {}

    def extract(url, **kwargs):
        captured.update(kwargs)
        return {"entries": []}

    monkeypatch.setattr(client, "_extract", extract)
    monkeypatch.setattr(client, "rss_dates", lambda cid: {})
    client._list_videos("UC-CSyyi47VX1lD9zyeABW3w", "video", 5)
    assert captured["approximate_dates"] is True
