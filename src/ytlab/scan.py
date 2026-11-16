"""Local, resumable YouTube scans.

TubeLab scans cost 50 to 100 credits and run for 30 minutes to 4 hours. This
engine does the same shape of work for free: seed from queries or channels,
walk channel uploads, score every video against its channel baseline, and keep
the results in SQLite. It is slower than a hosted index and bounded by
YouTube's patience, but it is persistent and searchable.
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import uuid
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from .core import SEARCH_UPLOAD_FILTERS, Ytlab, iso, now, score_for_view

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS scans (
    id TEXT PRIMARY KEY,
    name TEXT,
    status TEXT NOT NULL,
    mode TEXT,
    input_json TEXT,
    created_at TEXT,
    updated_at TEXT,
    ended_at TEXT,
    error TEXT,
    progress_json TEXT,
    pid INTEGER,
    max_channels INTEGER,
    max_outliers INTEGER,
    video_limit INTEGER,
    expand_top INTEGER,
    threshold REAL
);
CREATE TABLE IF NOT EXISTS scan_channels (
    scan_id TEXT,
    channel_id TEXT,
    title TEXT,
    handle TEXT,
    subscribers INTEGER,
    total_views INTEGER,
    video_count INTEGER,
    discovered_via TEXT,
    added_at TEXT,
    PRIMARY KEY (scan_id, channel_id)
);
CREATE TABLE IF NOT EXISTS scan_videos (
    scan_id TEXT,
    video_id TEXT,
    channel_id TEXT,
    title TEXT,
    views INTEGER,
    duration INTEGER,
    published_at TEXT,
    ratio REAL,
    zscore REAL,
    is_short INTEGER,
    url TEXT,
    found_at TEXT,
    PRIMARY KEY (scan_id, video_id)
);
CREATE INDEX IF NOT EXISTS idx_scan_videos_ratio
    ON scan_videos(scan_id, ratio DESC);
CREATE TABLE IF NOT EXISTS scan_queue (
    scan_id TEXT,
    channel_id TEXT,
    via TEXT,
    added_at TEXT,
    PRIMARY KEY (scan_id, channel_id)
);
"""

MODES = {
    "fast": {
        "max_channels": 100,
        "max_outliers": 1000,
        "video_limit": 50,
        "expand_top": 10,
    },
    "standard": {
        "max_channels": 250,
        "max_outliers": 2500,
        "video_limit": 100,
        "expand_top": 25,
    },
}


class ScanStore:
    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._cursor() as connection:
            connection.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _cursor(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    @staticmethod
    def _row(row: sqlite3.Row | None) -> dict | None:
        if row is None:
            return None
        data = dict(row)
        for key in ("input_json", "progress_json"):
            if data.get(key):
                try:
                    data[key.replace("_json", "")] = json.loads(data[key])
                except json.JSONDecodeError:
                    data[key.replace("_json", "")] = {}
            data.pop(key, None)
        return data

    def create(
        self,
        name: str,
        input_data: dict,
        mode: str = "fast",
        max_channels: int | None = None,
        max_outliers: int | None = None,
        video_limit: int | None = None,
        expand_top: int | None = None,
        threshold: float = 2.0,
    ) -> dict:
        settings = dict(MODES.get(mode, MODES["fast"]))
        settings["max_channels"] = max_channels or settings["max_channels"]
        settings["max_outliers"] = max_outliers or settings["max_outliers"]
        settings["video_limit"] = video_limit or settings["video_limit"]
        settings["expand_top"] = expand_top if expand_top is not None else settings["expand_top"]
        scan_id = uuid.uuid4().hex[:12]
        created = iso(now())
        progress = {
            "channelsDone": 0,
            "channelsQueued": 0,
            "videosSeen": 0,
            "outliersFound": 0,
            "current": None,
        }
        with self._cursor() as connection:
            connection.execute(
                """
                INSERT INTO scans
                (id, name, status, mode, input_json, created_at, updated_at,
                 progress_json, max_channels, max_outliers, video_limit,
                 expand_top, threshold)
                VALUES (?, ?, 'Queued', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scan_id,
                    name,
                    mode,
                    json.dumps(input_data),
                    created,
                    created,
                    json.dumps(progress),
                    settings["max_channels"],
                    settings["max_outliers"],
                    settings["video_limit"],
                    settings["expand_top"],
                    threshold,
                ),
            )
        return self.get(scan_id)

    @staticmethod
    def _pid_alive(pid: int | None) -> bool:
        if not pid:
            return False
        try:
            os.kill(int(pid), 0)
            return True
        except OSError:
            return False

    def get(self, scan_id: str) -> dict | None:
        with self._cursor() as connection:
            row = connection.execute(
                "SELECT * FROM scans WHERE id = ?", (scan_id,)
            ).fetchone()
        data = self._row(row)
        if (
            data
            and data.get("status") == "Running"
            and data.get("pid")
            and data["pid"] != os.getpid()
            and not self._pid_alive(data.get("pid"))
        ):
            self.update(
                scan_id,
                status="Failed",
                ended_at=iso(now()),
                error="worker process exited before the scan completed",
            )
            with self._cursor() as connection:
                row = connection.execute(
                    "SELECT * FROM scans WHERE id = ?", (scan_id,)
                ).fetchone()
            data = self._row(row)
        return data

    def list(self, limit: int = 20) -> list[dict]:
        with self._cursor() as connection:
            rows = connection.execute(
                "SELECT * FROM scans ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._row(row) for row in rows]

    def update(self, scan_id: str, **fields) -> None:
        if "progress" in fields:
            fields["progress_json"] = json.dumps(fields.pop("progress"))
        fields["updated_at"] = iso(now())
        columns = ", ".join(f"{key} = ?" for key in fields)
        values = list(fields.values()) + [scan_id]
        with self._cursor() as connection:
            connection.execute(
                f"UPDATE scans SET {columns} WHERE id = ?", values
            )

    def add_channel(self, scan_id: str, channel: dict, discovered_via: str) -> None:
        with self._cursor() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO scan_channels
                (scan_id, channel_id, title, handle, subscribers, total_views,
                 video_count, discovered_via, added_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scan_id,
                    channel["id"],
                    channel["snippet"].get("title"),
                    channel["snippet"].get("handle"),
                    channel["statistics"].get("subscribers"),
                    channel["statistics"].get("totalViews"),
                    channel["statistics"].get("videoCount"),
                    discovered_via,
                    iso(now()),
                ),
            )

    def add_video(
        self,
        scan_id: str,
        video: dict,
        channel_id: str,
        ratio: float | None,
        zscore: float | None,
        is_short: bool | None = None,
    ) -> None:
        with self._cursor() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO scan_videos
                (scan_id, video_id, channel_id, title, views, duration,
                 published_at, ratio, zscore, is_short, url, found_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scan_id,
                    video["id"],
                    channel_id,
                    video.get("title"),
                    video.get("viewCount"),
                    video.get("duration"),
                    video.get("publishedAt"),
                    ratio,
                    zscore,
                    1
                    if (
                        is_short
                        if is_short is not None
                        else (video.get("duration") or 0) <= 65
                    )
                    else 0,
                    video.get("url") or f"https://www.youtube.com/watch?v={video['id']}",
                    iso(now()),
                ),
            )

    def counts(self, scan_id: str) -> dict:
        with self._cursor() as connection:
            channels = connection.execute(
                "SELECT COUNT(*) FROM scan_channels WHERE scan_id = ?", (scan_id,)
            ).fetchone()[0]
            videos = connection.execute(
                "SELECT COUNT(*) FROM scan_videos WHERE scan_id = ?", (scan_id,)
            ).fetchone()[0]
        return {"channels": channels, "videos": videos}

    def results(
        self,
        scan_id: str,
        min_ratio: float = 1.5,
        days: int = 0,
        kind: str = "video",
        limit: int = 50,
        contains: str = "",
    ) -> dict:
        scan = self.get(scan_id)
        if not scan:
            return {"error": f"scan not found: {scan_id}"}
        where = ["v.scan_id = ?", "v.ratio IS NOT NULL", "v.ratio >= ?"]
        values: list = [scan_id, min_ratio]
        if kind == "short":
            where.append("v.is_short = 1")
        elif kind == "video":
            where.append("v.is_short = 0")
        if days:
            cutoff = iso(now() - timedelta(days=days))
            where.append("(v.published_at IS NULL OR v.published_at >= ?)")
            values.append(cutoff)
        if contains:
            where.append("v.title LIKE ?")
            values.append(f"%{contains}%")
        values.append(limit)
        query = f"""
            SELECT v.*, c.title AS channel_title, c.handle AS channel_handle,
                   c.subscribers AS channel_subscribers
            FROM scan_videos v
            LEFT JOIN scan_channels c
              ON c.scan_id = v.scan_id AND c.channel_id = v.channel_id
            WHERE {' AND '.join(where)}
            ORDER BY v.ratio DESC
            LIMIT ?
        """
        with self._cursor() as connection:
            rows = connection.execute(query, values).fetchall()
        hits = []
        for row in rows:
            hits.append(
                {
                    "id": row["video_id"],
                    "kind": "short" if row["is_short"] else "video",
                    "snippet": {
                        "channelId": row["channel_id"],
                        "title": row["title"],
                        "channelTitle": row["channel_title"],
                        "publishedAt": row["published_at"],
                        "url": row["url"],
                    },
                    "statistics": {
                        "viewCount": row["views"],
                        "duration": row["duration"],
                        "averageViewsRatio": row["ratio"],
                        "zScore": row["zscore"],
                    },
                    "channel": {
                        "subscribers": row["channel_subscribers"],
                        "handle": row["channel_handle"],
                    },
                }
            )
        return {
            "scan": scan,
            "pagination": {"total": len(hits), "from": 0, "size": limit},
            "hits": hits,
        }

    def queue_add(self, scan_id: str, channel_id: str, via: str) -> None:
        if not channel_id:
            return
        with self._cursor() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO scan_queue
                (scan_id, channel_id, via, added_at) VALUES (?, ?, ?, ?)
                """,
                (scan_id, channel_id, via, iso(now())),
            )

    def queue_pending(self, scan_id: str) -> list[tuple[str, str]]:
        with self._cursor() as connection:
            rows = connection.execute(
                """
                SELECT q.channel_id, q.via FROM scan_queue q
                LEFT JOIN scan_channels c
                  ON c.scan_id = q.scan_id AND c.channel_id = q.channel_id
                WHERE q.scan_id = ? AND c.channel_id IS NULL
                ORDER BY q.added_at
                """,
                (scan_id,),
            ).fetchall()
        return [(row["channel_id"], row["via"]) for row in rows]

    def processed_ids(self, scan_id: str) -> set[str]:
        with self._cursor() as connection:
            rows = connection.execute(
                "SELECT channel_id FROM scan_channels WHERE scan_id = ?", (scan_id,)
            ).fetchall()
        return {row["channel_id"] for row in rows}

    def cancel(self, scan_id: str) -> dict | None:
        scan = self.get(scan_id)
        if not scan:
            return None
        if scan["status"] in {"Queued", "Running"}:
            self.update(scan_id, status="Canceled", ended_at=iso(now()))
        return self.get(scan_id)


def _queue_add(queue: list[tuple[str, str]], seen: set[str], channel_id: str | None,
               via: str) -> None:
    if channel_id and channel_id not in seen and channel_id not in {
        item[0] for item in queue
    }:
        queue.append((channel_id, via))


def run_scan(
    scan_id: str,
    client: Ytlab,
    store: ScanStore,
    threshold: float | None = None,
) -> dict:
    scan = store.get(scan_id)
    if not scan:
        raise ValueError(f"scan not found: {scan_id}")
    if scan["status"] in {"Canceled", "Completed"}:
        return scan
    input_data = scan.get("input") or {}
    threshold = threshold if threshold is not None else scan.get("threshold") or 2.0
    max_channels = scan["max_channels"]
    max_outliers = scan["max_outliers"]
    video_limit = scan["video_limit"]
    expand_top = scan["expand_top"]
    progress = scan.get("progress") or {
        "channelsDone": 0,
        "channelsQueued": 0,
        "videosSeen": 0,
        "outliersFound": 0,
        "current": None,
    }
    counts = store.counts(scan_id)
    progress["channelsDone"] = max(progress.get("channelsDone", 0), counts["channels"])
    progress["videosSeen"] = max(progress.get("videosSeen", 0), counts["videos"])
    store.update(scan_id, status="Running", pid=os.getpid(), error=None)

    queue = store.queue_pending(scan_id)
    if not queue:
        if input_data.get("findBy") == "channels":
            for channel in input_data.get("channels") or input_data.get("query") or []:
                store.queue_add(scan_id, channel, "seed channel")
        else:
            for query in input_data.get("query") or []:
                for sp in ("", SEARCH_UPLOAD_FILTERS["year"], "CAMSAhAB"):
                    try:
                        for row in client.search_videos(
                            query, sp, limit=30, pages=2
                        ):
                            store.queue_add(
                                scan_id, row.get("channelId"), f"query:{query}"
                            )
                    except Exception:  # noqa: BLE001
                        continue
        queue = store.queue_pending(scan_id)

    if not queue:
        store.update(
            scan_id,
            status="Failed",
            ended_at=iso(now()),
            error="no channels found for this input",
        )
        return store.get(scan_id)

    processed = store.processed_ids(scan_id)
    try:
        while progress["channelsDone"] < max_channels:
            current = store.get(scan_id)
            if not current or current["status"] == "Canceled":
                break
            pending = [
                item for item in store.queue_pending(scan_id)
                if item[0] not in processed
            ]
            if not pending:
                break
            channel_id, via = pending[0]
            progress["current"] = channel_id
            progress["channelsQueued"] = len(pending)
            store.update(scan_id, progress=progress)
            try:
                listing = client.get_channel_videos(channel_id, limit=video_limit)
                item = listing["item"]
                channel = {
                    "id": listing["id"],
                    "snippet": item["snippet"],
                    "statistics": item["statistics"],
                }
                store.add_channel(scan_id, channel, via)
                videos = list(item.get("videos") or [])
                shorts_listing = client.get_channel_shorts(
                    channel_id, limit=video_limit
                )
                shorts = list(shorts_listing["item"].get("shorts") or [])
                for group, is_short in ((videos, False), (shorts, True)):
                    views = [v.get("viewCount") or 0 for v in group]
                    ids = [v["id"] for v in group]
                    for video in group:
                        scored = score_for_view(
                            video.get("viewCount") or 0,
                            views,
                            video.get("id"),
                            ids,
                        )
                        ratio = scored["medianViewsRatio"]
                        zscore = scored["zScore"]
                        store.add_video(
                            scan_id,
                            video,
                            channel_id,
                            ratio,
                            zscore,
                            is_short=is_short,
                        )
                        progress["videosSeen"] += 1
                        if ratio is not None and ratio >= threshold:
                            progress["outliersFound"] += 1
                processed.add(channel_id)
                progress["channelsDone"] = len(processed)
                store.update(scan_id, progress=progress)
                combined = videos + shorts
                if (
                    progress["channelsDone"] <= expand_top
                    and combined
                    and len(pending) + progress["channelsDone"] < max_channels
                ):
                    top = max(combined, key=lambda video: video.get("viewCount") or 0)
                    title = (top.get("title") or "").split("|")[0].strip()
                    if title:
                        try:
                            for row in client.search_videos(title, limit=10):
                                store.queue_add(
                                    scan_id, row.get("channelId"), "expansion"
                                )
                        except Exception:  # noqa: BLE001
                            pass
                if progress["outliersFound"] >= max_outliers:
                    break
            except Exception as exc:  # noqa: BLE001 - keep the scan alive
                progress["lastError"] = f"{channel_id}: {type(exc).__name__}: {exc}"
                processed.add(channel_id)
                progress["channelsDone"] = len(processed)
                store.update(scan_id, progress=progress)
        current = (store.get(scan_id) or {}).get("status")
        final_status = "Canceled" if current == "Canceled" else "Completed"
        store.update(
            scan_id,
            status=final_status,
            ended_at=iso(now()),
            progress=progress,
        )
    except Exception as exc:  # noqa: BLE001
        store.update(
            scan_id,
            status="Failed",
            ended_at=iso(now()),
            error=f"{type(exc).__name__}: {exc}",
            progress=progress,
        )
    return store.get(scan_id)


def start_scan(
    client: Ytlab,
    query: str | list[str] | None = None,
    channels: str | list[str] | None = None,
    name: str = "",
    mode: str = "fast",
    max_channels: int | None = None,
    max_outliers: int | None = None,
    video_limit: int | None = None,
    expand_top: int | None = None,
    threshold: float = 2.0,
    foreground: bool = False,
) -> dict:
    queries = [query] if isinstance(query, str) else list(query or [])
    channel_list = [channels] if isinstance(channels, str) else list(channels or [])
    queries = [item for item in queries if item]
    channel_list = [item for item in channel_list if item]
    if not queries and not channel_list:
        raise ValueError("pass query or channels")
    input_data = {
        "findBy": "channels" if channel_list and not queries else "query",
        "query": queries or channel_list,
        "channels": channel_list,
    }
    store = ScanStore(client.cache.root / "scans.db")
    scan = store.create(
        name or (queries[0] if queries else channel_list[0]),
        input_data,
        mode=mode,
        max_channels=max_channels,
        max_outliers=max_outliers,
        video_limit=video_limit,
        expand_top=expand_top,
        threshold=threshold,
    )
    if foreground:
        return run_scan(scan["id"], client, store)
    log_dir = client.cache.root / "scans"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{scan['id']}.log"
    environment = os.environ.copy()
    command = [
        client.python,
        "-m",
        "ytlab",
        "--cache-dir",
        str(client.cache.root),
        "scan",
        "run",
        scan["id"],
    ]
    with open(log_path, "ab") as log:
        process = subprocess.Popen(
            command,
            stdout=log,
            stderr=log,
            start_new_session=True,
            env=environment,
        )
    store.update(scan["id"], pid=process.pid)
    scan = store.get(scan["id"])
    scan["log"] = str(log_path)
    return scan
