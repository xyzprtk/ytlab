from ytlab.core import score_rows


def rows():
    return [
        {
            "id": "a",
            "title": "A",
            "channelId": "c1",
            "channelTitle": "C1",
            "viewCount": 1000,
            "duration": 600,
            "publishedAt": "2026-01-01T00:00:00Z",
        },
        {
            "id": "b",
            "title": "B",
            "channelId": "c2",
            "channelTitle": "C2",
            "viewCount": 500,
            "duration": 600,
            "publishedAt": "2026-01-01T00:00:00Z",
        },
    ]


def baselines():
    return {
        "c1": {
            "count": 10,
            "averageViews": 500,
            "medianViews": 500,
            "stdevViews": 100,
        },
        "c2": {"count": 3, "averageViews": 100, "medianViews": 100, "stdevViews": 50},
    }


def test_scores_ratio_and_zscore():
    hits = score_rows(rows(), baselines(), min_ratio=0)
    first = next(hit for hit in hits if hit["id"] == "a")
    assert first["statistics"]["averageViewsRatio"] == 2.0
    assert first["statistics"]["zScore"] == 5.0
    assert first["channel"]["videoSample"] == 10


def test_small_baseline_is_not_scored():
    hits = score_rows(rows(), baselines(), min_ratio=0)
    second = next(hit for hit in hits if hit["id"] == "b")
    assert second["statistics"]["averageViewsRatio"] is None
    assert second["statistics"]["zScore"] is None


def test_min_ratio_drops_unscored_and_low_rows():
    hits = score_rows(rows(), baselines(), min_ratio=1.0)
    assert [hit["id"] for hit in hits] == ["a"]


def test_sort_and_limit():
    hits = score_rows(rows(), baselines(), min_ratio=0, sort_by="views", limit=1)
    assert len(hits) == 1
    assert hits[0]["id"] == "a"
