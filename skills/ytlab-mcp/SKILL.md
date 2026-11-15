---
name: ytlab-mcp
description: Use when a ytlab tool call fails or returns nothing, when unsure which search tool or argument to use, or when the user asks how ytlab tools, caching or the local MCP work. Holds the rules and quirks every workflow skill assumes.
license: MIT
metadata:
  author: ytlab
  version: "1.0"
  kind: data-layer
  adaptedFrom: "TubeLabHQ/youtube-research-skills (MIT)"
---

# ytlab MCP: the data layer

ytlab is a free, local YouTube research server backed by yt-dlp. It reads public
YouTube pages and computes its own outlier scores. It is not TubeLab's index. This
skill is not a workflow. It holds the rules, tool names and quirks the workflow
skills assume. Open it when a call fails or returns nothing, or when you are unsure
which tool or argument to use.

## Connect and check

- The server is `ytlab-mcp`. Register it as a local stdio server in the client's MCP
  config. A ready snippet is in the ytlab repo's `examples/mcp.json`.
- For a shared HTTP server: `ytlab-mcp --http --host 127.0.0.1 --port 8765`, endpoint
  `http://127.0.0.1:8765/mcp`.
- Check the install with `ytlab doctor`. It prints the yt-dlp version, MCP version,
  cache path and a live network check.
- There are no credits and no account. `get_credits_balance` exists for
  compatibility and always returns "unlimited".
- The real cost is time. A cold outlier search makes three YouTube search requests
  plus one channel request per unique channel; with four workers it usually takes
  15 to 30 seconds. Cached repeats are near-instant.

## Tool map

TubeLab-compatible names:

| Tool | Use it for |
|---|---|
| `search_channels` | Channels by keyword. Supports `query`, `size`, `subscribersFrom`, `subscribersTo`. Other TubeLab filters are accepted but ignored and reported in `_limits`. |
| `search_related_channels` | Channels that co-occur beside a seed channel's top videos. A proxy, not a semantic graph. |
| `search_outliers` | Videos scored against their channel's last ~50 long-form uploads. Supports `query`, `size`, `days`, `publishedAtFrom`, `type`, `averageViewsRatioFrom`, `sortBy`, `excludeKeyword`. |
| `search_related_outliers` | YouTube's related shelf for a video, scored the same way. Prefer `videoId`; `title` also works. |
| `search_trending_formats` | Recurring title patterns over the current search pool. Local extraction, not a curated index. |
| `get_channel` | Subscribers, total views, video count, joined date, sample average and median. Also returns recent videos. |
| `get_channel_videos` | Recent long-form uploads with views, dates and per-video ratios. |
| `get_channel_shorts` | Recent Shorts with views. Dates are usually null. |
| `get_video` | Title, description, tags, publish date, views, likes, comments, chapters, caption languages. |
| `get_video_transcript` | Plain transcript by default, in the video language. Pass `includeEvents: true` for timed `events[]` (`startMs`, `durationMs`, `text`). |
| `get_video_comments` | Top comments, likes and pin state. Replies are not fetched. |
| `get_credits_balance` | Always unlimited. Compatibility only. |

ytlab extras:

| Tool | Use it for |
|---|---|
| `estimate_audience` | Google Trends country interest, comment language mix, caption and video languages, creator country. |
| `classify_channel` | Faceless signal from thumbnails and optional video frames, plus a quality heuristic. |
| `start_scan`, `get_scan`, `scan_results`, `list_scans`, `cancel_scan` | A local, persistent scan over queries or channels. |

## Identifiers and links

- Channel tools accept a channel ID (`UC...`), a URL or a handle (`@name`).
- Video tools accept a bare 11-character ID or a YouTube URL. Take the ID from
  `watch?v=ID`, `youtu.be/ID`, `shorts/ID` or `embed/ID`, and strip `&t=`.
- Search hits carry `id` (the video) and `snippet.channelId`. Use those. Never guess.
- Build report links only from tool data. Video:
  `https://www.youtube.com/watch?v=<id>`. Moment: the same plus `&t=<seconds>s`,
  where seconds are `startMs / 1000`. Channel: `https://www.youtube.com/@<handle>`,
  or `https://www.youtube.com/channel/<channelId>` when there is no handle.
- Brands, products and offers: the URL as read in a description, or the video
  moment where they were only heard.

## Craft rules

1. **Broad, then narrow.** Start with one wide search and read what comes back. Then
   add filters. Six filters on the first call often return nothing.
2. **Recency first.** Set `publishedAtFrom` to a token (`month`, `trimester`,
   `semester`, `year`) or `days` to an integer. If results are thin, widen one step
   at a time and say so. Channel listings now carry approximate dates for every
   upload; `get_video` gives the exact date. Rows without a date are excluded from a
   day-window search and counted in `_meta.undatedExcluded`.
3. **Ratio over raw views.** `averageViewsRatio` is views divided by the median
   views of the channel's other uploads, with the scored video excluded. `percentile`
   and `zScore` say how unusual it is; `meanViewsRatio` stays available for
   comparison. Raw views only say the channel is big. Rank by ratio, show both, and
   keep the subscriber count next to every ratio.
4. **No AI quality filter.** Search results are live YouTube results, not a curated
   index. Read the channel and use `classify_channel` on the shortlist when quality
   or facelessness matters. Do not pretend a `classificationQuality` argument did
   anything: ytlab ignores it and says so in `_limits`.
5. **No revenue, RPM, AdSense, sponsorship or age/gender/income.** Those are not
   available for competitor channels. Use views, ratios, engagement and public
   offers. Use `estimate_audience` for geography and language, and label it as a
   topic-level estimate. Never invent the rest.
6. **One page, then a new angle.** `search_channels` returns YouTube's first page of
   channel results. It has no cursor. To widen a sample, run two or three different
   query phrasings rather than pretending `from` paginates.
7. **Exclusions.** Use `excludeKeyword` on outlier searches. For channel searches,
   read the title and description and drop low-effort or off-topic channels by hand.
8. **Thin signal.** Fewer than five hits is not a trend. Say so and widen once. If it
   is still thin, report "no signal" instead of inventing one.
9. **Proof line.** Every claim about a channel or video carries channel (handle) ·
   video title verbatim · views · ratio · publish date. Link everything you cite,
   with a URL from tool data. A sponsor that was only heard links to its video
   moment. Label estimates. If you did not fetch it, you do not know it.
10. **Plain language.** Short, full sentences. Explain a metric the first time you
    use it. A reader who is not a YouTube strategist should follow every line.

## Reading results

- **Channel stats.** `get_channel` returns subscribers, total views, video count,
  joined date, country and a 50-video sample with average, median, standard
  deviation, variation coefficient and outlier count. Use the median for "typical"
  and the average for outlier scoring.
- **Videos.** `get_channel` also returns the sampled videos. Use
  `get_channel_videos` when you need a clean list or a different limit. Ratios in
  that list use the same sample's mean.
- **Outlier hits.** `statistics.averageViewsRatio` is the median-based ratio, with
  the scored video excluded from its own baseline. `statistics.percentile` and
  `statistics.zScore` are also returned. `channel.videoSample` tells you how many
  uploads the baseline used. A ratio is `null` when the sample is under five videos.
- **Search pool.** `search_outliers` merges three YouTube result pages: relevance,
  newest and most viewed. It then scores the unique channels. That is why a result
  can differ from TubeLab's number: TubeLab scores against its own tracked history.
- **Transcripts.** The default response is plain text in the video's original
  language and does not include events. Pass `includeEvents: true` when you need
  timings, then read until `startMs` passes 45000 for a hook. A 30-minute transcript
  is large; never echo it.
- **Comments.** Top comments only. `replyCount` is usually 0 because replies are not
  fetched. Comments can be disabled; treat an empty list as no data.
- **Audience.** `estimate_audience` returns Google Trends country interest for
  `trendQuery`, plus comment language mix, manual caption languages and video
  languages. `age`, `gender` and `income` are `null` with confidence `"none"`.
- **Faceless and quality.** `classify_channel` returns a `faceless` block and a
  `quality` block. Use `deep: true` when thumbnails contain faces but the channel may
  still be faceless. Read `method`, `components` and `caveats`.
- **Scans.** `start_scan` returns an id immediately. Poll `get_scan` at human pace.
  `scan_results` filters by ratio, days, kind and `contains`. Scans live in
  `<cache>/scans.db` and survive a cache clear. Scans now walk both the long-form and
  Shorts tabs, resume from a pending queue, and mark a dead worker as failed.
- **Thumbnails.** Use `https://i.ytimg.com/vi/<id>/mqdefault.jpg` (320px) in reports.
  The tools return links, not images. Download and open every thumbnail you describe.
  If one cannot be fetched, say it was not viewed.
- **Search totals.** `pagination.total` is the number returned, not the size of the
  niche. Do not use it as a market-size measure.

## Quirks and errors

- `search_channels` is YouTube's first page, about 20 results. There is no cursor.
- Search results carry relative dates ("3w ago") converted to approximate ISO.
  Channel listings have exact dates only for the latest 15 uploads.
- `search_related_channels` counts co-occurrence in searches for the seed's top two
  titles. It can miss small neighbours and favour large channels.
- `search_trending_formats` groups titles by structural words. Counts are a signal,
  not a census.
- `search_related_outliers` with a title can return off-topic hits. Prefer a video.
- Shorts are parsed from their own search cards and from each channel's Shorts tab.
  Their published date is often missing until `get_video` resolves it.
- HTTP 429 or "Sign in to confirm you're not a bot" means YouTube is throttling.
  Wait, retry once, or use cookies via `YTLAB_COOKIES`.
- Empty `hits`: widen recency, drop a keyword or rephrase the query. Keep the
  quality review for the shortlist.
- A failing channel read does not kill a scan; it records `lastError` in progress.

## Time and caching

Search and read live YouTube. Use two to six searches per job and read as much as
needed. `search_outliers` is the expensive call because it reads one baseline per
unique channel. Scans are minutes, not seconds. Do not start several scans at once.
The cache is at `YTLAB_CACHE_DIR` (default `~/.cache/ytlab`); `ytlab cache clear`
empties it. `ytlab cache info` shows size.

## Full reference

- Run `ytlab --help` or `ytlab <command> --help` for the exact arguments.
- In the ytlab repo, `docs/tools.md` has argument and response shapes, and
  `docs/tubelab-compatibility.md` maps every TubeLab tool and filter.
- Source and issues: the ytlab repository.

Adapted from TubeLab's MIT-licensed `youtube-research-skills`. The workflow text is
theirs; the data layer and tool mapping are rewritten for ytlab.
