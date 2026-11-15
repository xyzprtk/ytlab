"""Command line interface for ytlab."""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .audience import audience_estimate
from .classify import Classifier
from .core import Ytlab, YtlabError
from .scan import ScanStore, run_scan, start_scan


def _client(args) -> Ytlab:
    return Ytlab(
        cache_dir=args.cache_dir,
        cookies=args.cookies,
        timeout=args.timeout,
        workers=args.workers,
    )


def _print(value, compact: bool = False) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=None if compact else 2))


def _add_worker_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--workers",
        type=int,
        default=argparse.SUPPRESS,
        help="parallel channel requests when scoring outliers (default 4)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ytlab",
        description="Free YouTube research for agents, backed by yt-dlp.",
    )
    parser.add_argument("--version", action="version", version=f"ytlab {__version__}")
    parser.add_argument("--compact", action="store_true", help="minify JSON output")
    parser.add_argument("--workers", type=int, default=4, help="parallel requests")
    parser.add_argument("--cache-dir", default=None, help="override the cache directory")
    parser.add_argument("--cookies", default=None, help="Netscape cookies.txt for yt-dlp")
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds")
    sub = parser.add_subparsers(dest="command", required=True)

    def command(name: str, help_text: str, aliases: tuple[str, ...] = ()):
        item = sub.add_parser(name, help=help_text, aliases=list(aliases))
        _add_worker_option(item)
        return item

    item = command("search_channels", "search YouTube channels", ("search-channels",))
    item.add_argument("query")
    item.add_argument("--limit", type=int, default=20)

    item = command(
        "search_related_channels",
        "channels that co-occur with a channel",
        ("search-related-channels",),
    )
    item.add_argument("channel")
    item.add_argument("--limit", type=int, default=10)

    item = command(
        "search_outliers", "videos that beat their channel average", ("search-outliers",)
    )
    item.add_argument("query")
    item.add_argument("--limit", type=int, default=20)
    item.add_argument("--days", type=int, default=90, help="0 means no date limit")
    item.add_argument("--type", dest="kind", choices=["video", "short"], default="video")
    item.add_argument("--min-ratio", type=float, default=1.0)
    item.add_argument(
        "--sort", dest="sort_by", choices=["ratio", "zscore", "views"], default="ratio"
    )
    item.add_argument("--exclude", action="append", default=[])

    item = command(
        "search_related_outliers",
        "outliers related to a video or title",
        ("search-related-outliers",),
    )
    item.add_argument("--video")
    item.add_argument("--title")
    item.add_argument("--limit", type=int, default=15)

    item = command(
        "search_trending_formats",
        "recurring title templates in a niche",
        ("search-trending-formats",),
    )
    item.add_argument("query")
    item.add_argument("--limit", type=int, default=10)
    item.add_argument("--days", type=int, default=365)
    item.add_argument("--pool", type=int, default=40)

    item = command("get_channel", "channel stats", ("get-channel",))
    item.add_argument("channel")

    item = command(
        "get_channel_videos", "recent long-form videos", ("get-channel-videos",)
    )
    item.add_argument("channel")
    item.add_argument("--limit", type=int, default=50)

    item = command("get_channel_shorts", "recent Shorts", ("get-channel-shorts",))
    item.add_argument("channel")
    item.add_argument("--limit", type=int, default=30)

    item = command("get_video", "video details", ("get-video",))
    item.add_argument("video")

    item = command(
        "get_video_transcript", "video transcript", ("get-video-transcript",)
    )
    item.add_argument("video")
    item.add_argument("--lang", default=None, help="caption language (default: video language)")
    item.add_argument("--events", action="store_true", help="include timed caption events")
    item.add_argument("--text", action="store_true", help="print plain text only")

    item = command("get_video_comments", "top comments", ("get-video-comments",))
    item.add_argument("video")
    item.add_argument("--limit", type=int, default=50)

    item = command("audience", "estimate audience geography and language")
    audience_group = item.add_mutually_exclusive_group(required=True)
    audience_group.add_argument("--query")
    audience_group.add_argument("--channel")
    item.add_argument("--geo", default="", help="Google Trends region, e.g. IN")
    item.add_argument("--timeframe", default="today 12-m")
    item.add_argument("--comment-samples", type=int, default=100)

    item = command("classify", "faceless and quality labels for a channel")
    item.add_argument("channel")
    item.add_argument("--samples", type=int, default=10)
    item.add_argument("--quality-samples", type=int, default=8)
    item.add_argument(
        "--deep",
        action="store_true",
        help="sample real video frames to separate presenters from face-led thumbnails",
    )
    item.add_argument(
        "--vision-model",
        default="",
        help="Ollama vision model name, e.g. moondream",
    )

    scan = sub.add_parser("scan", help="run and query local scans")
    scan_sub = scan.add_subparsers(dest="scan_command", required=True)
    scan_start = scan_sub.add_parser("start", help="queue a scan")
    scan_start.add_argument("--query", action="append", default=[])
    scan_start.add_argument("--channel", action="append", default=[])
    scan_start.add_argument("--name", default="")
    scan_start.add_argument("--mode", choices=["fast", "standard"], default="fast")
    scan_start.add_argument("--max-channels", type=int)
    scan_start.add_argument("--max-outliers", type=int)
    scan_start.add_argument("--video-limit", type=int)
    scan_start.add_argument("--expand-top", type=int)
    scan_start.add_argument("--threshold", type=float, default=2.0)
    scan_start.add_argument("--foreground", action="store_true")
    _add_worker_option(scan_start)
    scan_status = scan_sub.add_parser("status", help="scan status")
    scan_status.add_argument("scan_id")
    scan_results = scan_sub.add_parser("results", help="scan results")
    scan_results.add_argument("scan_id")
    scan_results.add_argument("--min-ratio", type=float, default=1.5)
    scan_results.add_argument("--days", type=int, default=0)
    scan_results.add_argument("--type", dest="kind", choices=["video", "short"], default="video")
    scan_results.add_argument("--limit", type=int, default=50)
    scan_results.add_argument("--contains", default="", help="filter titles by text")
    scan_list = scan_sub.add_parser("list", help="recent scans")
    scan_list.add_argument("--limit", type=int, default=20)
    scan_cancel = scan_sub.add_parser("cancel", help="cancel a scan")
    scan_cancel.add_argument("scan_id")
    scan_run = scan_sub.add_parser("run", help=argparse.SUPPRESS)
    scan_run.add_argument("scan_id")

    cache = sub.add_parser("cache", help="inspect or clear the cache")
    cache_sub = cache.add_subparsers(dest="cache_command", required=True)
    cache_sub.add_parser("info", help="show cache size and location")
    cache_sub.add_parser("clear", help="delete every cached response")
    cache_sub.add_parser("prune", help="delete old or oversized cached responses")

    doctor = sub.add_parser("doctor", help="check dependencies and network")
    doctor.add_argument("--skip-network", action="store_true")

    config = sub.add_parser("mcp-config", help="print an MCP config snippet")
    config.add_argument("--client", choices=["claude", "opencode"], default="claude")
    config.add_argument("--name", default="tubelab")
    config.add_argument("--url", default="", help="print a remote HTTP entry instead")

    serve = sub.add_parser("serve", help="run the MCP server")
    serve.add_argument("--http", action="store_true", help="use streamable HTTP")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    _add_worker_option(serve)
    return parser


def _doctor(client: Ytlab, skip_network: bool) -> dict:
    import yt_dlp

    report = {
        "ytlab": __version__,
        "yt_dlp": getattr(yt_dlp.version, "__version__", "unknown"),
        "python": sys.version.split()[0],
        "cache": client.cache.info(),
        "cookies": bool(client.cookies),
        "network": "skipped",
    }
    try:
        import mcp

        report["mcp"] = getattr(mcp, "__version__", "installed")
    except ImportError:
        report["mcp"] = "missing"
    if not skip_network:
        try:
            client.search_videos("youtube", limit=1)
            report["network"] = "ok"
        except Exception as exc:  # noqa: BLE001
            report["network"] = f"failed: {exc}"
    return report


def _mcp_config(client: str, name: str, url: str) -> dict:
    import shutil

    binary = shutil.which("ytlab-mcp") or "ytlab-mcp"
    if client == "opencode":
        if url:
            entry = {"type": "remote", "url": url, "enabled": True}
        else:
            entry = {"type": "local", "command": [binary], "enabled": True}
        return {"mcp": {name: entry}}
    if url:
        entry = {"url": url}
    else:
        entry = {"command": binary}
    return {"mcpServers": {name: entry}}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    args.command = args.command.replace("-", "_")
    compact = args.compact

    if args.command == "cache":
        client = _client(args)
        if args.cache_command == "clear":
            _print({"cleared": client.cache.clear(), "cache": client.cache.info()}, compact)
        elif args.cache_command == "prune":
            _print(client.cache.prune(), compact)
        else:
            _print(client.cache.info(), compact)
        return 0

    if args.command == "doctor":
        client = _client(args)
        _print(_doctor(client, args.skip_network), compact)
        return 0

    if args.command == "mcp_config":
        _print(_mcp_config(args.client, args.name, args.url), compact)
        return 0

    if args.command == "serve":
        from .mcp_server import run

        run(http=args.http, host=args.host, port=args.port)
        return 0

    client = _client(args)
    try:
        if args.command == "audience":
            result = audience_estimate(
                client,
                query=args.query,
                channel=args.channel,
                geo=args.geo,
                timeframe=args.timeframe,
                comment_samples=args.comment_samples,
            )
        elif args.command == "classify":
            result = Classifier(client, vision_model=args.vision_model or None).classify(
                args.channel,
                samples=args.samples,
                quality_samples=args.quality_samples,
                deep=args.deep,
            )
        elif args.command == "scan":
            store = ScanStore(client.cache.root / "scans.db")
            if args.scan_command == "start":
                if not args.query and not args.channel:
                    raise YtlabError("pass --query or --channel")
                result = start_scan(
                    client,
                    query=args.query or None,
                    channels=args.channel or None,
                    name=args.name,
                    mode=args.mode,
                    max_channels=args.max_channels,
                    max_outliers=args.max_outliers,
                    video_limit=args.video_limit,
                    expand_top=args.expand_top,
                    threshold=args.threshold,
                    foreground=args.foreground,
                )
            elif args.scan_command == "run":
                result = run_scan(args.scan_id, client, store)
            elif args.scan_command == "status":
                result = store.get(args.scan_id)
                if not result:
                    raise YtlabError(f"scan not found: {args.scan_id}")
            elif args.scan_command == "results":
                result = store.results(
                    args.scan_id,
                    min_ratio=args.min_ratio,
                    days=args.days,
                    kind=args.kind,
                    limit=args.limit,
                    contains=args.contains,
                )
            elif args.scan_command == "list":
                result = {"scans": store.list(args.limit)}
            elif args.scan_command == "cancel":
                result = store.cancel(args.scan_id)
                if not result:
                    raise YtlabError(f"scan not found: {args.scan_id}")
            else:  # pragma: no cover
                raise YtlabError(f"unknown scan command: {args.scan_command}")
        elif args.command == "search_channels":
            result = client.search_channels(args.query, limit=args.limit)
        elif args.command == "search_related_channels":
            result = client.search_related_channels(args.channel, limit=args.limit)
        elif args.command == "search_outliers":
            result = client.search_outliers(
                args.query,
                limit=args.limit,
                days=args.days,
                kind=args.kind,
                min_ratio=args.min_ratio,
                sort_by=args.sort_by,
                exclude=args.exclude,
            )
        elif args.command == "search_related_outliers":
            result = client.search_related_outliers(
                video=args.video, title=args.title, limit=args.limit
            )
        elif args.command == "search_trending_formats":
            result = client.search_trending_formats(
                args.query, limit=args.limit, days=args.days, pool=args.pool
            )
        elif args.command == "get_channel":
            result = client.get_channel(args.channel)
        elif args.command == "get_channel_videos":
            result = client.get_channel_videos(args.channel, limit=args.limit)
        elif args.command == "get_channel_shorts":
            result = client.get_channel_shorts(args.channel, limit=args.limit)
        elif args.command == "get_video":
            result = client.get_video(args.video)
        elif args.command == "get_video_transcript":
            result = client.get_video_transcript(
                args.video, lang=args.lang, include_events=args.events
            )
            if args.text:
                print(result["items"][0]["transcript"])
                return 0
        elif args.command == "get_video_comments":
            result = client.get_video_comments(args.video, limit=args.limit)
        else:  # pragma: no cover - argparse prevents this
            raise YtlabError(f"unknown command: {args.command}")
    except YtlabError as exc:
        _print({"error": {"type": type(exc).__name__, "message": str(exc)}}, compact)
        return 1
    except Exception as exc:  # noqa: BLE001 - optional features fail cleanly
        _print({"error": {"type": type(exc).__name__, "message": str(exc)}}, compact)
        return 1
    except KeyboardInterrupt:
        return 130
    _print(result, compact)
    return 0
