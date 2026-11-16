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

    def search_videos(self, query, sp="", limit=30, pages=1):
        if sp == "":
            return [
                {"channelId": "UC1", "id": "v1", "title": "One", "viewCount": 100},
                {"channelId": "UC2", "id": "v2", "title": "Two", "viewCount": 50},
            ]
        return []

    def get_channel_shorts(self, channel, limit=30):
        shorts = {
            "UC1": [],
            "UC2": [
                {
                    "id": "v3",
                    "title": "Short",
                    "viewCount": 5000,
                    "duration": 30,
                    "publishedAt": "2026-10-03T00:00:00Z",
                },
                *[
                    {
                        "id": f"s{index}",
                        "title": f"Short {index}",
                        "viewCount": 500,
                        "duration": 30,
                        "publishedAt": "2026-10-04T00:00:00Z",
                    }
                    for index in range(2, 7)
                ],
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
                    "averageViews": 2500,
                    "medianViews": 2500,
                    "stdevViews": 100,
                    "count": len(shorts),
                },
                "shorts": shorts,
            },
        }

    def get_channel_videos(self, channel, limit=50):
        videos = {
            "UC1": [
                {
                    "id": "v1",
                    "title": "A hit",
                    "viewCount": 1000,
                    "duration": 600,
                    "publishedAt": "2026-10-01T00:00:00Z",
                },
                {
                    "id": "v2",
                    "title": "A normal video",
                    "viewCount": 100,
                    "duration": 600,
                    "publishedAt": "2026-10-02T00:00:00Z",
                },
                *[
                    {
                        "id": f"v{index}",
                        "title": f"Video {index}",
                        "viewCount": 100,
                        "duration": 600,
                        "publishedAt": "2026-10-03T00:00:00Z",
                    }
                    for index in range(4, 8)
                ],
            ],
            "UC2": [],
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
    assert results["hits"][0]["statistics"]["averageViewsRatio"] == 10.0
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
    shorts = store.results(scan["id"], min_ratio=1.5, kind="short")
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


def test_running_completed_scan_does_not_double_count(tmp_path):
    client = FakeClient(tmp_path / "cache")
    store = ScanStore(client.cache.root / "scans.db")
    scan = store.create(
        "test",
        {"findBy": "query", "query": ["mythology"]},
        max_channels=1,
        video_limit=10,
        expand_top=0,
    )
    first = run_scan(scan["id"], client, store)
    second = run_scan(scan["id"], client, store)
    assert first["status"] == "Completed"
    assert second["status"] == "Completed"
    assert second["progress"]["channelsDone"] == first["progress"]["channelsDone"]
    assert store.counts(scan["id"]) == {
        "channels": 1,
        "videos": first["progress"]["videosSeen"],
    }


def test_cancel_does_not_overwrite_completed(tmp_path):
    client = FakeClient(tmp_path / "cache")
    store = ScanStore(client.cache.root / "scans.db")
    scan = store.create("test", {"findBy": "query", "query": ["x"]})
    store.update(scan["id"], status="Completed")
    result = store.cancel(scan["id"])
    assert result["status"] == "Completed"


def test_dead_worker_is_marked_failed(tmp_path):
    store = ScanStore(tmp_path / "scans.db")
    scan = store.create("test", {"findBy": "query", "query": ["x"]})
    store.update(scan["id"], status="Running", pid=99999999)
    result = store.get(scan["id"])
    assert result["status"] == "Failed"
    assert "worker process exited" in result["error"]


def test_scan_resumes_from_pending_queue(tmp_path):
    client = FakeClient(tmp_path / "cache")
    store = ScanStore(client.cache.root / "scans.db")
    scan = store.create(
        "test",
        {"findBy": "query", "query": ["mythology"]},
        max_channels=1,
        video_limit=10,
        expand_top=0,
    )
    store.queue_add(scan["id"], "UC1", "seed")
    result = run_scan(scan["id"], client, store)
    assert result["status"] == "Completed"
    assert result["progress"]["channelsDone"] == 1
    assert store.counts(scan["id"])["channels"] == 1
