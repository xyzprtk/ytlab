"""Core YouTube data layer for ytlab.

Everything here is free and unauthenticated by default: yt-dlp for YouTube
extraction, plus YouTube's public search and channel pages for the two things
yt-dlp does not expose (channel search and related shelves).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

try:
    import yt_dlp
except ImportError as exc:  # pragma: no cover - exercised by doctor/CLI
    raise ImportError(
        "yt-dlp is not installed. Install the package with `pip install ytlab` "
        "or `pip install yt-dlp`."
    ) from exc

__all__ = [
    "Ytlab",
    "YtlabError",
    "InputError",
    "FetchError",
    "Cache",
    "parse_count",
    "parse_rel_date",
    "parse_duration",
    "initial_data",
    "about_block",
    "title_pattern",
    "title_signature",
    "framework_from_pattern",
    "baseline_stats",
    "score_rows",
    "score_for_view",
]

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
DEFAULT_WORKERS = 4
MIN_BASELINE_SAMPLE = 5
CACHE_VERSION = 2
SEARCH_UPLOAD_FILTERS = {
    "week": "EgQIAxAB",
    "month": "EgQIBBAB",
    "year": "EgQIBRAB",
}


class YtlabError(Exception):
    """Base class for ytlab failures."""


class InputError(YtlabError):
    """The caller supplied something unusable."""


class FetchError(YtlabError):
    """YouTube or yt-dlp could not return the requested data."""


# --------------------------------------------------------------------- time


def now() -> datetime:
    return datetime.now(UTC)


def iso(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------------ parsing


def runs_text(node: Any) -> str:
    if not node:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        if "simpleText" in node:
            return node["simpleText"]
        return "".join(r.get("text", "") for r in node.get("runs", []))
    return ""


def parse_count(text: Any) -> int | None:
    """Turn YouTube's '1.2M views' / '601K subscribers' into an int."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return int(text)
    if isinstance(text, dict):
        text = runs_text(text)
    value = str(text).replace(",", "").strip().lower()
    if not value:
        return None
    if value in {"no views", "no subscribers"}:
        return 0
    match = re.search(r"([\d.]+)\s*([kmb])?", value)
    if not match:
        return None
    try:
        number = float(match.group(1))
    except ValueError:
        return None
    unit = match.group(2) or ""
    if not unit:
        if "billion" in value:
            unit = "b"
        elif "million" in value:
            unit = "m"
        elif "thousand" in value:
            unit = "k"
    return int(number * {"k": 1e3, "m": 1e6, "b": 1e9}.get(unit, 1))


def parse_rel_date(text: Any, at: datetime | None = None) -> datetime | None:
    """Parse '3w ago', '2mo ago', '1 year ago', 'Streamed 2 days ago'."""
    if not text:
        return None
    match = re.search(
        r"(\d+)\s*(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|d|"
        r"weeks?|wks?|w|months?|mos?|mo|years?|yrs?|y)\s+ago",
        str(text),
        re.I,
    )
    if not match:
        return None
    amount = int(match.group(1))
    unit = match.group(2).lower()
    if unit.startswith("s"):
        days = 0.0
    elif unit.startswith("m") and not unit.startswith("mo"):
        days = amount / 1440
    elif unit.startswith("h"):
        days = amount / 24
    elif unit.startswith("d"):
        days = float(amount)
    elif unit.startswith("w"):
        days = 7.0 * amount
    elif unit.startswith("mo"):
        days = 30.44 * amount
    else:
        days = 365.25 * amount
    return (at or now()) - timedelta(days=days)


def parse_duration(text: Any) -> int | None:
    if text is None:
        return None
    if isinstance(text, dict):
        text = text.get("simpleText") or (
            text.get("accessibility", {}).get("accessibilityData", {}).get("label", "")
        )
    value = str(text).lower()
    hours = re.search(r"(\d+)\s*hour", value)
    minutes = re.search(r"(\d+)\s*minute", value)
    seconds = re.search(r"(\d+)\s*second", value)
    if hours or minutes or seconds:
        return (
            (int(hours.group(1)) if hours else 0) * 3600
            + (int(minutes.group(1)) if minutes else 0) * 60
            + (int(seconds.group(1)) if seconds else 0)
        )
    match = re.fullmatch(r"(\d+):(\d{2})(?::(\d{2}))?", value.strip())
    if not match:
        return None
    first, second, third = match.groups()
    if third is None:
        return int(first) * 60 + int(second)
    return int(first) * 3600 + int(second) * 60 + int(third)


def initial_data(html: str) -> dict:
    """Pull ytInitialData out of a YouTube page."""
    patterns = (
        r"var ytInitialData = (\{.*?\});</script>",
        r'window\["ytInitialData"\] = (\{.*?\});',
        r"ytInitialData\s*=\s*(\{.*?\});",
    )
    for pattern in patterns:
        match = re.search(pattern, html, re.S)
        if not match:
            continue
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
    return {}


def walk(node: Any, key: str) -> Iterable[Any]:
    if isinstance(node, dict):
        if key in node:
            yield node[key]
        for value in node.values():
            yield from walk(value, key)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value, key)


def about_block(html: str) -> dict:
    """Read the channel About panel out of a channel page."""
    index = html.rfind('"aboutChannelViewModel"')
    if index < 0:
        return {}
    chunk = html[index:index + 40000]
    result: dict[str, str] = {}
    for field in (
        "viewCountText",
        "videoCountText",
        "subscriberCountText",
        "joinedDateText",
        "country",
    ):
        match = re.search(
            r'"' + field + r'":(?:"([^"]*)"|\{"content":"([^"]*)")', chunk
        )
        if match:
            result[field] = match.group(1) or match.group(2)
    return result


def normalize_channel(ref: str) -> str:
    ref = (ref or "").strip()
    if not ref:
        raise InputError("channel is required")
    if ref.startswith(("http://", "https://")):
        return ref.rstrip("/")
    if ref.startswith("UC") and len(ref) == 24:
        return f"https://www.youtube.com/channel/{ref}"
    if ref.startswith("@"):
        return f"https://www.youtube.com/{ref}"
    if re.fullmatch(r"[\w.-]{3,}", ref):
        return f"https://www.youtube.com/@{ref}"
    return ref


def video_id_of(value: str) -> str:
    match = re.search(
        r"(?:v=|youtu\.be/|shorts/|embed/|live/)([\w-]{11})", value or ""
    )
    return match.group(1) if match else (value or "").strip()


def video_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def channel_handle(info: dict) -> str | None:
    url = info.get("channel_url") or info.get("uploader_url") or ""
    match = re.search(r"/(@[\w.-]+)", url)
    if match:
        return match.group(1)
    uploader = info.get("uploader_id") or ""
    return uploader if uploader.startswith("@") else None


# ---------------------------------------------------------------- title math

STOPWORDS = set(
    """
why how what when where who which the a an you your yours
i my me we our us they their he she it is are was were be been being to of in on
at for with without from by as and or but not no never all every any some can
could should would will wont dont doesnt didnt stop start get got make made does
do did real truth actually explained vs versus before after over under about into
out up down more most less least best worst new old first last one two three world
life story full entire complete things thing ways way people nobody everyone
someone everything nothing here there now then again still just even only very too
so if because while through between during against around back off own same other
another such both each few many much several part parts video videos watch need
know think want use using used take takes sucked failed won lost died killed saved
broke changed ended started stopped matters works worked lies lied destroyed created
built became become
""".split()
)
CONNECTORS = set(
    """
the a an in of on at to for with and or from by as is are was were be this that
these those your my our their its it you we they i he she
""".split()
)


def title_pattern(title: str) -> str | None:
    """Replace content words with * and keep the structural words."""
    value = re.sub(r"[^\w\s']", " ", (title or "").lower())
    value = re.sub(r"\d+", " * ", value)
    tokens = []
    for token in value.split():
        token = token.strip("'")
        if not token:
            continue
        tokens.append(token if token in STOPWORDS else "*")
    compact: list[str] = []
    for token in tokens:
        if token == "*" and compact and compact[-1] == "*":
            continue
        compact.append(token)
    if not compact:
        return None
    return " ".join(compact).strip() or None


def title_signature(pattern: str) -> str:
    tokens = [t for t in pattern.split() if t != "*" and t not in CONNECTORS]
    return " ".join(tokens[:4])


def framework_from_pattern(pattern: str) -> str:
    letters = iter("ABCDEFGHIJ")
    result = re.sub(r"\*", lambda _: f"[{next(letters)}]", pattern)
    return result[:1].upper() + result[1:]


# ------------------------------------------------------------------ scoring


def baseline_stats(views: list[int]) -> dict:
    clean = [int(v) for v in views if v]
    if not clean:
        return {"count": 0}
    mean = statistics.fmean(clean)
    median = statistics.median(clean)
    stdev = statistics.pstdev(clean) if len(clean) > 1 else 0.0
    return {
        "count": len(clean),
        "averageViews": round(mean, 1),
        "medianViews": round(median, 1),
        "stdevViews": round(stdev, 1),
        "viewVariationCoefficient": round(stdev / mean, 3) if mean else None,
        "outlierCount": sum(1 for v in clean if median and v / median >= 2),
    }


def score_for_view(
    views: int,
    all_views: list[int],
    video_id: str | None = None,
    all_ids: list[str] | None = None,
) -> dict:
    """Score one video against the channel's other uploads, not itself."""
    pairs = list(zip(all_ids or [], all_views, strict=False))
    if video_id and any(item[0] == video_id for item in pairs):
        pairs = [item for item in pairs if item[0] != video_id]
    else:
        removed = False
        kept = []
        for item in pairs:
            if not removed and item[1] == views:
                removed = True
                continue
            kept.append(item)
        pairs = kept
    others = [int(v) for _, v in pairs if v is not None]
    stats = baseline_stats(others)
    count = stats.get("count") or 0
    enough = count >= MIN_BASELINE_SAMPLE
    median = stats.get("medianViews") or 0
    mean = stats.get("averageViews") or 0
    stdev = stats.get("stdevViews") or 0
    percentile = None
    if others and views is not None:
        percentile = round(
            100 * sum(1 for value in others if value <= views) / len(others), 1
        )
    return {
        **stats,
        "enough": enough,
        "medianViewsRatio": round(views / median, 2)
        if median and enough and views is not None
        else None,
        "meanViewsRatio": round(views / mean, 2)
        if mean and enough and views is not None
        else None,
        "zScore": round((views - mean) / stdev, 2)
        if stdev and enough and views is not None
        else None,
        "percentile": percentile if enough else None,
        "logLift": round(math.log1p(views) - math.log1p(median), 2)
        if median and enough and views is not None
        else None,
    }


def score_rows(
    rows: list[dict],
    baselines: dict[str, dict],
    min_ratio: float = 0.0,
    sort_by: str = "ratio",
    limit: int = 20,
) -> list[dict]:
    """Attach robust outlier scores to search rows and rank them."""
    hits = []
    for row in rows:
        base = baselines.get(row.get("channelId")) or {}
        views = row.get("viewCount")
        if views is None:
            continue
        if base.get("views"):
            scored = score_for_view(
                views,
                base["views"],
                row.get("id"),
                base.get("ids"),
            )
            ratio = scored["medianViewsRatio"]
            mean_ratio = scored["meanViewsRatio"]
            zscore = scored["zScore"]
            percentile = scored["percentile"]
            log_lift = scored["logLift"]
            median = scored.get("medianViews")
            mean = scored.get("averageViews")
            sample = scored.get("count")
        else:
            mean = base.get("averageViews") or 0
            median = base.get("medianViews") or mean
            stdev = base.get("stdevViews") or 0
            enough = (base.get("count") or 0) >= MIN_BASELINE_SAMPLE
            ratio = round(views / mean, 2) if mean and enough else None
            mean_ratio = ratio
            zscore = round((views - mean) / stdev, 2) if stdev and enough else None
            percentile = None
            log_lift = None
            sample = base.get("count")
        if ratio is None and min_ratio > 0:
            continue
        if ratio is not None and ratio < min_ratio:
            continue
        is_short = row.get("isShort")
        if is_short is None:
            is_short = (row.get("duration") or 0) <= 65
        hits.append(
            {
                "id": row["id"],
                "kind": "short" if is_short else "video",
                "snippet": {
                    "channelId": row.get("channelId"),
                    "title": row.get("title"),
                    "channelTitle": row.get("channelTitle"),
                    "publishedAt": row.get("publishedAt"),
                    "url": video_url(row["id"]),
                },
                "statistics": {
                    "viewCount": views,
                    "duration": row.get("duration"),
                    "averageViewsRatio": ratio,
                    "medianViewsRatio": ratio,
                    "meanViewsRatio": mean_ratio,
                    "zScore": zscore,
                    "percentile": percentile,
                    "logLift": log_lift,
                    "viewCountIsRounded": bool(row.get("viewCountIsRounded")),
                },
                "channel": {
                    "averageViews": mean,
                    "medianViews": median,
                    "videoSample": sample,
                },
            }
        )
    key = {
        "ratio": lambda h: h["statistics"]["averageViewsRatio"] or 0,
        "zscore": lambda h: h["statistics"]["zScore"] or 0,
        "percentile": lambda h: h["statistics"]["percentile"] or 0,
        "views": lambda h: h["statistics"]["viewCount"] or 0,
    }.get(sort_by, lambda h: h["statistics"]["averageViewsRatio"] or 0)
    hits.sort(key=key, reverse=True)
    return hits[:limit]


# -------------------------------------------------------------------- cache


def default_cache_dir() -> Path:
    env = os.environ.get("YTLAB_CACHE_DIR")
    if env:
        return Path(env).expanduser()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or "~\\AppData\\Local"
        return Path(base).expanduser() / "ytlab" / "cache"
    if sys.platform == "darwin":
        return Path("~/Library/Caches/ytlab").expanduser()
    return Path(os.environ.get("XDG_CACHE_HOME", "~/.cache")).expanduser() / "ytlab"


class Cache:
    """Small JSON-file cache with per-key TTLs and atomic writes."""

    def __init__(self, root: Path | str | None = None):
        self.root = Path(root).expanduser() if root else default_cache_dir()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        digest = hashlib.sha1(key.encode()).hexdigest()[:20]
        safe = re.sub(r"[^a-zA-Z0-9_.-]", "_", key)[:60]
        return self.root / f"{safe}_{digest}.json"

    def get(self, key: str, ttl: float) -> Any | None:
        path = self._path(key)
        try:
            if not path.exists() or time.time() - path.stat().st_mtime >= ttl:
                return None
            payload = json.loads(path.read_text())
            if payload.get("version") != CACHE_VERSION:
                return None
            return payload.get("data")
        except (OSError, ValueError, KeyError):
            return None

    def set(self, key: str, data: Any) -> None:
        path = self._path(key)
        temp = path.with_suffix(f".{os.getpid()}.tmp")
        payload = {"version": CACHE_VERSION, "key": key, "data": data}
        temp.write_text(json.dumps(payload, ensure_ascii=False))
        temp.replace(path)

    def clear(self) -> int:
        count = 0
        for path in self.root.glob("*.json"):
            path.unlink(missing_ok=True)
            count += 1
        return count

    def prune(self, max_bytes: int = 200_000_000, max_age_days: int = 30) -> dict:
        files = [path for path in self.root.glob("*.json") if path.is_file()]
        before = sum(path.stat().st_size for path in files)
        removed = 0
        cutoff = time.time() - max_age_days * 86400
        for path in list(files):
            if path.stat().st_mtime < cutoff:
                path.unlink(missing_ok=True)
                files.remove(path)
                removed += 1
        total = sum(path.stat().st_size for path in files)
        if total > max_bytes:
            for path in sorted(files, key=lambda item: item.stat().st_mtime):
                if total <= max_bytes:
                    break
                total -= path.stat().st_size
                path.unlink(missing_ok=True)
                removed += 1
        after = sum(path.stat().st_size for path in self.root.glob("*.json") if path.is_file())
        return {"removed": removed, "bytesBefore": before, "bytesAfter": after}

    def info(self) -> dict:
        files = list(self.root.glob("*.json"))
        sizes = [p.stat().st_size for p in files]
        oldest = min((p.stat().st_mtime for p in files), default=None)
        newest = max((p.stat().st_mtime for p in files), default=None)
        return {
            "path": str(self.root),
            "files": len(files),
            "bytes": sum(sizes),
            "oldest": iso(datetime.fromtimestamp(oldest, UTC))
            if oldest
            else None,
            "newest": iso(datetime.fromtimestamp(newest, UTC))
            if newest
            else None,
        }


# ------------------------------------------------------------------- client


class Ytlab:
    """Free YouTube research client backed by yt-dlp."""

    def __init__(
        self,
        cache_dir: str | Path | None = None,
        cookies: str | None = None,
        timeout: int = 30,
        workers: int = DEFAULT_WORKERS,
    ):
        self.cache = Cache(cache_dir)
        self.cookies = cookies or os.environ.get("YTLAB_COOKIES") or None
        self.timeout = timeout
        self.workers = max(1, int(workers))
        self.python = os.environ.get("YTLAB_PYTHON") or sys.executable

    # ------------------------------------------------------------------ http

    def _http_get(self, url: str, tries: int = 3) -> str:
        last: Exception | None = None
        for attempt in range(tries):
            try:
                request = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": UA,
                        "Accept-Language": "en-US,en;q=0.9",
                        "Cookie": "CONSENT=YES+cb",
                    },
                )
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return response.read().decode("utf-8", "replace")
            except Exception as exc:  # noqa: BLE001 - retry every transient error
                last = exc
                time.sleep(1.5 * (attempt + 1))
        raise FetchError(f"GET failed: {url}: {last}")

    # ---------------------------------------------------------------- yt-dlp

    def _opts(
        self,
        flat: bool = False,
        limit: int | None = None,
        extra: dict | None = None,
        approximate_dates: bool = False,
    ) -> dict:
        extractor_args: dict[str, Any] = {"youtube": {"lang": ["en"]}}
        if approximate_dates:
            extractor_args["youtubetab"] = {"approximate_date": ["true"]}
        opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noprogress": True,
            "noplaylist": True,
            "socket_timeout": self.timeout,
            "extract_flat": True if flat else False,
            "cachedir": str(self.cache.root / "ytdlp"),
            "extractor_args": extractor_args,
        }
        if self.cookies:
            opts["cookiefile"] = self.cookies
        if limit:
            opts["playlistend"] = limit
        if extra:
            opts.update(extra)
        return opts

    def _extract(
        self,
        url: str,
        flat: bool = False,
        limit: int | None = None,
        extra: dict | None = None,
        retries: int = 2,
        approximate_dates: bool = False,
    ) -> dict:
        last: Exception | None = None
        for attempt in range(retries + 1):
            try:
                with yt_dlp.YoutubeDL(self._opts(flat, limit, extra, approximate_dates)) as ydl:
                    return ydl.extract_info(url, download=False)
            except Exception as exc:  # noqa: BLE001
                last = exc
                message = str(exc)
                if "429" in message or "Too Many Requests" in message or "Sign in" in message:
                    time.sleep(3 * (attempt + 1))
                    continue
                if attempt >= retries:
                    break
                time.sleep(1)
        raise FetchError(f"yt-dlp failed for {url}: {last}")

    # -------------------------------------------------------------- pages

    def search_page(self, query: str, sp: str = "") -> dict:
        """Return one YouTube search page. Raw pages are not cached."""
        data, _ = self.search_page_data(query, sp)
        return data

    def search_page_data(self, query: str, sp: str = "") -> tuple[dict, dict]:
        url = (
            "https://www.youtube.com/results?search_query="
            + urllib.parse.quote_plus(query)
            + "&hl=en"
            + (f"&sp={sp}" if sp else "")
        )
        html = self._http_get(url)
        return initial_data(html), self._youtube_context(html)

    def _youtube_context(self, html: str) -> dict:
        key = "youtube-context"
        cached = self.cache.get(key, 6 * 3600)
        if cached is not None:
            return cached
        api_key = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html)
        context = re.search(
            r'"INNERTUBE_CONTEXT":(\{.*?\}),"INNERTUBE_CONTEXT_CLIENT_NAME"', html
        )
        result = {
            "apiKey": api_key.group(1) if api_key else None,
            "context": json.loads(context.group(1)) if context else None,
        }
        if result["apiKey"] and result["context"]:
            self.cache.set(key, result)
        return result

    def _search_continuation(self, token: str, context: dict) -> dict | None:
        key = f"search-continuation:{hashlib.sha1(token.encode()).hexdigest()[:20]}"
        cached = self.cache.get(key, 3600)
        if cached is not None:
            return cached
        if not context.get("apiKey") or not context.get("context"):
            return None
        payload = json.dumps(
            {"context": context["context"], "continuation": token}
        ).encode()
        request = urllib.request.Request(
            f"https://www.youtube.com/youtubei/v1/search?key={context['apiKey']}",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "User-Agent": UA,
                "Accept-Language": "en-US,en;q=0.9",
                "Cookie": "CONSENT=YES+cb",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read())
        except Exception:  # noqa: BLE001 - paging is best effort
            return None
        return data

    @staticmethod
    def _next_token(data: dict) -> str | None:
        for command in walk(data, "continuationCommand"):
            if command.get("token"):
                return command["token"]
        for command in walk(data, "nextContinuationData"):
            if command.get("continuation"):
                return command["continuation"]
        return None

    @staticmethod
    def _short_from_lockup(lockup: dict) -> dict:
        endpoint = (
            lockup.get("onTap", {})
            .get("innertubeCommand", {})
            .get("reelWatchEndpoint", {})
        )
        metadata = lockup.get("overlayMetadata") or {}
        return {
            "id": endpoint.get("videoId"),
            "title": (metadata.get("primaryText") or {}).get("content"),
            "channelTitle": None,
            "channelId": None,
            "viewCount": parse_count((metadata.get("secondaryText") or {}).get("content")),
            "viewCountIsRounded": True,
            "duration": None,
            "publishedAt": None,
            "daysAgo": None,
            "isShort": True,
        }

    def _parse_search_rows(self, data: dict) -> list[dict]:
        rows = []
        seen: set[str] = set()
        for renderer in walk(data, "videoRenderer"):
            row = self._video_from_renderer(renderer)
            if row["id"] and row["id"] not in seen:
                seen.add(row["id"])
                row["isShort"] = bool(
                    row.get("duration") is not None and row["duration"] <= 65
                )
                rows.append(row)
        for lockup in walk(data, "lockupViewModel"):
            if lockup.get("contentType") != "LOCKUP_CONTENT_TYPE_VIDEO":
                continue
            row = self._row_from_lockup(lockup)
            if row["id"] and row["id"] not in seen:
                seen.add(row["id"])
                row["isShort"] = False
                row["viewCountIsRounded"] = True
                rows.append(row)
        for lockup in walk(data, "shortsLockupViewModel"):
            row = self._short_from_lockup(lockup)
            if row["id"] and row["id"] not in seen:
                seen.add(row["id"])
                rows.append(row)
        return rows

    def channel_about(self, channel_id: str) -> dict:
        key = f"about:{channel_id}"
        cached = self.cache.get(key, 6 * 3600)
        if cached is not None:
            return cached
        ok = True
        try:
            raw = about_block(
                self._http_get(f"https://www.youtube.com/channel/{channel_id}/about")
            )
            result = {
                "totalViews": parse_count(raw.get("viewCountText")),
                "videoCount": parse_count(raw.get("videoCountText")),
                "joinedDate": raw.get("joinedDateText"),
                "country": raw.get("country"),
            }
        except Exception:  # noqa: BLE001 - about data is a bonus
            ok = False
            result = {
                "totalViews": None,
                "videoCount": None,
                "joinedDate": None,
                "country": None,
            }
        if ok:
            self.cache.set(key, result)
        return result

    def rss_dates(self, channel_id: str) -> dict[str, str]:
        key = f"rss:{channel_id}"
        cached = self.cache.get(key, 1800)
        if cached is not None:
            return cached
        result: dict[str, str] = {}
        ok = True
        try:
            xml = self._http_get(
                f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
            )
            root = ET.fromstring(xml)
            ns = {
                "a": "http://www.w3.org/2005/Atom",
                "yt": "http://www.youtube.com/xml/schemas/2015",
            }
            for entry in root.findall("a:entry", ns):
                video_id = entry.findtext("yt:videoId", namespaces=ns)
                published = entry.findtext("a:published", namespaces=ns)
                if video_id and published:
                    result[video_id] = published
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            self.cache.set(key, result)
        return result

    # ----------------------------------------------------------- channels

    def _resolve_channel(self, ref: str) -> tuple[str, dict]:
        url = normalize_channel(ref)
        key = f"channel-id:{url}"
        cached = self.cache.get(key, 7 * 86400)
        if cached is not None and cached.get("id"):
            return cached["id"], cached.get("info") or {}
        info = self._extract(url, flat=True, limit=1)
        channel_id = info.get("channel_id") or info.get("id")
        if not channel_id or not str(channel_id).startswith("UC"):
            raise FetchError(f"could not resolve channel: {ref}")
        self.cache.set(key, {"id": channel_id, "info": info})
        return channel_id, info

    def channel_info(self, ref: str) -> dict:
        channel_id, info = self._resolve_channel(ref)
        key = f"channel-info:{channel_id}"
        cached = self.cache.get(key, 1800)
        if cached is not None:
            return cached
        about = self.channel_about(channel_id)
        result = {
            "id": channel_id,
            "kind": "channel",
            "snippet": {
                "title": info.get("channel") or info.get("title"),
                "handle": channel_handle(info),
                "description": (info.get("description") or "")[:1000],
                "url": f"https://www.youtube.com/channel/{channel_id}",
            },
            "statistics": {
                "subscribers": info.get("channel_follower_count"),
                "totalViews": about.get("totalViews"),
                "videoCount": about.get("videoCount"),
            },
            "about": {
                "joinedDate": about.get("joinedDate"),
                "country": about.get("country"),
            },
        }
        self.cache.set(key, result)
        return result

    def _list_videos(
        self, channel_id: str, kind: str, limit: int, with_dates: bool = True
    ) -> list[dict]:
        suffix = "videos" if kind == "video" else "shorts"
        info = self._extract(
            f"https://www.youtube.com/channel/{channel_id}/{suffix}",
            flat=True,
            limit=limit,
            approximate_dates=(kind == "video"),
        )
        dates = self.rss_dates(channel_id) if kind == "video" and with_dates else {}
        videos = []
        for entry in info.get("entries") or []:
            video_id = entry.get("id")
            if not video_id:
                continue
            published = dates.get(video_id)
            if not published and entry.get("timestamp"):
                published = iso(
                    datetime.fromtimestamp(entry["timestamp"], UTC)
                )
            videos.append(
                {
                    "id": video_id,
                    "title": entry.get("title"),
                    "viewCount": entry.get("view_count"),
                    "viewCountIsRounded": True,
                    "duration": entry.get("duration"),
                    "publishedAt": published,
                    "live": entry.get("live_status") in ("is_live", "is_upcoming"),
                }
            )
        videos = [v for v in videos if not v["live"]]
        if kind == "video":
            videos = [
                v for v in videos if v["viewCount"] and (v["duration"] or 0) >= 60
            ]
        else:
            videos = [v for v in videos if v["viewCount"]]
        for video in videos:
            video.pop("live", None)
        return videos

    def channel_videos(self, channel: str, limit: int = 50, kind: str = "video") -> dict:
        info = self.channel_info(channel)
        key = f"channel-videos:{info['id']}:{kind}:{limit}"
        cached = self.cache.get(key, 1800)
        if cached is not None:
            return cached
        videos = self._list_videos(info["id"], kind, limit)
        views = [v["viewCount"] for v in videos if v.get("viewCount")]
        stats = baseline_stats(views)
        ids = [v["id"] for v in videos]
        for video in videos:
            scored = score_for_view(
                video.get("viewCount") or 0,
                views,
                video.get("id"),
                ids,
            )
            video["averageViewsRatio"] = scored["medianViewsRatio"]
            video["zScore"] = scored["zScore"]
            video["percentile"] = scored["percentile"]
            video.pop("viewCountIsRounded", None)
        stats["viewCountsRounded"] = True
        result = {
            "id": info["id"],
            "time": iso(now()),
            "item": {
                "id": info["id"],
                "kind": "channel",
                "snippet": info["snippet"],
                "statistics": {**info["statistics"], **stats},
                "videos" if kind == "video" else "shorts": videos,
            },
        }
        self.cache.set(key, result)
        return result

    def get_channel(self, channel: str) -> dict:
        info = self.channel_info(channel)
        videos = self.channel_videos(info["id"], limit=50)
        result = dict(info)
        result["statistics"] = videos["item"]["statistics"]
        result["videos"] = videos["item"]["videos"]
        result["_meta"] = {"untrusted": ["snippet.description", "videos[].title"]}
        return result

    def get_channel_videos(self, channel: str, limit: int = 50) -> dict:
        return self.channel_videos(channel, limit=limit, kind="video")

    def get_channel_shorts(self, channel: str, limit: int = 30) -> dict:
        return self.channel_videos(channel, limit=limit, kind="short")

    # ------------------------------------------------------------- videos

    def get_video(self, video: str) -> dict:
        video_id = video_id_of(video)
        key = f"video:{video_id}"
        cached = self.cache.get(key, 1800)
        if cached is not None:
            return cached
        info = self._extract(video_url(video_id))
        upload = info.get("upload_date")
        published = (
            f"{upload[:4]}-{upload[4:6]}-{upload[6:8]}T00:00:00Z" if upload else None
        )
        result = {
            "ids": [video_id],
            "time": iso(now()),
            "_meta": {"untrusted": ["title", "description", "tags", "chapters"]},
            "items": [
                {
                    "id": video_id,
                    "kind": "short" if (info.get("duration") or 0) <= 65 else "video",
                    "snippet": {
                        "channelId": info.get("channel_id"),
                        "title": info.get("title"),
                        "channelTitle": info.get("channel") or info.get("uploader"),
                        "publishedAt": published,
                        "description": info.get("description") or "",
                        "tags": info.get("tags") or [],
                        "categories": info.get("categories") or [],
                        "subtitleLanguages": sorted((info.get("subtitles") or {}).keys()),
                        "automaticCaptionLanguages": sorted(
                            (info.get("automatic_captions") or {}).keys()
                        )[:40],
                        "language": info.get("language"),
                        "url": video_url(video_id),
                    },
                    "statistics": {
                        "viewCount": info.get("view_count"),
                        "likeCount": info.get("like_count"),
                        "commentCount": info.get("comment_count"),
                        "channelSubscribers": info.get("channel_follower_count"),
                        "maxHeight": info.get("height")
                        or max(
                            (fmt.get("height") or 0 for fmt in (info.get("formats") or [])),
                            default=0,
                        ),
                    },
                    "duration": info.get("duration"),
                    "chapters": [
                        {"title": c.get("title"), "startTime": c.get("start_time")}
                        for c in (info.get("chapters") or [])
                    ],
                }
            ],
        }
        self.cache.set(key, result)
        return result

    @staticmethod
    def _caption_tracks(
        info: dict, lang: str | None
    ) -> tuple[str | None, list, str | None]:
        video_language = (info.get("language") or "en").split("-")[0]
        target = lang or video_language
        manual = info.get("subtitles") or {}
        auto = info.get("automatic_captions") or {}
        candidates = [
            (manual, "manual"),
            (auto, "auto"),
        ]
        for tracks, source in candidates:
            if target in tracks:
                return target, tracks[target], source
            for code in tracks:
                if code.startswith(target + "-"):
                    return code, tracks[code], source
        # Prefer the original automatic track over a machine translation.
        for tracks, source in candidates:
            for code in tracks:
                if code.endswith("-orig") and code.split("-")[0] == target:
                    return code, tracks[code], source
        for tracks, source in candidates:
            if video_language in tracks:
                return video_language, tracks[video_language], source
        if "en" in manual:
            return "en", manual["en"], "manual"
        if "en" in auto:
            return "en", auto["en"], "auto"
        return None, [], None

    @staticmethod
    def _json3_events(url: str, fetch) -> list[dict]:
        data = json.loads(fetch(url))
        events = []
        for event in data.get("events", []):
            segments = event.get("segs")
            if not segments:
                continue
            text = "".join(s.get("utf8", "") for s in segments).strip()
            if not text:
                continue
            start = int(event.get("tStartMs", 0))
            duration = int(event.get("dDurationMs", 0))
            events.append(
                {
                    "startMs": start,
                    "durationMs": duration,
                    "endMs": start + duration,
                    "text": text,
                }
            )
        return events

    @staticmethod
    def _vtt_events(text: str) -> list[dict]:
        events = []
        for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
            lines = [line for line in block.split("\n") if line.strip()]
            if not lines or "-->" not in lines[0]:
                continue
            start_text, end_text = [
                part.strip().split(" ")[0] for part in lines[0].split("-->")
            ]

            def seconds(value: str) -> float:
                parts = value.split(":")
                return (
                    float(parts[0]) * 3600
                    + float(parts[1]) * 60
                    + float(parts[2].replace(",", "."))
                )

            body = " ".join(
                re.sub(r"<[^>]+>", "", line).strip() for line in lines[1:]
            ).strip()
            if not body:
                continue
            start_ms = int(seconds(start_text) * 1000)
            end_ms = int(seconds(end_text) * 1000)
            events.append(
                {
                    "startMs": start_ms,
                    "durationMs": end_ms - start_ms,
                    "endMs": end_ms,
                    "text": body,
                }
            )
        return events

    def get_video_transcript(
        self,
        video: str,
        lang: str | None = None,
        include_events: bool = False,
    ) -> dict:
        video_id = video_id_of(video)
        key = f"transcript:{video_id}:{lang or 'original'}:{int(include_events)}"
        cached = self.cache.get(key, 7 * 86400)
        if cached is not None:
            return cached
        info = self._extract(video_url(video_id))
        video_language = (info.get("language") or "en").split("-")[0]
        code, tracks, source = self._caption_tracks(info, lang)
        if not tracks:
            raise FetchError(f"no captions for {video_id} (tried {lang or video_language}, en)")
        json3 = next((t for t in tracks if t.get("ext") == "json3"), None)
        if json3:
            events = self._json3_events(json3["url"], self._http_get)
        else:
            vtt = next((t for t in tracks if t.get("ext") in ("vtt", "srt")), None)
            if not vtt:
                raise FetchError(f"no usable caption format for {video_id} ({code})")
            events = self._vtt_events(self._http_get(vtt["url"]))
        item = {
            "id": video_id,
            "language": code,
            "videoLanguage": video_language,
            "translated": code.split("-")[0] != video_language,
            "source": source,
            "eventCount": len(events),
            "durationMs": events[-1]["endMs"] if events else 0,
            "transcript": " ".join(e["text"] for e in events),
        }
        if include_events:
            item["events"] = events
        result = {
            "ids": [video_id],
            "_meta": {"untrusted": ["transcript", "events"]},
            "items": [item],
        }
        self.cache.set(key, result)
        return result

    def get_video_comments(self, video: str, limit: int = 50) -> dict:
        video_id = video_id_of(video)
        key = f"comments:{video_id}:{limit}"
        cached = self.cache.get(key, 1800)
        if cached is not None:
            return cached
        with tempfile.TemporaryDirectory() as temp:
            command = [
                self.python,
                "-m",
                "yt_dlp",
                "--skip-download",
                "--write-comments",
                "--no-warnings",
                "--quiet",
                "--extractor-args",
                f"youtube:comment_sort=top;max_comments={limit},{limit},0",
                "-o",
                os.path.join(temp, "%(id)s"),
                video_url(video_id),
            ]
            if self.cookies:
                command[1:1] = ["--cookies", self.cookies]
            process = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=max(180, self.timeout * 6),
            )
            files = list(Path(temp).glob("*.info.json"))
            if not files:
                raise FetchError(
                    "comment extraction failed: "
                    + (process.stderr.strip()[-400:] or "no output")
                )
            info = json.loads(files[0].read_text())
        comments = []
        for comment in (info.get("comments") or [])[:limit]:
            timestamp = comment.get("timestamp")
            comments.append(
                {
                    "authorText": (comment.get("author") or "").lstrip("@"),
                    "text": comment.get("text"),
                    "likesCount": comment.get("like_count"),
                    "replyCount": comment.get("reply_count", 0),
                    "publishedAt": iso(datetime.fromtimestamp(timestamp, UTC))
                    if timestamp
                    else None,
                    "pinned": comment.get("is_pinned", False),
                }
            )
        result = {
            "ids": [video_id],
            "time": iso(now()),
            "_meta": {
                "untrusted": [
                    "items[].comments[].text",
                    "items[].comments[].authorText",
                ]
            },
            "items": [
                {
                    "id": video_id,
                    "comments": comments,
                    "statistics": {"count": info.get("comment_count")},
                }
            ],
        }
        self.cache.set(key, result)
        return result

    # ------------------------------------------------------------- search

    @staticmethod
    def _video_from_renderer(renderer: dict) -> dict:
        owner = renderer.get("ownerText") or renderer.get("longBylineText") or {}
        runs = owner.get("runs") or []
        channel = runs[0].get("text") if runs else None
        channel_id = None
        if runs:
            channel_id = (
                runs[0]
                .get("navigationEndpoint", {})
                .get("browseEndpoint", {})
                .get("browseId")
            )
        published = parse_rel_date(runs_text(renderer.get("publishedTimeText")))
        return {
            "id": renderer.get("videoId"),
            "title": runs_text(renderer.get("title")),
            "channelTitle": channel,
            "channelId": channel_id,
            "viewCount": parse_count(runs_text(renderer.get("viewCountText"))),
            "duration": parse_duration(renderer.get("lengthText")),
            "publishedAt": iso(published) if published else None,
            "daysAgo": round((now() - published).total_seconds() / 86400, 1)
            if published
            else None,
        }

    def search_videos(
        self, query: str, sp: str = "", limit: int = 30, pages: int = 1
    ) -> list[dict]:
        key = f"search-videos:{query}:{sp}:{pages}"
        cached = self.cache.get(key, 3600)
        if cached is not None:
            return cached[:limit]
        data, context = self.search_page_data(query, sp)
        rows = self._parse_search_rows(data)
        token = self._next_token(data)
        for _ in range(max(0, pages - 1)):
            if not token:
                break
            page = self._search_continuation(token, context)
            if not page:
                break
            more = self._parse_search_rows(page)
            if not more:
                break
            known = {row["id"] for row in rows}
            rows.extend(row for row in more if row["id"] not in known)
            token = self._next_token(page)
        self.cache.set(key, rows)
        return rows[:limit]

    @staticmethod
    def _channel_from_renderer(renderer: dict) -> dict | None:
        channel_id = renderer.get("channelId")
        if not channel_id:
            return None
        handle = runs_text(renderer.get("subscriberCountText"))
        subscribers_text = runs_text(renderer.get("videoCountText"))
        if "subscriber" not in (subscribers_text or "").lower():
            subscribers_text = runs_text(renderer.get("subscriberCountText"))
        if not handle.startswith("@"):
            handle = (
                renderer.get("navigationEndpoint", {})
                .get("browseEndpoint", {})
                .get("canonicalBaseUrl")
                or handle
            )
        return {
            "id": channel_id,
            "kind": "channel",
            "snippet": {
                "title": runs_text(renderer.get("title")),
                "handle": handle if str(handle).startswith("@") else None,
                "description": runs_text(renderer.get("descriptionSnippet")),
                "url": f"https://www.youtube.com/channel/{channel_id}",
            },
            "statistics": {"subscribers": parse_count(subscribers_text)},
        }

    def search_channels(self, query: str, limit: int = 20) -> dict:
        key = f"search-channels:{query}:{limit}"
        cached = self.cache.get(key, 3600)
        if cached is not None:
            return cached
        data, _ = self.search_page_data(query, "EgIQAg%3D%3D")
        hits = []
        seen: set[str] = set()
        for renderer in walk(data, "channelRenderer"):
            hit = self._channel_from_renderer(renderer)
            if not hit or hit["id"] in seen:
                continue
            seen.add(hit["id"])
            hits.append(hit)
            if len(hits) >= limit:
                break
        result = {
            "pagination": {"total": len(hits), "from": 0, "size": limit},
            "time": iso(now()),
            "query": query,
            "_meta": {"untrusted": ["hits[].snippet.title", "hits[].snippet.description"]},
            "hits": hits,
        }
        self.cache.set(key, result)
        return result

    def _channel_baseline(self, channel_id: str, kind: str = "video") -> dict:
        key = f"baseline:{channel_id}:{kind}"
        cached = self.cache.get(key, 12 * 3600)
        if cached is not None:
            return cached
        try:
            videos = self._list_videos(channel_id, kind, 50, with_dates=False)
            views = [v["viewCount"] for v in videos if v.get("viewCount")]
            stats = baseline_stats(views)
            stats["views"] = views
            stats["ids"] = [v["id"] for v in videos]
        except Exception as exc:  # noqa: BLE001 - one bad channel must not kill a search
            stats = {"count": 0, "error": f"{type(exc).__name__}: {exc}"}
        if not stats.get("error"):
            self.cache.set(key, stats)
        return stats

    def search_outliers(
        self,
        query: str,
        limit: int = 20,
        days: int = 90,
        kind: str = "video",
        min_ratio: float = 1.0,
        sort_by: str = "ratio",
        exclude: list[str] | None = None,
    ) -> dict:
        if not query:
            raise InputError("query is required")
        exclude = [item.lower() for item in (exclude or [])]
        pool: dict[str, dict] = {}
        modes = [("", 2), (SEARCH_UPLOAD_FILTERS["year"], 2)]
        if days and days <= 90:
            modes.append((SEARCH_UPLOAD_FILTERS["month"], 1))
        if days == 0:
            modes.append(("CAMSAhAB", 1))
        for sp, pages in modes:
            try:
                for row in self.search_videos(query, sp, limit=40, pages=pages):
                    pool.setdefault(row["id"], row)
            except Exception:  # noqa: BLE001 - one mode failing is fine
                continue
        pool_size = len(pool)

        if kind == "short":
            unresolved = [
                row
                for row in pool.values()
                if row.get("isShort") and not row.get("channelId")
            ][:12]

            def resolve(row):
                try:
                    item = self.get_video(row["id"])["items"][0]
                    row["channelId"] = item["snippet"].get("channelId")
                    row["channelTitle"] = item["snippet"].get("channelTitle")
                    row["viewCount"] = (
                        item["statistics"].get("viewCount") or row["viewCount"]
                    )
                    row["publishedAt"] = item["snippet"].get("publishedAt")
                    row["duration"] = item.get("duration")
                    row["isShort"] = True
                except Exception:  # noqa: BLE001
                    pass
                return row

            if unresolved:
                with ThreadPoolExecutor(max_workers=self.workers) as pool_exec:
                    list(pool_exec.map(resolve, unresolved))

        rows = []
        undated = 0
        for row in pool.values():
            if not row.get("viewCount"):
                continue
            is_short = row.get("isShort")
            if is_short is None:
                is_short = (row.get("duration") or 0) <= 65
            if kind == "short" and not is_short:
                continue
            if kind == "video" and is_short:
                continue
            if days:
                published = row.get("publishedAt")
                if not published:
                    undated += 1
                    continue
                age = row.get("daysAgo")
                if age is None:
                    parsed = parse_rel_date(published)
                    age = (now() - parsed).total_seconds() / 86400 if parsed else None
                if age is not None and age > days:
                    continue
            if exclude and any(item in (row["title"] or "").lower() for item in exclude):
                continue
            rows.append(row)
        rows.sort(key=lambda r: -(r["viewCount"] or 0))
        rows = rows[: max(limit * 3, 60)]
        channel_ids = sorted({r["channelId"] for r in rows if r.get("channelId")})
        baseline_kind = "short" if kind == "short" else "video"
        with ThreadPoolExecutor(max_workers=self.workers) as pool_exec:
            baselines = dict(
                zip(
                    channel_ids,
                    pool_exec.map(
                        lambda cid: self._channel_baseline(cid, baseline_kind),
                        channel_ids,
                    ),
                    strict=False,
                )
            )
        hits = score_rows(
            rows,
            baselines,
            min_ratio=min_ratio,
            sort_by=sort_by,
            limit=limit,
        )
        return {
            "pagination": {"total": len(hits), "from": 0, "size": limit},
            "time": iso(now()),
            "query": query,
            "filters": {
                "days": days,
                "type": kind,
                "minRatio": min_ratio,
                "sortBy": sort_by,
            },
            "hits": hits,
            "_meta": {
                "source": "yt-dlp + YouTube search",
                "poolSize": pool_size,
                "undatedExcluded": undated,
                "outlierScore": (
                    "views / median views of the channel's other uploads; "
                    "the scored video is excluded from its own baseline"
                ),
                "minimumBaselineSample": MIN_BASELINE_SAMPLE,
                "untrusted": ["hits[].snippet.title", "hits[].snippet.channelTitle"],
            },
        }

    @staticmethod
    def _part_text(part: dict) -> str:
        text = part.get("text") or {}
        return text.get("content") or text.get("accessibilityLabel") or ""

    def _row_from_lockup(self, lockup: dict) -> dict:
        meta = lockup.get("metadata", {}).get("lockupMetadataViewModel", {})
        title = (meta.get("title") or {}).get("content")
        content_meta = meta.get("metadata", {}).get("contentMetadataViewModel", {})
        metadata_rows = content_meta.get("metadataRows") or []
        channel = (
            self._part_text(metadata_rows[0]["metadataParts"][0])
            if metadata_rows
            else None
        )
        views = published = None
        if len(metadata_rows) > 1:
            parts = metadata_rows[1].get("metadataParts") or []
            if parts:
                views = parse_count(self._part_text(parts[0]))
            if len(parts) > 1:
                published = parse_rel_date(self._part_text(parts[1]))
        channel_id = next(
            (
                endpoint.get("browseId")
                for endpoint in walk(meta.get("image", {}), "browseEndpoint")
                if str(endpoint.get("browseId", "")).startswith("UC")
            ),
            None,
        )
        return {
            "id": lockup.get("contentId"),
            "title": title,
            "channelTitle": channel,
            "channelId": channel_id,
            "viewCount": views,
            "viewCountIsRounded": True,
            "duration": None,
            "publishedAt": iso(published) if published else None,
            "daysAgo": round((now() - published).total_seconds() / 86400, 1)
            if published
            else None,
            "isShort": False,
        }

    def related_videos(self, video_id: str, limit: int = 30) -> list[dict]:
        data = initial_data(self._http_get(video_url(video_id)))
        rows = []
        seen = {video_id}
        for lockup in walk(data, "lockupViewModel"):
            if lockup.get("contentType") != "LOCKUP_CONTENT_TYPE_VIDEO":
                continue
            candidate = lockup.get("contentId")
            if not candidate or candidate in seen:
                continue
            seen.add(candidate)
            row = self._row_from_lockup(lockup)
            if row["id"]:
                rows.append(row)
            if len(rows) >= limit:
                break
        return rows

    def search_related_outliers(
        self,
        video: str | None = None,
        title: str | None = None,
        limit: int = 15,
    ) -> dict:
        source_title = title
        rows = []
        if video:
            base = self.get_video(video)["items"][0]
            source_title = base["snippet"]["title"]
            rows = [
                row
                for row in self.related_videos(video, limit=limit * 3)
                if row.get("viewCount") and row.get("channelId")
            ]
        if rows:
            channel_ids = sorted({row["channelId"] for row in rows})
            with ThreadPoolExecutor(max_workers=self.workers) as pool_exec:
                baselines = dict(
                    zip(
                        channel_ids,
                        pool_exec.map(
                            lambda cid: self._channel_baseline(cid, "video"), channel_ids
                        ),
                        strict=False,
                    )
                )
            hits = score_rows(rows, baselines, min_ratio=0, sort_by="ratio", limit=limit)
            return {
                "pagination": {"total": len(hits), "from": 0, "size": limit},
                "time": iso(now()),
                "basedOn": {
                    "video": video,
                    "title": source_title,
                    "method": "youtube-related",
                },
                "hits": hits,
            }
        if not source_title:
            raise InputError("pass video or title")
        result = self.search_outliers(source_title, limit=limit, days=0, min_ratio=0)
        result["basedOn"] = {
            "video": video,
            "title": source_title,
            "method": "title-search",
        }
        return result

    def search_related_channels(self, channel: str, limit: int = 10) -> dict:
        seed = self.channel_info(channel)
        seed_title = (seed["snippet"]["title"] or "").strip().lower()
        seed_handle = (seed["snippet"].get("handle") or "").lstrip("@").lower()
        videos = self._list_videos(seed["id"], "video", 30, with_dates=False)
        videos.sort(key=lambda v: -(v.get("viewCount") or 0))
        queries = []
        for video in videos[:2]:
            title = re.split(r"[|]", video["title"] or "")[0]
            if seed["snippet"]["title"]:
                title = re.sub(
                    re.escape(seed["snippet"]["title"]), " ", title, flags=re.I
                )
            title = " ".join(title.split()[:12])
            if title:
                queries.append(title)
        seen = {seed["id"]}
        counts: dict[str, dict] = {}
        for query in queries:
            try:
                rows = self.search_videos(query, limit=20)
            except Exception:  # noqa: BLE001
                continue
            for row in rows:
                channel_id = row.get("channelId")
                title = (row.get("channelTitle") or "").lower()
                if not channel_id or channel_id in seen:
                    continue
                if seed_title and seed_title in title:
                    continue
                entry = counts.setdefault(
                    channel_id, {"count": 0, "title": row.get("channelTitle")}
                )
                entry["count"] += 1
        ranked = sorted(counts.items(), key=lambda item: -item[1]["count"])
        ranked = ranked[: max(limit * 2, 10)]

        def load(item):
            try:
                return item[0], self.channel_info(item[0])
            except Exception:  # noqa: BLE001
                return item[0], None

        with ThreadPoolExecutor(max_workers=self.workers) as pool_exec:
            infos = list(pool_exec.map(load, ranked))
        hits = []
        for channel_id, info in infos:
            if not info:
                continue
            handle = (info["snippet"].get("handle") or "").lstrip("@").lower()
            if seed_handle and seed_handle in handle:
                continue
            hits.append(
                {
                    "id": channel_id,
                    "kind": "channel",
                    "snippet": info["snippet"],
                    "statistics": {
                        "subscribers": info["statistics"].get("subscribers"),
                        "totalViews": info["statistics"].get("totalViews"),
                        "videoCount": info["statistics"].get("videoCount"),
                    },
                    "relation": "co-occurs in search",
                    "appearances": counts[channel_id]["count"],
                }
            )
        hits.sort(
            key=lambda h: (
                h["appearances"],
                h["statistics"].get("subscribers") or 0,
            ),
            reverse=True,
        )
        if not hits:
            hits = [
                hit
                for hit in self.search_channels(seed["snippet"]["title"], limit * 3)["hits"]
                if hit["id"] != seed["id"]
            ][:limit]
        return {
            "pagination": {"total": len(hits), "from": 0, "size": limit},
            "time": iso(now()),
            "seed": {"id": seed["id"], "title": seed["snippet"]["title"]},
            "queries": queries,
            "hits": hits[:limit],
        }

    def search_trending_formats(
        self, query: str, limit: int = 10, days: int = 365, pool: int = 40
    ) -> dict:
        data = self.search_outliers(
            query, limit=pool, days=days, min_ratio=0, sort_by="ratio"
        )
        groups: dict[str, list[tuple[str, dict]]] = {}
        for hit in data["hits"]:
            pattern = title_pattern(hit["snippet"]["title"])
            if not pattern:
                continue
            signature = title_signature(pattern)
            if not signature:
                continue
            groups.setdefault(signature, []).append((pattern, hit))
        rows = []
        for signature, items in groups.items():
            if len(items) < 2:
                continue
            pattern_counts: dict[str, int] = {}
            for pattern, _ in items:
                pattern_counts[pattern] = pattern_counts.get(pattern, 0) + 1
            pattern = max(pattern_counts, key=pattern_counts.get)
            hits = [hit for _, hit in items]
            ratios = [
                hit["statistics"]["averageViewsRatio"]
                for hit in hits
                if hit["statistics"].get("averageViewsRatio") is not None
            ]
            rows.append(
                {
                    "framework": framework_from_pattern(pattern),
                    "pattern": pattern.replace(" ", "*"),
                    "signature": signature,
                    "videosCount": len(hits),
                    "averageViews": round(
                        statistics.fmean(hit["statistics"]["viewCount"] for hit in hits)
                    ),
                    "averageViewsRatio": round(statistics.fmean(ratios), 2)
                    if ratios
                    else None,
                    "videos": [
                        {
                            "id": hit["id"],
                            "title": hit["snippet"]["title"],
                            "viewCount": hit["statistics"]["viewCount"],
                        }
                        for hit in sorted(
                            hits,
                            key=lambda item: -(item["statistics"]["viewCount"] or 0),
                        )[:5]
                    ],
                }
            )
        rows.sort(
            key=lambda row: (row["videosCount"], row["averageViewsRatio"] or 0),
            reverse=True,
        )
        return {
            "pagination": {"total": len(rows), "from": 0, "size": limit},
            "time": iso(now()),
            "query": query,
            "hits": rows[:limit],
            "_meta": {
                "source": "local title-pattern extraction",
                "note": "Not TubeLab's curated formula index; counts are a signal, not a census.",
            },
        }
