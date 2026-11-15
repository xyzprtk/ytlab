"""Local MCP server with the same tool names as TubeLab's YouTube MCP."""
from __future__ import annotations

import argparse
import functools
import json
import re
from datetime import datetime, timezone

from . import __version__
from .audience import audience_estimate
from .classify import Classifier
from .core import Ytlab
from .scan import ScanStore
from .scan import start_scan as _start_scan

try:
    from mcp.server.mcpserver import MCPServer
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "The mcp package is missing. Install with `pip install 'ytlab[mcp]'` "
        "or `pip install mcp`."
    ) from exc

IGNORED_FILTERS = (
    "revenueMonthlyEstimation, rpmEstimation, monetizationAdsense, "
    "monetizationSponsored, classificationQuality, classificationIsFaceless, "
    "classificationIsOnCamera, audienceRegion, audienceAge, audienceDominantGender, "
    "audienceDominantIncome, detectionsMonetization, detectionsMadeWithAI"
)


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False)


RECENCY_TOKENS = {
    "week": 7,
    "month": 30,
    "trimester": 90,
    "semester": 180,
    "year": 365,
}


def _days_since(value: str) -> int:
    if not value:
        return 0
    if str(value).lower() in RECENCY_TOKENS:
        return RECENCY_TOKENS[str(value).lower()]
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return 0
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return max(0, int((datetime.now(timezone.utc) - moment).total_seconds() / 86400))


def _clean_channel(value: str) -> str:
    return re.sub(r"^https?://(www\.)?youtube\.com/", "", str(value)).strip("/")


def _limit(size: int, limit: int, fallback: int = 20) -> int:
    return int(limit or size or fallback)


def _text(value) -> str:
    if isinstance(value, list):
        return " ".join(str(item) for item in value)
    return str(value or "")


def create_server(client: Ytlab | None = None) -> MCPServer:
    client = client or Ytlab()
    scan_store = ScanStore(client.cache.root / "scans.db")
    server = MCPServer(
        name="ytlab",
        version=__version__,
        instructions=(
            "Free YouTube research backed by yt-dlp. Same tool names as TubeLab's "
            "YouTube MCP. Outlier scores come from each channel's recent uploads. "
            "Revenue, RPM, monetization and audience age/gender/income are not "
            "available offline. Audience geography uses Google Trends. Faceless "
            "and quality labels are local estimates. Scans run locally in SQLite."
        ),
    )

    def tool(description: str):
        """Register a tool that returns JSON errors instead of protocol errors."""

        def register(function):
            @functools.wraps(function)
            def wrapped(*args, **kwargs):
                try:
                    return function(*args, **kwargs)
                except Exception as exc:  # noqa: BLE001 - report to the agent
                    return _json(
                        {"error": {"type": type(exc).__name__, "message": str(exc)}}
                    )

            return server.tool(description=description)(wrapped)

        return register

    @tool("Search YouTube channels by keyword. Live YouTube data.")
    def search_channels(
        query: str | list[str] = "",
        size: int = 20,
        limit: int = 0,
        subscribersFrom: int = 0,
        subscribersTo: int = 0,
        publishedAtFrom: str = "",
        language: str | list[str] = "",
        sortBy: str = "",
        excludeNiche: str | list[str] = "",
    ) -> str:
        if not query:
            return _json({"error": "query is required"})
        wanted = _limit(size, limit)
        data = client.search_channels(_text(query), limit=max(wanted, 20))
        hits = data["hits"]
        if subscribersFrom:
            hits = [
                hit
                for hit in hits
                if (hit["statistics"].get("subscribers") or 0) >= subscribersFrom
            ]
        if subscribersTo:
            hits = [
                hit
                for hit in hits
                if (hit["statistics"].get("subscribers") or 0) <= subscribersTo
            ]
        excludes = [item.lower() for item in _text(excludeNiche).split(",") if item]
        if excludes:
            hits = [
                hit
                for hit in hits
                if not any(
                    item
                    in (
                        (hit["snippet"].get("title") or "")
                        + " "
                        + (hit["snippet"].get("description") or "")
                    ).lower()
                    for item in excludes
                )
            ]
        data["hits"] = hits[:wanted]
        data["pagination"]["size"] = wanted
        data["_limits"] = (
            "Live YouTube channel search only. No revenue, RPM, monetization, "
            "faceless/on-camera or audience-demographic filters. publishedAtFrom "
            "and language are not applied by YouTube's channel search."
        )
        return _json(data)

    @tool("Channels that co-occur beside a channel's best videos.")
    def search_related_channels(
        relatedChannelId: str = "",
        channel: str = "",
        size: int = 10,
        limit: int = 0,
    ) -> str:
        reference = relatedChannelId or channel
        if not reference:
            return _json({"error": "relatedChannelId or channel is required"})
        return _json(
            client.search_related_channels(
                _clean_channel(reference), limit=_limit(size, limit, 10)
            )
        )

    @tool("Find videos that beat their channel's usual views.")
    def search_outliers(
        query: str | list[str] = "",
        size: int = 20,
        limit: int = 0,
        publishedAtFrom: str = "",
        days: int = 0,
        type: str = "video",
        averageViewsRatioFrom: float = 1.0,
        sortBy: str = "averageViewsRatio",
        excludeKeyword: str | list[str] = "",
    ) -> str:
        if not query:
            return _json({"error": "query is required"})
        window = days or _days_since(publishedAtFrom) or 90
        sort = {
            "views": "views",
            "zScore": "zscore",
            "averageViewsRatio": "ratio",
            "ratio": "ratio",
        }.get(sortBy, "ratio")
        excludes = [x.strip() for x in _text(excludeKeyword).split(",") if x.strip()]
        data = client.search_outliers(
            _text(query),
            limit=_limit(size, limit),
            days=window,
            kind="short" if type == "short" else "video",
            min_ratio=averageViewsRatioFrom,
            sort_by=sort,
            exclude=excludes,
        )
        data["_limits"] = (
            "Outlier score = video views / mean views of the channel's last ~50 "
            "long-form uploads (live, cached 12h). No revenue, RPM or AI "
            "quality/faceless labels."
        )
        return _json(data)

    @tool("Outlier videos related to a video, title or channel.")
    def search_related_outliers(
        videoId: str = "",
        video: str = "",
        title: str = "",
        relatedChannelId: str = "",
        size: int = 15,
        limit: int = 0,
    ) -> str:
        candidate = videoId or video
        if not candidate and relatedChannelId:
            listing = client.get_channel_videos(_clean_channel(relatedChannelId), limit=20)
            rows = listing["item"].get("videos") or []
            if rows:
                candidate = max(rows, key=lambda row: row.get("viewCount") or 0)["id"]
        return _json(
            client.search_related_outliers(
                video=candidate or None,
                title=title or None,
                limit=_limit(size, limit, 15),
            )
        )

    @tool("Title templates that recur across a niche's outliers.")
    def search_trending_formats(
        query: str | list[str] = "",
        size: int = 10,
        limit: int = 0,
        publishedAtFrom: str = "",
        days: int = 0,
    ) -> str:
        if not query:
            return _json({"error": "query is required"})
        window = days or _days_since(publishedAtFrom) or 365
        data = client.search_trending_formats(
            _text(query), limit=_limit(size, limit, 10), days=window, pool=40
        )
        data["_limits"] = (
            "Local pattern extraction over the current search pool, not TubeLab's "
            "curated 18+ video formulas. Treat counts as a signal, not a census."
        )
        return _json(data)

    @tool("Channel info, subscribers, total views and recent stats.")
    def get_channel(channel: str = "", id: str = "", channelId: str = "") -> str:
        reference = channel or id or channelId
        if not reference:
            return _json({"error": "channel, id or channelId is required"})
        return _json(client.get_channel(_clean_channel(reference)))

    @tool("Recent long-form videos with per-video outlier scores.")
    def get_channel_videos(
        channel: str = "",
        id: str = "",
        channelId: str = "",
        size: int = 50,
        limit: int = 0,
    ) -> str:
        reference = channel or id or channelId
        if not reference:
            return _json({"error": "channel, id or channelId is required"})
        return _json(
            client.get_channel_videos(
                _clean_channel(reference), limit=_limit(size, limit, 50)
            )
        )

    @tool("Recent Shorts with view counts.")
    def get_channel_shorts(
        channel: str = "",
        id: str = "",
        channelId: str = "",
        size: int = 30,
        limit: int = 0,
    ) -> str:
        reference = channel or id or channelId
        if not reference:
            return _json({"error": "channel, id or channelId is required"})
        return _json(
            client.get_channel_shorts(
                _clean_channel(reference), limit=_limit(size, limit, 30)
            )
        )

    @tool("Full metadata for one video.")
    def get_video(id: str = "", video: str = "", videoId: str = "") -> str:
        reference = id or video or videoId
        if not reference:
            return _json({"error": "id, video or videoId is required"})
        return _json(client.get_video(reference))

    @tool("Transcript with timings, from manual or auto captions.")
    def get_video_transcript(
        id: str = "",
        video: str = "",
        videoId: str = "",
        lang: str = "en",
        language: str = "",
        maxChars: int = 0,
    ) -> str:
        reference = id or video or videoId
        if not reference:
            return _json({"error": "id, video or videoId is required"})
        data = client.get_video_transcript(reference, lang=language or lang)
        item = data["items"][0]
        if maxChars and len(item["transcript"]) > maxChars:
            item["fullLength"] = len(item["transcript"])
            kept = []
            used = 0
            for event in item["events"]:
                if used >= maxChars:
                    break
                kept.append(event)
                used += len(event["text"]) + 1
            item["events"] = kept
            item["transcript"] = item["transcript"][:maxChars]
            item["truncated"] = True
        return _json(data)

    @tool("Top comments for one video.")
    def get_video_comments(
        id: str = "",
        video: str = "",
        videoId: str = "",
        size: int = 50,
        limit: int = 0,
    ) -> str:
        reference = id or video or videoId
        if not reference:
            return _json({"error": "id, video or videoId is required"})
        return _json(
            client.get_video_comments(reference, limit=_limit(size, limit, 50))
        )

    @tool("Estimate audience geography and language for a niche or channel.")
    def estimate_audience(
        query: str | list[str] = "",
        channel: str = "",
        geo: str = "",
        timeframe: str = "today 12-m",
        commentSamples: int = 100,
    ) -> str:
        if not query and not channel:
            return _json({"error": "query or channel is required"})
        query_text = _text(query) if query else None
        return _json(
            audience_estimate(
                client,
                query=query_text,
                channel=channel or None,
                geo=geo,
                timeframe=timeframe,
                comment_samples=commentSamples,
            )
        )

    @tool("Faceless and quality heuristic labels for a channel.")
    def classify_channel(
        channel: str = "",
        id: str = "",
        samples: int = 10,
        qualitySamples: int = 8,
        deep: bool = False,
        visionModel: str = "",
    ) -> str:
        reference = channel or id
        if not reference:
            return _json({"error": "channel or id is required"})
        classifier = Classifier(client, vision_model=visionModel or None)
        return _json(
            classifier.classify(
                _clean_channel(reference),
                samples=samples,
                quality_samples=qualitySamples,
                deep=deep,
            )
        )

    @tool("Start a local scan over queries or channels. Returns a scan id.")
    def start_scan(
        query: str | list[str] = "",
        channels: str | list[str] = "",
        name: str = "",
        mode: str = "fast",
        maxChannels: int = 0,
        maxOutliers: int = 0,
        videoLimit: int = 0,
        expandTop: int = -1,
        threshold: float = 2.0,
    ) -> str:
        return _json(
            _start_scan(
                client,
                query=query or None,
                channels=channels or None,
                name=name,
                mode=mode,
                max_channels=maxChannels or None,
                max_outliers=maxOutliers or None,
                video_limit=videoLimit or None,
                expand_top=None if expandTop < 0 else expandTop,
                threshold=threshold,
            )
        )

    @tool("Get one local scan's status and progress.")
    def get_scan(id: str = "", scanId: str = "") -> str:
        reference = id or scanId
        if not reference:
            return _json({"error": "id is required"})
        scan = scan_store.get(reference)
        if not scan:
            return _json({"error": f"scan not found: {reference}"})
        return _json(scan)

    @tool("Query a local scan's scored videos.")
    def scan_results(
        id: str = "",
        scanId: str = "",
        minRatio: float = 1.5,
        days: int = 0,
        type: str = "video",
        limit: int = 50,
        contains: str = "",
    ) -> str:
        reference = id or scanId
        if not reference:
            return _json({"error": "id is required"})
        return _json(
            scan_store.results(
                reference,
                min_ratio=minRatio,
                days=days,
                kind=type,
                limit=limit,
                contains=contains,
            )
        )

    @tool("List recent local scans.")
    def list_scans(limit: int = 20) -> str:
        return _json({"scans": scan_store.list(limit)})

    @tool("Cancel a local scan.")
    def cancel_scan(id: str = "", scanId: str = "") -> str:
        reference = id or scanId
        if not reference:
            return _json({"error": "id is required"})
        scan = scan_store.cancel(reference)
        if not scan:
            return _json({"error": f"scan not found: {reference}"})
        return _json(scan)

    @tool("TubeLab credit balance. Always unlimited here.")
    def get_credits_balance() -> str:
        return _json(
            {
                "balance": None,
                "note": "Local yt-dlp server: no TubeLab account, no credits, no limits.",
            }
        )

    return server


def run(http: bool = False, host: str = "127.0.0.1", port: int = 8765) -> None:
    server = create_server()
    if http:
        server.run("streamable-http", host=host, port=port)
    else:
        server.run("stdio")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ytlab-mcp", description="MCP server for ytlab (stdio or streamable HTTP)."
    )
    parser.add_argument("--version", action="version", version=f"ytlab {__version__}")
    parser.add_argument("--http", action="store_true", help="serve streamable HTTP")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    run(http=args.http, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
