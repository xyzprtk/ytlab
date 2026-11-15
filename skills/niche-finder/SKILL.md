---
name: niche-finder
description: Use when the user wants new YouTube niche ideas, an untapped or faceless channel idea, or to twist or combine niches, ranked by opportunity. Requires the ytlab MCP.
license: MIT
metadata:
  author: ytlab
  version: "1.0"
  requires: ytlab-mcp
  adaptedFrom: "TubeLabHQ/youtube-research-skills (MIT)"
---

# Niche Finder

## Overview

The product is new channel ideas, not a list of channels that already exist. Start
from a sample of channels that are breaking out or have a clear repeatable format.
Then bend what works: twist a format, merge two formats, or carry a format to an
audience or topic where it is missing.

## Workflow

1. Clarify scope only if needed. If the user names a topic, use it in both query
   variants. If the user names a language, put it in the query words; ytlab searches
   YouTube's local relevance, not a language filter.
2. Run both searches below, one page each, for two or three query phrasings. ytlab
   has no cursor, so a new angle is a new query, not page 2. Read the channels that
   look like real channels, not AI filler.
3. From the sample, pick channels with a clear, repeatable format. Read the best ones
   with `get_channel`, which returns the stats and the recent videos. Use the median
   views for a typical video and the ratio for a hit. Run `classify_channel` when
   facelessness or quality matters. Fetch and view their thumbnails, and say so if
   one fails to load.
4. Turn them into new niches with one of the three moves in the Overview.
5. For each idea, note one public way it could earn beyond ads: a product, course,
   community, affiliate link or sponsor seen in the parent's descriptions or videos.
   ytlab cannot see AdSense, RPM or sponsorship flags, so say "no public offer found"
   when the parent shows nothing. Never invent revenue.
6. Rank the best 10 by opportunity, audience value, public monetization signal and
   originality. Check the top 3 with one outlier search each, in the idea's language
   and over the last year. Count how many returned results closely match the idea,
   because the search total is capped and means nothing. When a checked idea is
   crowded, rank it lower and check the idea that takes its place, up to five checks
   in all. Say so for any top-3 idea left unchecked.

Breakout channels, which are new channels doing better than their size:

```json
{ "query": ["<topic> breakout"], "subscribersFrom": 100,
  "subscribersTo": 500000, "size": 20,
  "excludeNiche": "music, song, lofi, movies, kids, news, politics, reaction" }
```

Established channels, which have a format worth studying:

```json
{ "query": ["<topic>"], "subscribersFrom": 1000, "size": 20,
  "excludeNiche": "music, song, lofi, movies, kids, news, politics, reaction" }
```

## Output Format

```markdown
# 🧩 Niche Ideas: {topic or "open discovery"}

- **Best idea:** {one sentence}
- **Sample:** {n} channels from {n} query angles

## 🏆 Ranking
Scores are judgment calls: High, Medium or Low.

| # | Idea | Opportunity | Audience value | Monetization signal | Originality |
|---|---|---|---|---|---|

## 💡 Ideas

### 1. {Idea}

[![]({parent video thumbnail})]({video url})

- **What it is:** {one sentence on the idea and its audience}
- **Bent from:** [{channel}]({url}), {the move, in a few words}
- **Proof:** [{title}]({video url}) · {views, ratio, date}
- **Audience already watches:** [{channel}]({url}) · [{title}]({video url}) · {views, ratio, date}
- **Public monetization signal:** {one sentence from descriptions or links; say "no public offer found" when the parents show nothing}
- **Open check:** {top 3 only: how many returned results match the idea, with the closest one linked; leave this bullet out for the rest}
- **Title formula and first video:** {template}, for example "{first title}"
```

- Length: about 1,800 words. Ten ideas, best first.
- Language: plain words and short, complete sentences. Nothing compressed.
- Bullets: one fact each, under 25 words, except quotes and verbatim titles. No extra sections or bullets.
- If it runs long, cut whole items. Never cut proof, and never squeeze sentences.
- Links: link every video, channel, moment, brand and offer you cite, built from IDs, handles and links in the data. Never guess one.
- Thumbnails: use the 320px `mqdefault.jpg` image, on its own line under the heading, linked to the video.

## Common Pitfalls

- Do not pad the sample with low-effort or AI-filler channels. ytlab has no AI
  quality filter, so read the channel and use `classify_channel` on the shortlist.
- Do not trust ratios from channels with almost no subscribers, or huge views with
  almost no likes, which are usually paid. Check the title and thumbnail too: the
  video language can differ from the title script.
- Do not trust a parent channel's numbers alone. Many breakout parents are AI-made
  or tiny, with a few hundred subscribers. Borrow the format and say what the parent
  is.
- Do not move a format to a new audience on words alone. The audience must already
  watch the topic.
- Do not suggest reupload, compilation or AI filler niches without warning that
  YouTube often demonetizes them.
- Do not present AdSense, RPM or revenue estimates. ytlab does not have them; use
  public offers and say when none are visible.
