---
name: audit-channel-risk
description: Use when the user wants a public-signal review of whether a YouTube channel's videos are at risk under YouTube's monetization guidelines, with the proof and what to fix first. Requires the ytlab MCP.
license: MIT
metadata:
  author: ytlab
  version: "1.0"
  requires: ytlab-mcp
  adaptedFrom: "TubeLabHQ/youtube-research-skills (MIT)"
---

# Audit Channel Risk

## Overview

YouTube's [channel monetization policies](https://support.google.com/youtube/answer/1311392?hl=en)
set the rules, and they change often. Read the page on every run and check the
channel against it, never against memory.

ytlab can read public videos, descriptions, thumbnails and transcripts. It cannot see
AdSense status, termination, strikes or a channel's private analytics. This is a
public-signal review of the videos, not a prediction that YouTube will demonetize or
terminate the channel. Say that in the report.

## Workflow

1. Read the policy page and list the sections that set a rule for what videos
   contain. Skip those about the review, the creator's behaviour or another page. If
   it will not open, ask for a paste.
2. Read the channel with `get_channel`: top and newest videos, About text and recent
   list. Read three to five transcripts. View the thumbnails of the videos you cite.
3. Check the channel against each section across titles, descriptions, thumbnails and
   transcripts. For the section on repetitive content, a video counts when:
   - its script could swap names and places with an earlier video's and still work,
     or repeats its entries. A shared intro or outro does not count.
   - its title has the shape used on over half the videos. Count shapes, not words.
4. Note what already shows real people behind the channel: a real presenter on
   camera, and an About text naming who makes the videos.
5. Score two risks from 0 to 100, where higher is riskier. Take the highest signal,
   never a sum. Under 30 is low 🟢, 30 to 59 is medium 🟡, and 60 or more is high 🔴.
   - Policy risk: the channel's worst guidelines section. A section scores 0 when at
     most two videos, or under a tenth, run into it, 60 when more do, and 100 when
     over half do. Drop it one level, 100 to 60 or 60 to 30, when the newest ten
     videos run into it at under half the older ones' rate.
   - Originality risk: 0 when the channel uses three or more distinct formats with no
     template over half the videos; 40 when one template covers over half or two
     videos repeat a script; 70 when the template covers over 70 percent and the
     scripts are near-identical; 100 when the videos are wholesale reuploads or
     clones. Say what drove it.
6. With several channels, compare them. A shared template, presenter or description
   block, or uploads minutes apart, may link channels as one network. Do not claim
   termination or AdSense status for any of them.
7. Suggest only changes to the videos or to how the channel shows who makes them.
   Never suggest hiding from detection.

## Output Format

One HTML page from this template. Change nothing in the style block.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Channel Risk Review: {channel}</title>
<style>
:root{--bg:#fff;--fg:#1c1c1c;--mut:#666;--line:#e3e3e3;--low:#0c8a4d;--med:#c26a00;--high:#d42a2a}
@media(prefers-color-scheme:dark){:root{--bg:#0f0f0f;--fg:#f1f1f1;--mut:#9a9a9a;--line:#2b2b2b;--low:#3ddc97;--med:#ffa400;--high:#ff4e42}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}
main{max-width:920px;margin:auto;padding:32px 16px 72px}
a{color:inherit}
h1{font-size:24px;margin:0}
h2{font-size:19px;margin:44px 0 6px}
h3{font-size:13px;margin:16px 0 0;color:var(--mut);text-transform:uppercase;letter-spacing:.06em}
.mut{color:var(--mut)}
.center{text-align:center}
.low{--c:var(--low)}.med{--c:var(--med)}.high{--c:var(--high)}
.gauges{display:flex;justify-content:center;gap:40px;flex-wrap:wrap;margin:40px 0 24px;text-align:center}
.gauge{position:relative;width:220px;font-weight:600}
.gauge svg{display:block;width:132px;margin:0 auto 8px;transform:rotate(-90deg)}
.gauge circle{fill:none;stroke:var(--line);stroke-width:8}
.gauge .arc{stroke:var(--c);fill:color-mix(in srgb,var(--c) 12%,transparent)}
.gauge b{position:absolute;top:0;left:0;width:100%;line-height:132px;font-size:44px;color:var(--c)}
.legend{display:flex;justify-content:center;gap:20px;flex-wrap:wrap;font-size:13px}
.legend i,.row i{flex:none;display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--c)}
.big{font-size:19px;max-width:660px;margin:24px auto 8px}
.row{border-bottom:1px solid var(--line)}
div.row,.row>summary{display:flex;align-items:center;gap:12px;padding:13px 0}
.row>summary{cursor:pointer;list-style:none}
.row>summary::-webkit-details-marker{display:none}
.row>summary::after{content:"+";color:var(--mut);width:12px;text-align:center}
.row[open]>summary::after{content:"\2212"}
.row span{flex:1}
.row b{color:var(--c)}
.row small{display:block;font-size:13px;color:var(--mut)}
.proof{padding:0 24px 18px 22px}
.proof p{margin:6px 0}
.vids{display:flex;gap:14px;flex-wrap:wrap;margin:10px 0}
.vids a{width:200px;font-size:13px;line-height:1.35;text-decoration:none}
.vids img{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:8px;margin-bottom:6px;background:var(--line)}
blockquote{margin:10px 0;padding-left:12px;border-left:3px solid var(--line);color:var(--mut)}
ol{padding-left:22px}
li{margin:12px 0}
table{border-collapse:collapse;width:100%;margin-top:24px}
td,th{text-align:left;padding:10px 12px 10px 0;border-bottom:1px solid var(--line)}
</style>
</head>
<body>
<main>
{With several channels, one page: first a table of channel, both scores and biggest risk, then one line on what links the channels. Then everything below once per channel, riskiest first.}

<h1>Channel Risk Review: <a href="{url}">{channel}</a></h1>
<p class="mut">{run date} · checked against <a href="{policy page url}">YouTube's channel monetization policies</a></p>

<div class="gauges">
  <div class="gauge {low, med or high}"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="54"/><circle class="arc" cx="60" cy="60" r="54" pathLength="100" stroke-dasharray="{n} 100"/></svg><b>{n}</b>Policy risk</div>
  <div class="gauge {band}"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="54"/><circle class="arc" cx="60" cy="60" r="54" pathLength="100" stroke-dasharray="{n} 100"/></svg><b>{n}</b>Originality risk</div>
</div>
<div class="legend"><span class="low"><i></i> 0–29 low</span><span class="med"><i></i> 30–59 medium</span><span class="high"><i></i> 60–100 high</span></div>
<p class="big center">{biggest risk, one sentence with numbers}</p>
<p class="mut center">Higher is riskier. A low score means no public signal was found, not that the channel is safe. ytlab cannot see AdSense, strikes or termination.</p>

<h2>Guidelines check</h2>
{One block per section checked, failed ones first.}
<details class="row {band}">
  <summary><i></i><span>{section name as the page words it}</span><b>{n}</b></summary>
  <div class="proof">
    <p>{what was found, one or two sentences, then how many of the newest ten videos still do it against the older ones, and whether that lowered the score}</p>
    {The next three only for a failed section.}
    <div class="vids">
      <a href="{video url}"><img src="{320px mqdefault.jpg}" alt="">{title} · {views, ratio, date}</a>
    </div>
    <blockquote>{the policy line it runs into, quoted from the page}</blockquote>
    <p><strong>Fix:</strong> {one sentence per thing to change}</p>
  </div>
</details>

<h2>Originality check</h2>
<p>{the repeated template, the videos that reuse a script, or the evidence that the formats are distinct. Link the two closest examples.}</p>

<h2>Who makes it</h2>
<p>{what the About text and videos show about a real presenter or team, and what is missing. Link the About page or the video where they appear.}</p>

<h2>Actions to reduce risk</h2>
{One action per fix in a failed section first, biggest first. Then one action for what step 4 found missing. Up to four.}
<ol>
  <li><strong>{Action}</strong><br><span class="mut">{why, one sentence}</span></li>
</ol>
</main>
</body>
</html>
```

- File: save it as `channel-risk-{handle}.html` and open it, or make it an artifact.
- Chat: reply with only the two scores, the biggest risk and the file.
- Language: plain words and short sentences.
- Proof: every claim has its videos or channels under it.
- Links: link every video and channel you cite, from IDs in the data.

## Common Pitfalls

- Do not say why a similar channel was terminated. ytlab cannot see termination at all.
- Do not score AdSense status. Off can mean never monetized.
- Do not flag AI use or upload pace alone.
- Do not rate originality by topic alone. Count repeated scripts, templates and reuploads.
- A score is not a probability, and a low one does not mean safe.
- Never suggest hiding from detection. Every action changes the videos or shows who makes them.
