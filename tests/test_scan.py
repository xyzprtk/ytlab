from pathlib import Path

from ytlab.scan import ScanStore, run_scan, start_scan


class FakeCache:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)


class FakeClient:
    def __init__(self, root):
        self.cache = FakeCache(root)
        self.python = "python3"

    def search_videos(self, query, sp="", limit=30):
        if sp == "":
            return [
                {"channelId": "UC1", "id": "v1", "title": "One", "viewCount": 100},
                {"channelId": "UC2", "id": "v2", "title": "Two", "viewCount": 50},
            ]
        return []

    def get_channel_videos(self, channel, limit=50):
        videos = {
            "UC1": [
                {
                    "id": "v1",
                    "title": "A hit",
                    "viewCount": 1000,
                    "duration": 600,
                    "publishedAt": "2026-10-01T00:00:00Z",
                    "url": "https://www.youtube.com/watch?v=v1",
                },
                {
                    "id": "v2",
                    "title": "A normal video",
                    "viewCount": 100,
                    "duration": 600,
                    "publishedAt": "2026-10-02T00:00:00Z",
                    "url": "https://www.youtube.com/watch?v=v2",
                },
            ],
            "UC2": [
                {
                    "id": "v3",
                    "title": "Short",
                    "viewCount": 5000,
                    "duration": 30,
                    "publishedAt": "2026-10-03T00:00:00Z",
                    "url": "https://www.youtube.com/watch?v=v3",
                }
            ],
        }[channel]
        return {
            "id": channel,
            "item": {
                "snippet": {"title": channel, "handle": "@" + channel.lower()},
                "statistics": {
                    "subscribers": 1000,
                    "totalViews": 10000,
                    "videoCount": 10,
                    "averageViews": 550,
                    "medianViews": 550,
                    "stdevViews": 450,
                    "count": len(videos),
                },
                "videos": videos,
            },
        }


def test_store_create_and_list(tmp_path):
    store = ScanStore(tmp_path / "scans.db")
    scan = store.create("test", {"findBy": "query", "query": ["x"]})
    assert scan["status"] == "Queued"
    assert scan["progress"]["channelsDone"] == 0
    assert store.list()[0]["id"] == scan["id"]
    assert store.get(scan["id"])["name"] == "test"


def test_run_scan_finds_outliers(tmp_path):
    client = FakeClient(tmp_path / "cache")
    store = ScanStore(client.cache.root / "scans.db")
    scan = store.create(
        "test",
        {"findBy": "query", "query": ["mythology"]},
        max_channels=2,
        video_limit=10,
        expand_top=0,
        threshold=1.5,
    )
    result = run_scan(scan["id"], client, store)
    assert result["status"] == "Completed"
    assert result["progress"]["channelsDone"] == 2
    assert result["progress"]["outliersFound"] == 2
    results = store.results(scan["id"], min_ratio=1.5)
    assert [hit["id"] for hit in results["hits"]] == ["v1"]
    assert results["hits"][0]["statistics"]["averageViewsRatio"] == 1.82
    contains = store.results(scan["id"], min_ratio=0, contains="normal")
    assert [hit["id"] for hit in contains["hits"]] == ["v2"]


def test_scan_results_filter_kind(tmp_path):
    client = FakeClient(tmp_path / "cache")
    store = ScanStore(client.cache.root / "scans.db")
    scan = store.create(
        "test",
        {"findBy": "channels", "query": ["UC2"], "channels": ["UC2"]},
        max_channels=1,
        video_limit=10,
        expand_top=0,
    )
    run_scan(scan["id"], client, store)
    shorts = store.results(scan["id"], min_ratio=0, kind="short")
    assert [hit["id"] for hit in shorts["hits"]] == ["v3"]
    videos = store.results(scan["id"], min_ratio=0, kind="video")
    assert videos["hits"] == []


def test_canceled_scan_does_not_run(tmp_path):
    client = FakeClient(tmp_path / "cache")
    store = ScanStore(client.cache.root / "scans.db")
    scan = store.create("test", {"findBy": "query", "query": ["x"]})
    store.cancel(scan["id"])
    result = run_scan(scan["id"], client, store)
    assert result["status"] == "Canceled"


def test_start_scan_foreground(tmp_path):
    client = FakeClient(tmp_path / "cache")
    result = start_scan(
        client,
        query="mythology",
        foreground=True,
        max_channels=1,
        video_limit=10,
        expand_top=0,
    )
    assert result["status"] == "Completed"
    assert result["progress"]["channelsDone"] == 1
