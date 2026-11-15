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

Output includes subscribers, total views, video count, joined date, country, and a
50-video sample with average, median, standard deviation, variation coefficient and
outlier count.

### `get_channel_videos`

Arguments: `channel`, `size` / `limit` (default 50).

Returns the channel's recent long-form uploads with views, duration, published date
and per-video `averageViewsRatio` and `zScore`. Dates are exact for the latest 15
uploads (from the channel RSS feed) and `null` for older rows where YouTube only
shows a relative date.

### `get_channel_shorts`

Arguments: `channel`, `size` / `limit` (default 30).

Returns recent Shorts with view counts. Shorts do not expose published dates in the
listing, so `publishedAt` is usually `null`.

## Video data

### `get_video`

Arguments: `video` / `id` / `videoId` (id or URL).

Returns title, channel, publish date, description, tags, categories, views, likes,
comment count, duration and chapters.

### `get_video_transcript`

Arguments: `video`, `lang` (default `en`), `maxChars` (MCP only, 0 means full).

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

Manual captions are preferred over auto captions. json3 timings are used when
available, with a VTT fallback.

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
| `publishedAtFrom` | ISO date | empty | Converted to a day window |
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

The score is computed live. It is not TubeLab's number.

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
