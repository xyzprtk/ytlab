---
name: monetization-research
description: Use when the user wants public monetization gaps for a YouTube channel or niche, what to sell, or who could sponsor it. Requires the ytlab MCP.
license: MIT
metadata:
  author: ytlab
  version: "1.0"
  requires: ytlab-mcp
  adaptedFrom: "TubeLabHQ/youtube-research-skills (MIT)"
---

# Monetization Research

## Overview

Find public monetization gaps: things this audience already pays for elsewhere that
the channel does not offer, and open products nobody in the niche sells. It also
lists the brands that sponsor channels like this one. The evidence is in video
descriptions, offer pages and sponsor reads.

ytlab does not have AdSense status, RPM, revenue or sponsorship flags. This is a
public-signal read, not a revenue estimate. Never present a revenue figure.

## Workflow

1. Clarify scope only if needed. With no channel, audit the niche for a new entrant.
2. Read the channel's descriptions to see what it offers publicly and who already
   pays it.
3. Find peers: competitors you can name, plus channels with a similar audience from
   one or two searches. Use `search_related_channels` for neighbours and
   `estimate_audience` for their geography and language. Age, gender and income are
   not available; do not rank on them.
4. Open the peers' actual offers. Note what each one is, who it is for, the price if
   shown, and the link. If a brand is only mentioned out loud, link the moment in the
   video. Keep a list of every sponsor and the peers that carry it.
5. Separate the creator's own products from affiliate links and real sponsors. A
   discount code or a named sponsor read is stronger evidence than a bare link.

## Output Format

```markdown
# 💰 Monetization Research: {channel or niche}

- **Biggest gap:** {one sentence}
- **Peers:** {n}, from {named, search}
- **Not available:** AdSense, RPM, revenue and sponsorship flags. This is public evidence only.

## 🎯 Monetization Method Gaps
❌ not done yet, a gap to test · ✅ already done, with its offer linked · Commercial potential is a judgment call.

| Method | Description | Inspiration | Commercial potential |
|---|---|---|---|
| ❌ {method} | {what it would be here} | [{offer}]({link}) on [{channel}]({url}), {price} | {High, Medium or Low}, {why} |

## 🤝 Sponsors on Channels Like This
✅ this channel already works with the brand.

- [{brand}]({the link the peer gives}) {✅ if this channel already works with it} · [{channel}]({url}) ([{sponsor read, or link in description}]({video or moment url})), [{channel}]({url}) ([{sponsor read, or link in description}]({video or moment url}))

## 🧪 Open Products to Test
1. **{Specific offer}**
   - **Evidence:** {linked proof}
   - **First test:** {one sentence}
```

- Length: about 800 words. Up to eight sponsors, then three open products.
- Language: plain words and short, complete sentences. Nothing compressed.
- Bullets: one fact each, under 25 words, except quotes and verbatim titles. No extra sections or bullets.
- If it runs long, cut whole items. Never cut proof, and never squeeze sentences.
- Links: link every video, channel, moment, brand and offer you cite, built from IDs, handles and links in the data. Never guess one.
- Rows: cover products, courses, communities, newsletters, services, sponsors, affiliates, merch, events and software. Put ❌ rows first, highest potential on top, and ✅ rows last. No RPM or "ads with RPM levers".
- Sponsors: list brands seen on peers, starting with the brand on the most peers. Say whether each is a sponsor read or only a link in the description. Leave out a peer's own products and the company that owns its show. Mark ✅ only when the channel's own videos or descriptions show the brand.

## Common Pitfalls

- Do not pad the sample with low-effort channels. ytlab has no AI quality filter, so
  read the channel and use `classify_channel` on the shortlist when quality matters.
- Do not call every mention a sponsor. Some are affiliate links or the creator's own
  products.
- Do not invent AdSense status, RPM or revenue. Use public offers only.
- Do not rank a method high when this channel already runs it well.
- Do not copy a method without the trust behind it. A 2K channel cannot run a 500K
  channel's course funnel.
- Do not rank on audience age, gender or income. Those fields are unavailable.
