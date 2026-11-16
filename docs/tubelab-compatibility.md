# TubeLab MCP compatibility

This page is for migrating a skill written against TubeLab's hosted MCP
(`https://public-api.tubelab.net/mcp`) to ytlab.

## Tool mapping

| TubeLab tool | ytlab | Status |
|---|---|---|
| `search_channels` | `search_channels` | Partial: live YouTube search, subscribers and description. No revenue, RPM, monetization, audience or AI filters |
| `search_related_channels` | `search_related_channels` | Approximation: channels that co-occur beside the seed's top two videos |
| `search_outliers` | `search_outliers` | Partial: live search and a computed ratio, not TubeLab's tracked index |
| `search_related_outliers` | `search_related_outliers` | Good: YouTube's related shelf, scored the same way |
| `search_trending_formats` | `search_trending_formats` | Approximation: local pattern extraction |
| `get_channel` | `get_channel` | Exact for subscribers, total views, video count, joined date |
| `get_channel_videos` | `get_channel_videos` | Exact views and titles; dates exact for the latest 15, `null` for older rows |
| `get_channel_shorts` | `get_channel_shorts` | Exact views; dates usually `null` |
| `get_video` | `get_video` | Exact |
| `get_video_transcript` | `get_video_transcript` | Exact, manual or auto captions |
| `get_video_comments` | `get_video_comments` | Top comments; replies not fetched |
| `get_credits_balance` | `get_credits_balance` | Stub: no account, no credits |

## Argument translation

TubeLab uses camelCase API names. ytlab accepts the common ones directly on MCP and
maps them. The CLI uses kebab-case flags.

| TubeLab | ytlab MCP | ytlab CLI |
|---|---|---|
| `query` | `query` | positional `query` |
| `size` | `size` or `limit` | `--limit` |
| `publishedAtFrom` | `publishedAtFrom` or `days` | `--days` (integer) |
| `averageViewsRatioFrom` | `averageViewsRatioFrom` | `--min-ratio` |
| `sortBy: "averageViewsRatio"` | same | `--sort ratio` |
| `sortBy: "zScore"` | same | `--sort zscore` |
| `sortBy: "views"` | same | `--sort views` |
| `type: "short"` | same | `--type short` |
| `excludeKeyword` | `excludeKeyword` | `--exclude WORD` (repeatable) |
| `relatedChannelId` | `relatedChannelId` | positional `channel` |
| `videoId` | `videoId` or `video` | `--video` |
| `channelId` | `channelId`, `id`, or `channel` | positional `channel` |

Filters that TubeLab's dataset answers but ytlab does not:

```
revenueMonthlyEstimationFrom/To   rpmEstimationFrom/To
monetizationAdsense               monetizationSponsored
classificationQuality             classificationIsFaceless
classificationIsOnCamera          audienceRegion
audienceAgeFrom/To                audienceDominantGender
audienceDominantIncome            detectionsMonetization
detectionsMadeWithAI              detectionsForKids
```

ytlab accepts them where the tool signature includes them, ignores them, and returns
a `_limits` string explaining what was skipped. A skill that depends on those filters
will run but its conclusions will be weaker. Rewrite that step around views,
subscriber count and the computed outlier ratio, or keep it for a TubeLab run.

## Output differences

- **Outlier score.** TubeLab scores against its own tracked history. ytlab scores
  against the median of the channel's other recent uploads, excluding the scored
  video, and also returns `percentile` and `zScore`. Ratios can differ substantially,
  especially for channels that changed format recently.
- **`publishedAt`.** Exact on `get_video`; approximate across the whole channel
  listing (yt-dlp `approximate_date`) and exact for the latest 15 uploads;
  approximate on search results; often missing on Shorts until `get_video` resolves
  them.
- **`commentCount` / comments.** ytlab reads top comments, not replies. `replyCount`
  is usually `0`.
- **Transcripts.** ytlab returns plain text in the original language by default.
  Pass `includeEvents: true` for timed events; TubeLab returned both by default.
- **Trending formats.** ytlab groups the current search pool by structural words. It
  is a useful signal, not an 18+ video curated formula.
- **Related channels.** No public YouTube endpoint exists. ytlab counts co-occurrence
  in searches for the seed's top two titles. It is a proxy, not a semantic graph.
- **Extra fields.** ytlab adds `_meta`, `_limits`, `queries`, `appearances` and
  `videoSample`. They are safe to ignore, but reading them prevents overclaiming.

## Missing features: workarounds

### Audience geography

TubeLab's `audienceRegion` filter is replaced by `estimate_audience`:

- Google Trends country interest for the query or the channel's top titles.
- Comment language mix from sampled videos.
- Manual caption languages, which show where the creator localised.
- Creator country from the channel About page.

Long-tail phrases are noisy, so format words such as "explained" are stripped and
the response reports the phrase that was measured in `trendQuery`.

This is niche-level and directional. It is not the channel's actual viewer
breakdown. Use it to choose a market, never to state "X% of this channel's viewers
are from India".

### Audience age, gender, income

Still unavailable. YouTube only exposes these to the channel owner in YouTube
Analytics. HypeAuditor, NoxInfluencer and similar services gate them behind paid
accounts and their pages are not reliable to scrape. `estimate_audience` returns
`null` with confidence `"none"` for these three fields.

If a skill insists on them, rewrite that step around geography, language and the
content itself. Do not fill the gap with a guess.

### Faceless classification

`classify_channel` samples recent thumbnails:

- OpenCV YuNet detects real faces in thumbnails. A high face ratio suggests
  on-camera or face-led; a low ratio suggests faceless or object-led.
- `deep: true` samples real video frames. A presenter appears in frames; a
  documentary channel that uses AI or statue faces only on the cover does not. That
  produces the useful `likely faceless with face-led thumbnails` label.
- If `YTLAB_VISION_MODEL` points at an Ollama vision model, the model labels each
  thumbnail as presenter, animated, faceless or mixed. That handles animation
  better and is preferred when available.

This is a signal, not proof. Stock faces and cartoon faces are the known failure
modes and are reported with the result.

### Quality classification

`classify_channel.quality` is a transparent 100-point heuristic:

- title length, all-caps and clickbait words,
- description length and chapters,
- likes and comments per view,
- upload consistency,
- resolution and manual captions.

It returns the five component scores so a skill can explain the label. It is not
TubeLab's AI quality label, and the response says so.

### Scans

The local scan engine replaces `POST /scan` and `GET /scan/{id}`:

- `start_scan` walks queries or channels, fetches recent uploads, scores every video
  against its channel baseline and stores results in SQLite.
- `fast` targets 100 channels and 1,000 outliers; `standard` targets 250 and 2,500.
- `get_scan` shows progress; `scan_results` filters by ratio, days and kind.
- It runs in the background and survives the agent session.
- It is free but takes minutes and is bounded by YouTube's patience.

TubeLab's scan is a hosted crawl with a much larger seed graph. The local scan is
narrower but persistent and inspectable.

### Other tools that help

- **Google Trends** for topic geography and related queries.
- **OpenCV YuNet** for face detection. The model is 230 KB and downloads on first use.
- **Ollama** for a local vision model. No vision model is installed by default;
  `qwen2.5-vl` or `moondream` work when you pull one.
- **YouTube Data API v3** is optional and free within its quota. It does not add
  competitor demographics, but it gives stable search with `regionCode` if you need
  more market splits than Google Trends.
- **Third-party audience panels** (HypeAuditor, NoxInfluencer) are paid and
  Cloudflare-protected. They are not integrated.

## Migrating a skill: checklist

1. Replace the MCP server URL or registration with `ytlab-mcp`. Keep the server name
   `tubelab` if the skill uses prefixed tool names.
2. Run the skill's first workflow on a known channel. Compare `get_channel` numbers
   with the YouTube About page. If those match, the transport is working.
3. Run its outlier step. Compare the returned absolute views and titles with what the
   skill expects. Ratios will differ; views should not.
4. Find every filter in the skill that only TubeLab can answer. The responses'
   `_limits` field lists them. Rewrite those steps or mark them as TubeLab-only.
5. Pull one transcript and one comments page. Confirm the skill can handle the JSON
   shapes.
6. Time a cold run and a cached run. Put a budget in the skill: at most three
   transcripts and two outlier searches per report is a good default.

## What not to claim

ytlab cannot prove revenue, RPM, AdSense status, sponsorship, audience country, age,
gender, income, or whether a channel is faceless or AI-made. If a skill asks for
those, the honest answer is that they are TubeLab-only, and the free run substitutes
views, engagement and qualitative review of titles and thumbnails.
