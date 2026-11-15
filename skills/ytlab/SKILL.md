---
name: ytlab
description: Free YouTube research with yt-dlp. Use when a task needs channel stats, recent uploads, Shorts, video details, transcripts, comments, channel search, outlier videos or recurring title patterns. Drop-in MCP tool names match TubeLab's YouTube MCP, but revenue, RPM, monetization, audience demographics and AI classification are unavailable.
---

# ytlab

Free YouTube research for agents. Prefer the MCP tools if the client has them.
Otherwise run `ytlab <command>` and parse stdout as JSON.

## Tools

| Tool | Use it for |
|---|---|
| `get_channel` | Subscribers, total views, video count, joined date, sample average and median |
| `get_channel_videos` | Recent long-form uploads with views, dates and outlier ratios |
| `get_channel_shorts` | Recent Shorts |
| `get_video` | Title, views, likes, comments, date, tags, chapters |
| `get_video_transcript` | What was said, with timings |
| `get_video_comments` | What viewers said |
| `search_channels` | Find channels in a niche |
| `search_related_channels` | Find neighbouring channels |
| `search_outliers` | Find videos that beat their channel's usual views |
| `search_related_outliers` | Find videos beside a known video, scored |
| `search_trending_formats` | Find reusable title structures |

## Workflows

**Channel teardown:** `get_channel`, then `get_channel_videos`. Pick the biggest
outlier and one or two underperformers. Call `get_video` on them. Pull a transcript
only when the content contract is in question. Add `search_outliers` in the niche for
comparison.

**Niche scan:** `search_channels` with 2 to 4 descriptive words. Then
`search_outliers` at 90 days, widening to 365 if thin. Confirm with `get_channel` on
two or three channels. Finish with `search_trending_formats`.

**Trend report:** `search_outliers` at 30, then 90, then 365 days. Use
`search_related_outliers` on the strongest hit. Transcripts on at most three videos.
`search_trending_formats` for the title structures.

**Video ideation:** `get_channel_videos` for the channel baseline, then
`search_outliers` in the niche. Compare medians and absolute views, not ratios alone.

## Rules

- Report absolute views next to every outlier ratio.
- A `null` ratio means the baseline was too small (fewer than five uploads), not zero.
- Listing dates are exact for the latest 15 uploads and `null` for older rows.
- Pull at most three transcripts per task.
- Never state revenue, RPM, AdSense, sponsorship, audience demographics, or
  faceless/quality labels. ytlab does not have them. Say so and use views and
  engagement instead.
- Read `_limits` and `_meta`. Quote the caveat when a filter was ignored.
- Prefer one well-chosen query over many broad ones. Cold outlier searches take 15 to
  30 seconds; cached repeats are instant.

## CLI examples

```bash
ytlab get-channel @DhruvRathee
ytlab get-channel-videos @DhruvRathee --limit 50
ytlab get-video V2fgXzoj0xg
ytlab get-video-transcript V2fgXzoj0xg --text
ytlab get-video-comments dQw4w9WgXcQ --limit 50
ytlab search-outliers "indian mythology explained" --days 365 --limit 10
ytlab search-related-outliers --video V2fgXzoj0xg --limit 10
ytlab search-trending-formats "indian mythology explained" --days 365
ytlab search-channels "indian mythology documentary" --limit 10
ytlab search-related-channels @DhruvRathee --limit 10
```

`ytlab cache info` and `ytlab cache clear` manage the shared response cache.
