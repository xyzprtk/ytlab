# For agents

ytlab is built to be called by another agent, not read by a human first. This page
is the short instruction set to put in front of a model.

## Pick an interface

1. **MCP** if the client supports it. Add `ytlab-mcp` and use the 12 tool names.
2. **CLI** if the agent has a shell. Run `ytlab <command>` and parse stdout as JSON.

Both return the same data. The CLI is useful when the agent runs in a sandbox where
spawning a stdio server is awkward.

## Tool selection

| The user asks | Call |
|---|---|
| "Tear down this channel" | `get_channel`, then `get_channel_videos` |
| "What is working in this niche?" | `search_outliers`, then `search_trending_formats` |
| "Find channels like this one" | `search_related_channels` |
| "Find videos like this one" | `search_related_outliers --video ...` |
| "What does this video say?" | `get_video_transcript` |
| "What do viewers think?" | `get_video_comments` |
| "How big is this channel?" | `get_channel` |
| "What is this video's title, tags, date?" | `get_video` |
| "Who is this niche's audience?" | `estimate_audience` |
| "Is this channel faceless? Is it high quality?" | `classify_channel` |
| "Scan a whole niche and keep the results" | `start_scan`, `get_scan`, `scan_results` |

## Recommended workflows

### Channel teardown

1. `get_channel` for subscribers, total views, average and median views, variation.
2. `get_channel_videos` for titles, views, dates and per-video ratios.
3. Pick the biggest positive outlier and one or two recent underperformers.
4. Call `get_video` on those, and a transcript only if the content contract is in
   question.
5. `search_outliers` in the channel's niche for comparison. Two or three angles are
   enough. Do not run ten searches for one report.

### Niche scan

1. `search_channels` with 2 to 4 descriptive words.
2. `search_outliers` with `--days 90`, then widen to 365 if the pool is thin.
3. `get_channel` on two or three of the strongest channels to confirm the pattern.
4. `search_trending_formats` to see which structures repeat.

Remember: this is live YouTube search, not a 5M-video database. A niche scan is a
sample, not a census.

### Trend report

1. `search_outliers` with `--days 30`; widen to 90, then 365.
2. `search_related_outliers` on the strongest hit to find the neighbouring set.
3. Transcripts on at most three videos.
4. `search_trending_formats` for the reusable title structures.

### Video ideation

1. `get_channel_videos` for the channel's own baseline.
2. `search_outliers` in the same niche.
3. Compare the channel's median views to the outliers' absolute views and ratios.
4. Derive patterns, then propose ideas. Label every idea with the data it came from.

### Audience estimate

1. `estimate_audience` with the niche query or channel handle.
2. Use the geography list as a topic signal, not as the channel's actual audience.
3. Use `commentLanguages` and `captionLanguages` for language-market hints.
4. Never fill in age, gender or income. They are `null` because YouTube does not
   publish them for other channels.

### Channel classification

1. `classify_channel` after `get_channel` and `get_channel_videos`.
2. Treat `faceless.label` as a signal from thumbnails. A faceless channel can use
   stock faces; an animated channel has drawn faces the detector may miss.
3. Use `quality.components` rather than the single score when giving advice. The
   score is a heuristic, not TubeLab's label.

### Long scan

1. `start_scan` with one or two descriptive queries, `mode: "fast"` first.
2. Return the scan id to the user. Do not block waiting for completion.
3. Poll `get_scan` at human pace, not in a tight loop.
4. When `Completed`, call `scan_results` with `minRatio: 2`, a day window and
   `contains` to keep only titles relevant to the niche. Scans include Shorts and
   resume from their pending queue if the worker restarts.
5. Scans can be resumed by reading `get_scan`; they are stored in SQLite.

## Rules

- **One transcript is expensive; ten are wasteful.** Pull a transcript only when the
  question is about what was said, not what performed. The default is plain text;
  pass `includeEvents: true` only when timestamps matter.
- **Ratios are per channel.** A 3x video on a 2K-view channel is not comparable to a
  3x video on a 2M-view channel. Always report absolute views next to the ratio.
  `averageViewsRatio` is median-based and excludes the scored video from its own
  baseline; `percentile` is often easier to explain than a huge ratio.
- **A ratio of `null` means "not enough baseline", not zero.** Channels with fewer
  than five usable uploads are not scored.
- **Listings have approximate dates.** The latest 15 uploads get exact RSS dates;
  older rows are `null`. Use `get_video` for an exact upload date.
- **Never invent money.** ytlab has no RPM, revenue, AdSense or sponsorship data. If
  a user asks, say the free tool cannot answer it and use views and engagement
  instead.
- **Read `_limits` and `_meta`.** They say which filters were ignored and how a score
  was computed. Quote those caveats when they matter.
- **Cache is shared.** Repeating a query within an hour is cheap. Clear it with
  `ytlab cache clear` when the user asks for fresh numbers.
- **Audience age, gender and income are unavailable.** `estimate_audience` returns
  geography and language only. Do not turn a Google Trends country score into a
  claim about the channel's viewers.
- **Faceless and quality are local signals.** Say which method produced them
  (`thumbnail-faces`, `video-frames`, `vision-model` or `published heuristic`) and
  include the caveat. Use `deep: true` when thumbnails have faces but the channel may
  still be faceless.
- **Google Trends has low-volume noise.** Read `trendQuery` and treat the region
  list as directional. Do not quote a country percentage as the channel's audience.
- **Scans are slow.** A fast scan is minutes, not seconds. Start one, report the id,
  and check later. Do not start several scans at once.

## Output size

Transcripts and comments can be large. In MCP, pass `maxChars` to
`get_video_transcript` (for example `maxChars: 12000`) when you only need the gist.
In the CLI, use `--text` and pipe through `head -c 12000` if needed.

## Errors

CLI failures print JSON to stdout and exit 1:

```json
{ "error": { "type": "FetchError", "message": "no captions for ..." } }
```

Retry once with a simpler request (shorter query, fewer days, lower limit). If the
error is `InputError`, fix the argument. If it is `FetchError`, the video may have no
captions, be private, or YouTube may be throttling; try later or use cookies.

## Suggested system prompt

```text
You have ytlab, a free YouTube research tool. Use its MCP tools when available,
otherwise run `ytlab <command>` and parse JSON.

Ground every claim in a returned number. Report absolute views next to outlier
ratios. Pull at most three transcripts per task. Never state revenue, RPM,
monetization or audience demographics: ytlab does not have them. Include the
`_limits` caveat when a search filter was ignored. Prefer one well-chosen query
over many broad ones.
```

## Rate and cost

There is no credit system. The real cost is time and YouTube's patience. A cold
outlier search makes three search requests plus one channel request per unique
channel; with four workers it usually takes 15 to 30 seconds. Cached repeats are
near-instant. Do not parallelise multiple outlier searches in one agent turn.
