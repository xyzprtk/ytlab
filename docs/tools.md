# Tool reference

All tools return JSON. Timestamps are ISO 8601 UTC. Missing values are `null`, not
invented. Every search response includes a `_meta` or `_limits` note when the data
is approximate or a filter could not be applied.

## Channel search

### `search_channels`

Arguments:

| Name | Type | Default | Meaning |
|---|---|---|---|
| `query` | string or list | required | Keywords, 2 to 4 words work best |
| `size` / `limit` | int | 20 | Results to return |
| `subscribersFrom` | int | 0 | Post-filter on subscriber count |
| `subscribersTo` | int | 0 | Post-filter on subscriber count |
| `publishedAtFrom` | string | empty | Accepted for compatibility; not applied |
| `language` | string or list | empty | Accepted for compatibility; not applied |
| `sortBy` | string | empty | Accepted for compatibility; YouTube decides order |
| `excludeNiche` | comma string or list | empty | Post-filter on channel title and description |

Output:

```json
{
  "pagination": { "total": 2, "from": 0, "size": 2 },
  "time": "2026-11-15T12:00:00Z",
  "query": "indian mythology documentary",
  "hits": [
    {
      "id": "UCS-3kFqNMSkVMutEICGa3Mw",
      "kind": "channel",
      "snippet": {
        "title": "Akshat Gupta",
        "handle": "@AkshatGuptaAuthor",
        "description": "Akshat Gupta is a bestselling multilingual author...",
        "url": "https://www.youtube.com/channel/UCS-3kFqNMSkVMutEICGa3Mw"
      },
      "statistics": { "subscribers": 601000 }
    }
  ]
}
```

## Channel data

### `get_channel`

Arguments: `channel` (handle, channel id, or URL), or `id` / `channelId` through MCP.

Output includes subscribers, total views, video count, joined date, country, a
50-video sample with average, median, standard deviation, variation coefficient and
outlier count, and the sampled videos themselves.

### `get_channel_videos`

Arguments: `channel`, `size` / `limit` (default 50).

Returns the channel's recent long-form uploads with views, duration, published date,
`averageViewsRatio`, `zScore` and `percentile`. Dates come from yt-dlp's
`approximate_date` for the whole listing and are exact for the latest 15 uploads;
`get_video` gives the exact date. View counts from listings are marked
`viewCountsRounded`.

### `get_channel_shorts`

Arguments: `channel`, `size` / `limit` (default 30).

Returns recent Shorts with view counts and the same robust scores, using the
channel's Shorts baseline rather than its long-form baseline. `publishedAt` is
usually `null` until `get_video` resolves it.

## Video data

### `get_video`

Arguments: `video` / `id` / `videoId` (id or URL).

Returns title, channel, publish date, description, tags, categories, views, likes,
comment count, duration and chapters.

### `get_video_transcript`

Arguments: `video`, `lang` (default: the video's original language),
`includeEvents` (default false; pass true for timed events), `maxChars` (MCP only).

Returns:

```json
{
  "ids": ["SVeXR66hcIg"],
  "items": [{
    "id": "SVeXR66hcIg",
    "language": "en",
    "source": "auto",
    "events": [
      { "startMs": 1360, "durationMs": 1680, "endMs": 3040, "text": "Hello..." }
    ],
    "transcript": "Hello..."
  }]
}
```

Manual captions are preferred over auto captions. The default response is plain
text without events; `includeEvents: true` adds `events[]`. json3 timings are used
when available, with a VTT fallback. `language`, `videoLanguage` and `translated`
say which track was used.

### `get_video_comments`

Arguments: `video`, `size` / `limit` (default 50).

Returns top comments with author, text, likes, reply count, publish date and pinned
state. Replies are not fetched, so `replyCount` is often `0`.

## Outliers

### `search_outliers`

Arguments:

| Name | Type | Default | Meaning |
|---|---|---|---|
| `query` | string or list | required | Niche or topic |
| `size` / `limit` | int | 20 | Results |
| `publishedAtFrom` | ISO date or token (`month`, `trimester`, `semester`, `year`) | empty | Converted to a day window |
| `days` | int | 90 | Day window; 0 means all time |
| `type` | `video` or `short` | `video` | Content kind |
| `averageViewsRatioFrom` | float | 1.0 | Minimum views-to-channel-average ratio |
| `sortBy` | `averageViewsRatio`, `zScore`, `views` | `averageViewsRatio` | Ranking |
| `excludeKeyword` | comma string or list | empty | Drop titles containing these words |

Output hit:

```json
{
  "id": "2pr1cXxRsXM",
  "kind": "video",
  "snippet": {
    "channelId": "UCy1tllLvl7wjjQP0-hIKkfA",
    "title": "How to Make Mythology Animation Videos with AI",
    "channelTitle": "We Make Editor",
    "publishedAt": "2026-09-01T00:00:00Z",
    "url": "https://www.youtube.com/watch?v=2pr1cXxRsXM"
  },
  "statistics": {
    "viewCount": 58326,
    "duration": 359,
    "averageViewsRatio": 2.4,
    "zScore": 3.1
  },
  "channel": {
    "averageViews": 24302.5,
    "medianViews": 18000,
    "videoSample": 50
  }
}
```

The score is computed live. `averageViewsRatio` is views divided by the median of
the channel's other uploads; the scored video is excluded from its own baseline.
`percentile` and `zScore` show how unusual it is. It is not TubeLab's number.

### `search_related_outliers`

Arguments: `video` / `videoId`, or `title`, or `relatedChannelId` (MCP picks that
channel's most viewed recent video). Uses YouTube's related shelf when a video is
given, then scores each result.

### `search_trending_formats`

Arguments: `query`, `size` / `limit` (default 10), `days` (default 365), `pool`
(default 40).

Groups titles by their structural words and returns reusable patterns:

```json
{
  "framework": "Every [A] Explained in [B]",
  "pattern": "every* *explained*in*",
  "signature": "every explained",
  "videosCount": 5,
  "averageViews": 240000,
  "averageViewsRatio": 6.2,
  "videos": [
    { "id": "...", "title": "Every Hindu God Explained in 11 Minutes", "viewCount": 300000 }
  ]
}
```

This is local pattern extraction, not TubeLab's curated formula index.

## Audience

### `estimate_audience`

Arguments: `query` or `channel`, `geo` (Google Trends region, default world),
`timeframe` (default `today 12-m`), `commentSamples`.

Returns country interest from Google Trends, comment language mix, manual caption
languages, video languages and the creator country. Age, gender and income are
`null` with confidence `"none"`.

```json
{
  "scope": "channel",
  "query": "Dhruv Rathee",
  "trendQuery": "Dhruv Rathee",
  "geography": [
    { "region": "India", "score": 100 },
    { "region": "Nepal", "score": 58 }
  ],
  "commentLanguages": [
    { "code": "en", "share": 0.85 },
    { "code": "hi", "share": 0.15 }
  ],
  "captionLanguages": ["en"],
  "videoLanguages": ["en"],
  "age": null,
  "gender": null,
  "income": null
}
```

Requires the `trends` extra. Without it the response has
`geographySource.available: false` and a reason.

## Faceless and quality

### `classify_channel`

Arguments: `channel`, `samples` (thumbnails, default 10), `qualitySamples`
(default 8), `deep` (sample real video frames), `visionModel` (Ollama model name).

Returns:

- `faceless.label`: `likely on-camera`, `likely faceless`, `likely animated`,
  `mixed` or `unclear`.
- `faceless.thumbnailFaceRatio`, `averageFaceArea`, `frameFaceRatio` in deep
  mode, and per-sample face counts. `method` is `thumbnail-faces`, `video-frames`
  or `vision-model`.
- `quality.score` (0 to 100), `quality.label` (`positive`, `neutral`, `negative`),
  and the five component scores with evidence.

Requires the `vision` extra for face detection. Without it the response has
`faceless.available: false`. A configured Ollama vision model is used when present.

## Scans

Local scans are extra tools, not part of TubeLab's MCP. They persist in
`<cache>/scans.db` and run in a background process.

### `start_scan`

Arguments: `query` or `channels`, `name`, `mode` (`fast` or `standard`),
`maxChannels`, `maxOutliers`, `videoLimit`, `expandTop`, `threshold` (default 2.0).

Returns the scan row with an `id` and `status: "Queued"`. The worker updates it to
`Running`, then `Completed`, `Canceled` or `Failed`.

### `get_scan`

Arguments: `id`.

Returns the scan row and progress: channels done, channels queued, videos seen,
outliers found, current channel, last error.

### `scan_results`

Arguments: `id`, `minRatio` (default 1.5), `days`, `type`, `limit`, `contains`
(title text filter). Use `minRatio: 0` to count every stored row, including normal
videos; the default hides rows below 1.5x.

Returns scored videos from the scan, ordered by ratio, with channel title,
subscribers and handle. Scans now include both the long-form and Shorts tabs, and a
resumed scan continues from its pending queue without double-counting.

### `list_scans` and `cancel_scan`

`list_scans(limit)` returns recent scans. `cancel_scan(id)` marks the scan canceled;
the worker stops at the next channel boundary.

## Compatibility

### `get_credits_balance`

Returns `{"balance": null, "note": "..."}` so a skill that checks credits does not
break. There is nothing to spend.

## Errors

CLI errors are JSON on stdout with exit code 1:

```json
{ "error": { "type": "InputError", "message": "query is required" } }
```

MCP tool errors are returned as a normal text result containing the same JSON, so an
agent can read the reason and retry with different arguments. Validation errors from
the MCP client (a missing required argument) are reported by the client itself.
