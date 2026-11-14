# Awesome Luck of the Draw 🎲 [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)

> A curated **Awesome list** of anti-algorithmic, serendipitous web discovery & concept-collision engines — **plus a mathematically fair, CSPRNG-powered Blind-Box & 200k BPE Token Combinator Skill** ([`SKILL.md`](./SKILL.md) + [`scripts/draw.py`](./scripts/draw.py)) spanning **11 orthogonal pools and 40 live sources** for **Antigravity** and **Claude Code**.

Modern feeds trap you inside engagement-optimized filter bubbles, and asking an LLM to *"pick something random"* collapses onto high-probability training modes. **Awesome Luck of the Draw** combines **OS hardware entropy (`secrets.SystemRandom`)**, **200,000-entry LLM BPE token tables (`o200k_base`)**, **billion-ID integer archives**, **equal-area spherical Earth coordinates**, **Certificate Transparency Merkle trees**, and **human-curated Small Web directories** — engineered from the ground up for **mathematical sampling fairness**.

---

## Contents

- [Curated Serendipity Directory (The Awesome List)](#curated-serendipity-directory-the-awesome-list)
  - [1. Small Web & Human Blog Feeds](#1-small-web--human-blog-feeds)
  - [2. Weird Web, Neocities & StumbleUpon Successors](#2-weird-web-neocities--stumbleupon-successors)
  - [3. Geek Communities & Open-Source Discovery](#3-geek-communities--open-source-discovery)
  - [4. Global 348-Language Knowledge, 260M Papers & Indie Comics](#4-global-348-language-knowledge-260m-papers--indie-comics)
  - [5. Chinese Indie Webrings & Communities (中文独立博客虫洞与社区)](#5-chinese-indie-webrings--communities-中文独立博客虫洞与社区)
  - [6. Global Domain & Certificate Transparency Roulette (十亿级全网域名与证书轮盘)](#6-global-domain--certificate-transparency-roulette-十亿级全网域名与证书轮盘)
  - [7. LLM Tokenizer Vocabularies & Lexical Concept Collision (词元表合成与概念碰撞)](#7-llm-tokenizer-vocabularies--lexical-concept-collision-词元表合成与概念碰撞)
  - [8. Sequential Integer-ID & Raw Camera Filename Roulette (十亿级自增 ID 与相机原片直抽)](#8-sequential-integer-id--raw-camera-filename-roulette-十亿级自增-id-与相机原片直抽)
  - [9. Time Capsules, Equal-Area Earth Darts & Markov Link Surfers (时间胶囊、球面飞镖与外链漫游)](#9-time-capsules-equal-area-earth-darts--markov-link-surfers-时间胶囊球面飞镖与外链漫游)
  - [10. Domain Hygiene, Blocklists & Extraction Stack (成熟抓取与安全基建)](#10-domain-hygiene-blocklists--extraction-stack-成熟抓取与安全基建)
- [Executable Blind-Box & BPE Combinator Engine](#executable-blind-box--bpe-combinator-engine)
  - [Standalone CLI Usage](#standalone-cli-usage)
  - [Mathematical Fairness Guarantees & Residual Biases](#mathematical-fairness-guarantees--residual-biases)
  - [Install as an Agent Skill (Antigravity & Claude Code)](#install-as-an-agent-skill-antigravity--claude-code)
  - [Adding Your Own Sources](#adding-your-own-sources)

---

## Curated Serendipity Directory (The Awesome List)

### 1. Small Web & Human Blog Feeds
*Strictly human-authored, ad-free, non-SEO personal blogs publishing fresh thoughts.*

- **[Kagi Small Web](https://github.com/kagisearch/smallweb)** (`kagi.com/smallweb`) — Open-source list of 30,000+ hand-vetted personal blogs with zero ads and zero AI slop; exposes a live [RSS/Atom feed](https://kagi.com/api/v1/smallweb/feed).
- **[Bear Blog Discover](https://bearblog.dev/discover/)** — Minimalist, tracker-free blogging platform prioritizing pure writing ([Discover feed](https://bearblog.dev/discover/feed/)).
- **[IndieBlog.page](https://indieblog.page/)** (`indieblog.page/random`) — Instant HTTP redirect roulette across thousands of IndieWeb personal blog posts.
- **[Blogroll.org](https://blogroll.org/)** & **[ooh.directory](https://ooh.directory/)** — Human-curated directories of independent personal blogs across crafts, engineering, history, and niche hobbies.

### 2. Weird Web, Neocities & StumbleUpon Successors
*Tools that revive the golden era of clicking "Stumble!" into handcrafted rabbit holes.*

- **[Marginalia Search](https://github.com/MarginaliaSearch/MarginaliaSearch)** (`marginalia-search.com/explore/random`) — Independent search engine penalizing JS bloat and trackers to surface text-oriented, old, and wonderfully weird websites.
- **[StumbleUponAwesome](https://github.com/basharovV/StumbleUponAwesome)** — Open-source dataset harvesting tens of thousands of niche websites from hundreds of GitHub `Awesome-*` lists.
- **[Wiby](https://wiby.me/)** (`wiby.me/surprise/`) — Search engine for classic Web 1.0 hobbyist pages; `/surprise/` teleports to a random page.
- **[Neocities Random Browse](https://neocities.org/browse?sort_by=random)** — GeoCities' modern spiritual successor hosting hundreds of thousands of handcrafted HTML/CSS personal shrines and zines.
- **[The Useless Web](https://theuselessweb.com/)** ([`tholman/the-useless-web`](https://github.com/tholman/the-useless-web)) — Playful single-serving internet art and interactive toy websites.
- **[Cloudhiker](https://cloudhiker.net/)** & **[Serendip.bot](https://github.com/MountainManTechnology/Serendip.bot)** — Community-moderated and open-source StumbleUpon successors.

### 3. Geek Communities & Open-Source Discovery
*Technical discussions, Show/Ask HN threads, and newly born repositories.*

- **[Hacker News Firebase API](https://github.com/HackerNews/API)** — Official JSON API exposing full 500-item `topstories`, `newstories`, `showstories`, and `askstories` queues plus every item ID since 2007.
- **[Lobste.rs](https://lobste.rs/)** ([RSS](https://lobste.rs/rss)) — Computing-focused link aggregation community with deep technical commentary.
- **[GitHub Search & Repositories REST API](https://docs.github.com/en/rest/search/search)** — Supports both fresh breakout discovery (`created:>7d` at uniform offsets) and all-time exact integer ID lookup (`/repositories/{id}`).
- **[GitHub Serendipity](https://github.com/sivagao/github-serendipity.github.io)** & **[RepoStumble](https://github.com/thedillonb/RepoStumble)** — StumbleUpon-style clients for hidden-gem repositories.

### 4. Global 348-Language Knowledge, 260M Papers & Indie Comics
*Every human Wikipedia edition, global scholarly works across centuries, and indie webcomics.*

- **[Wikimedia Global Statistics (`data.tab`)](https://commons.wikimedia.org/wiki/Data:Wikipedia_statistics/data.tab)** + **Wikipedia Random APIs** — Live article counts across **~348 active Wikipedia language editions** (`68.7M+` articles), enabling true article-uniform global encyclopedia draws beyond English/Chinese.
- **[OpenAlex API](https://docs.openalex.org/how-to-use-the-api/get-lists-of-entities/sample-entities)** (`?sample=1&seed=...`) — Open index of **260M+ global scholarly works** (journal papers, theses, books, monographs across all languages) with server-side seeded uniform sampling.
- **[CrossRef REST API](https://api.crossref.org/swagger-ui/index.html)** (`/works?sample=1`) — Server-side uniform random draw across **165M+ registered DOIs** from humanities book chapters to obscure medical proceedings.
- **[arXiv Daily RSS Feeds](https://info.arxiv.org/help/rss.html)** (`cs`, `math`, `physics`, `q-bio`, `q-fin`, `stat`, `eess`, `econ`) — Daily stream of newly announced preprints across all 8 arXiv archives.
- **[Kagi Small Web Comics](https://kagi.com/smallweb?comic)** ([Feed](https://kagi.com/api/v1/smallweb/feed/?comic)) — Independent, human-drawn webcomics.

### 5. Chinese Indie Webrings & Communities (中文独立博客虫洞与社区)
*Login-free Chinese independent blog directories, 10-year covenants, and developer forums.*

- **[十年之约 ForeverBlog](https://www.foreverblog.cn/)** (`/api/v1/blog/feeds`) — Bloggers committed to keeping their independent blogs alive for at least 10 years, indexing **131,000+ archived posts** addressable by exact uniform offset.
- **[中文独立博客列表 (`timqian/chinese-independent-blogs`)](https://github.com/timqian/chinese-independent-blogs)** — Community-maintained CSV/OPML of **1,590+ Chinese independent personal blogs**.
- **[博友圈 Boyouquan](https://www.boyouquan.com/)** ([RSS](https://www.boyouquan.com/feed.xml)) & **[开往 Travelling](https://github.com/travellings-link/travellings)** — Aggregators and random jump relays across active Chinese personal blogs.
- **[V2EX Open API](https://www.v2ex.com/p/7v9TEc53)** & **[少数派 Sspai RSS](https://sspai.com/feed)** — Login-free developer discussions and digital-life essays.

### 6. Global Domain & Certificate Transparency Roulette (十亿级全网域名与证书轮盘)
*Rolling dice directly across billions of live X.509 certificates and a million active global domains.*

- **[RFC 6962 Certificate Transparency Logs](https://certificate.transparency.dev/)** ([Chrome v3 Log List](https://www.gstatic.com/ct/log_list/v3/log_list.json)) — Append-only cryptographic Merkle trees (`Google Xenon`, `Cloudflare Nimbus`) holding **7.8B+ certificates** queryable at arbitrary tree offsets (`/ct/v1/get-entries`).
- **[Tranco Full 1,000,000 Global Domain List](https://tranco-list.eu/)** — Manipulation-resistant academic aggregation of `#1–#1,000,000` active global domains across CrUX, Cloudflare Radar, Umbrella, and Majestic.
- **[The Internet Portal](https://github.com/Uden-AI/TheInternetPortal)** & **[CertStream](https://github.com/CaliDog/certstream-server)** — ICANN CZDS zone-file portals and real-time TLS issuance streams.

### 7. LLM Tokenizer Vocabularies & Lexical Concept Collision (词元表合成与概念碰撞)
*Treating real LLM BPE token tables and multilingual dictionaries as orthogonal concept dice (`Infinite Craft`-style pairwise synthesis & cross-corpus search collision).*

- **[OpenAI `tiktoken` Public BPE Vocabularies (`o200k_base` / `cl100k_base`)](https://github.com/openai/tiktoken)** — MIT-licensed 199,998-token multilingual byte-pair encoding vocabulary spanning 30+ scripts (Latin, CJK, Cyrillic, Arabic, Devanagari, Bengali, Hebrew, Georgian, Hangul, Kana, symbols, and code).
- **[Multilingual Wiktionary Random Lemma API](https://www.wiktionary.org/)** — Random dictionary headwords and glosses across 22 major Wiktionary language editions (`33M+` lexical entries).
- **[HN Algolia 19-Year Full-Text Search API](https://hn.algolia.com/api)** — Sub-200ms full-text search across 50M+ Hacker News stories and comments for colliding improbable token pairs.

### 8. Sequential Integer-ID & Raw Camera Filename Roulette (十亿级自增 ID 与相机原片直抽)
*Bypassing ranking algorithms completely by rolling uniform integers across dense auto-increment ID spaces and unedited camera filenames.*

- **[Hacker News `maxitem` & `/v0/item/{id}`](https://hacker-news.firebaseio.com/v0/maxitem.json)** — Direct integer roulette across `1 .. 50,500,000+` every story and comment posted since February 2007.
- **[GitHub `/repositories/{id}`](https://api.github.com/repositories/1)** — Exact repository ID roulette across `1 .. 1,460,000,000+` public repos with zero star/trending filter.
- **[Wikimedia Commons Random Media (`ns=6`)](https://commons.wikimedia.org/)** & **Default Camera Filename Roulette (`IMG_XXXX` / `DSC_XXXX` / `MVI_XXXX`)** — `110M+` public photographs, scans, maps, field audio, and unedited raw camera uploads.
- **[Wikidata Entity Roulette (`Q-ID`)](https://www.wikidata.org/)** — `115M+` structured concepts, stars, villages, species, manuscripts, and artworks.

### 9. Time Capsules, Equal-Area Earth Darts & Markov Link Surfers (时间胶囊、球面飞镖与外链漫游)
*Sampling across time (`1997–present`), physical Earth surface area ($S^2$), and human blogroll graphs.*

- **[Internet Archive Universal Vault](https://archive.org/advancedsearch.php)** (`87M+` texts, software, audio, movies, old-school zines) & **[Wayback Machine Availability API](https://archive.org/help/wayback_api.php)** (`1997–2015` pre-SEO web snapshots).
- **[Project Gutenberg](https://www.gutenberg.org/)** (`1 .. 80,000` public-domain ebooks) & **[Open Library Works](https://openlibrary.org/)** (`OL1W .. OL34,000,000W`).
- **[iNaturalist Citizen-Science API](https://api.inaturalist.org/v1/docs/)** (`415M+` geotagged wild organism sightings) + **[Wikipedia GeoSearch](https://www.mediawiki.org/wiki/Extension:GeoData)** — Paired with Archimedes equal-area spherical coordinates ($\varphi = \arcsin(u)$).
- **IndieWeb 2-Hop Outbound Link Surfer** — Random walk following external `<a href>` blogroll/citation links hop-by-hop across independent websites.

### 10. Domain Hygiene, Blocklists & Extraction Stack (成熟抓取与安全基建)
- **[Trafilatura](https://github.com/adbar/trafilatura)** — CommonCrawl/FineWeb-grade HTML boilerplate removal and readable text extraction.
- **[tldextract](https://github.com/john-kurkowski/tldextract)** + **[Mozilla Public Suffix List (PSL)](https://publicsuffix.org/)** — Accurate registrable `site_key` resolution (`include_psl_private_domains=True` keeps `alice.github.io` vs `bob.github.io` distinct while folding `mail.example.com` into `example.com`).
- **[MISP Warninglists](https://github.com/MISP/misp-warninglists)** & **[HaGeZi DNS Blocklists](https://github.com/hagezi/dns-blocklists)** — Advisory hint lists for domain parking, dynamic DNS, sinkholes, gambling, and Top-10k giants.
- **[Encode HTTPX](https://github.com/encode/httpx)** — Streaming HTTP client with per-hop SSRF IP pinning and SNI preservation.

---

## Executable Blind-Box & BPE Combinator Engine

This repository ships with a **zero-gatekeeping, mathematically audited CSPRNG engine**:
- [`scripts/draw.py`](./scripts/draw.py) — Core CLI, SSRF-guarded HTTP fetcher, `FilterEngine`, upgraded samplers, and `--tokens` / `--raw` / `--read` modes.
- [`scripts/tokens.py`](./scripts/tokens.py) — `o200k_base` / `cl100k_base` BPE tokenizer loader, `NFKC + casefold` surface deduplicator, script classifier, pure combinator, and 5 cross-corpus token collision handlers.
- [`scripts/samplers_v2.py`](./scripts/samplers_v2.py) — 16 fair samplers across global 348-language Wikipedia, CrossRef/OpenAlex, exact integer IDs, stratified Internet Archive, Wayback, Gutenberg, Open Library, Archimedes spherical coordinates, and 2-hop link walks.
- [`resources/sources.json`](./resources/sources.json) & [`resources/config.default.json`](./resources/config.default.json) — Declarative 11-pool (40-source) registry and configuration defaults.
- [`tests/test_fairness_and_pools.py`](./tests/test_fairness_and_pools.py) — Automated unit, security-boundary, and $\chi^2$ statistical fairness test suite.

### Standalone CLI Usage

```bash
pip install -r requirements.txt

# 1. Draw 5 blind-box picks stratified across all 11 orthogonal pools
python scripts/draw.py --count 5 --pool all

# 2. Pure BPE Token Combinator: roll 8 random token pairs from GPT-4o's 200k vocabulary
python scripts/draw.py --tokens 8

# 3. Synthesize 6 three-word concepts with equal probability across all 23+ human writing scripts
python scripts/draw.py --tokens 6 --arity 3 --token-scope words --token-balance uniform_script

# 4. Collide random BPE token pairs against live Wikipedia, OpenAlex, Internet Archive & HN
python scripts/draw.py --pool token-collision --count 5

# 5. Roll exact integer IDs (all-time HN, 1.45B GitHub repos, Wikidata, Commons, IMG_XXXX)
python scripts/draw.py --pool id-roulette,time-capsule,earth-dartboard,link-walk --count 6

# 6. Pure raw lottery: draw 33 candidates (exact 3 per pool) without fetching a single external page
python scripts/draw.py --raw --count 33 --pool all

# 7. Read a drawn URL safely through the SSRF-guarded plain-text extractor
python scripts/draw.py --read "https://example.com/" --max-chars 6000

# 8. Run the unit & statistical fairness test suite
python tests/test_fairness_and_pools.py
```

### Mathematical Fairness Guarantees & Residual Biases

1. **Zero LLM Prior Bias**: All randomness comes strictly from OS CSPRNG (`secrets.SystemRandom`).
2. **Stratified Pool Allocation**: Drawing $N$ items across $K$ pools uses shuffled round-robin batches (`count = 33` across `11` pools guarantees **strictly 3 picks per pool** with zero variance).
3. **BPE Token Surface Deduplication & Script Parity**: Raw BPE tables give common English words 4–6 tickets (`"apple"`, `" apple"`, `"Apple"`, `" APPLE"`). `tokens.py` normalizes via `NFKC.strip().casefold()` so every distinct surface token gets **strictly 1 ticket**, includes 1-char CJK morphemes in `words`, and supports both `uniform_token` ($1/|V|$) and `uniform_script` ($1/S$). When colliding pairs in search indexes, `same_script_pair_prob` (`0.75`, configurable to `0.0`) prevents minority scripts ($p_s$) from suffering quadratic $p_s^2$ extinction while preserving 25% wild cross-script collisions.
4. **Rank-Free Search Collisions**: Token collisions never take BM25 rank `#1`; they draw uniform offsets across the result set (`sroffset` on Wikipedia, `sample=1&seed=...` on OpenAlex, `sample=1` on CrossRef, `start` on Internet Archive, `page/slot` on Algolia).
5. **Exact-ID Rejection Sampling (No `?since=` Inspection Paradox)**: Probing `/repositories?since={id}` weights items by the size of preceding deleted/private ID gaps. `id-roulette` and `time-capsule` probe **exact** integer IDs (`GET /repositories/{id}`, `/v0/item/{id}.json`, `/v1/observations/{id}`, `/ebooks/{id}`, `/works/OL{id}W.json`), guaranteeing exact $P(x) = 1/|S|$ uniformity over public items.
6. **Count-Weighted Stratification (Fixing Broken `sort=random`)**: `archive.org` Solr hashes `sort[]=random` to a static constant. `draw_from_internet_archive` caches exact yearly item counts $C_y$, draws a year proportional to $C_y$, probes $m$ random 6-hour windows weighted by their exact `numFound`, and draws a uniform offset inside the winning window.
7. **Equal-Area Spherical Earth Coordinates**: Latitude is sampled via Archimedes' theorem $\varphi = \arcsin(u), u \sim \text{Uniform}(-1, 1)$ rather than naive $\text{Uniform}(-90^\circ, 90^\circ)$, eliminating polar over-sampling.
8. **Tree-Size Weighted CT Logs & 1-Ticket-Per-Site Deduplication**: Usable CT shards are selected proportional to `tree_size` across full Merkle trees (`0 .. tree_size`), ASN.1 `dNSName` extraction supports full 4–127 byte Punycode IDN labels, and both CT slices and `link-walk` collapse hostnames by `site_key` (Mozilla PSL including private multi-tenant suffixes) to **1 ticket per site**.
9. **Zero Latency Bias (`first_verified_batch`)**: Concurrent candidate verification accepts the **first passing URL by pre-shuffled CSPRNG index**, never the fastest responder.
10. **Browser-Style Security Boundary & Transparent Residual Biases**:
    - Only safety (loopback/RFC1918/link-local/NAT64 SSRF blocking with Clash `198.18.0.0/15` Fake-IP compatibility, TLS verification, terminal control/bidi stripping) and reachability (HTTP 200 HTML) gate live picks; blocklists and thin-text observations are surfaced as non-blocking `hints`.
    - *Residual biases disclosed*: Across separate CT certificates, domains that renew/issue certificates across many distinct leaf entries still appear in more Merkle leaves than single-cert domains (though collapsed to 1 ticket within each draw); search engines cap deep pagination (`1,000` on GitHub/Algolia, `10,000` on MediaWiki/Solr); and live HTML checks without JS favor static/SSR HTML over client-only SPAs.

### Install as an Agent Skill (Antigravity & Claude Code)

**macOS / Linux:**
```bash
git clone https://github.com/rangersui/awesome-luck-of-the-draw.git ~/awesome-luck-of-the-draw
ln -s ~/awesome-luck-of-the-draw ~/.gemini/config/skills/luck-of-the-draw
ln -s ~/awesome-luck-of-the-draw ~/.claude/skills/luck-of-the-draw
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/rangersui/awesome-luck-of-the-draw.git "$HOME\awesome-luck-of-the-draw"
New-Item -ItemType Junction -Path "$HOME\.gemini\config\skills\luck-of-the-draw" -Target "$HOME\awesome-luck-of-the-draw"
New-Item -ItemType Junction -Path "$HOME\.claude\skills\luck-of-the-draw" -Target "$HOME\awesome-luck-of-the-draw"
```

### Adding Your Own Sources

Edit [`resources/sources.json`](./resources/sources.json) and append any RSS 2.0 or Atom URL under a pool with `"type": "feed"` — no code changes required.

## License

[MIT](./LICENSE)
