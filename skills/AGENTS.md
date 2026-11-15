# Agent routing guide

This is a set of Agent Skills for YouTube research on top of the local ytlab MCP.
Skills live in `skills/<name>/SKILL.md`. Read the one that matches the ask, then
follow it. `skills/ytlab-mcp` is the data layer every workflow names; load it when a
tool call fails, returns nothing, or you are unsure which argument to use.

## Which skill for which ask

| The user asks | Load |
|---|---|
| Find a niche, unsaturated niches, faceless ideas, niches with public offers, twist or combine niches | `niche-finder` |
| Bend this channel's format into another market, which proven formats can I bring to my market | `niche-bending` |
| What is working in X, why did this video blow up, trend report, weekly digest, hooks and formats to steal | `trend-report` |
| Video ideas for my channel, what should I make next | `video-ideation` |
| Analyze or roast my channel, why did views drop, what to change first | `channel-analysis` |
| Will my channel get demonetized or terminated, is my channel at risk, audit my channels against the guidelines | `audit-channel-risk` |
| Reverse engineer a channel, what works for it, its title, thumbnail and hook formulas, how it earns publicly, what can I copy from it | `reverse-engineer-channel` |
| Thumbnail for this video or title or script, thumbnail concepts, which thumbnails work in a niche | `thumbnail-concepts` |
| Is X worth entering, is this niche saturated, go or no-go, score this niche, compare a shortlist | `niche-validator` |
| Titles for my video, title formulas, trending title templates, rewrite a title, a title and a thumbnail together (titles first) | `title-formulas` |
| Who are my competitors, how do I compare, competitive landscape, who is growing in my space | `competitor-research` |
| What do viewers ask or complain about, voice of audience, comments | `comment-mining` |
| Script structure, beat sheet, hook of this video, script skeleton, how the top videos are built | `script-breakdown` |
| Monetization gaps, what to sell, how channels like mine make money publicly, who could sponsor my channel | `monetization-research` |
| Which channels should we sponsor, creator prospect list for a product | `sponsorship-prospecting` |
| Watch a niche, which channels broke out since last run, scheduled digest | `niche-watchlist` |
| How do ytlab tools work, which argument, caching, scans | `ytlab-mcp` |

Ordered chains for common jobs live in `../playbooks/`.

## Roles (Claude Code agents)

The pack ships six agents in `../agents/`, one per role. Each loads the skills below
and returns the skill's report. On other clients, load the skills directly.

| Agent | Skills |
|---|---|
| `niche-scout` | `niche-finder`; `niche-bending` to bend one channel's format; `niche-watchlist` to watch a niche |
| `validator` | `niche-validator` |
| `trend-analyst` | `trend-report` |
| `script-analyst` | `script-breakdown` |
| `packaging-team` | `title-formulas`, then `thumbnail-concepts` for the chosen title |
| `monetization-team` | `monetization-research`; `sponsorship-prospecting` for a brand choosing channels |

## Rules every skill follows

1. Set `publishedAtFrom` to a token (`month`, `trimester`, `semester`, `year`) or
   `days`. Widen one step at a time and say so.
2. ytlab has no AI quality filter. Read the channel and use `classify_channel` on the
   shortlist when quality or facelessness matters. Never pretend a
   `classificationQuality` argument did anything.
3. Rank by `averageViewsRatio`, not raw views. Show both.
4. Every finding carries channel (handle) · video title verbatim · views · ratio ·
   date. Invent nothing.
5. Link everything you cite: videos, channels, moments, brands and products. Use a URL
   from tool data, never a guessed one.
6. Look at the thumbnail of every video you analyze. Fetch the image from its link and
   open it.
7. Do not present revenue, RPM, AdSense, sponsorship flags or audience
   age/gender/income. Use public offers and `estimate_audience` geography/language.
8. Searches are free but live. Two to six searches per job is a sane norm. Reads are
   cached and cheap. Scans are minutes, not seconds.
9. Write reports in plain language. Short, full sentences, no jargon.
10. End with the artifact laid out in the skill's "Output Format" section.

## Connecting the MCP

- Register `ytlab-mcp` as a local stdio server. A ready snippet is in the ytlab
  repo's `examples/mcp.json`.
- For a shared server: `ytlab-mcp --http --host 127.0.0.1 --port 8765`, endpoint
  `http://127.0.0.1:8765/mcp`.
- Check the install with `ytlab doctor`.
- No API key, OAuth, credits or account.

## Repo conventions for contributors

Each workflow skill is one self-contained `SKILL.md` with the sections Overview ·
Workflow · Output Format · Common Pitfalls. No skill has a `references/` folder; the
tool reference lives in the app's `docs/tools.md`. Run
`node scripts/validate-skills.mjs` before committing. Keep the MIT license and the
TubeLab attribution.
