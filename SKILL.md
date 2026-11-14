---
name: luck-of-the-draw
description: >-
  True-random internet serendipity blind-box & BPE token combinator ("Luck of the Draw") skill. Use this skill
  whenever the user asks to open an internet blind box ("开盲盒", "随机冲浪", "随便看点今天的新东西", "摇几个野生网页",
  "随机域名投骰子", "token合成", "随机抽token碰撞", "词表发散", "时间胶囊", "地球飞镖", "luck of the draw",
  "stumble", "domain roulette", "token collision"), synthesize random concept pairs from LLM token tables, break out
  of algorithmic filter bubbles, or sample mathematically fair random items across 11 orthogonal internet pools.
---

# Luck of the Draw (全维度真·随机盲盒与 20 万词元合成器)

A hardware-random serendipity & divergence engine backed by OS CSPRNG (`secrets.SystemRandom`), spanning **11 orthogonal discovery pools (40 live sources)** plus a standalone **200k BPE Tokenizer Combinator**, so randomness never comes from an LLM's biased priors. This file explains how to run it; what to do with what it draws is up to you.

## Draw Web & Archive Blind Boxes

```bash
python "<SKILL_DIR>/scripts/draw.py" --count 5 --pool all
```

| Option | What it does |
|---|---|
| `--count N` | Number of picks, `1–30` (`1–500` with `--raw`; default `3`). |
| `--pool NAMES` | `all` (default) or comma-separated pool names (stratified round-robin without bias). |
| `--verify` | Fetch every pick to verify HTTP 200 HTML. Auto-enabled on wild/directory/walk pools. |
| `--no-verify` | Skip live HTTP verification where optional (`wild-domains` and `link-walk` still verify unless `--raw`). |
| `--raw` | Pure lottery: draw up to `500` candidates and contact **none** of the picked pages; writes `.jsonl`. |
| `--out FILE` | Write picks (or `--tokens` tuples) to `FILE` as JSON Lines and print a short summary. |
| `--json` | Structured JSON output instead of Markdown. |
| `--list-pools` | Print all 11 pools and 40 sources. |
| `--config FILE` / `--dump-config` | Override settings / print effective merged config. |

## Pure BPE Token-Table Combinator (`--tokens`)

Rolls hardware-random token tuples directly from OpenAI's 200k multilingual BPE vocabulary (`o200k_base`, surface-deduplicated via `NFKC + casefold` across 30+ scripts so English case/space variants don't get 4–6× extra tickets):

```bash
# 8 pure 2-token collisions across all 143k printable deduplicated tokens
python "<SKILL_DIR>/scripts/draw.py" --tokens 8

# 6 standalone 3-word concept syntheses with equal weight per writing script (CJK, Arabic, Latin, Devanagari, ...)
python "<SKILL_DIR>/scripts/draw.py" --tokens 6 --arity 3 --token-scope words --token-balance uniform_script
```

| Option | What it does |
|---|---|
| `--tokens N` | Draw `N` (`1–200`) pure CSPRNG token combinations and exit. |
| `--arity K` | Tokens per combination (`1–8`, default `2`). |
| `--token-scope` | `all` (143k printable deduplicated tokens, default), `words` (88k standalone words & CJK morphemes), or `raw_id` (all 199,998 raw BPE IDs including byte fragments). |
| `--token-balance` | `uniform_token` (`1/\|V\|` per token, default) or `uniform_script` (`1/S` per writing script first). |

## The 11 Orthogonal Pools

- `small-web`: today's human personal blog posts (Kagi Small Web, Bear Blog Discover, IndieBlog.page random jump).
- `geek-opensource`: Hacker News (`top`/`new`/`show`/`ask` full 500 depth), Lobste.rs, and fresh 7-day GitHub repos at uniform search offsets.
- `weird-awesome`: size-weighted StumbleUponAwesome lists, Marginalia random, Wiby Web 1.0, Neocities random shrines, and The Useless Web art toys.
- `knowledge-papers`: article-weighted Global Wikipedia across **~348 languages** (`68M+` articles), paper-uniform arXiv across all 8 archives, `165M+` CrossRef DOIs, `260M+` OpenAlex works, and indie webcomics.
- `cn-community`: V2EX, 博友圈, 少数派, ForeverBlog 十年之约 (`131k+` posts at exact uniform index), and `1,590+` deduplicated Chinese independent blogs.
- `wild-domains`: tree-size weighted RFC 6962 Certificate Transparency shards (`7.8B+` certs, 1 ticket per registrable site) and Tranco's full `#1–#1,000,000` global domain list.
- `token-collision`: collides random `o200k_base` BPE token pairs (and 22-language Wiktionary lemmas) at uniform result offsets across Wikipedia, OpenAlex/CrossRef, Internet Archive, and 19 years of Hacker News.
- `id-roulette`: exact integer-ID rejection sampling (zero `?since=` gap paradox, zero star/upvote bias) across `50M+` all-time HN items, `1.45B+` GitHub repo IDs, `110M+` Wikimedia Commons files, `115M+` Wikidata Q-IDs, and unedited camera filenames (`IMG_XXXX` / `DSC_XXXX`).
- `time-capsule`: year- & window-count stratified `87M+` Internet Archive items, `1997–2015` pre-SEO Wayback Machine snapshots, `80k` Project Gutenberg ebooks, and `34M` Open Library works.
- `earth-dartboard`: Archimedes equal-area spherical Earth coordinates ($\text{lat} = \arcsin(u)$) hitting nearby landmarks/organisms, plus exact-ID wildlife sightings across `415M+` iNaturalist records.
- `link-walk`: 2-hop Markov outbound external-link surfer starting from random IndieWeb / Neocities / Chinese indie blog seeds (1 ticket per linked external site, skipping Top-10k silos).

## Raw Pool & Guarded Page Reader

```bash
python "<SKILL_DIR>/scripts/draw.py" --raw --count 33 --pool all
python "<SKILL_DIR>/scripts/draw.py" --read "<URL>" --max-chars 6000
```

- `--raw` writes compact JSONL (`n`, `pool`, `source`, `url`, plus `title`/`summary`/`discussion_url` when supplied by an index API) without fetching any picked external page.
- `--read` fetches readable text through the SSRF-guarded HTTP layer (no JavaScript; use a browser tool for JS-heavy apps). For V2EX topics behind challenge pages, read `https://www.v2ex.com/api/topics/show.json?id=<ID>` and `https://www.v2ex.com/api/replies/show.json?topic_id=<ID>`.

## Output & Transparency Rules

- **`✅LIVE`** (`verified`): fetched and answered HTTP 200 HTML. **`📇API-listed`** (`listed_by_api`): returned by an index API; target page not fetched.
- **`Screening`** (`screening`): exact rejection counts/reasons, pool sizes, uniform offsets, Markov link trails, and advisory content `hints` (parking/gambling lists, thin text, top-10k domain, login-like title). Hints inform you; they do not gate picks.
- The script enforces only safety (non-public IPs, schemes, TLS, control chars), reachability, and HTTP 200 HTML. If you drop or replace a pick when presenting to the user, disclose why.
