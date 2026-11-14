---
name: luck-of-the-draw
description: >-
  True-random internet serendipity blind-box ("Luck of the Draw") skill. Use this skill whenever the user asks to
  open an internet blind box ("开盲盒", "随机冲浪", "随便看点今天的新东西", "摇几个野生网页", "随机域名投骰子",
  "luck of the draw", "stumble", "domain roulette"), break out of algorithmic filter bubbles, or sample random
  articles and websites across the Small Web, geek communities, weird indie sites, papers, Chinese blogs, or
  billion-entry global Certificate Transparency (CA) & DNS domain pools.
---

# Luck of the Draw (互联网真·随机盲盒与全网域名轮盘)

A tool that draws random web pages using OS entropy (`secrets.SystemRandom`), so the randomness doesn't come from a model's "pick something random". This file only explains how to use it. What to do with what it draws is up to you.

## Draw

```bash
python "<SKILL_DIR>/scripts/draw.py" --count 3 --pool all
```

| Option | What it does |
|---|---|
| `--count N` | Number of picks, 1–15 (default 3). |
| `--pool NAMES` | `all` (default) or a comma-separated list of pool names. |
| `--verify` | Fetch every pick to check it is live (reachable, HTTP 200, HTML). `wild-domains` and `weird-awesome` always do this. |
| `--no-verify` | Skip that check on the curated pools. |
| `--raw` | Pure draw: pick from the pools and fetch none of the picked pages. Up to 200 picks, written to a file (see below). |
| `--out FILE` | Write the picks to `FILE` as JSON Lines and print only a summary. |
| `--json` | Structured output instead of Markdown. |
| `--list-pools` | Print pools and their sources. |
| `--config FILE` / `--dump-config` | Override settings / print the effective config. |

## Pools

- `small-web`: today's posts from personal blogs (Kagi Small Web, Bear Blog Discover).
- `geek-opensource`: Hacker News, Lobste.rs, GitHub repos created in the last 7 days.
- `weird-awesome`: sites from GitHub `Awesome-*` lists (StumbleUponAwesome), Marginalia random, Wiby Web 1.0.
- `knowledge-papers`: random Wikipedia (EN/ZH), today's arXiv, indie webcomics.
- `cn-community`: V2EX, 博友圈, 少数派.
- `wild-domains`: random domains from Certificate Transparency logs and the Tranco list (ranks 5k–200k). This is the raw web: the script only checks that a page is live, so anything can come up.

## Raw pool

```bash
python "<SKILL_DIR>/scripts/draw.py" --raw --count 30 --pool wild-domains
```

Just the lottery: the script draws and touches none of the drawn sites. Nothing is checked, so many `wild-domains` entries won't resolve or load. It prints a short summary with the path of a `.jsonl` file; each line of that file is one candidate:

```json
{"n": 4, "pool": "wild-domains", "source": "Tranco Global Domain Roulette (Tranco #85,713)", "url": "https://presslabs.net/"}
```

`title`, `summary` and `discussion_url` appear when the source itself supplies them (feeds, Hacker News, Wikipedia). The disclosure is in three steps: the summary on screen, the list in the file, and a page's content only when you open it.

## Read a page

```bash
python "<SKILL_DIR>/scripts/draw.py" --read "<URL>" --max-chars 6000
```

Prints the page's readable text (add `--json` for structured output). It doesn't run JavaScript; for pages that need it, use a browser tool. V2EX topic pages sit behind a challenge, but its public API works with `--read`: `https://www.v2ex.com/api/topics/show.json?id=<ID>` and `https://www.v2ex.com/api/replies/show.json?topic_id=<ID>`.

## What the output tells you

- **Pool / source**: where the pick came from, including the CT log size or Tranco rank for `wild-domains`.
- **`Discussion`**: the comment thread, when the source has one (Hacker News, Lobste.rs).
- **`✅LIVE`** (`verified` in JSON): the script fetched the page and got HTTP 200 with HTML. Nothing more.
- **`📇API-listed`** (`listed_by_api`): a source API returned it (GitHub, Wikipedia, arXiv, V2EX); the page itself was not fetched.
- **`Screening`** (`screening`): what happened on the way to this pick: how many candidates were dropped and why (unreachable, HTTP 403, …), source fallbacks, pool sizes, and hints the script noticed about the page (on a parking or gambling list, very little text, login-like title, top-10k site, …). Hints are observations, not decisions.
- **`⚠️` lines** (`errors`, `warnings`): picks that could not be drawn, a capped `--count`, a list that failed to load.

The script refuses only non-public IP addresses, non-http(s) URLs, TLS certificate errors, unreachable hosts, and responses that aren't HTTP 200 HTML. It does not judge content.

The user wants to see what happened to their draw: if you drop or replace a pick, say so.
