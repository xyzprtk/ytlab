import json

from ytlab.core import Cache


def test_cache_round_trip(tmp_path):
    cache = Cache(tmp_path)
    cache.set("hello", {"value": 1})
    assert cache.get("hello", 60) == {"value": 1}


def test_cache_ttl_expires(tmp_path):
    cache = Cache(tmp_path)
    cache.set("hello", {"value": 1})
    assert cache.get("hello", 0) is None


def test_cache_clear_and_info(tmp_path):
    cache = Cache(tmp_path)
    cache.set("one", 1)
    cache.set("two", 2)
    info = cache.info()
    assert info["files"] == 2
    assert info["bytes"] > 0
    assert cache.clear() == 2
    assert cache.info()["files"] == 0


def test_cache_ignores_corrupt_files(tmp_path):
    cache = Cache(tmp_path)
    cache.set("hello", 1)
    for path in tmp_path.glob("*.json"):
        path.write_text("{not json")
    assert cache.get("hello", 60) is None


def test_cache_file_contains_version(tmp_path):
    cache = Cache(tmp_path)
    cache.set("hello", 1)
    payload = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert payload["version"] == 1
    assert payload["key"] == "hello"
