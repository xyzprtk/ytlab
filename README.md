# ytlab

Free YouTube research for agents, backed by [yt-dlp](https://github.com/yt-dlp/yt-dlp).

ytlab gives an agent the YouTube reads that most research workflows need: channel
stats, recent uploads, Shorts, video details, transcripts, comments, channel search,
outlier videos and recurring title patterns. It ships as:

- a **CLI** (`ytlab`) that any shell-capable agent can call;
- a **local MCP server** (`ytlab-mcp`) with the same tool names as TubeLab's hosted
  YouTube MCP, over stdio or streamable HTTP.

No API key, no account, no credits. The trade-off is that the things only TubeLab's
own dataset can answer (revenue, RPM, AdSense, audience demographics, AI faceless and
quality labels, multi-hour scans) are not available. ytlab says so in a `_limits`
field instead of making numbers up.

## Install

From this checkout:

```bash
python -m pip install .
```

The PyPI name `ytlab` is unclaimed but not published yet. Once it is, `pip install
ytlab` will work. Python 3.11 or newer. yt-dlp and the MCP SDK are installed as
dependencies.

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
```

Every command prints JSON. The command names work with hyphens or underscores, so
`get-channel` and `get_channel` are the same command. Use `--compact` for one-line
JSON and `--cache-dir` to isolate a project's cache.

## MCP setup

The server exposes 12 tools:

```
search_channels          get_channel
search_related_channels  get_channel_videos
search_outliers          get_channel_shorts
search_related_outliers  get_video
search_trending_formats  get_video_transcript
                         get_video_comments
                         get_credits_balance
```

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

## Configuration

| Environment variable | Meaning |
|---|---|
| `YTLAB_CACHE_DIR` | Cache directory. Default: `~/.cache/ytlab` (Linux), `~/Library/Caches/ytlab` (macOS), `%LOCALAPPDATA%\ytlab\cache` (Windows) |
| `YTLAB_COOKIES` | Path to a Netscape `cookies.txt` for age-restricted or login-required videos |
| `YTLAB_PYTHON` | Python used for the comment subprocess. Default: the running interpreter |
| `YTLAB_WORKERS` | Not read directly; pass `--workers` or `workers=` |

The cache is JSON files with per-key TTLs. `ytlab cache info` shows size and
location; `ytlab cache clear` empties it.

## For agents

- [docs/agents.md](docs/agents.md): how to call the tools, output shapes, rate
  limits and example instructions.
- [skills/ytlab/SKILL.md](skills/ytlab/SKILL.md): a ready skill file.
- [docs/tubelab-compatibility.md](docs/tubelab-compatibility.md): what maps exactly,
  what is approximate, and what cannot be reproduced.

## Development

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
```

The network tests are skipped by default. Run them with:

```bash
YTLAB_NETWORK=1 pytest tests/test_network.py
```

## Limits

ytlab reads public YouTube pages and uses yt-dlp. It is not affiliated with YouTube
or TubeLab. YouTube can throttle bursts; the client retries and caches, but it is
still slower than a hosted index. Use it for research at a human pace, respect
YouTube's terms, and do not expose the HTTP server publicly without authentication.

## License

No license has been chosen yet. Treat this repository as private until one is added.
