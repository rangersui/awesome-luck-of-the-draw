#!/usr/bin/env python3
"""True-entropy internet blind-box ("Luck of the Draw") sampler & live filter.

Draws serendipitous web content across curated anti-algorithmic pools AND
billion-entry global Certificate Transparency / DNS domain pools using OS
hardware entropy (secrets.SystemRandom) — zero third-party dependencies.
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import datetime as dt
import html
import json
import re
import secrets
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

USER_AGENT = "awesome-luck-of-the-draw/1.1 (+https://github.com/awesome-luck-of-the-draw)"
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
SOURCES_FILE = Path(__file__).resolve().parent.parent / "resources" / "sources.json"
CACHE_DIR = Path(tempfile.gettempdir()) / "luck-of-the-draw-cache"
RNG = secrets.SystemRandom()

# ---------------------------------------------------------------------------
# Stage 1 & Stage 2 Filters: Domain Hygiene + Anti-404 / Anti-Parked / Anti-Spam
# ---------------------------------------------------------------------------

INFRA_SUFFIXES = (
    ".aws.dev",
    ".amazonaws.com",
    ".cloudfront.net",
    ".sfdc.net",
    ".googleusercontent.com",
    ".appspot.com",
    ".azurewebsites.net",
    ".azurefd.net",
    ".trafficmanager.net",
    ".cloudapp.azure.com",
    ".workers.dev",
    ".pages.dev",
    ".vercel.app",
    ".netlify.app",
    ".herokuapp.com",
    ".fly.dev",
    ".render.com",
    ".fastly.net",
    ".akamaiedge.net",
    ".akadns.net",
    ".edgekey.net",
    ".plesk.page",
    ".cprapid.com",
    ".duckdns.org",
    ".ddns.net",
    ".synology.me",
    ".myqnapcloud.com",
    ".ngrok-free.app",
    ".tailscale.net",
    ".fbcdn.net",
    ".cdninstagram.com",
    ".tiktokcdn.com",
    ".doubleclick.net",
    ".googlesyndication.com",
)

BAD_SUBDOMAIN_PREFIXES = (
    "mail.",
    "webmail.",
    "smtp.",
    "imap.",
    "pop.",
    "autodiscover.",
    "autoconfig.",
    "cpanel.",
    "whm.",
    "webdisk.",
    "cpcalendars.",
    "cpcontacts.",
    "ns1.",
    "ns2.",
    "dns.",
    "api.",
    "auth.",
    "sso.",
    "login.",
    "admin.",
    "portal.",
    "vpn.",
    "remote.",
    "dev.",
    "staging.",
    "test.",
    "qa.",
    "uat.",
    "sandbox.",
    "canary.",
    "internal.",
    "metrics.",
    "grafana.",
    "status.",
    "cdn.",
    "static.",
    "assets.",
)

ABUSE_TLDS = {
    "cyou",
    "icu",
    "buzz",
    "loan",
    "click",
    "work",
    "gq",
    "cf",
    "tk",
    "ml",
    "ga",
    "men",
    "date",
    "bid",
    "stream",
    "download",
    "win",
    "vip",
    "xin",
    "top",
    "xyz",
    "sbs",
    "cfd",
    "rest",
    "hair",
    "beauty",
    "quest",
    "cam",
    "adult",
    "xxx",
    "porn",
    "sex",
    "casino",
    "bet",
}

SECOND_LEVEL_CCTLDS = {"co", "com", "org", "net", "edu", "ac", "gov", "ne", "or", "go", "asso", "nom", "gob"}

JUNK_PAGE_PATTERNS = re.compile(
    r"("
    r"domain\s+(is\s+)?for\s+sale|buy\s+this\s+domain|inquire\s+about\s+this\s+domain|"
    r"sedoparking|hugedomains|afternic|dan\.com|parkingcrew|bodis\.com|above\.com|"
    r"parked\s+free|courtesy\s+of\s+godaddy|domain\s+parking|domain\s+reseller|"
    r"register\s+your\s+domain|this\s+domain\s+is\s+registered|"
    r"welcome\s+to\s+nginx|apache2?\s+(ubuntu|debian)\s+default\s+page|"
    r"test\s+page\s+for\s+the\s+(apache|nginx|centos|redhat)\s+http\s+server|"
    r"iis\s+windows\s+server|index\s+of\s+/|default\s+web\s+site\s+page|cgi-sys/defaultwebpage|"
    r"website\s+is\s+coming\s+soon|under\s+construction|future\s+home\s+of\s+something|"
    r"launching\s+soon|site\s+maintenance|maintenance\s+mode|"
    r"just\s+a\s+moment\.\.\.|attention\s+required!\s*\|\s*cloudflare|"
    r"enable\s+javascript\s+and\s+cookies\s+to\s+continue|ddos-guard|"
    r"slot\s+gacor|online\s+casino|togel\s+online|bandar\s+judi|sports\s+betting|"
    r"porn\s+videos|xxx\s+videos|escort\s+service"
    r")",
    re.IGNORECASE,
)

PURE_LOGIN_TITLE_RE = re.compile(
    r"^(sign\s*in|log\s*in|login|authentication\s+required|403\s+forbidden|404\s+not\s+found|"
    r"page\s+not\s+found|error\s+\d{3}|access\s+denied|redirecting\.\.\.|untitled|home)$",
    re.IGNORECASE,
)


def is_clean_human_domain(domain: str) -> bool:
    """Stage-1 filter: reject cloud infra, service subdomains, spam TLDs, and DGA gibberish."""
    d = domain.lower().strip().strip(".")
    if d.startswith("*."):
        d = d[2:]
    if any(d.startswith(p) for p in BAD_SUBDOMAIN_PREFIXES):
        return False
    if d.startswith("www."):
        d = d[4:]
    if any(d.endswith(s) for s in INFRA_SUFFIXES):
        return False

    parts = d.split(".")
    if len(parts) == 2:
        sld, tld = parts[0], parts[1]
    elif len(parts) == 3 and parts[1] in SECOND_LEVEL_CCTLDS and len(parts[2]) == 2:
        sld, tld = parts[0], parts[2]
    else:
        return False

    if tld in ABUSE_TLDS or tld.startswith("xn--"):
        return False
    if len(sld) < 4 or len(sld) > 26:
        return False
    if sum(c.isdigit() for c in sld) > 2:
        return False

    letters = [c for c in sld if c.isalpha()]
    if len(letters) < 4:
        return False
    vowels = sum(c in "aeiouy" for c in letters)
    ratio = vowels / len(letters)
    if ratio < 0.20 or ratio > 0.85:
        return False
    # Reject 5+ consecutive consonants typical of machine/DGA hashes
    if re.search(r"[bcdfghjklmnpqrstvwxz]{5,}", sld):
        return False
    return True


def http_get(url: str, timeout: float = 10.0, accept: str = "*/*", browser_ua: bool = False) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": BROWSER_UA if browser_ua else USER_AGENT,
            "Accept": accept,
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def clean_text(raw: str | None, max_len: int = 240) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(raw)
    stripped = re.sub(r"<[^>]+>", " ", unescaped)
    compact = re.sub(r"\s+", " ", stripped).strip()
    if len(compact) > max_len:
        return compact[: max_len - 1].rstrip() + "…"
    return compact


def probe_and_filter_url(url: str, timeout: float = 5.5, min_text_chars: int = 300) -> dict[str, Any] | None:
    """Stage-2 live HTTP filter: verifies HTTP 200 HTML, extracts real title/summary,
    and rejects 404s, parked domains, default server pages, login shells, and spam.
    """
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": BROWSER_UA,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            ctype = resp.headers.get("Content-Type", "").lower()
            if "html" not in ctype and "xml" not in ctype:
                return None
            final_url = resp.url
            raw_bytes = resp.read(110_000)
    except Exception:
        return None

    # Respect charset hint when present, fallback utf-8
    charset_m = re.search(rb"charset=([a-zA-Z0-9_-]+)", raw_bytes[:2048], re.I)
    encoding = charset_m.group(1).decode("ascii", "ignore") if charset_m else "utf-8"
    try:
        page_html = raw_bytes.decode(encoding, errors="replace")
    except LookupError:
        page_html = raw_bytes.decode("utf-8", errors="replace")

    title_m = re.search(r"<title[^>]*>(.*?)</title>", page_html, re.I | re.S)
    title = clean_text(title_m.group(1), 160) if title_m else ""
    if not title or len(title) < 3 or PURE_LOGIN_TITLE_RE.match(title):
        return None

    if JUNK_PAGE_PATTERNS.search(title) or JUNK_PAGE_PATTERNS.search(page_html[:16_000]):
        return None

    # Strip non-visible tags and measure real prose content
    body_clean = re.sub(r"<(script|style|noscript|svg|template)[^>]*>.*?</\1>", " ", page_html, flags=re.I | re.S)
    visible_text = clean_text(body_clean, 4000)
    if len(visible_text) < min_text_chars:
        return None

    # Extract meta description / og:description if available
    desc = ""
    for pat in (
        r'<meta[^>]+(?:name|property)=["\'](?:og:)?description["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:name|property)=["\'](?:og:)?description["\']',
    ):
        m = re.search(pat, page_html[:24_000], re.I)
        if m:
            desc = clean_text(m.group(1), 220)
            break
    if not desc:
        desc = clean_text(visible_text, 220)

    return {
        "url": final_url,
        "title": title,
        "summary": desc,
        "verified": True,
    }


def first_verified_candidate(urls: list[str], timeout: float = 5.5, min_text_chars: int = 300) -> dict[str, Any] | None:
    """Concurrently probes a batch of candidate URLs and returns a live quality-verified hit."""
    if not urls:
        return None
    batch = urls[:16]
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(batch), 8)) as ex:
        futs = [ex.submit(probe_and_filter_url, u, timeout, min_text_chars) for u in batch]
        hits: list[dict[str, Any]] = []
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            if res:
                hits.append(res)
                if len(hits) >= 2:
                    break
        if hits:
            return RNG.choice(hits)
    return None


# ---------------------------------------------------------------------------
# Pool Source Handlers
# ---------------------------------------------------------------------------


def local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def parse_feed_bytes(data: bytes) -> list[dict[str, str]]:
    root = ET.fromstring(data)
    items: list[dict[str, str]] = []

    for elem in root.iter():
        t = local_tag(elem.tag)
        if t not in ("item", "entry"):
            continue

        title = ""
        link = ""
        summary = ""
        comments = ""

        for child in elem:
            ct = local_tag(child.tag)
            if ct == "title" and child.text:
                title = child.text.strip()
            elif ct == "link":
                href = child.attrib.get("href", "").strip()
                rel = child.attrib.get("rel", "alternate")
                if href:
                    if rel == "alternate" or not link:
                        link = href
                elif child.text and child.text.strip():
                    link = child.text.strip()
            elif ct in ("description", "summary", "content") and not summary:
                summary = "".join(child.itertext()).strip()
            elif ct == "comments" and child.text:
                comments = child.text.strip()

        if link:
            entry = {
                "title": clean_text(title, 180) or link,
                "url": link,
                "summary": clean_text(summary, 240),
            }
            if comments and comments != link:
                entry["discussion_url"] = comments
            items.append(entry)

    return items


def draw_from_feed(source: dict[str, Any], verify: bool = False) -> dict[str, Any]:
    entries = parse_feed_bytes(http_get(source["url"]))
    if not entries:
        raise RuntimeError(f"Empty feed: {source['url']}")
    RNG.shuffle(entries)
    for pick in entries[:6]:
        if verify:
            live = probe_and_filter_url(pick["url"], min_text_chars=180)
            if not live:
                continue
            pick["url"] = live["url"]
            pick["verified"] = True
        return {
            "source_id": source["id"],
            "source_name": source["name"],
            **pick,
        }
    raise RuntimeError(f"No live verified entries in feed: {source['url']}")


def draw_from_hackernews(source: dict[str, Any], verify: bool = False) -> dict[str, Any]:
    bucket = RNG.choice(["topstories", "topstories", "showstories", "newstories"])
    base = source["url"].rstrip("/")
    ids: list[int] = json.loads(http_get(f"{base}/{bucket}.json"))
    ids = ids[:100] if bucket == "newstories" else ids[:80]

    for _ in range(6):
        story_id = RNG.choice(ids)
        item = json.loads(http_get(f"{base}/item/{story_id}.json"))
        if not item or item.get("dead") or item.get("deleted"):
            continue
        hn_url = f"https://news.ycombinator.com/item?id={story_id}"
        target_url = item.get("url") or hn_url
        if verify and target_url != hn_url:
            if not probe_and_filter_url(target_url, min_text_chars=160):
                continue
        score = item.get("score", 0)
        descendants = item.get("descendants", 0)
        return {
            "source_id": source["id"],
            "source_name": f"Hacker News ({bucket.replace('stories', '')})",
            "title": clean_text(item.get("title"), 180),
            "url": target_url,
            "discussion_url": hn_url,
            "summary": clean_text(item.get("text"), 200)
            or f"HN {score} pts · {descendants} comments · by {item.get('by', 'unknown')}",
        }
    raise RuntimeError("Failed to sample active Hacker News item")


def draw_from_github_recent(source: dict[str, Any], verify: bool = False) -> dict[str, Any]:
    since = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    page = RNG.randint(1, 2)
    q = urllib.parse.quote(f"created:>{since} stars:>15")
    url = f"{source['url']}?q={q}&sort=stars&order=desc&per_page=50&page={page}"
    data = json.loads(http_get(url, accept="application/vnd.github+json"))
    repos = data.get("items") or []
    if not repos:
        raise RuntimeError("No recent GitHub repositories returned")
    repo = RNG.choice(repos)
    lang = repo.get("language") or "Unknown"
    stars = repo.get("stargazers_count", 0)
    desc = clean_text(repo.get("description"), 200)
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": f"{repo['full_name']} (★ {stars} · {lang})",
        "url": repo["html_url"],
        "summary": desc or "Newly created breakout open-source repository on GitHub.",
        "verified": True,
    }


def draw_from_stumbleupon_awesome(source: dict[str, Any], verify: bool = True) -> dict[str, Any]:
    listing = json.loads(http_get(source["url"], accept="application/vnd.github+json"))
    txt_files = [
        f for f in listing if isinstance(f, dict) and f.get("name", "").endswith(".txt") and f.get("size", 0) > 64
    ]
    if not txt_files:
        raise RuntimeError("No StumbleUponAwesome topic lists found")

    for _ in range(4):
        chosen_file = RNG.choice(txt_files)
        topic = chosen_file["name"].removesuffix(".txt")
        raw_txt = http_get(chosen_file["download_url"]).decode("utf-8", errors="replace")
        rows = [line.strip() for line in raw_txt.splitlines() if line.strip().startswith("http")]
        if not rows:
            continue
        RNG.shuffle(rows)
        for chosen_row in rows[:8]:
            parts = [p.strip() for p in chosen_row.split(",")]
            chosen_url = parts[0]
            site_name = parts[1] if len(parts) > 1 and parts[1] else chosen_url
            awesome_repo = parts[2] if len(parts) > 2 and parts[2].startswith("http") else ""
            if verify:
                live = probe_and_filter_url(chosen_url, timeout=5.0, min_text_chars=200)
                if not live:
                    continue
                return {
                    "source_id": source["id"],
                    "source_name": f"StumbleUponAwesome · {topic}",
                    "title": f"{live['title']} ({topic})",
                    "url": live["url"],
                    "summary": f"{live['summary']} [Awesome '{topic}']",
                    "verified": True,
                }
            return {
                "source_id": source["id"],
                "source_name": f"StumbleUponAwesome · {topic}",
                "title": f"{site_name} ({topic})",
                "url": chosen_url,
                "summary": (
                    f"Curated gem from Awesome '{topic}' ({awesome_repo})"
                    if awesome_repo
                    else f"Curated site drawn from the Awesome '{topic}' list."
                ),
            }
    raise RuntimeError("Could not draw live URL from StumbleUponAwesome")


def draw_from_marginalia(source: dict[str, Any], verify: bool = True) -> dict[str, Any]:
    page_html = http_get(source["url"]).decode("utf-8", errors="replace")
    candidates = re.findall(r'href="(https?://[^"#\s]+)"', page_html)
    blocked = ("marginalia-search.com", "marginalia.nu", "github.com/MarginaliaSearch", "patreon.com")
    external = list({u for u in candidates if not any(b in u for b in blocked)})
    if not external:
        raise RuntimeError("No external links found on Marginalia random explore")
    RNG.shuffle(external)
    if verify:
        live = first_verified_candidate(external[:8], timeout=5.0, min_text_chars=220)
        if live:
            return {
                "source_id": source["id"],
                "source_name": source["name"],
                "title": live["title"],
                "url": live["url"],
                "summary": live["summary"],
                "verified": True,
            }
    chosen = external[0]
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": f"Marginalia Small-Web Gem: {chosen}",
        "url": chosen,
        "summary": "Text-oriented independent website surfaced by Marginalia Search.",
    }


def draw_from_wiby(source: dict[str, Any], verify: bool = True) -> dict[str, Any]:
    cands: list[str] = []
    for _ in range(5):
        raw = http_get(source["url"], timeout=6.0, browser_ua=True).decode("utf-8", errors="replace")
        m = re.search(r"URL=(https?://[^\"'\s>]+)", raw, re.I)
        if m:
            cands.append(m.group(1).strip())
            if not verify:
                break
    if not cands:
        raise RuntimeError("Wiby /surprise/ returned no target URL")
    if verify:
        live = first_verified_candidate(cands, timeout=5.5, min_text_chars=180)
        if not live:
            raise RuntimeError("Wiby candidates did not pass live quality check")
        return {
            "source_id": source["id"],
            "source_name": source["name"],
            "title": live["title"],
            "url": live["url"],
            "summary": f"[Classic Web 1.0] {live['summary']}",
            "verified": True,
        }
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": f"Wiby Surprise: {cands[0]}",
        "url": cands[0],
        "summary": "Classic lightweight Web 1.0 hobbyist page via Wiby.",
    }


def draw_from_wikipedia(source: dict[str, Any], verify: bool = False) -> dict[str, Any]:
    data = json.loads(http_get(source["url"], accept="application/json"))
    page_url = (
        data.get("content_urls", {}).get("desktop", {}).get("page")
        or f"{source['homepage'].rstrip('/')}/wiki/{urllib.parse.quote(data.get('title', ''))}"
    )
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": clean_text(data.get("title"), 180),
        "url": page_url,
        "summary": clean_text(data.get("extract"), 240),
        "verified": True,
    }


def draw_from_arxiv(source: dict[str, Any], verify: bool = False) -> dict[str, Any]:
    disciplines = list(source.get("disciplines") or ["cs", "math", "physics"])
    RNG.shuffle(disciplines)
    for disc in disciplines[:2]:
        feed_url = f"{source['url'].rstrip('/')}/{disc}"
        entries = parse_feed_bytes(http_get(feed_url))
        if entries:
            pick = RNG.choice(entries)
            return {
                "source_id": source["id"],
                "source_name": f"arXiv Today ({disc})",
                "verified": True,
                **pick,
            }
    disc = disciplines[0]
    start = RNG.randint(0, 60)
    api_url = (
        f"https://export.arxiv.org/api/query?search_query=cat:{disc}.*&sortBy=submittedDate"
        f"&sortOrder=descending&start={start}&max_results=20"
    )
    entries = parse_feed_bytes(http_get(api_url))
    if not entries:
        raise RuntimeError("arXiv returned no entries")
    pick = RNG.choice(entries)
    return {
        "source_id": source["id"],
        "source_name": f"arXiv Recent ({disc})",
        "verified": True,
        **pick,
    }


def draw_from_v2ex(source: dict[str, Any], verify: bool = False) -> dict[str, Any]:
    mode = RNG.choice(["hot", "latest"])
    topics = json.loads(http_get(f"{source['url'].rstrip('/')}/{mode}.json"))
    if not topics:
        raise RuntimeError("V2EX returned empty list")
    t = RNG.choice(topics)
    node = (t.get("node") or {}).get("title") or "V2EX"
    replies = t.get("replies", 0)
    snippet = clean_text(t.get("content"), 200)
    return {
        "source_id": source["id"],
        "source_name": f"V2EX ({mode} · {node})",
        "title": clean_text(t.get("title"), 180),
        "url": t.get("url", "https://www.v2ex.com/"),
        "summary": (f"[{replies} 条回复] {snippet}" if snippet else f"{node} 节点 · {replies} 条回复"),
        "verified": True,
    }


# ---------------------------------------------------------------------------
# Wild-Domains Pool: RFC 6962 Certificate Transparency + Tranco Long-Tail
# ---------------------------------------------------------------------------


def _cached_json_or_fetch(cache_name: str, ttl_sec: int, fetch_fn) -> Any:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / cache_name
    if path.exists() and (time.time() - path.stat().st_mtime) < ttl_sec:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    val = fetch_fn()
    try:
        path.write_text(json.dumps(val), encoding="utf-8")
    except Exception:
        pass
    return val


def _usable_ct_logs(log_list_url: str) -> list[dict[str, str]]:
    def _fetch() -> list[dict[str, str]]:
        data = json.loads(http_get(log_list_url, timeout=8.0))
        logs: list[dict[str, str]] = []
        for op in data.get("operators", []):
            for lg in op.get("logs", []):
                u = lg.get("url", "")
                # Prefer fast, high-diversity RFC 6962 HTTP logs (Google & Cloudflare)
                if "usable" in lg.get("state", {}) and (
                    "ct.googleapis.com/logs/" in u or "ct.cloudflare.com/logs/" in u
                ):
                    logs.append({"description": lg.get("description", u), "url": u.rstrip("/")})
        return logs

    return _cached_json_or_fetch("ct_usable_logs_v3.json", 86_400, _fetch)


def _extract_ct_san_domains(entries: list[dict[str, Any]]) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for e in entries:
        blob = base64.b64decode(e.get("leaf_input", "")) + base64.b64decode(e.get("extra_data", ""))
        # X.509 SubjectAltName dNSName uses ASN.1 context-specific IA5String tag 0x82 + length
        for m in re.finditer(rb"\x82([\x04-\x32])([a-z0-9*.-]{4,50})", blob):
            ln = m.group(1)[0]
            raw_dom = m.group(2)[:ln].decode("ascii", "ignore").lower().lstrip("*.")
            if raw_dom.startswith("www."):
                raw_dom = raw_dom[4:]
            if raw_dom in seen:
                continue
            if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", raw_dom) and is_clean_human_domain(raw_dom):
                seen.add(raw_dom)
                found.append(raw_dom)
    return found


def draw_from_ct_logs(source: dict[str, Any], verify: bool = True) -> dict[str, Any]:
    """Rolls random offsets across billion-entry Certificate Transparency Merkle trees,
    extracts clean human apex domains from X.509 SANs, and live-verifies HTTP 200 content.
    """
    logs = list(_usable_ct_logs(source["url"]))
    RNG.shuffle(logs)

    active_log: dict[str, str] | None = None
    tree_size = 0
    for lg in logs:
        try:
            sth = json.loads(http_get(f"{lg['url']}/ct/v1/get-sth", timeout=5.0))
            ts = int(sth.get("tree_size", 0))
            if ts > 1_000_000:
                active_log = lg
                tree_size = ts
                break
        except Exception:
            continue

    if not active_log:
        raise RuntimeError("No active Certificate Transparency log with >1M certificates reachable")

    candidates: list[str] = []
    # Sample 4 random slices across the recent 200M leaves of the CT Merkle tree
    window_low = max(0, tree_size - 200_000_000)
    slice_offsets = [RNG.randint(window_low, tree_size - 64) for _ in range(4)]

    def _fetch_slice(pos: int) -> list[str]:
        raw = http_get(f"{active_log['url']}/ct/v1/get-entries?start={pos}&end={pos + 31}", timeout=6.0)
        return _extract_ct_san_domains(json.loads(raw).get("entries", []))

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for doms in ex.map(_fetch_slice, slice_offsets):
            for d in doms:
                if d not in candidates:
                    candidates.append(d)

    RNG.shuffle(candidates)
    urls = [f"https://{d}/" for d in candidates[:20]]
    hit = first_verified_candidate(urls, timeout=5.5, min_text_chars=320)
    if not hit:
        raise RuntimeError(f"CT log sampled {len(candidates)} clean domains, none passed strict content check")

    log_short = active_log["description"].replace(" Log", "")
    return {
        "source_id": source["id"],
        "source_name": f"CT Log Roulette · {log_short} ({tree_size:,} certs)",
        "title": hit["title"],
        "url": hit["url"],
        "summary": f"[CA Certificate Log Live Hit] {hit['summary']}",
        "verified": True,
    }


def _tranco_longtail_domains(meta_url: str) -> list[tuple[int, str]]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / "tranco_longtail_5k_200k.txt"
    if cache_file.exists() and (time.time() - cache_file.stat().st_mtime) < 86_400:
        lines = cache_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        if len(lines) > 10_000:
            out: list[tuple[int, str]] = []
            for ln in lines:
                rank_s, _, dom = ln.partition(",")
                if rank_s.isdigit() and dom:
                    out.append((int(rank_s), dom))
            return out

    meta = json.loads(http_get(meta_url, timeout=8.0))
    dl_prefix = meta["download"].rsplit("/", 1)[0]
    raw_csv = http_get(f"{dl_prefix}/200000", timeout=15.0).decode("utf-8", errors="ignore")
    # Keep rank #5,000 .. #200,000 (skip Big Tech/CDNs in top 5k; keep rich global long tail)
    slice_lines = raw_csv.splitlines()[5000:]
    cleaned_lines: list[str] = []
    parsed: list[tuple[int, str]] = []
    for ln in slice_lines:
        ln = ln.strip()
        rank_s, sep, dom = ln.partition(",")
        if sep and rank_s.isdigit() and is_clean_human_domain(dom):
            cleaned_lines.append(f"{rank_s},{dom}")
            parsed.append((int(rank_s), dom))
    try:
        cache_file.write_text("\n".join(cleaned_lines), encoding="utf-8")
    except Exception:
        pass
    return parsed


def draw_from_tranco(source: dict[str, Any], verify: bool = True) -> dict[str, Any]:
    """Samples uniformly from Tranco's global long-tail (#5k–#200k) and live-filters content."""
    pool = _tranco_longtail_domains(source["url"])
    if not pool:
        raise RuntimeError("Tranco long-tail pool is empty")

    sampled = RNG.sample(pool, k=min(16, len(pool)))
    rank_by_domain = {dom: rnk for rnk, dom in sampled}
    urls = [f"https://{dom}/" for _, dom in sampled]

    hit = first_verified_candidate(urls, timeout=5.5, min_text_chars=320)
    if not hit:
        raise RuntimeError("Tranco sampled domains did not pass strict live content filter")

    matched_rank: int | None = None
    host = urllib.parse.urlparse(hit["url"]).hostname or ""
    host_apex = host[4:] if host.startswith("www.") else host
    for dom, rnk in rank_by_domain.items():
        if dom in host_apex or host_apex in dom:
            matched_rank = rnk
            break

    rank_tag = f"Tranco #{matched_rank:,}" if matched_rank else "Tranco Long-Tail"
    return {
        "source_id": source["id"],
        "source_name": f"Tranco Global Domain Roulette ({rank_tag})",
        "title": hit["title"],
        "url": hit["url"],
        "summary": f"[{rank_tag}] {hit['summary']}",
        "verified": True,
    }


HANDLERS = {
    "feed": draw_from_feed,
    "hackernews": draw_from_hackernews,
    "github_recent": draw_from_github_recent,
    "stumbleupon_awesome": draw_from_stumbleupon_awesome,
    "marginalia_random": draw_from_marginalia,
    "wiby_surprise": draw_from_wiby,
    "wikipedia_random": draw_from_wikipedia,
    "arxiv_random": draw_from_arxiv,
    "v2ex": draw_from_v2ex,
    "ct_log_roulette": draw_from_ct_logs,
    "tranco_roulette": draw_from_tranco,
}

# Handlers where dead links / parked domains happen naturally unless verified
AUTO_VERIFY_TYPES = {"stumbleupon_awesome", "marginalia_random", "wiby_surprise", "ct_log_roulette", "tranco_roulette"}


def draw_one_from_pool(pool_key: str, pool_cfg: dict[str, Any], verify_mode: str = "auto") -> dict[str, Any]:
    sources = list(pool_cfg.get("sources") or [])
    RNG.shuffle(sources)
    last_err: Exception | None = None
    for src in sources:
        stype = src["type"]
        handler = HANDLERS.get(stype)
        if not handler:
            continue
        if stype in ("ct_log_roulette", "tranco_roulette"):
            do_verify = True
        elif verify_mode == "always":
            do_verify = True
        elif verify_mode == "never":
            do_verify = False
        else:
            do_verify = stype in AUTO_VERIFY_TYPES

        try:
            result = handler(src, verify=do_verify)
            result["pool"] = pool_key
            result["pool_title"] = pool_cfg["title"]
            return result
        except Exception as exc:
            last_err = exc
            continue
    raise RuntimeError(f"All sources in pool '{pool_key}' failed (last error: {last_err})")


def main() -> int:
    parser = argparse.ArgumentParser(description="True-random internet serendipity blind-box sampler & live filter.")
    parser.add_argument("--count", "-n", type=int, default=3, help="Number of blind-box picks to draw (default: 3)")
    parser.add_argument(
        "--pool",
        "-p",
        type=str,
        default="all",
        help="Comma-separated pool names (e.g. wild-domains,small-web) or 'all'",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Force live HTTP 200 + anti-parked/anti-404 screening on every pool (default: auto on wild/weird pools)",
    )
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip live HTTP verification on curated pools (wild-domains always verifies)",
    )
    parser.add_argument("--list-pools", action="store_true", help="List available pools and sources")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args()

    registry = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))
    pools: dict[str, Any] = registry["pools"]

    if args.list_pools:
        for key, cfg in pools.items():
            print(f"- {key}: {cfg['title']}")
            for s in cfg["sources"]:
                print(f"    • {s['id']} — {s['name']} ({s['homepage']})")
        return 0

    if args.pool.strip().lower() == "all":
        selected_keys = list(pools.keys())
    else:
        selected_keys = [k.strip() for k in args.pool.split(",") if k.strip()]
        unknown = [k for k in selected_keys if k not in pools]
        if unknown:
            print(f"Unknown pool(s): {', '.join(unknown)}. Valid pools: {', '.join(pools.keys())}", file=sys.stderr)
            return 2

    verify_mode = "always" if args.verify else ("never" if args.no_verify else "auto")
    count = max(1, min(args.count, 15))
    draw_plan: list[str] = []
    while len(draw_plan) < count:
        batch = list(selected_keys)
        RNG.shuffle(batch)
        draw_plan.extend(batch)
    draw_plan = draw_plan[:count]

    results: list[dict[str, Any]] = []
    errors: list[str] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(count, 6)) as pool_exec:
        future_map = {
            pool_exec.submit(draw_one_from_pool, pkey, pools[pkey], verify_mode): idx
            for idx, pkey in enumerate(draw_plan)
        }
        ordered: dict[int, dict[str, Any]] = {}
        for fut in concurrent.futures.as_completed(future_map):
            idx = future_map[fut]
            try:
                ordered[idx] = fut.result()
            except Exception as exc:
                errors.append(str(exc))
        for idx in sorted(ordered):
            results.append(ordered[idx])

    if args.json:
        print(
            json.dumps(
                {
                    "entropy": "secrets.SystemRandom (OS CSPRNG)",
                    "verify_mode": verify_mode,
                    "drawn_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                    "count": len(results),
                    "picks": results,
                    "errors": errors,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if results else 1

    print(f"🎲 Luck of the Draw — {len(results)} True-Random Picks (OS CSPRNG · Filter={verify_mode})\n")
    for i, item in enumerate(results, 1):
        badge = " ✅LIVE" if item.get("verified") else ""
        print(f"### Pick #{i} · [{item['pool']}] {item['source_name']}{badge}")
        print(f"- **Title**: {item['title']}")
        print(f"- **URL**: {item['url']}")
        if item.get("discussion_url") and item["discussion_url"] != item["url"]:
            print(f"- **Discussion**: {item['discussion_url']}")
        if item.get("summary"):
            print(f"- **Preview**: {item['summary']}")
        print()

    if errors and not results:
        for e in errors:
            print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
