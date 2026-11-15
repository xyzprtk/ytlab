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
  against the channel's last ~50 long-form uploads at request time. Ratios can differ
  substantially, especially for channels that changed format recently.
- **`publishedAt`.** Exact on `get_video`; exact for the latest 15 channel uploads;
  approximate on search results; `null` on older channel rows and Shorts.
- **`commentCount` / comments.** ytlab reads top comments, not replies. `replyCount`
  is usually `0`.
- **Trending formats.** ytlab groups the current search pool by structural words. It
  is a useful signal, not an 18+ video curated formula.
- **Related channels.** No public YouTube endpoint exists. ytlab counts co-occurrence
  in searches for the seed's top two titles. It is a proxy, not a semantic graph.
- **Extra fields.** ytlab adds `_meta`, `_limits`, `queries`, `appearances` and
  `videoSample`. They are safe to ignore, but reading them prevents overclaiming.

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
