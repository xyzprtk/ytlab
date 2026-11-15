---
name: video-ideation
description: Use when the user wants video ideas for a YouTube channel, what to make next, or topics for the coming month. Requires the ytlab MCP.
license: MIT
metadata:
  author: ytlab
  version: "5.0"
  requires: ytlab-mcp
---

# Video Ideation

## Overview

About ten ideas for one channel, drawn from three sources and ranked: the channel's own winning formats, outliers in its niche, and related niches. A fourth source, channels with the same audience, runs only on request. Every idea needs proof that the audience wants it (potential) and proof that this channel can deliver it (fit). An idea with demand but no fit belongs on someone else's channel. Adapt each winner with a twist; never copy it.

## Workflow

1. Clarify scope only if needed. Unless told otherwise, the goal is reach, or conversion if the channel sells something.
2. Source one, the channel's own formats. Read the channel and find the formats that win for it by ratio. Double down on each with a new twist. A new channel has no formats of its own: say so, and lean on the other sources.
3. Source two, outliers in its niche. Search them and twist the best for this channel.
4. Source three, related niches. Pick one or two neighbouring niches, find the formats winning there, and twist them.
5. Only if the user asks for ideas from channels with the same audience: use `estimate_audience` on the channel for geography and language, then `search_related_channels` and one channel search with those topic and language words. ytlab cannot measure age, gender or income for other channels; say that in the Source bullet. If fewer than two usable channels come back, say so.
6. Keep at most 2 winners per other channel; the channel's own formats have no limit. Fetch and view the thumbnail of every source video, and say so if one fails to load. Expect about three to four searches by default.
7. For the twists you may use SCAMPER: substitute, combine, adapt, modify, put to another use, eliminate, or reverse. It is a tool, not a form to fill in.
8. Judge each idea on potential (how strong the demand evidence is) and fit (how well it suits what this channel already wins with). Rank on both.

## Output Format

```markdown
# 💡 Video Ideas: [{channel}]({url})

- **Best idea:** {title, and why in one sentence}

## 🏆 Ranking
Potential and fit are judgment calls: High, Medium or Low.

| # | Idea | Source | Potential | Fit |
|---|---|---|---|---|

## 💡 Ideas

### 1. {Title}

[![]({source video thumbnail})]({video url})

- **Source:** {own format, niche outlier, related niche, or same audience (on request, noting an assumed profile)}
- **Proof:** [{channel}]({url}) · [{title}]({video url}) · {views, ratio, date}
- **Twist:** {the SCAMPER move and what it changes, in one sentence}
- **Why it fits:** {one sentence}
```

- Length: about 1,100 words. About ten ideas, with every source used represented, best first.
- Language: plain words and short, complete sentences. Nothing compressed.
- Bullets: one fact each, under 25 words, except quotes and verbatim titles. No extra sections or bullets.
- If it runs long, cut whole items. Never cut proof, and never squeeze sentences.
- Links: link every video, channel, moment, brand and offer you cite, built from IDs, handles and links in the data. Never guess one.
- Own formats: for an idea from the channel's own format, the proof is the channel's own video, and the linked title is enough.
- Thumbnails: use the 320px `mqdefault.jpg` image, on its own line under the heading, linked to the video.

## Common Pitfalls

- Do not pad the sample with low-effort channels. ytlab has no AI quality filter, so read the channel and use `classify_channel` on the shortlist when quality matters.
- Do not take proof from another audience or language, from sister channels, or from paid placements (huge views, almost no likes). Use `estimate_audience` only for geography and language; age, gender and income are unavailable. Check the title script and comment language rather than trusting a language tag.
- Do not trust ratios from channels with a few hundred subscribers.
- Do not mix in Shorts, and do not pitch a video the channel already made.
- Do not write titles over 60 characters.
