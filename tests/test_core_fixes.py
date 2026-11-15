import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

from ytlab.core import Cache, Ytlab, normalize_channel, score_for_view, score_rows


def test_score_for_view_excludes_the_video_and_uses_median():
    views = [80, 90, 100, 110, 120, 1000]
    ids = ["v1", "v2", "v3", "v4", "v5", "hit"]
    scored = score_for_view(1000, views, "hit", ids)
    assert scored["count"] == 5
    assert scored["medianViews"] == 100
    assert scored["medianViewsRatio"] == 10.0
    assert scored["percentile"] == 100.0
    assert scored["zScore"] > 0


def test_score_rows_uses_excluded_median_baseline():
    rows = [
        {
            "id": "hit",
            "title": "Hit",
            "channelId": "c1",
            "channelTitle": "C1",
            "viewCount": 1000,
            "duration": 600,
        }
    ]
    baselines = {
        "c1": {
            "count": 5,
            "averageViews": 100,
            "medianViews": 100,
            "stdevViews": 0,
            "views": [100, 100, 100, 100, 100, 1000],
            "ids": ["v1", "v2", "v3", "v4", "v5", "hit"],
        }
    }
    hits = score_rows(rows, baselines, min_ratio=1)
    assert len(hits) == 1
    assert hits[0]["statistics"]["averageViewsRatio"] == 10.0
    assert hits[0]["statistics"]["medianViewsRatio"] == 10.0


def test_failed_baseline_is_not_cached(tmp_path, monkeypatch):
    client = Ytlab(cache_dir=tmp_path)

    def boom(*args, **kwargs):
        raise RuntimeError("throttled")

    monkeypatch.setattr(client, "_list_videos", boom)
    stats = client._channel_baseline("UC-CSyyi47VX1lD9zyeABW3w")
    assert stats["count"] == 0
    assert "throttled" in stats["error"]
    assert client.cache.get("baseline:UC-CSyyi47VX1lD9zyeABW3w:video", 12 * 3600) is None


def test_full_channel_url_is_not_stripped(tmp_path, monkeypatch):
    client = Ytlab(cache_dir=tmp_path)
    seen = []

    def extract(url, **kwargs):
        seen.append(url)
        return {
            "channel_id": "UC-CSyyi47VX1lD9zyeABW3w",
            "channel": "Dhruv Rathee",
            "description": "d",
            "channel_follower_count": 1,
        }

    monkeypatch.setattr(client, "_extract", extract)
    monkeypatch.setattr(
        client,
        "channel_about",
        lambda cid: {
            "totalViews": 1,
            "videoCount": 1,
            "joinedDate": "Joined Jan 1, 2020",
            "country": "India",
        },
    )
    info = client.channel_info("https://www.youtube.com/channel/UC-CSyyi47VX1lD9zyeABW3w")
    assert info["id"] == "UC-CSyyi47VX1lD9zyeABW3w"
    assert seen[0] == "https://www.youtube.com/channel/UC-CSyyi47VX1lD9zyeABW3w"


def test_normalize_channel_keeps_urls():
    url = "https://www.youtube.com/channel/UC-CSyyi47VX1lD9zyeABW3w"
    assert normalize_channel(url) == url


def test_transcript_defaults_to_original_and_omits_events(tmp_path, monkeypatch):
    client = Ytlab(cache_dir=tmp_path)
    info = {
        "language": "hi",
        "subtitles": {},
        "automatic_captions": {"hi": [{"ext": "json3", "url": "https://example.test/hi"}]},
    }
    body = {
        "events": [
            {
                "tStartMs": 0,
                "dDurationMs": 1000,
                "segs": [{"utf8": "नमस्ते"}],
            }
        ]
    }
    monkeypatch.setattr(client, "_extract", lambda *args, **kwargs: info)
    monkeypatch.setattr(client, "_http_get", lambda url: json.dumps(body))
    data = client.get_video_transcript("abc12345678")
    item = data["items"][0]
    assert item["language"] == "hi"
    assert item["translated"] is False
    assert item["eventCount"] == 1
    assert "events" not in item
    with_events = client.get_video_transcript(
        "abc12345678", include_events=True
    )["items"][0]
    assert with_events["events"][0]["text"] == "नमस्ते"


def test_short_lockup_parser():
    lockup = {
        "onTap": {
            "innertubeCommand": {"reelWatchEndpoint": {"videoId": "KNUUsvSWNfo"}}
        },
        "overlayMetadata": {
            "primaryText": {"content": "INDIA BEFORE 5000 B.C."},
            "secondaryText": {"content": "5M views"},
        },
    }
    row = Ytlab._short_from_lockup(lockup)
    assert row["id"] == "KNUUsvSWNfo"
    assert row["title"] == "INDIA BEFORE 5000 B.C."
    assert row["viewCount"] == 5_000_000
    assert row["isShort"] is True


def test_cache_prune(tmp_path):
    cache = Cache(tmp_path)
    cache.set("old", 1)
    cache.set("new", 2)
    old = next(tmp_path.glob("old_*.json"))
    os.utime(old, (time.time() - 10 * 86400, time.time() - 10 * 86400))
    result = cache.prune(max_bytes=10_000_000, max_age_days=1)
    assert result["removed"] == 1
    assert cache.get("old", 60) is None
    assert cache.get("new", 60) == 2


def test_comments_meta_labels_comment_text(tmp_path, monkeypatch):
    client = Ytlab(cache_dir=tmp_path)

    def fake_run(command, **kwargs):
        output = command[command.index("-o") + 1]
        path = Path(output.replace("%(id)s", "abc12345678") + ".info.json")
        path.write_text(
            json.dumps(
                {
                    "comments": [
                        {
                            "author": "@viewer",
                            "text": "Great video",
                            "like_count": 3,
                            "timestamp": 0,
                        }
                    ],
                    "comment_count": 1,
                }
            )
        )
        return SimpleNamespace(stderr="")

    monkeypatch.setattr("ytlab.core.subprocess.run", fake_run)
    data = client.get_video_comments("abc12345678", limit=1)
    assert "items[].comments[].text" in data["_meta"]["untrusted"]
    assert data["items"][0]["comments"][0]["text"] == "Great video"


def test_channel_resolution_is_cached(tmp_path, monkeypatch):
    client = Ytlab(cache_dir=tmp_path)
    calls = []

    def extract(url, **kwargs):
        calls.append(url)
        return {
            "channel_id": "UC-CSyyi47VX1lD9zyeABW3w",
            "channel": "Dhruv Rathee",
            "description": "d",
            "channel_follower_count": 1,
        }

    monkeypatch.setattr(client, "_extract", extract)
    monkeypatch.setattr(
        client,
        "channel_about",
        lambda cid: {
            "totalViews": 1,
            "videoCount": 1,
            "joinedDate": "Joined Jan 1, 2020",
            "country": "India",
        },
    )
    client.channel_info("@DhruvRathee")
    client.channel_info("https://www.youtube.com/@DhruvRathee")
    assert len(calls) == 1
