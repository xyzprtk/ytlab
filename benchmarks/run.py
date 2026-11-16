#!/usr/bin/env python3
"""Reproducible before/after metrics for the ytlab audit improvements.

Usage:
    python benchmarks/run.py --repo /path/to/ytlab --cache /tmp/ytlab-bench --out /tmp/base.json
    python benchmarks/run.py --repo /path/to/improved --cache /tmp/new-cache --out /tmp/new.json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path


def run(repo: Path, cache: Path, args: list[str], timeout: int = 300) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(repo / "src"), str(repo / ".deps"), env.get("PYTHONPATH", "")]
    ).strip(os.pathsep)
    env["YTLAB_PYTHON"] = "/usr/bin/python3"
    env["YTLAB_CACHE_DIR"] = str(cache)
    started = time.time()
    process = subprocess.run(
        ["/usr/bin/python3", "-m", "ytlab", "--cache-dir", str(cache), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=repo,
        env=env,
    )
    elapsed = round(time.time() - started, 1)
    try:
        data = json.loads(process.stdout)
    except json.JSONDecodeError:
        data = {"raw": process.stdout[:1000], "stderr": process.stderr[-1000:]}
    return {
        "ok": process.returncode == 0 and not data.get("error"),
        "seconds": elapsed,
        "bytes": len(process.stdout.encode()),
        "data": data,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--cache", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    repo = Path(args.repo).resolve()
    cache = Path(args.cache).resolve()
    if cache.exists():
        import shutil

        shutil.rmtree(cache)

    metrics = {}
    channel = run(repo, cache, ["get-channel", "@DhruvRathee"])
    videos = channel["data"].get("videos") or []
    dated = sum(1 for video in videos if video.get("publishedAt"))
    metrics["channel"] = {
        "ok": channel["ok"],
        "seconds": channel["seconds"],
        "bytes": channel["bytes"],
        "videos": len(videos),
        "dated": dated,
        "dateCoverage": round(dated / len(videos), 3) if videos else 0,
    }

    transcript = run(repo, cache, ["get-video-transcript", "dQw4w9WgXcQ"])
    item = (transcript["data"].get("items") or [{}])[0]
    metrics["transcript"] = {
        "ok": transcript["ok"],
        "seconds": transcript["seconds"],
        "bytes": transcript["bytes"],
        "events": len(item.get("events") or []),
        "textChars": len(item.get("transcript") or ""),
        "includeEventsDefault": "events" in item,
    }

    outliers = run(
        repo,
        cache,
        ["search-outliers", "ancient india history documentary", "--days", "365", "--limit", "20"],
    )
    metrics["outliers"] = {
        "ok": outliers["ok"],
        "seconds": outliers["seconds"],
        "bytes": outliers["bytes"],
        "hits": len(outliers["data"].get("hits") or []),
        "poolSize": (outliers["data"].get("_meta") or {}).get("poolSize"),
        "undatedExcluded": (outliers["data"].get("_meta") or {}).get("undatedExcluded"),
    }

    shorts = run(
        repo,
        cache,
        [
            "search-outliers",
            "ancient india history documentary",
            "--type",
            "short",
            "--days",
            "365",
            "--limit",
            "20",
        ],
    )
    metrics["shortsSearch"] = {
        "ok": shorts["ok"],
        "seconds": shorts["seconds"],
        "hits": len(shorts["data"].get("hits") or []),
    }

    scan = run(
        repo,
        cache,
        [
            "scan",
            "start",
            "--channel",
            "@DhruvRathee",
            "--max-channels",
            "1",
            "--video-limit",
            "8",
            "--expand-top",
            "0",
            "--foreground",
        ],
        timeout=300,
    )
    scan_id = (scan["data"] or {}).get("id")
    short_rows = 0
    video_rows = 0
    if scan_id:
        result = run(
            repo,
            cache,
            ["scan", "results", scan_id, "--type", "short", "--min-ratio", "0", "--limit", "100"],
        )
        short_rows = len((result["data"] or {}).get("hits") or [])
        result = run(
            repo,
            cache,
            ["scan", "results", scan_id, "--type", "video", "--min-ratio", "0", "--limit", "100"],
        )
        video_rows = len((result["data"] or {}).get("hits") or [])
    metrics["scan"] = {
        "ok": scan["ok"],
        "seconds": scan["seconds"],
        "status": (scan["data"] or {}).get("status"),
        "shortRows": short_rows,
        "videoRows": video_rows,
    }

    cache_info = run(repo, cache, ["cache", "info"])
    metrics["cache"] = cache_info["data"]
    metrics["repo"] = str(repo)
    metrics["commit"] = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=repo
    ).stdout.strip()
    Path(args.out).write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
