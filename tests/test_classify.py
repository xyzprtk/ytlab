from pathlib import Path

from ytlab.classify import Classifier


class FakeCache:
    root = Path("/tmp/ytlab-test-cache")


class FakeClient:
    timeout = 10
    cache = FakeCache()

    def get_video(self, video_id):
        return {
            "items": [
                {
                    "snippet": {
                        "description": "A detailed description. " * 30,
                        "subtitleLanguages": ["en", "hi"],
                    },
                    "statistics": {
                        "viewCount": 1000,
                        "likeCount": 50,
                        "commentCount": 5,
                        "maxHeight": 1080,
                    },
                    "chapters": [{"title": "One", "startTime": 0}],
                    "duration": 600,
                }
            ]
        }


def videos():
    return [
        {
            "id": "v1",
            "title": "A clear and specific title about the subject",
            "viewCount": 1000,
            "duration": 600,
            "publishedAt": "2026-10-01T00:00:00Z",
        },
        {
            "id": "v2",
            "title": "Another clear and specific title on the topic",
            "viewCount": 900,
            "duration": 600,
            "publishedAt": "2026-10-10T00:00:00Z",
        },
    ]


def test_quality_heuristic_returns_components():
    classifier = Classifier(FakeClient())
    result = classifier._quality("UC1", videos(), samples=2)
    assert result["label"] == "positive"
    assert 80 <= result["score"] <= 100
    assert set(result["components"]) == {
        "titles",
        "description",
        "engagement",
        "consistency",
        "production",
    }
    assert result["components"]["production"]["maxHeight"] == 1080


def test_quality_heuristic_penalises_all_caps_and_short_descriptions():
    class ThinClient(FakeClient):
        def get_video(self, video_id):
            data = super().get_video(video_id)
            data["items"][0]["snippet"]["description"] = "short"
            data["items"][0]["statistics"]["maxHeight"] = 360
            data["items"][0]["statistics"]["likeCount"] = 1
            data["items"][0]["statistics"]["commentCount"] = 0
            data["items"][0]["chapters"] = []
            data["items"][0]["snippet"]["subtitleLanguages"] = []
            return data

    rows = videos()
    rows[0]["title"] = "THIS IS A VERY LOUD TITLE THAT SHOUTS"
    rows[1]["title"] = "THIS ONE SHOUTS TOO"
    result = Classifier(ThinClient())._quality("UC1", rows, samples=2)
    assert result["label"] in {"negative", "neutral"}
    assert result["components"]["titles"]["score"] < 20
    assert result["components"]["description"]["score"] < 10
