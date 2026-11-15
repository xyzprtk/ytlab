import os

import pytest

from ytlab.core import Ytlab

pytestmark = [
    pytest.mark.network,
    pytest.mark.skipif(
        os.environ.get("YTLAB_NETWORK") != "1",
        reason="set YTLAB_NETWORK=1 to hit YouTube",
    ),
]


def test_video_smoke(tmp_path):
    client = Ytlab(cache_dir=tmp_path)
    data = client.get_video("dQw4w9WgXcQ")
    item = data["items"][0]
    assert item["id"] == "dQw4w9WgXcQ"
    assert item["statistics"]["viewCount"] > 0
    assert item["snippet"]["title"]


def test_transcript_smoke(tmp_path):
    client = Ytlab(cache_dir=tmp_path)
    data = client.get_video_transcript("dQw4w9WgXcQ", lang="en")
    assert data["items"][0]["events"]
    assert data["items"][0]["transcript"]
