---
name: sponsorship-prospecting
description: Use when the user wants to find YouTube channels to sponsor for a product or business, build a creator prospect list, or match creators to a buyer. Requires the ytlab MCP.
license: MIT
metadata:
  author: ytlab
  version: "1.0"
  requires: ytlab-mcp
  adaptedFrom: "TubeLabHQ/youtube-research-skills (MIT)"
---

# Sponsorship Prospecting

## Overview

A scored list of YouTube channels worth sponsoring for one product. A brand pays for
views by the right people, not for subscribers. Judge reach by median views, and fit
by the audience's geography and language. ytlab cannot measure age, gender or income
for other channels. Use `estimate_audience`, label it as a topic-level estimate, and
ask the creator for an analytics screenshot before paying.

## Workflow

1. Clarify scope only if needed: the product, the buyer, and any budget.
2. Start with outlier searches on the topics the buyer watches. Then run one channel
   search with the buyer's topic words. Similar-channels discovery is optional.
   Expect three to five searches; reads are cheap.
3. Keep two pools. Channels that already take sponsors are proven, and their sponsors
   show what sells to this audience. One tied to a competing product has little room
   left; say so. Channels with the right audience and no sponsor yet are cheaper and
   more open.
4. Read each shortlisted channel. Note median views (the last ten or so long videos,
   skipping any under a week old), upload rhythm, how steady its views are, sponsor
   mentions in two or three recent descriptions, and a public contact path from the
   description or links. Run `estimate_audience` for geography and language. Fetch
   and view the thumbnail of each video you feature.
5. Score each prospect from 1 to 5 on audience fit (counted double), topic fit, reach,
   steady views, sponsor room (none yet, some, or crowded), brand safety and contact
   path. Rank by total. Drop any prospect whose geography or language makes it a poor
   match for the buyer, whatever its total. If `estimate_audience` is unavailable,
   write "no estimate" and judge fit from who the channel says it serves.
6. Estimate a cost band per sponsored video from median views. Unless the user gives
   a rate, assume $20 to $40 per 1,000 median views, and note that small channels often
   set a minimum fee above it. Label it as an estimate, not the creator's rate.

## Output Format

```markdown
# 🤝 Sponsorship Prospects: {product}

- **Best fit:** {channel, and why in one sentence}
- **Buyer:** {the audience searched for}
- **Budget:** {if given, and how the top picks fit inside it}
- **Audience data:** geography and language are topic-level estimates; age, gender and income are unavailable.

## 🏆 Prospects

Median views come from each channel's last {n} long videos.

| Channel (link) | Subs | Median views | Audience (geography/language estimate) | Sponsors now (competitors marked) | Fit (total score) | Contact |
|---|---:|---:|---|---|---:|---|

## ✅ Best Fits

### 1. [{channel}]({url})

[![]({thumbnail of a recent strong video})]({video url})

- **Why it fits:** {one sentence}
- **Proof:** [{title}]({video url}) · {views, ratio, date}
- **Sponsors now:** {linked brands, or "none found"; say if one is a competitor of the product}
- **Outreach angle:** {one sentence the brand could open with, tied to a specific video}
- **Estimated cost:** {band per sponsored video, labelled as an estimate}

## 📋 CSV

~~~csv
channel,url,subscribers,median_views,audience_geography,audience_language,sponsors_now,fit_score,contact
~~~
```

- Length: about 900 words, not counting the CSV. 10 to 15 prospects in the table, best first, and the top 3 to 5 as blocks.
- Language: plain words and short, complete sentences. Nothing compressed.
- Bullets: one fact each, under 25 words, except quotes and verbatim titles. No extra sections or bullets.
- If it runs long, cut whole items. Never cut proof, and never squeeze sentences.
- Links: link every video, channel, moment, brand and offer you cite, built from IDs, handles and links in the data. Never guess one.
- Thumbnails: use the 320px `mqdefault.jpg` image, on its own line under the heading, linked to the video.

## Common Pitfalls

- Do not pad the sample with low-effort channels. ytlab has no AI quality filter, so
  read the channel and use `classify_channel` on the shortlist when quality matters.
- Do not rank by subscribers. A mismatched big channel is a worse buy than a matched
  small one.
- Do not present geography or language estimates as facts, and never invent age,
  gender or income. Ask the creator for an analytics screenshot before paying.
- Do not trust the title language for the audience's country. Check the title script,
  the comment language mix and the caption languages.
- Do not list made-for-kids channels, dormant channels (no upload in about the last
  month), or channels whose views swing wildly.
- Do not publish private contact details. Use only what the channel shows publicly.
- Do not trust a sponsor flag alone. ytlab has no sponsor flag; read the descriptions.
