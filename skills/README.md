# YouTube Research Skills for ytlab

Practical agent skills for YouTube research, adapted from
[TubeLab's MIT-licensed skill pack](https://github.com/TubeLabHQ/youtube-research-skills)
to run on the local, free [ytlab](../README.md) MCP server.

The workflow text, output formats and playbooks are TubeLab's. The data layer, tool
mapping, audience work and risk language are rewritten for what ytlab can actually
measure.

## What is different from the TubeLab pack

- No TubeLab account, API key, OAuth, credits or pricing.
- `ytlab-mcp` replaces the hosted TubeLab MCP.
- No search-time AI quality filter. Use `classify_channel` on a shortlist instead.
- No revenue, RPM, AdSense, sponsorship flags or audience age/gender/income.
  `estimate_audience` gives Google Trends geography and language only.
- `classify_channel` gives a faceless signal and a transparent quality heuristic.
- `start_scan` and `scan_results` replace hosted scans with a local SQLite crawl.
- The niche tools use open scores: Market Size, Unsaturated and Momentum.

## Setup

1. Install the ytlab app from the repository root:

   ```bash
   python -m pip install ".[full]"
   ytlab doctor
   ```

2. Register the local MCP server. For Claude Code, Cursor or another stdio client:

   ```json
   {
     "mcpServers": {
       "ytlab": {
         "command": "ytlab-mcp"
       }
     }
   }
   ```

   For a shared HTTP server:

   ```bash
   ytlab-mcp --http --host 127.0.0.1 --port 8765
   ```

   Endpoint: `http://127.0.0.1:8765/mcp`.

3. Install the skills. Copy each skill folder into your agent's skills directory.
   For Claude Code, that is usually `~/.claude/skills/`; for agents that read the
   `~/.agents/skills/` convention, use that directory.

   ```bash
   mkdir -p ~/.claude/skills
   for d in skills/*/; do
     [ -f "$d/SKILL.md" ] && cp -r "$d" ~/.claude/skills/
   done
   ```

   Do not copy `agents/`, `playbooks/` or this README as skills. Only folders with a
   `SKILL.md` are skills.

4. Start with `ytlab-mcp`. Every workflow skill names it for the rules and limits.

## Skills

| Skill | Use it when you want to... |
|---|---|
| [`ytlab`](ytlab/SKILL.md) | Short overview of the CLI and MCP setup |
| [`ytlab-mcp`](ytlab-mcp/SKILL.md) | Understand the tools, limits and quirks every workflow assumes |
| [`niche-finder`](niche-finder/SKILL.md) | Turn channels with clear formats into ten ranked niche ideas |
| [`niche-bending`](niche-bending/SKILL.md) | Carry a proven format into a new market or language |
| [`niche-validator`](niche-validator/SKILL.md) | Decide go or no-go on a niche, with Market Size, Unsaturated and Momentum scores |
| [`niche-watchlist`](niche-watchlist/SKILL.md) | Watch niches on a schedule and report the delta |
| [`trend-report`](trend-report/SKILL.md) | See what is winning in a niche and why |
| [`script-breakdown`](script-breakdown/SKILL.md) | Break a video into hooks, beats and a script skeleton |
| [`title-formulas`](title-formulas/SKILL.md) | Write titles built on formulas with proof |
| [`thumbnail-concepts`](thumbnail-concepts/SKILL.md) | Turn 50 viewed thumbnails into three concepts |
| [`channel-analysis`](channel-analysis/SKILL.md) | Find what works, what holds a channel back and what to test next |
| [`audit-channel-risk`](audit-channel-risk/SKILL.md) | Review a channel against YouTube's monetization guidelines from public signals |
| [`reverse-engineer-channel`](reverse-engineer-channel/SKILL.md) | Take a channel apart into formats, titles, thumbnails, hooks and public offers |
| [`competitor-research`](competitor-research/SKILL.md) | Compare a channel with 12 to 15 real neighbours |
| [`comment-mining`](comment-mining/SKILL.md) | Mine comments for questions, objections and audience language |
| [`video-ideation`](video-ideation/SKILL.md) | Get ranked video ideas with proof of demand and fit |
| [`monetization-research`](monetization-research/SKILL.md) | Find public offers, sponsors and product gaps |
| [`sponsorship-prospecting`](sponsorship-prospecting/SKILL.md) | Build a creator prospect list for a product |

The six roles in `../agents/` are thin wrappers that load these skills. The ordered
chains are in `playbooks/`.

## Example prompts

```text
Find me unsaturated faceless niche ideas in English, ranked, with the proof.
```

```text
Bend @channel's best format into three new markets. Football first.
```

```text
Trend report for @mychannel this month. Hooks word for word, and ideas I can make.
```

```text
Analyze @mychannel. Be direct. Why did the last six videos underperform?
```

```text
Reverse engineer @channel. Which formats, titles, thumbnails and hooks work, and what can I copy?
```

```text
Who are my real competitors and how do I compare?
```

## Rules that changed from the TubeLab pack

1. Use `publishedAtFrom` tokens (`month`, `trimester`, `semester`, `year`) or `days`.
   Widen one step at a time and say so.
2. Rank by `averageViewsRatio`, show views too, and keep subscribers beside the ratio.
3. ytlab has no AI quality filter. Read the channel and use `classify_channel` when
   quality or facelessness matters.
4. Do not present revenue, RPM, AdSense, sponsorship flags or audience
   age/gender/income. Use public offers and `estimate_audience` geography/language.
5. Every finding carries channel · title verbatim · views · ratio · date, with links
   from tool data.
6. Scans are local and slow. Start one, return the id, and check later.

## License and attribution

MIT. The original skills are copyright TubeLab and contributors; see
[`LICENSE`](LICENSE). The ytlab adaptation is a derivative work. Keep the license and
this attribution when you copy the skills into another project.
