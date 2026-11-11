# Awesome Luck of the Draw 🎲 [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)

> A curated **Awesome list** of anti-algorithmic, serendipitous web discovery engines — **plus an executable AI Agent Skill** (`SKILL.md` + zero-dependency CSPRNG sampler) that turns the entire list into a live internet blind-box machine for **Antigravity** and **Claude Code**.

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
*Rolling dice directly across hundreds of millions of registered DNS domains and global HTTPS certificates — paired with multi-stage junk filtering.*

- **[RFC 6962 Certificate Transparency Logs](https://certificate.transparency.dev/)** ([Chrome v3 Log List](https://www.gstatic.com/ct/log_list/v3/log_list.json)) — Append-only cryptographic Merkle trees operated by Google (`Xenon` / `Argon`) and Cloudflare (`Nimbus`), holding billions of live X.509 certificates queryable at random offsets via `/ct/v1/get-sth` & `/ct/v1/get-entries`.
- **[The Internet Portal](https://github.com/Uden-AI/TheInternetPortal)** — Open-source all-internet random portal built by extracting hundreds of millions of registered domain names directly from **ICANN CZDS (Centralized Zone Data Service)** root DNS zone files.
- **[CertStream](https://github.com/CaliDog/certstream-server)** ([`certstream-python`](https://github.com/CaliDog/certstream-python), [`certstream-server-go`](https://github.com/d-Rickyy-b/certstream-server-go)) & **[CertPatrol](https://github.com/ToritoIO/CertPatrol)** — Real-time firehose servers and CLIs streaming newly issued SSL/TLS certificates across global Certificate Authorities the moment websites come online.
- **[Tranco Research Top-Sites List](https://tranco-list.eu/)** ([GitHub](https://github.com/DistriNet/tranco-python-package)) — Manipulation-resistant academic aggregation of active global domains (combining CrUX, Cloudflare Radar, Umbrella, and Majestic); sampling its long tail (`#5,000–#200,000`) skips Big Tech/CDNs while surfacing active indie institutions, regional culture, and niche shops worldwide.
- **[dcrawl](https://github.com/kgretzky/dcrawl)** — Multi-threaded smart crawler designed specifically to harvest millions of unique live domains across the public web.

---

## Executable Blind-Box Engine & Agent Skill

Unlike static `Awesome` lists, this repository ships with a **zero-dependency Python 3.10+ CSPRNG blind-box engine & multi-stage live filter** ([`scripts/draw.py`](./scripts/draw.py)) backed by [`resources/sources.json`](./resources/sources.json) and an Agent Skill manifest ([`SKILL.md`](./SKILL.md)).

### Multi-Stage Anti-Junk & Anti-404 Filter
Raw domain and old Awesome-list roulette usually suffers from dead links and parked domains. `draw.py` solves this in two stages:
1. **Stage-1 Domain Hygiene (`is_clean_human_domain`)**: Strips cloud/CDN/serverless noise (`*.aws.dev`, `*.cloudfront.net`, `*.sfdc.net`, `*.workers.dev`), service subdomains (`mail.`, `api.`, `cpanel.`, `autodiscover.`, `vpn.`), high-abuse TLDs (`.cyou`, `.icu`, `.top`, `.xyz`), and DGA consonant hashes.
2. **Stage-2 Live Content Verification (`probe_and_filter_url`)**: Concurrently probes candidates for `HTTP 200` HTML, extracts real `<title>` and `<meta description>`, requires `>= 300` characters of visible prose, and blocks domain-parking pages (Sedo, Afternic, HugeDomains, GoDaddy), default Nginx/Apache/IIS placeholders, Cloudflare challenge walls, pure login screens, and gambling/adult spam.

### Standalone CLI Usage

Requires only Python 3.10+ standard library (zero `pip install`):

```bash
# Draw 3 true-random picks across all 6 pools
python scripts/draw.py

# Draw 6 picks (1 from each pool, including wild CA/DNS domains)
python scripts/draw.py --count 6 --pool all

# Roll pure global wild domains (Certificate Transparency + Tranco Long-Tail, live-filtered)
python scripts/draw.py --count 4 --pool wild-domains

# Force live HTTP 200 + anti-parked screening on ALL pools
python scripts/draw.py --count 4 --pool all --verify

# Output machine-readable JSON for pipelines or custom agents
python scripts/draw.py --count 3 --json

# List all configured pools and live sources
python scripts/draw.py --list-pools
```

### Install as an Agent Skill (Antigravity & Claude Code)

Clone or link this repository into your global Skills directory so your AI agent automatically triggers it whenever you say **"开盲盒"**, **"随便看点今天的新东西"**, or **"luck of the draw"**:

**macOS / Linux:**
```bash
git clone https://github.com/<your-username>/awesome-luck-of-the-draw.git ~/awesome-luck-of-the-draw
ln -s ~/awesome-luck-of-the-draw ~/.gemini/config/skills/luck-of-the-draw
ln -s ~/awesome-luck-of-the-draw ~/.claude/skills/luck-of-the-draw
```

**Windows (PowerShell):**
```powershell
New-Item -ItemType Junction -Path "$HOME\.gemini\config\skills\luck-of-the-draw" -Target "$HOME\awesome-luck-of-the-draw"
New-Item -ItemType Junction -Path "$HOME\.claude\skills\luck-of-the-draw" -Target "$HOME\awesome-luck-of-the-draw"
```

When paired with a browser MCP (such as **CloakBrowser MCP** or Playwright MCP), your agent rolls true hardware-random URLs via `draw.py`, navigates into each page in a real browser, reads the article & community comments, and unboxes the highlights for you.

### Adding Your Own Sources

Edit [`resources/sources.json`](./resources/sources.json) and append any RSS 2.0 or Atom URL under a pool with `"type": "feed"` — no code changes required!

## License

[MIT](./LICENSE)
