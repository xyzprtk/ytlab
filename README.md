# ytlab

Free YouTube research for agents, backed by [yt-dlp](https://github.com/yt-dlp/yt-dlp).

ytlab gives an agent the YouTube reads that most research workflows need: channel
stats, recent uploads, Shorts, video details, transcripts, comments, channel search,
outlier videos, recurring title patterns, audience geography, faceless/quality
signals and local scans. It ships as:

- a **CLI** (`ytlab`) that any shell-capable agent can call;
- a **local MCP server** (`ytlab-mcp`) with the same tool names as TubeLab's hosted
  YouTube MCP, over stdio or streamable HTTP.

No API key, no account, no credits. The free core covers the YouTube facts and
computes its own outlier scores. Revenue, RPM, AdSense, sponsorship and audience
age/gender/income are still unavailable. Audience geography, faceless/quality
signals and local scans exist as explicit estimates, not as TubeLab's proprietary
dataset. The estimate tools say which method produced them and where the limits are.

## Install

From this checkout:

```bash
python -m pip install .
```

For Google Trends geography and thumbnail or frame face detection:

```bash
python -m pip install ".[full]"
```

That adds OpenCV (face detection) and pytrends (Google Trends). Without them, the
core tools still work and those two tools return an `available: false` reason
instead of failing.

The PyPI name `ytlab` is unclaimed but not published yet. Once it is, `pip install
ytlab` will work. Python 3.11 or newer.

Check it:

```bash
ytlab doctor
```

## CLI quickstart

```bash
# channel teardown
ytlab get-channel @DhruvRathee
ytlab get-channel-videos @DhruvRathee --limit 50
ytlab get-video V2fgXzoj0xg
ytlab get-video-transcript V2fgXzoj0xg --text

# find videos that beat their channel's usual views
ytlab search-outliers "indian mythology explained" --days 365 --limit 10
ytlab search-outliers "indian mythology explained" --sort zscore --min-ratio 2

# related work and title patterns
ytlab search-related-outliers --video V2fgXzoj0xg --limit 10
ytlab search-trending-formats "indian mythology explained" --days 365

# channels and comments
ytlab search-channels "indian mythology documentary" --limit 10
ytlab search-related-channels @DhruvRathee --limit 10
ytlab get-video-comments dQw4w9WgXcQ --limit 50

# audience and channel style
ytlab audience --query "indian mythology explained"
ytlab classify @DhruvRathee --deep
```

Every command prints JSON, except `get-video-transcript --text`. The command names
work with hyphens or underscores, so `get-channel` and `get_channel` are the same
command. Use `--compact` for one-line JSON and `--cache-dir` to isolate a project's
cache.

## MCP setup

The server exposes TubeLab's 12 tool names:

```
search_channels          get_channel
search_related_channels  get_channel_videos
search_outliers          get_channel_shorts
search_related_outliers  get_video
search_trending_formats  get_video_transcript
                         get_video_comments
                         get_credits_balance
```

Plus seven local extras: `estimate_audience`, `classify_channel`, `start_scan`,
`get_scan`, `scan_results`, `list_scans`, `cancel_scan`.

### Stdio, per project

Add this to the agent's MCP config (Claude Code `.mcp.json`, Cursor, or any client
that supports stdio servers):

```json
{
  "mcpServers": {
    "tubelab": {
      "command": "ytlab-mcp"
    }
  }
}
```

Use the server name `tubelab` if you want existing TubeLab tool references such as
`mcp__tubelab__search_outliers` to resolve unchanged. The name is just a label; the
tools are ytlab's.

Print a ready config for your client:

```bash
ytlab mcp-config --client claude
ytlab mcp-config --client opencode
ytlab mcp-config --client opencode --url http://127.0.0.1:8765/mcp
```

### Streamable HTTP, shared by several projects

Run one server and point every agent at it:

```bash
ytlab-mcp --http --host 127.0.0.1 --port 8765
```

The endpoint is `http://127.0.0.1:8765/mcp`. Keep it on localhost, or put it behind
a reverse proxy with authentication before exposing it. See
[docs/deployment.md](docs/deployment.md).

## Tools

| Tool | What it returns |
|---|---|
| `search_channels` | YouTube channel search: id, title, handle, subscribers, description |
| `search_related_channels` | Channels that co-occur beside the seed channel's top videos |
| `search_outliers` | Videos scored against their channel's last ~50 long-form uploads |
| `search_related_outliers` | YouTube's related shelf for a video, scored the same way |
| `search_trending_formats` | Recurring title patterns in a niche, with examples |
| `get_channel` | Subscribers, total views, video count, joined date, sample average and median |
| `get_channel_videos` | Recent long-form uploads with view counts and outlier scores |
| `get_channel_shorts` | Recent Shorts with view counts |
| `get_video` | Views, likes, comments, upload date, tags, chapters |
| `get_video_transcript` | Manual or auto captions, with timings and plain text |
| `get_video_comments` | Top comments, likes, pin state |
| `get_credits_balance` | Always unlimited, for compatibility |
| `estimate_audience` | Google Trends geography, comment language mix, caption languages |
| `classify_channel` | Faceless signal from thumbnails and optional video frames, plus a quality heuristic |
| `start_scan`, `get_scan`, `scan_results`, `list_scans`, `cancel_scan` | Local, persistent scans over hundreds of channels |

Full argument and output reference: [docs/tools.md](docs/tools.md).

## How the outlier score works

For each unique channel in a search pool, ytlab fetches the last 50 long-form
uploads and computes:

```
mean   = average views
stdev  = population standard deviation
ratio  = video views / mean
zScore = (video views - mean) / stdev
```

A baseline needs at least 5 videos, otherwise the ratio is `null`. The search pool
is three YouTube result pages for the query: relevance, newest, and most viewed.
That is why a result can differ from TubeLab's number: TubeLab scores against its
own tracked history, ytlab scores against the channel's current uploads.

## Audience estimates

`ytlab audience --channel @handle` or `--query "indian mythology"` returns:

- country interest from Google Trends for the topic,
- comment language mix from sampled videos,
- manual caption languages offered by recent videos,
- the creator country from the channel About page.

It returns `age`, `gender` and `income` as `null` with confidence `"none"`. YouTube
does not publish competitor audience demographics. TubeLab estimates them; a free
tool that invents them would be lying.

Long-tail queries are noisy in Google Trends, so `trendQuery` shows the phrase that
was actually measured after format words like "explained" were stripped. Read the
region list as a direction, not a census.

## Faceless and quality labels

`ytlab classify @handle` samples recent thumbnails and runs OpenCV's YuNet face
detector. Add `--deep` to sample real frames from a few videos; that separates a
presenter from a documentary channel that uses faces only in its thumbnails. A high
frame face ratio points to on-camera, while face-led thumbnails with few frame faces
point to a faceless channel with stock or AI faces on the cover.

If you set `YTLAB_VISION_MODEL` to an Ollama vision model, it asks the model for a
style label instead, which handles animation better.

The quality label is a published heuristic over title length, clickbait words,
description length, chapters, engagement ratios, upload consistency and production
signals. It is not TubeLab's AI label and the output says so.

## Scans

A scan walks queries or channels, scores every recent upload against its channel
baseline, and stores the results in SQLite. It runs in the background and can be
queried while it works:

```bash
ytlab scan start --query "indian mythology explained" --mode fast
ytlab scan status <id>
ytlab scan results <id> --min-ratio 2 --days 90 --contains "mythology"
ytlab scan list
ytlab scan cancel <id>
```

`fast` targets 100 channels and 1,000 outliers; `standard` targets 250 channels and
2,500. Override with `--max-channels`, `--max-outliers`, `--video-limit`,
`--expand-top` and `--threshold`. A local scan is free but takes minutes, not
seconds, and is bounded by YouTube's patience.

## Configuration

| Environment variable | Meaning |
|---|---|
| `YTLAB_CACHE_DIR` | Cache directory. Default: `~/.cache/ytlab` (Linux), `~/Library/Caches/ytlab` (macOS), `%LOCALAPPDATA%\ytlab\cache` (Windows) |
| `YTLAB_COOKIES` | Path to a Netscape `cookies.txt` for age-restricted or login-required videos |
| `YTLAB_PYTHON` | Python used for comment subprocesses, frame sampling and the scan worker. Default: the running interpreter |
| `YTLAB_VISION_MODEL` | Ollama vision model for thumbnail style labels, for example `moondream` |
| `YTLAB_OLLAMA_URL` | Ollama base URL. Default: `http://127.0.0.1:11434` |

Pass `--workers` to control parallel channel requests when scoring outliers.

The cache is JSON files with per-key TTLs. `ytlab cache info` shows size and
location; `ytlab cache clear` empties it. Scans are stored separately in
`<cache>/scans.db` and survive a cache clear.

## For agents

- [docs/agents.md](docs/agents.md): how to call the tools, output shapes, rate
  limits and example instructions.
- [skills/README.md](skills/README.md): the adapted TubeLab research pack, 18
  skills, six agents and three playbooks.
- [skills/ytlab/SKILL.md](skills/ytlab/SKILL.md): the short overview skill.
- [docs/tubelab-compatibility.md](docs/tubelab-compatibility.md): what maps exactly,
  what is approximate, and what cannot be reproduced.

The repository includes a local `.mcp.json`:

```json
{ "mcpServers": { "ytlab": { "command": "ytlab-mcp" } } }
```

Validate the skills with:

```bash
node scripts/validate-skills.mjs
```

## Development

```bash
python -m pip install -e ".[dev,full]"
pytest
ruff check .
```

The network tests are skipped by default. Run them with:

```bash
YTLAB_NETWORK=1 pytest tests/test_network.py
```

## Audit work

The response to the Fable 5.2 audit is in
[docs/audit-improvements.md](docs/audit-improvements.md). Before/after numbers are
in [benchmarks/README.md](benchmarks/README.md), with raw runs in
`benchmarks/baseline.json` and `benchmarks/improved.json`.

## Limits

ytlab reads public YouTube pages and uses yt-dlp. It is not affiliated with YouTube
or TubeLab. YouTube can throttle bursts; the client retries and caches, but it is
still slower than a hosted index. Use it for research at a human pace, respect
YouTube's terms, and do not expose the HTTP server publicly without authentication.

- **Audience age, gender and income are not available.** YouTube only exposes them
  to the channel owner. Use YouTube Analytics for channels you own, or a paid
  demographics panel for competitors. `estimate_audience` returns `null` for these.
- **Faceless and quality are signals.** They are not TubeLab's AI labels. Name the
  method and repeat the caveat when you use them.
- **Local scans are bounded.** They crawl live YouTube, not a 5M-video index. A fast
  scan is minutes, not seconds, and results depend on where the crawl started.

## License

No license has been chosen yet. Treat this repository as private until one is added.
