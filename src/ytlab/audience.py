"""Audience estimates from free public signals.

There is no public per-channel age, gender or income data. YouTube only gives
that to the channel owner. This module returns what can actually be measured:

- topic geography from Google Trends,
- content and comment language mix,
- caption languages offered by recent videos,
- the creator country from the channel About page.

Age, gender and income are returned as null with an explicit confidence of
"none". Nothing here is presented as TubeLab's audience data.
"""
from __future__ import annotations

import re
from collections import Counter

from .core import Ytlab, iso, now

TREND_CACHE_TTL = 7 * 86400
FORMAT_WORDS = {
    "explained", "explainer", "documentary", "documentaries", "video", "videos",
    "full", "guide", "story", "stories", "history", "facts", "reaction", "review",
    "tutorial", "shorts", "short", "compilation", "episode", "part", "series",
}

# Unicode blocks that identify the script, which is enough for the Indian and
# major non-Latin markets this tool is used for. Latin text is labelled "en"
# unless a short stopword check says Spanish, French or Portuguese.
SCRIPT_RANGES = [
    (0x0900, 0x097F, "hi"),
    (0x0980, 0x09FF, "bn"),
    (0x0A00, 0x0A7F, "pa"),
    (0x0A80, 0x0AFF, "gu"),
    (0x0B00, 0x0B7F, "or"),
    (0x0B80, 0x0BFF, "ta"),
    (0x0C00, 0x0C7F, "te"),
    (0x0C80, 0x0CFF, "kn"),
    (0x0D00, 0x0D7F, "ml"),
    (0x0600, 0x06FF, "ar"),
    (0x0E00, 0x0E7F, "th"),
    (0x3040, 0x30FF, "ja"),
    (0xAC00, 0xD7AF, "ko"),
    (0x4E00, 0x9FFF, "zh"),
    (0x0400, 0x04FF, "ru"),
]
LATIN_HINTS = {
    "es": {"el", "la", "los", "las", "que", "de", "una", "para", "con", "por"},
    "fr": {"le", "la", "les", "des", "une", "pour", "avec", "est", "dans"},
    "pt": {"o", "a", "os", "as", "que", "uma", "para", "com", "não", "você"},
}


def script_language(text: str) -> str:
    if not text:
        return "unknown"
    counts: Counter[str] = Counter()
    for char in text:
        code = ord(char)
        for start, end, language in SCRIPT_RANGES:
            if start <= code <= end:
                counts[language] += 1
                break
    if counts:
        language, hits = counts.most_common(1)[0]
        if hits >= max(3, len(text) * 0.05):
            return language
    latin_words = set(re.findall(r"[a-záéíóúñãõçèêàìòùü]+", text.lower()))
    for language, words in LATIN_HINTS.items():
        if len(latin_words & words) >= 3:
            return language
    if re.search(r"[A-Za-z]", text):
        return "en"
    return "unknown"


def trend_query(query: str) -> str:
    words = re.findall(r"[A-Za-z0-9']+", query)
    filtered = [word for word in words if word.lower() not in FORMAT_WORDS]
    return " ".join(filtered[:4]) or query


def language_mix(texts: list[str]) -> list[dict]:
    counts = Counter(script_language(text) for text in texts if text)
    total = sum(counts.values()) or 1
    return [
        {"code": code, "share": round(count / total, 3)}
        for code, count in counts.most_common()
    ]


def _patch_pytrends() -> None:
    """pytrends still passes urllib3's old method_whitelist argument."""
    import urllib3

    original = urllib3.util.Retry.__init__
    if getattr(original, "_ytlab_patched", False):
        return

    def patched(self, *args, **kwargs):
        if "method_whitelist" in kwargs:
            kwargs["allowed_methods"] = kwargs.pop("method_whitelist")
        return original(self, *args, **kwargs)

    patched._ytlab_patched = True  # type: ignore[attr-defined]
    urllib3.util.Retry.__init__ = patched


def trends_interest(
    client: Ytlab,
    query: str,
    geo: str = "",
    timeframe: str = "today 12-m",
) -> dict:
    key = f"trends:{query}:{geo}:{timeframe}"
    cached = client.cache.get(key, TREND_CACHE_TTL)
    if cached is not None:
        return cached
    try:
        _patch_pytrends()
        from pytrends.request import TrendReq

        pytrends = TrendReq(
            hl="en-US", tz=330, timeout=(10, 30), retries=2, backoff_factor=0.5
        )
        pytrends.build_payload([query], timeframe=timeframe, geo=geo)
        frame = pytrends.interest_by_region(
            resolution="COUNTRY", inc_low_vol=True
        )
        scores = frame[frame.columns[0]].sort_values(ascending=False)
        regions = [
            {"region": name, "score": int(value)}
            for name, value in scores.items()
            if value and int(value) > 0
        ][:15]
        related = []
        try:
            related_frame = pytrends.related_queries()[query]["top"]
            if related_frame is not None:
                related = [str(value) for value in related_frame["query"].head(10)]
        except Exception:  # noqa: BLE001 - related queries are a bonus
            related = []
        result = {
            "available": True,
            "query": query,
            "timeframe": timeframe,
            "geo": geo or "world",
            "regions": regions,
            "relatedQueries": related,
        }
    except Exception as exc:  # noqa: BLE001 - trends is a best-effort source
        result = {
            "available": False,
            "query": query,
            "timeframe": timeframe,
            "geo": geo or "world",
            "error": f"{type(exc).__name__}: {exc}",
        }
    if result.get("available"):
        client.cache.set(key, result)
    return result


def _sample_videos(client: Ytlab, query: str | None, channel: str | None) -> list[dict]:
    if channel:
        listing = client.get_channel_videos(channel, limit=20)
        return listing["item"].get("videos") or []
    if query:
        return client.search_videos(query, limit=12)
    return []


def audience_estimate(
    client: Ytlab,
    query: str | None = None,
    channel: str | None = None,
    geo: str = "",
    timeframe: str = "today 12-m",
    comment_samples: int = 100,
) -> dict:
    if not query and not channel:
        raise ValueError("pass query or channel")

    scope = "channel" if channel else "niche"
    channel_data = None
    if channel:
        channel_data = client.get_channel(channel)
        query = query or channel_data["snippet"]["title"]

    videos = _sample_videos(client, query, channel)
    top_videos = sorted(videos, key=lambda video: -(video.get("viewCount") or 0))[:3]
    video_ids = [video["id"] for video in top_videos]

    trend_phrase = trend_query(query or "")
    trends = trends_interest(client, trend_phrase, geo=geo, timeframe=timeframe)
    if len(trends.get("regions") or []) < 3 and trend_phrase.count(" ") >= 1:
        shorter = " ".join(trend_phrase.split()[:2])
        if shorter != trend_phrase:
            alternative = trends_interest(client, shorter, geo=geo, timeframe=timeframe)
            if alternative.get("regions"):
                trends = alternative
                trend_phrase = shorter

    captions: Counter[str] = Counter()
    video_languages: Counter[str] = Counter()
    for video_id in video_ids[:3]:
        try:
            item = client.get_video(video_id)["items"][0]
            for code in item["snippet"].get("subtitleLanguages") or []:
                if code not in {"live_chat", "rechat"}:
                    captions[code.split("-")[0]] += 1
            language = item["snippet"].get("language")
            if language:
                video_languages[language.split("-")[0]] += 1
        except Exception:  # noqa: BLE001
            continue
    caption_languages = [code for code, _ in captions.most_common(15)]

    comments = []
    for video_id in video_ids[:2]:
        try:
            data = client.get_video_comments(video_id, limit=comment_samples // 2)
            comments.extend(
                comment["text"] for comment in data["items"][0]["comments"] if comment.get("text")
            )
        except Exception:  # noqa: BLE001
            continue

    result = {
        "scope": scope,
        "query": query,
        "trendQuery": trend_phrase,
        "time": iso(now()),
        "channel": {
            "id": channel_data["id"],
            "title": channel_data["snippet"]["title"],
            "country": channel_data.get("about", {}).get("country"),
            "subscribers": channel_data["statistics"].get("subscribers"),
        }
        if channel_data
        else None,
        "geography": trends.get("regions", []),
        "geographySource": {
            "source": "Google Trends",
            "available": trends.get("available", False),
            "error": trends.get("error"),
            "timeframe": timeframe,
            "geo": geo or "world",
        },
        "relatedQueries": trends.get("relatedQueries", []),
        "commentLanguages": language_mix(comments),
        "captionLanguages": caption_languages,
        "videoLanguages": [code for code, _ in video_languages.most_common(10)],
        "sampledVideos": video_ids,
        "age": None,
        "gender": None,
        "income": None,
        "confidence": {
            "geography": "medium" if trends.get("available") else "none",
            "language": "low" if comments or caption_languages else "none",
            "age": "none",
            "gender": "none",
            "income": "none",
        },
        "caveats": [
            "Google Trends measures search interest for the topic, not the "
            "channel's actual audience.",
            "Language is inferred from the script of sampled comments and the "
            "caption tracks offered by recent videos.",
            "YouTube does not publish competitor audience age, gender or income. "
            "Those fields are null, not estimates.",
        ],
        "_meta": {"source": "google-trends + youtube-public-signals"},
    }
    return result
