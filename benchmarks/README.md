# Audit benchmarks

Reproducible before/after numbers for the Fable 5.2 audit. Baseline is commit
`509d249`; improved is branch `ft/audit-improvements`.

Run either side with:

```bash
PYTHONPATH=src:.deps python benchmarks/run.py \
  --repo /home/prtk/Documents/Projects/ytlab \
  --cache /tmp/ytlab-bench-base \
  --out /tmp/base.json

PYTHONPATH=src:.deps python benchmarks/run.py \
  --repo /home/prtk/Documents/Projects/ytlab-improvements \
  --cache /tmp/ytlab-bench-new \
  --out /tmp/new.json
```

Both runs use a cold cache, the same channel (`@DhruvRathee`), the same video
(`dQw4w9WgXcQ`), the same query (`ancient india history documentary`), and a
one-year window. Network conditions and YouTube results vary; the structural
metrics (date coverage, payload size, Shorts coverage, cache size) are stable, and
the count metrics are from one run on 2026-11-15.

## Results

| Metric | Baseline | Improved | Change |
|---|---:|---:|---:|
| Channel videos with a date | 12 / 49 (24.5%) | 49 / 49 (100%) | +75.5 pp |
| `get_channel` payload | 18,079 B | 16,177 B | -10.5% |
| Transcript payload | 12,618 B | 2,717 B | -78.5% |
| Transcript events by default | yes (61) | no, opt-in | - |
| Outlier search pool | 43 | 75 | +74% |
| Outlier hits (limit 20, 365 days) | 6 | 20 | +233% |
| Outlier cold run | 23.0 s | 30.9 s | +34% (more work) |
| Outlier warm run | 0.32 s | 0.29 s | -9% |
| Shorts search hits | 0 | 11 | from none |
| Scan short-form rows | 0 | 8 | from none |
| Scan long-form rows | 8 | 8 | unchanged |
| Cache after the run | 2.35 MB | 145 KB | -94% |
| Tests | 60 passed | 81 passed | +21 |
| Ruff errors | 0 | 0 | unchanged |
| Skill validator | 18 skills, 0 errors, 6 warnings | same | unchanged |

The cold outlier search is slower because it now reads about 75 candidates and
scores more channel baselines. The warm cache is slightly faster because parsed
search rows are cached instead of raw pages. For a strategy report, 41 seconds cold
once per niche is a fair trade for 3.3x more hits and a larger pool.

## What the benchmark proves

- **Dates:** every channel video now has a date, from yt-dlp's
  `youtubetab:approximate_date` argument.
- **Score:** `averageViewsRatio` uses the median of the channel's other uploads, with
  the scored video removed. `percentile` and `logLift` are added. The old mean-based
  score included the video in its own baseline.
- **Search:** YouTube upload-date filters plus continuation paging replace the
  three-page relevance-only pool.
- **Shorts:** search parses `shortsLockupViewModel`; scans walk the `/shorts` tab and
  store short-form rows with their own baseline.
- **Response size:** transcripts return plain text by default; full `events[]` is
  opt-in. Channel rows drop `url`, `live`, duplicate ratios and per-row rounding
  flags.
- **Cache:** parsed search rows replace raw `ytInitialData` pages, and continuation
  responses are no longer stored.
- **Correctness:** failed fetches are not cached, full channel URLs work through MCP,
  comments and frame extraction pass cookies, transcript language defaults to the
  original, and MCP errors are real protocol errors.
- **Scans:** a queue table makes a scan resumable, a dead worker is marked failed,
  `cancel` does not overwrite `Completed`, and both tabs are scanned.

## Not in this batch

These need a user decision or an external key, so they are not measured here:

- YouTube Analytics OAuth for the owner's own channels.
- An optional YouTube Data API v3 key for exact counts and dates at scale.
- A long-lived snapshot store and watchlist.

See `docs/audit-improvements.md` for the full decision list.
