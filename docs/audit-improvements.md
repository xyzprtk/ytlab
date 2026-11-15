# Audit response: what was fixed, what was deferred

Source: `agents/review/improvements.md`, the Fable 5.2 audit of commit `509d249`.
This branch is `ft/audit-improvements`. The benchmark numbers are in
[`benchmarks/README.md`](../benchmarks/README.md); raw runs are in
[`benchmarks/baseline.json`](../benchmarks/baseline.json) and
[`benchmarks/improved.json`](../benchmarks/improved.json).

Independent verification is in
[`verification/audit-improvements.md`](../verification/audit-improvements.md), with the
rendered proof page at
[`verification/assets/audit-evidence.png`](../verification/assets/audit-evidence.png).

## Verdict on the audit

The audit is largely legitimate. The strongest findings were the missing dates, the
mean-based score, the small and stale search pool, failure caching, the channel URL
bug, the Shorts gap, scan resumability and transcript language. Those are fixed and
covered by tests.

The owner-analytics and history recommendations are also real, but they need a
decision and credentials. They are not silently half-built.

## Legitimate and fixed

| Audit item | Status | Evidence |
|---|---|---|
| 3a. Dates missing from flat listings | Fixed | `get_channel` date coverage 24.5% to 100% on @DhruvRathee; yt-dlp `youtubetab:approximate_date` |
| 3b. Search pool small and stale | Fixed | Pool 43 to 75; hits 6 to 20 at the same limit and window; upload-date filters plus continuation paging |
| 3c. Mean baseline includes the scored video | Fixed | `averageViewsRatio` is median-based, scored video excluded; `percentile` and `logLift` added |
| 3d. Rounded counts unlabelled | Fixed | `viewCountIsRounded` / `viewCountsRounded`; `get_video` keeps exact counts |
| 5.1 Failures cached as results | Fixed | Failed baselines, About pages, RSS feeds, Trends calls and frame downloads are no longer cached |
| 5.2 Full channel URL breaks through MCP | Fixed | `_clean_channel` removed; `normalize_channel` gets the raw URL; regression test |
| 5.3 Shorts mishandled | Fixed | Search parses `shortsLockupViewModel`; scans walk `/shorts`; Shorts use their own baseline; scan short rows 0 to 8 |
| 5.4 Scans not resumable | Fixed | `scan_queue` table, persisted progress, dead-pid check, `cancel` will not overwrite `Completed`; tests |
| 5.5 Transcript language is a translation | Fixed | Original video language is the default; `translated` is reported; `includeEvents` is opt-in |
| 5.6 Cookies missing in subprocesses | Fixed | Comment and frame subprocesses pass `YTLAB_COOKIES` |
| 5.7 Channel resolution repeated | Fixed | `channel-id:<ref>` cache; `channel_info` reuses the resolved seed |
| 5.8 Two MCP error shapes | Fixed | Tools raise; MCP returns `isError: true`; test added |
| 5.9 Responses too large | Fixed | Transcript 12.6 KB to 2.7 KB (-78.5%); channel 18.1 KB to 16.2 KB (-10.5%) |
| 5.10 Cache never pruned and stores raw pages | Fixed | Parsed search rows replace raw pages; continuation responses are not stored; cache 2.35 MB to 140 KB (-94%); `ytlab cache prune` |
| 5.11 Importing library raises SystemExit | Fixed | Raises `ImportError` |
| 5.12 Ruff target older than requires-python | Fixed | `target-version = "py311"`; `datetime.UTC` cleanup |
| 5.13 Untrusted text handed to agents | Fixed | `_meta.untrusted` on video, transcript, comments, channel and search outputs; server instructions warn |
| 6. Parser tests are hand-written only | Improved | Real fixtures for video renderer, watch lockup, Shorts lockup and channel renderer; 60 to 81 tests |
| 4. MCP command not on PATH | Mitigated | `bin/ytlab` and `bin/ytlab-mcp` wrappers; `.mcp.json` points at `bin/ytlab-mcp` |
| Skills installed only under `~/.agents` | Mitigated | `scripts/install-skills.sh --claude` installs to `~/.claude/skills` |

## Deferred, with reasons

### Owner analytics (audit section 1)

Real gap. ytlab still cannot read impressions, CTR, retention, subscribers per 1,000
views, or the owner's true age/gender/geography. The fix is the YouTube Analytics
API over OAuth, plus a Studio CSV import as a fallback. Both need the owner's
decision and credentials. Not started.

### Long-lived snapshots (audit section 2)

Real gap. The cache is still a TTL cache, not a history. A `video_snapshots` table
would enable view velocity, age-matched baselines, breakout detection and a real
watchlist. This is the next architectural step, but it is larger than the
correctness batch and was not mixed into this branch.

### YouTube Data API v3 (audit section 3)

Optional. A free key would give exact counts and dates for 50 videos per unit, and
remove the last HTML-count rounding. It adds a key to a tool that is currently
key-free, so it is a product decision. The `approximate_date` fix already removes
the worst symptom without a key.

### Surface cuts (audit section 4)

Not cut: the TubeLab aliases, `get_credits_balance`, HTTP mode, Docker, systemd, the
agency playbooks, and the monetization/sponsorship skills. The owner asked for
compatibility and multi-agent access, and the adapted skills now state their limits
instead of pretending to have revenue data. These can be removed once the owner
decides the tool is private and single-user.

### `classify_channel` quality score

Kept, because the owner asked for a quality signal. It is now labelled a published
heuristic, returns its five component scores, and does not pretend to be TubeLab's
AI label. Faceless detection defaults to thumbnails; `deep: true` samples real video
frames.

### `core.py` module split

Not split. It grew, but the split is only worth doing when the owner API and
snapshot store are added. A split now would add churn without a user-visible metric.

## Measured result

The full table is in [`benchmarks/README.md`](../benchmarks/README.md). Headline
numbers:

- Dates: 12/49 to 49/49.
- Search pool: 43 to 75; hits 6 to 20.
- Shorts: 0 search hits and 0 scan rows, to 11 and 8.
- Transcript: 12,618 to 2,717 bytes.
- Cache: 2.35 MB to 140 KB.
- Tests: 60 to 81.
- Cold outlier run: 23 s to 31 s because it reads more candidates; warm run 0.32 s
  to 0.29 s.

## Post-verification fixes

The independent verifier found two small gaps. Both are closed:

- The comments output now lists `items[].comments[].text` and
  `items[].comments[].authorText` in `_meta.untrusted`, not the video fields.
- A dedicated `channel-id:<ref>` resolution-reuse test was added, plus a pending-queue
  scan-resume test. The suite is now 81 passed, 2 skipped.

The verifier's report remains the snapshot at commit `3f1aa43`; these are the only
changes after it.

## How to reproduce

```bash
cd /home/prtk/Documents/Projects/ytlab-improvements
PYTHONPATH=src:.deps pytest
PYTHONPATH=.deps ruff check src tests benchmarks
node scripts/validate-skills.mjs
PYTHONPATH=src:.deps python benchmarks/run.py \
  --repo /home/prtk/Documents/Projects/ytlab-improvements \
  --cache /tmp/ytlab-bench-new \
  --out /tmp/new.json
```
