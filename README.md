# Awesome Luck of the Draw 🎲 [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)

> A curated **Awesome list** of anti-algorithmic, serendipitous web discovery engines — **plus an executable AI Agent Skill** (`SKILL.md` + CSPRNG sampler with optional `httpx`/`tldextract`/`trafilatura` stack and pure-stdlib fallback) that turns the entire list into a live internet blind-box machine for **Antigravity** and **Claude Code**.

Modern feeds trap you inside engagement-optimized filter bubbles, and asking an LLM to *"pick something random"* falls prey to token probability bias. **Awesome Luck of the Draw** combines **human-curated Small Web directories** with **OS hardware entropy (`secrets.SystemRandom`)** and stealth browser reading so you (or your AI agent) can genuinely stumble across weird, insightful, freshly published corners of the internet every day.

---

## Contents

- [Curated Serendipity Directory (The Awesome List)](#curated-serendipity-directory-the-awesome-list)
  - [Small Web & Human Blog Feeds](#1-small-web--human-blog-feeds)
  - [Weird Web & StumbleUpon Successors](#2-weird-web--stumbleupon-successors)
  - [Geek Communities & Open-Source Discovery](#3-geek-communities--open-source-discovery)
  - [Knowledge, Preprints & Indie Comics](#4-knowledge-preprints--indie-comics)
  - [Chinese Indie Web & Communities (中文独立博客与社区)](#5-chinese-indie-web--communities-中文独立博客与社区)
  - [Global Domain & Certificate Transparency Roulette (全网域名与 CA 证书轮盘)](#6-global-domain--certificate-transparency-roulette-全网域名与-ca-证书轮盘)
  - [Domain Hygiene, Blocklists & Content Extraction Stack (成熟抓取与过滤基建)](#7-domain-hygiene-blocklists--content-extraction-stack-成熟抓取与过滤基建)
- [Executable Blind-Box Engine & Agent Skill](#executable-blind-box-engine--agent-skill)
  - [Standalone CLI Usage](#standalone-cli-usage)
  - [Install as an Agent Skill (Antigravity & Claude Code)](#install-as-an-agent-skill-antigravity--claude-code)
  - [Adding Your Own Sources](#adding-your-own-sources)

---

## Curated Serendipity Directory (The Awesome List)

### 1. Small Web & Human Blog Feeds
*Strictly human-authored, ad-free, non-SEO personal blogs publishing fresh thoughts today.*

- **[Kagi Small Web](https://github.com/kagisearch/smallweb)** (`kagi.com/smallweb`) — Open-source list of 30,000+ hand-vetted personal blogs with zero ads, zero popups, and zero AI-generated slop. Exposes a live aggregated [RSS/Atom feed](https://kagi.com/api/v1/smallweb/feed).
- **[Bear Blog Discover](https://bearblog.dev/discover/)** — Minimalist, tracker-free blogging platform prioritizing pure writing; provides a live [Discover feed](https://bearblog.dev/discover/feed/).
- **[IndieBlog.page](https://indieblog.page/)** — One-button random jump to a post from thousands of IndieWeb personal blogs.
- **[Blogroll.org](https://blogroll.org/)** — Human-curated directory of independent personal blogs organized by topic with daily fresh picks.
- **[ooh.directory](https://ooh.directory/)** — Categorized collection of thousands of active RSS blogs across crafts, engineering, history, and niche hobbies.

### 2. Weird Web & StumbleUpon Successors
*Tools that revive the golden era of clicking "Stumble!" into unexpected rabbit holes.*

- **[Marginalia Search](https://github.com/MarginaliaSearch/MarginaliaSearch)** (`marginalia-search.com`) — Independent open-source search engine that penalizes modern JS bloat and trackers to surface text-oriented, old, and wonderfully weird websites. Features a live [Random Explore](https://marginalia-search.com/explore/random) view.
- **[StumbleUponAwesome](https://github.com/basharovV/StumbleUponAwesome)** — Open-source browser extension & dataset harvesting tens of thousands of niche websites from hundreds of GitHub `Awesome-*` lists.
- **[Wiby](https://wiby.me/)** (`wiby.me/surprise/`) — Search engine for classic, lightweight Web 1.0 hobbyist pages; `/surprise/` teleports you to a random page.
- **[Cloudhiker](https://cloudhiker.net/)** — Community-moderated modern StumbleUpon alternative for weird and interactive websites.
- **[The Useless Web](https://theuselessweb.com/)** ([`tholman/useless-web-archive`](https://github.com/tholman/useless-web-archive)) — Pure playful single-serving internet art and toy websites.
- **[ Serendip.bot ](https://github.com/MountainManTechnology/Serendip.bot)** — Open-source mood-driven StumbleUpon prototype.

### 3. Geek Communities & Open-Source Discovery
*High-signal technical discussions, Show HN builds, and newly born repositories.*

- **[Hacker News API](https://github.com/HackerNews/API)** — Official Firebase JSON API exposing `topstories`, `newstories`, `showstories`, and `askstories` so you can sample far beyond the top 5 slots.
- **[Lobste.rs](https://lobste.rs/)** ([RSS](https://lobste.rs/rss)) — Invite-only computing-focused link aggregation community with thoughtful technical commentary.
- **[GitHub Serendipity](https://github.com/sivagao/github-serendipity.github.io)** — Serendipitous discovery interface for hidden-gem open-source repositories and topics.
- **[RepoStumble](https://github.com/thedillonb/RepoStumble)** — StumbleUpon-style discovery client specifically for GitHub repositories.
- **[r/Serendipity Bot](https://github.com/umbrae/Serendipity)** — Open-source bot powering Reddit's `/r/serendipity`, pulling posts at random from thousands of obscure subreddits.

### 4. Knowledge, Preprints & Indie Comics
*Deep encyclopedic rabbit holes, today's scientific preprints, and independent comics.*

- **[Wikipedia Random Summary API](https://en.wikipedia.org/api/rest_v1/page/random/summary)** — Official Wikimedia REST endpoint returning a random encyclopedia article (works across `en`, `zh`, `ja`, `fr`, `de`, etc.).
- **[arXiv Daily RSS Feeds](https://info.arxiv.org/help/rss.html)** (`rss.arxiv.org/rss/<archive>`) — Daily stream of newly announced preprints across Computer Science (`cs`), Mathematics (`math`), Physics (`physics`), Quantitative Biology (`q-bio`), Statistics (`stat`), and Economics (`econ`).
- **[Kagi Small Web Comics](https://kagi.com/smallweb?comic)** ([Feed](https://kagi.com/api/v1/smallweb/feed/?comic)) — Curated feed of independent, non-syndicated, human-drawn webcomics.

### 5. Chinese Indie Web & Communities (中文独立博客与社区)
*Login-free Chinese independent blog rings and tech communities.*

- **[博友圈 Boyouquan](https://www.boyouquan.com/)** ([RSS](https://www.boyouquan.com/feed.xml)) — Aggregator and random planet ("穿梭星球") for thousands of active Chinese independent personal blogs.
- **[十年之约 ForeverBlog](https://www.foreverblog.cn/)** (`foreverblog.cn/go.html` "虫洞") — Community of Chinese bloggers committed to keeping their independent blogs alive for at least 10 years, featuring a random "Wormhole" jump.
- **[开往 Travelling](https://github.com/travellings-link/travellings)** — Open-source webring relay connecting hundreds of Chinese indie sites via a single random jump link.
- **[中文独立博客列表](https://github.com/timqian/chinese-independent-blogs)** — Community-maintained GitHub Awesome list & OPML of Chinese independent blogs.
- **[V2EX Open API](https://www.v2ex.com/p/7v9TEc53)** (`hot.json` / `latest.json`) & **[少数派 Sspai RSS](https://sspai.com/feed)** — Direct, login-free feeds for Chinese developer discussions and digital-life essays.

### 6. Global Domain & Certificate Transparency Roulette (全网域名与 CA 证书轮盘)
*Rolling dice directly across hundreds of millions of registered DNS domains and global HTTPS certificates — checked only for being live, and handed to the reader with hints.*

- **[RFC 6962 Certificate Transparency Logs](https://certificate.transparency.dev/)** ([Chrome v3 Log List](https://www.gstatic.com/ct/log_list/v3/log_list.json)) — Append-only cryptographic Merkle trees operated by Google (`Xenon` / `Argon`) and Cloudflare (`Nimbus`), holding billions of live X.509 certificates queryable at random offsets via `/ct/v1/get-sth` & `/ct/v1/get-entries`.
- **[The Internet Portal](https://github.com/Uden-AI/TheInternetPortal)** — Open-source all-internet random portal built by extracting hundreds of millions of registered domain names directly from **ICANN CZDS (Centralized Zone Data Service)** root DNS zone files.
- **[CertStream](https://github.com/CaliDog/certstream-server)** ([`certstream-python`](https://github.com/CaliDog/certstream-python), [`certstream-server-go`](https://github.com/d-Rickyy-b/certstream-server-go)) & **[CertPatrol](https://github.com/ToritoIO/CertPatrol)** — Real-time firehose servers and CLIs streaming newly issued SSL/TLS certificates across global Certificate Authorities the moment websites come online.
- **[Tranco Research Top-Sites List](https://tranco-list.eu/)** ([GitHub](https://github.com/DistriNet/tranco-python-package)) — Manipulation-resistant academic aggregation of active global domains (combining CrUX, Cloudflare Radar, Umbrella, and Majestic); sampling its long tail (`#5,000–#200,000`) skips Big Tech/CDNs while surfacing active indie institutions, regional culture, and niche shops worldwide.
- **[dcrawl](https://github.com/kgretzky/dcrawl)** — Multi-threaded smart crawler designed specifically to harvest millions of unique live domains across the public web.

### 7. Domain Hygiene, Blocklists & Content Extraction Stack (成熟抓取与过滤基建)
*Battle-tested open-source libraries and threat-intel feeds so we never have to hand-roll domain parsers, parking regexes, or HTML boilerplate strippers.*

- **[Trafilatura](https://github.com/adbar/trafilatura)** — Industry-standard Python web content extractor & boilerplate remover (used across CommonCrawl / RefinedWeb / FineWeb pipelines) that strips navbars, cookie banners, login shells, and empty templates while extracting clean prose, metadata, and language tags.
- **[tldextract](https://github.com/john-kurkowski/tldextract)** + **[Mozilla Public Suffix List (PSL)](https://publicsuffix.org/)** — Accurately resolves registrable apex domains across 9,000+ global ccTLDs and flags shared multi-tenant cloud/CDN/serverless suffixes (`*.amazonaws.com`, `*.workers.dev`, `*.vercel.app`, `*.pages.dev`, `*.github.io`) via the official `PRIVATE DOMAINS` registry (`include_psl_private_domains=True`).
- **[MISP Warninglists](https://github.com/MISP/misp-warninglists)** — Community-maintained JSON threat-intel lists covering **domain-parking nameservers & vendors** (`parking-domain-ns`), **45,000+ dynamic DNS suffixes** (`dynamic-dns`), **sinkholes**, and **Top-10k mainstream domains** (`tranco10k`).
- **[HaGeZi's DNS Blocklists](https://github.com/hagezi/dns-blocklists)** & **[StevenBlack/hosts](https://github.com/StevenBlack/hosts)** — Continuously updated domain blocklists for parked domains, badware hosters, scams, gambling, and adult spam (plug-and-play via `upstream_lists` in config).
- **[ProjectDiscovery httpx](https://github.com/projectdiscovery/httpx)** & **[Encode HTTPX](https://github.com/encode/httpx)** — Fast HTTP probing, redirect resolution, and streaming response inspection.

---

## Executable Blind-Box Engine & Agent Skill

Unlike static `Awesome` lists, this repository ships with a **100% configuration-driven CSPRNG blind-box engine** ([`scripts/draw.py`](./scripts/draw.py)) backed by:
- [`resources/config.default.json`](./resources/config.default.json) — Default HTTP, Mozilla PSL, upstream lists, Trafilatura extraction, and sampler settings. Every taste rule (lists, TLDs, text length, phrases, spelling) is configured here and off or advisory by default.
- [`config.example.json`](./config.example.json) — Template for user overrides (`./config.json`, `~/.config/luck-of-the-draw/config.json`, or `--config <file>`).
- [`resources/sources.json`](./resources/sources.json) — Declarative pool & feed registry.
- [`SKILL.md`](./SKILL.md) — Agent Skill manifest for Antigravity and Claude Code.

### Standalone CLI Usage

Install the mature filtering stack (`pip install -r requirements.txt` — `draw.py` also degrades gracefully to Python stdlib if run bare):

```bash
pip install -r requirements.txt

# Draw 3 true-random picks across all 6 pools
python scripts/draw.py

# Roll pure global wild domains (CT Logs + Tranco Long-Tail; live-checked, with list / content hints)
python scripts/draw.py --count 4 --pool wild-domains

# Pass a custom override config (e.g. target_language, or opting back in to stricter filtering)
python scripts/draw.py --config my-config.json --count 4 --verify

# Inspect the effective merged configuration
python scripts/draw.py --dump-config

# List all configured pools and live sources
python scripts/draw.py --list-pools

# Raw pool: draw only, fetch none of the picked pages; the list goes to a .jsonl file
python scripts/draw.py --raw --count 30 --pool wild-domains

# Read one page as plain text through the same guarded fetcher (handy for agents)
python scripts/draw.py --read https://example.com/ --max-chars 6000
```

**Design principle: the script enforces safety, the agent judges content.** Like a browser, which is rich in features but only *enforces* security boundaries (CSP, cookies, same-origin), `draw.py` hard-enforces only the basics: the safety boundary (non-public IPs, URL schemes, TLS errors, control characters), reachability (DNS, connect, timeout), HTTP status and content type. Whether a page is interesting, parked, spammy or a lure is left to whoever reads it. Blocklists, top-10k skipping, TLD bans, text-length thresholds, phrase blacklists and spelling heuristics all still exist in the config, but by default they are off or only produce *hints*: hand-coded taste rules shrink the pool and misfire (text length, for one, rejects real institutions' navigation homepages while passing SEO landing pages). Expect some junk in the raw draw; that is the price of a pool that isn't pre-chewed.

- **Raw mode (`--raw`)**: the purest form of the tool. The script only draws from the pools and never contacts a drawn site, so nothing (not even "is it up?") shapes the result. Up to 200 candidates are written as JSON Lines to a file; the terminal shows just a summary and the file path. Whoever reads the file decides what to open, with `--read`, a browser, or anything else. Note that the non-public-IP guard lives in this script's fetcher: it protects `--read`, not other tools.
- **Transparency**: each pick carries a `screening` record (how many candidates were filtered out and why, source fallbacks, pool sizes, and *hints* such as "final domain is on the domain-parking list", "little extractable article text" or "page mentions 'under construction'"). Failed picks, capped counts and unavailable lists are printed, not swallowed. `✅LIVE` means the page was fetched and answered HTTP 200 with HTML (nothing more); `📇API-listed` means a source API returned it and nothing was fetched.
- **Known sampling biases**: CT roulette is uniform over *certificates*, not sites, so sites with many or frequently renewed certificates are likelier, and only the most recent 200M log entries are sampled. SAN names are pulled from the raw certificate bytes with a pattern match, not a full X.509 parse. The live check reads the first 160 KB without running JavaScript, so text-first static sites pass more easily than JS-rendered apps.

- **GitHub rate limits**: the GitHub search API allows only ~10 anonymous requests/min. Export `GITHUB_TOKEN` (or `GH_TOKEN`) to raise it. The token is sent only to `api.github.com`.
- **Fairness**: every verified candidate in a batch gets the same time budget, and the pick is uniform among all that pass (response speed has no effect). StumbleUponAwesome topic files are weighted by size, so each curated site has roughly equal odds.
- **Network safety**: random domains (and every redirect hop) that resolve to loopback, private, link-local or other non-public IPs are skipped before any request is made. Direct connections are pinned to the checked IP; behind an HTTP proxy (env vars or the OS system proxy) requests go by hostname so the proxy's DNS and routing rules still apply. The cache lives in the per-user cache directory, not a shared temp folder.

### Install as an Agent Skill (Antigravity & Claude Code)

Clone or link this repository into your global Skills directory so your AI agent automatically triggers it whenever you say **"开盲盒"**, **"随便看点今天的新东西"**, or **"luck of the draw"**:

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

When paired with a browser MCP (such as **CloakBrowser MCP** or Playwright MCP), your agent rolls true hardware-random URLs via `draw.py`, navigates into each page in a real browser, reads the article & community comments, and unboxes the highlights for you.

### Adding Your Own Sources

Edit [`resources/sources.json`](./resources/sources.json) and append any RSS 2.0 or Atom URL under a pool with `"type": "feed"` — no code changes required!

## License

[MIT](./LICENSE)
