---
name: niche-validator
description: Use when the user wants to know whether a YouTube niche, or a shortlist of niches, is worth entering or already saturated. Requires the ytlab MCP.
license: MIT
metadata:
  author: ytlab
  version: "1.0"
  requires: ytlab-mcp
  adaptedFrom: "TubeLabHQ/youtube-research-skills (MIT)"
---

# Niche Validator

## Overview

One niche, one verdict: enter, enter with a twist, or stay out. A shortlist of up to
three is compared first. The formula scores are ytlab's open definitions, not a proprietary
analyzer. Your own scores set the verdict. The real test is whether
new channels are breaking in.

## Workflow

1. Clarify scope only if needed. Name the niche in 2 to 3 words; for a channel, take
   it from its titles. Sample and score each shortlist niche the same way. For a new
   idea, do the same for the two existing niches it draws on, such as its topic and
   its format, and name both. Start with the last 3 months; widen to 6 months, then a
   year, if results are thin.
2. Search videos for the niche from two angles, sorted by views with no ratio floor.
   Take the first 10 to 15 on-topic channels behind the top results, where most
   recent titles serve the niche's audience. Skip channels under 1,000 subscribers.
   Read each with `get_channel` for its most-viewed video as returned, average views,
   subscribers and joined date. Add a known leader only if the searches missed it.
   Use `estimate_audience` for geography and language; it is a topic-level estimate,
   not the channel's actual audience.
3. Compute three scores from the sample. Leave out, and name, any channel whose views
   per subscriber exceed three times the sample's median. Do not leave a channel out
   because it is big. If a read and a search hit disagree, trust the read. Round each
   score, cap it at 100, then band it.
   - Market Size: average each channel's most-viewed video, divide by 1,000,000, and
     multiply by 100.
   - Unsaturated: for each channel, divide average views by subscribers. Average
     those ratios, divide by 1.1, and multiply by 100.
   - Momentum: the share of sampled channels that joined in the last 24 months and
     whose average views are at or above the sample's median, multiplied by 100. A
     niche with no young winners scores 0.
   - Bands: under 50 is weak 🔴, 50 to 70 is fair 🟡, and 71 or more is strong 🟢.
4. For Breaking In, search once for young channels in the niche. Read each candidate,
   keep those that joined in the last year and have at least 1K median views, and view
   the thumbnail of every video you feature. Say if one fails.
5. Score all three yourself for this exact niche or idea, from all you read. Say why
   wherever you differ from the formula.
6. Name the formats behind the winners, by ratio on the same hits, what the leaders
   never cover, and two or three ideas that bend it. Do not estimate revenue: ytlab
   has no RPM or AdSense data. If the user asks about money, use public offers and
   `monetization-research`, and label it as a public-signal read.

## Output Format

```markdown
# ⚖️ Niche Verdict: {niche, or the strongest of the shortlist}

- **Verdict:** {enter, enter with a twist, or stay out}, {why, with numbers}
- **Sample:** {n} on-topic channels, {n} videos, {window, and whether it was widened}, {for a new idea: the two related niches sampled, by name}
- **Left out of the scores:** {channels, and why; drop this bullet if none}

## 🆚 Shortlist
{Only with a shortlist. Write "not scored" for a niche with fewer than 10 on-topic channels. Everything after this section is about the strongest niche.}

Each score here is my read of that niche. The formula scores for the strongest are below.

| Niche | Market Size | Unsaturated | Momentum | Verdict |
|---|---|---|---|---|
| {niche} | {my read} {band emoji} | {my read} {band emoji} | {my read} {band emoji} | {verdict} |

- **Why {niche}:** {one sentence on why it is the strongest}

## 📊 Scores
Formula scores are ytlab's open definitions, computed from the sample. My read is my
own judgment of this exact {niche or idea}, from everything I read. Both run from 0
to 100.

{For a new idea, give one Formula column per related niche, headed by that niche's name. When My read differs from the formula, say why in a few words in Based on, such as "one video sets the average", "the idea is narrower than the niches sampled" or "the leaders are all old".}

| Score | Formula | My read | Based on |
|---|---|---|---|
| Market Size | {n} {🟢, 🟡 or 🔴} | {n} {band emoji} | viral views potential {n}, average views {n}, {"set by one video" if the band changes without it}, {why my read differs, if it does} |
| Unsaturated | {n} {band emoji} | {n} {band emoji} | reach beyond subscribers {ratio}, {why my read differs, if it does} |
| Momentum | {n} {band emoji} | {n} {band emoji} | {n} of {n} channels joined in the last 24 months and beat the sample median, {why my read differs, if it does} |

## 🌍 Audience
- **Geography:** {top regions from estimate_audience, and the confidence}
- **Language:** {comment and caption language mix}
- **Not available:** age, gender and income. YouTube does not publish them for other channels.

## 🚀 Breaking In
- [{channel}]({url}) · {age, subscribers, median views}

## ✅ Formats That Work

### 1. {Format}

[![]({thumbnail})]({video url})

- [{channel}]({url}) · [{title}]({video url}) · {views, ratio, date}
- [{channel}]({url}) · [{title}]({video url}) · {views, ratio, date}
- [{channel}]({url}) · [{title}]({video url}) · {views, ratio, date}

## 🎯 Gaps and Ideas
- **Leaders never cover:** {one sentence}
- **{Idea}:** {one sentence}

## 🌍 Other Languages
{Check French, German and Spanish markets only if the user asked or the niche looks saturated. Say the market, channels found, and open or not. Otherwise leave this section out.}

## 🧭 Entry Plan
- **Angle:** {the gap and the format, in one sentence}
- **First titles:** {three titles}
```

- Length: about 700 words, plus any shortlist. Three items per section.
- Language: plain words and short, complete sentences. Nothing compressed.
- Bullets: one fact each, under 25 words, except quotes and verbatim titles. No extra sections or bullets.
- If it runs long, cut whole items. Never cut proof, and never squeeze sentences.
- Links: link every video, channel, moment, brand and offer you cite, built from IDs, handles and links in the data. Never guess one.
- Thumbnails: use the 320px `mqdefault.jpg` image, on its own line under the heading, linked to the video.

## Common Pitfalls

- Do not pad the sample with low-effort channels. ytlab has no AI quality filter, so
  read the channel and use `classify_channel` on the shortlist when quality matters.
- Do not present the scores as measurements. The formula estimates from a sample;
  yours are judgments.
- Do not call a niche open on big views alone. Ten established channels and no
  newcomer means it is closed.
- Do not count huge views with almost no likes as demand; they are usually paid.
- Do not name a format from fewer than 3 outliers on different channels.
- Do not judge fewer than 10 on-topic channels. Say what would settle it.
- Do not present revenue, RPM or AdSense. ytlab cannot see them.
