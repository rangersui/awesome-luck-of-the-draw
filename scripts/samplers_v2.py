#!/usr/bin/env python3
"""Expanded true-entropy, mathematically fair samplers for Awesome Luck of the Draw v2.

Covers:
- `wikipedia_global`: All ~348 active Wikipedia language editions weighted strictly by article count
- `crossref_random` & `openalex_random`: 165M–260M global scholarly works uniform sampling
- `indieblog_random`, `neocities_random`, `useless_web`: Small-web & handcrafted indie shrines
- `foreverblog_random` & `cn_indie_blogs`: Uniform index over 131k+ ForeverBlog posts & 1,590+ CN blogs
- `id-roulette`: Exact integer ID rejection sampling (`P(x) = 1/|S|`, zero gap/inspection paradox)
  for all-time Hacker News (`1..50M+`), GitHub (`1..1.45B+`), Wikimedia Commons (`110M+`),
  Wikidata (`115M+`), and raw camera default filenames (`IMG_XXXX` / `DSC_XXXX`)
- `time-capsule`: Year-count + window-count stratified Internet Archive (`82M+`), 1997–2015 Wayback
  snapshots, Project Gutenberg (`1..80k`), and Open Library (`OL1W..OL34M`)
- `earth-dartboard`: Archimedes equal-area spherical coordinates (`lat = arcsin(u)`) & iNaturalist (`415M+`)
- `indieweb_random_walk`: Multi-hop outbound external-link Markov surfer (1 ticket per linked site)
"""

from __future__ import annotations

import concurrent.futures
import csv
import datetime as dt
import io
import json
import math
import os
import re
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

_WIKI_STATS_LOCK = threading.Lock()
_IA_YEAR_LOCK = threading.Lock()
_META_ID_LOCK = threading.Lock()

# Fallback article counts (thousands) if Wikimedia Commons data.tab is unreachable
_FALLBACK_WIKI_WEIGHTS: list[tuple[str, int]] = [
    ("en", 7264000), ("ceb", 6120000), ("de", 3020000), ("fr", 2690000), ("sv", 2610000),
    ("nl", 2190000), ("ru", 2050000), ("es", 2040000), ("it", 1920000), ("pl", 1660000),
    ("arz", 1620000), ("zh", 1566000), ("ja", 1528000), ("uk", 1380000), ("vi", 1295000),
    ("ar", 1270000), ("pt", 1150000), ("fa", 1040000), ("ca", 770000), ("id", 730000),
    ("ko", 710000), ("sr", 710000), ("no", 650000), ("tr", 640000), ("fi", 595000),
    ("cs", 570000), ("hu", 560000), ("ro", 510000), ("eu", 460000), ("he", 380000),
]

_UTM_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content"}


def strip_utm(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    if not parts.query:
        return url
    kept = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if k.lower() not in _UTM_PARAMS]
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(kept), parts.fragment))


def _cached_max_int(cache_path: Path, ttl: int, fetch_fn, fallback: int, write_atomic_fn) -> int:
    with _META_ID_LOCK:
        if cache_path.exists() and (time.time() - cache_path.stat().st_mtime) < ttl:
            try:
                val = int(cache_path.read_text(encoding="utf-8").strip())
                if val > 0:
                    return val
            except Exception:
                pass
        try:
            val = int(fetch_fn())
            if val > 0:
                try:
                    write_atomic_fn(cache_path, str(val))
                except OSError:
                    pass
                return val
        except Exception:
            pass
    return fallback


# ---------------------------------------------------------------------------
# 1. Global 348-Language Article-Weighted Wikipedia & 260M Scholarly Works
# ---------------------------------------------------------------------------


_WIKI_NON_LANGUAGE_CODES = {"total", "totalactive", "totalclosed", "nostalgia", "sep11", "ten", "test", "test2", " outreach", "incubator"}


def _load_wikipedia_editions(engine: Any, stats_url: str, min_articles: int) -> list[tuple[str, int]]:
    cfile = engine._cdir / "wikipedia_editions_v2.json"
    ttl = int(engine.cfg["cache"]["ttl_sec"])
    with _WIKI_STATS_LOCK:
        if cfile.exists() and (time.time() - cfile.stat().st_mtime) < ttl:
            try:
                rows = json.loads(cfile.read_text(encoding="utf-8"))
                filtered = [
                    (str(c), int(n))
                    for c, n in rows
                    if int(n) >= min_articles and str(c) not in _WIKI_NON_LANGUAGE_CODES and not str(c).startswith("total")
                ]
                if filtered:
                    return filtered
            except Exception:
                pass
        try:
            raw = json.loads(engine.http_get(stats_url, engine.cfg, timeout=8.0, accept="application/json"))
            data_rows = raw["jsondata"]["data"]
            fields = [f["name"] for f in raw["jsondata"]["schema"]["fields"]]
            site_idx = fields.index("site")
            art_idx = fields.index("articles")
            parsed: list[tuple[str, int]] = []
            for r in data_rows:
                site = str(r[site_idx] or "")
                arts = int(r[art_idx] or 0)
                if site.endswith(".wikipedia") and arts > 0:
                    code = site.removesuffix(".wikipedia")
                    if (
                        re.fullmatch(r"[a-z0-9-]+", code)
                        and code not in _WIKI_NON_LANGUAGE_CODES
                        and not code.startswith(("total", "test"))
                    ):
                        parsed.append((code, arts))
            if parsed:
                try:
                    engine.write_atomic(cfile, json.dumps(parsed))
                except OSError:
                    pass
                return [(c, n) for c, n in parsed if n >= min_articles]
        except Exception as exc:
            engine.warnings.append(
                f"Wikipedia global stats table unavailable ({engine.clean_text(str(exc), 80)}); using 30-edition fallback"
            )
    return [(c, n) for c, n in _FALLBACK_WIKI_WEIGHTS if n >= min_articles]


def draw_from_wikipedia_global(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    wcfg = engine.cfg["samplers"]["wikipedia_global"]
    min_arts = int(wcfg.get("min_articles", 100))
    weighting = str(wcfg.get("weighting", "articles"))
    editions = _load_wikipedia_editions(engine, source["url"], min_arts)
    total_articles = sum(n for _, n in editions)

    codes = [c for c, _ in editions]
    weights = [n for _, n in editions] if weighting == "articles" else [1] * len(editions)
    counts_by_code = dict(editions)

    for _ in range(4):
        lang = engine.rng.choices(codes, weights=weights, k=1)[0]
        ed_arts = counts_by_code[lang]
        share_pct = (ed_arts / total_articles * 100.0) if total_articles else 0.0
        try:
            rest_url = f"https://{lang}.wikipedia.org/api/rest_v1/page/random/summary"
            data = json.loads(engine.http_get(rest_url, engine.cfg, accept="application/json"))
            page_url = (
                data.get("content_urls", {}).get("desktop", {}).get("page")
                or f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(data.get('title', ''))}"
            )
            title = engine.clean_text(data.get("title"), 180)
            extract = engine.clean_text(data.get("extract"), 240)
        except Exception:
            # Fallback to MediaWiki Action API for smaller editions without REST summary
            act_url = (
                f"https://{lang}.wikipedia.org/w/api.php?action=query&generator=random&grnnamespace=0"
                f"&grnlimit=1&prop=extracts&exintro=1&explaintext=1&exchars=240&format=json"
            )
            adata = json.loads(engine.http_get(act_url, engine.cfg, accept="application/json"))
            pages = (adata.get("query") or {}).get("pages") or {}
            if not pages:
                continue
            p = next(iter(pages.values()))
            title = engine.clean_text(p.get("title"), 180)
            extract = engine.clean_text(p.get("extract"), 240)
            page_url = f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"

        if verify:
            live = engine.verify_and_extract(page_url)
            if not live:
                continue
        engine.trace_note(
            f"Wikipedia global ({weighting}-weighted across {len(editions)} editions, {total_articles:,} articles): "
            f"drew '{lang}.wikipedia' ({ed_arts:,} articles, {share_pct:.2f}% share)"
        )
        return {
            "source_id": source["id"],
            "source_name": f"Wikipedia Global · {lang}.wikipedia ({ed_arts:,} articles)",
            "title": title,
            "url": page_url,
            "summary": extract,
            **({"verified": True} if verify else {"listed_by_api": True}),
        }
    raise RuntimeError("Could not sample article from global Wikipedia")


def draw_from_crossref(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    data = json.loads(engine.http_get(source["url"], engine.cfg, accept="application/json"))
    items = (data.get("message") or {}).get("items") or []
    if not items:
        raise RuntimeError("CrossRef sample=1 returned empty items")
    it = items[0]
    titles = it.get("title") or []
    title = engine.clean_text(titles[0] if titles else it.get("DOI"), 180) or "Untitled DOI Record"
    doi = it.get("DOI", "")
    url = it.get("URL") or f"https://doi.org/{doi}"
    wtype = it.get("type", "work")
    container = ((it.get("container-title") or [""])[0])
    issued = (((it.get("issued") or {}).get("date-parts") or [[None]])[0] or [None])[0]
    yr = str(issued) if issued else "n.d."
    authors = [
        f"{a.get('given', '')} {a.get('family', '')}".strip()
        for a in (it.get("author") or [])[:3]
        if a.get("family") or a.get("name")
    ]
    byline = ", ".join(authors)
    meta_bits = " · ".join(x for x in [yr, wtype, container, byline] if x)
    engine.trace_note("CrossRef server-side uniform random sample across 165M+ registered DOIs")
    return {
        "source_id": source["id"],
        "source_name": f"CrossRef Global DOI ({yr} · {wtype})",
        "title": title,
        "url": url,
        "summary": engine.clean_text(meta_bits, 240),
        "listed_by_api": True,
    }


def draw_from_openalex(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    seed = engine.rng.randint(1, 2_000_000_000)
    oa_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    key_q = f"&api_key={urllib.parse.quote(oa_key)}" if oa_key else ""
    url = f"{source['url'].rstrip('/')}?sample=1&seed={seed}{key_q}"
    try:
        data = json.loads(engine.http_get(url, engine.cfg, accept="application/json"))
        results = data.get("results") or []
    except Exception as exc:
        # Anonymous $0.10/day OpenAlex IP budget fallback -> CrossRef 165M uniform sample
        engine.trace_note(f"OpenAlex sample unavailable ({engine.clean_text(str(exc), 70)}); fell back to CrossRef")
        return draw_from_crossref({"id": source["id"], "url": "https://api.crossref.org/works?sample=1"}, engine, verify)
    if not results:
        raise RuntimeError("OpenAlex returned empty sample")
    w = results[0]
    title = engine.clean_text(w.get("display_name") or w.get("title"), 180) or w.get("id", "OpenAlex Work")
    yr = w.get("publication_year") or "n.d."
    wtype = w.get("type") or "work"
    loc = w.get("primary_location") or {}
    venue = ((loc.get("source") or {}).get("display_name")) or ""
    target_url = w.get("doi") or loc.get("landing_page_url") or w.get("id")
    engine.trace_note(f"OpenAlex server-side uniform sample across 260M+ works (seed={seed})")
    return {
        "source_id": source["id"],
        "source_name": f"OpenAlex Scholarly Graph ({yr} · {wtype})",
        "title": title,
        "url": str(target_url),
        "summary": engine.clean_text(" · ".join(x for x in [str(yr), wtype, venue] if x), 240),
        "listed_by_api": True,
    }


# ---------------------------------------------------------------------------
# 2. Small Web, Neocities, Useless Web & Chinese Indie Webrings
# ---------------------------------------------------------------------------


def draw_from_indieblog(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    tries = 4 if verify else 1
    cands: list[str] = []
    for _ in range(tries):
        try:
            cur = source["url"]
            for _hop in range(4):
                status, loc = engine.http_get_redirect_location(cur, engine.cfg, timeout=7.0)
                if not (300 <= status < 400 and loc):
                    break
                nxt = urllib.parse.urljoin(cur, loc)
                host = (urllib.parse.urlsplit(nxt).hostname or "").lower()
                if host and "indieblog.page" not in host:
                    cands.append(strip_utm(nxt))
                    break
                cur = nxt
        except Exception:
            continue

    if not cands:
        raise RuntimeError("IndieBlog.page /random returned no target post redirect")
    if not verify:
        return {
            "source_id": source["id"],
            "source_name": source["name"],
            "title": cands[0],
            "url": cands[0],
            "summary": "Random post from the IndieBlog.page personal blog directory.",
        }
    live = engine.first_verified_batch(cands)
    if not live:
        raise RuntimeError("IndieBlog.page candidates did not pass live HTML check")
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": live["title"],
        "url": strip_utm(live["url"]),
        "summary": live["summary"],
        "verified": True,
    }


def draw_from_neocities(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    _, _, _, raw_b = engine.http_fetch_bytes(source["url"], engine.cfg, timeout=8.0, browser_ua=True, guard_private=True)
    html_s = raw_b.decode("utf-8", errors="replace")
    links = list(dict.fromkeys(re.findall(r'href="(https?://[a-z0-9-]+\.neocities\.org/?)"', html_s, re.I)))
    if not links:
        raise RuntimeError("Neocities random browse returned no site links")
    engine.rng.shuffle(links)
    if not verify:
        return {
            "source_id": source["id"],
            "source_name": source["name"],
            "title": links[0],
            "url": links[0],
            "summary": "Handcrafted personal site on Neocities.",
        }
    live = engine.first_verified_batch(links[:10])
    if not live:
        raise RuntimeError("No sampled Neocities site passed live HTML check")
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": live["title"],
        "url": live["url"],
        "summary": f"[Neocities Indie Shrine] {live['summary']}",
        "verified": True,
    }


def draw_from_useless_web(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    cfile = engine._cdir / "useless_web_urls_v1.json"
    ttl = int(engine.cfg["cache"]["ttl_sec"])
    urls: list[str] = []
    if cfile.exists() and (time.time() - cfile.stat().st_mtime) < ttl:
        try:
            urls = json.loads(cfile.read_text(encoding="utf-8"))
        except Exception:
            urls = []
    if not urls:
        js_text = engine.http_get(source["url"], engine.cfg, timeout=8.0).decode("utf-8", errors="replace")
        urls = list(dict.fromkeys(re.findall(r"['\"](https?://[^'\"]+)['\"]", js_text)))
        urls = [u for u in urls if "theuselessweb.com" not in u and "tholman.com" not in u]
        if urls:
            try:
                engine.write_atomic(cfile, json.dumps(urls))
            except OSError:
                pass
    if not urls:
        raise RuntimeError("Useless Web list contained no URLs")
    engine.rng.shuffle(urls)
    if not verify:
        return {
            "source_id": source["id"],
            "source_name": source["name"],
            "title": urls[0],
            "url": urls[0],
            "summary": "Playful single-serving web toy from The Useless Web.",
        }
    live = engine.first_verified_batch(urls[:10])
    if not live:
        raise RuntimeError("No Useless Web site passed live HTML check")
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": live["title"],
        "url": live["url"],
        "summary": f"[Single-Serving Web Toy] {live['summary']}",
        "verified": True,
    }


def draw_from_foreverblog(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Uniform exact-index draw (`0 .. total-1`) across 130,000+ ForeverBlog (十年之约) posts."""
    base = source["url"].rstrip("/")
    meta_resp = json.loads(engine.http_get(f"{base}?page=1", engine.cfg, accept="application/json"))
    d0 = meta_resp.get("data") or {}
    total = int(d0.get("total") or 0)
    per_page = int(d0.get("per_page") or 30)
    if total <= 0:
        raise RuntimeError("ForeverBlog returned empty feed count")

    for _ in range(4):
        idx = engine.rng.randint(0, total - 1)
        page = (idx // per_page) + 1
        slot = idx % per_page
        pdata = d0 if page == 1 else (
            json.loads(engine.http_get(f"{base}?page={page}", engine.cfg, accept="application/json")).get("data") or {}
        )
        rows = pdata.get("data") or []
        if slot >= len(rows):
            continue
        post = rows[slot]
        link = (post.get("link") or "").strip()
        if not link:
            continue
        title = engine.clean_text(post.get("title"), 180) or link
        author = engine.clean_text(post.get("author"), 60)
        created = engine.clean_text(post.get("created_at"), 30)
        desc = engine.clean_text(post.get("desc"), 200)
        if verify:
            live = engine.verify_and_extract(link)
            if not live:
                continue
            link = live["url"]
        engine.trace_note(f"ForeverBlog exact uniform index #{idx + 1:,} of {total:,} posts (page {page}, slot {slot + 1})")
        return {
            "source_id": source["id"],
            "source_name": f"十年之约 ForeverBlog ({author or '独立博客'})",
            "title": title,
            "url": link,
            "summary": engine.clean_text(f"[{created}] {desc}" if created else desc, 240),
            **({"verified": True} if verify else {"listed_by_api": True}),
        }
    raise RuntimeError("Could not draw live post from ForeverBlog")


def draw_from_cn_indie_blogs(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Uniform 1-ticket-per-site draw across ~1,590 Chinese independent blogs (`timqian/chinese-independent-blogs`)."""
    cfile = engine._cdir / "cn_indie_blogs_v1.json"
    ttl = int(engine.cfg["cache"]["ttl_sec"])
    blogs: list[dict[str, str]] = []
    if cfile.exists() and (time.time() - cfile.stat().st_mtime) < ttl:
        try:
            blogs = json.loads(cfile.read_text(encoding="utf-8"))
        except Exception:
            blogs = []
    if not blogs:
        raw_csv = engine.http_get(source["url"], engine.cfg, timeout=10.0).decode("utf-8", errors="replace")
        seen_sites: set[str] = set()
        reader = csv.reader(io.StringIO(raw_csv))
        for row in reader:
            if len(row) < 2:
                continue
            name, url = row[0].strip(), row[1].strip()
            tags = row[3].strip() if len(row) > 3 else ""
            if not url.startswith(("http://", "https://")):
                continue
            host = (urllib.parse.urlsplit(url).hostname or "").lower()
            skey = engine.site_key(host) if host else url
            if skey in seen_sites:
                continue
            seen_sites.add(skey)
            blogs.append({"name": name, "url": url, "tags": tags})
        if blogs:
            try:
                engine.write_atomic(cfile, json.dumps(blogs, ensure_ascii=False))
            except OSError:
                pass
    if not blogs:
        raise RuntimeError("Chinese independent blogs directory is empty")

    sampled = engine.rng.sample(blogs, k=min(10 if verify else 1, len(blogs)))
    if not verify:
        b = sampled[0]
        return {
            "source_id": source["id"],
            "source_name": source["name"],
            "title": f"{b['name']} ({b['tags']})" if b["tags"] else b["name"],
            "url": b["url"],
            "summary": f"中文独立博客 · {b['tags']}" if b["tags"] else "中文独立博客",
        }

    meta_by_host = {(urllib.parse.urlsplit(b["url"]).hostname or "").lower(): b for b in sampled}
    engine.trace_note(f"Chinese indie blogs: {len(blogs):,} deduplicated blogs; probing {len(sampled)} in CSPRNG order")
    live = engine.first_verified_batch([b["url"] for b in sampled])
    if not live:
        raise RuntimeError("None of the sampled Chinese indie blogs was reachable")
    probed_host = (urllib.parse.urlsplit(live.get("requested_url", live["url"])).hostname or "").lower()
    meta = meta_by_host.get(probed_host) or {}
    tag_note = f" [{meta['tags']}]" if meta.get("tags") else ""
    return {
        "source_id": source["id"],
        "source_name": f"中文独立博客 · {meta.get('name') or live['title']}",
        "title": live["title"],
        "url": live["url"],
        "summary": f"{live['summary']}{tag_note}",
        "verified": True,
    }


# ---------------------------------------------------------------------------
# 3. Pool `id-roulette`: Exact Integer ID Rejection Sampling (Zero Gap Bias)
# ---------------------------------------------------------------------------


def draw_from_hn_alltime_id(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Exact integer ID rejection sampling across `1 .. maxitem` (~50.5M items since Feb 2007)."""
    base = source["url"].rstrip("/")
    max_id = int(json.loads(engine.http_get(f"{base}/maxitem.json", engine.cfg)))
    if engine.verify_mode == "raw":
        iid = engine.rng.randint(1, max_id)
        return {
            "source_id": source["id"],
            "source_name": f"HN All-Time Exact ID (#{iid:,} / {max_id:,})",
            "title": f"HN Item #{iid}",
            "url": f"https://news.ycombinator.com/item?id={iid}",
            "summary": "",
        }

    max_tries = int(engine.cfg["samplers"]["id_roulette"].get("hn_max_attempts", 14))
    for attempt in range(1, max_tries + 1):
        iid = engine.rng.randint(1, max_id)
        item = json.loads(engine.http_get(f"{base}/item/{iid}.json", engine.cfg))
        if not item or item.get("dead") or item.get("deleted"):
            engine.trace_reject("deleted / dead / null HN item ID")
            continue

        itype = item.get("type", "item")
        ts = item.get("time")
        date_s = dt.datetime.fromtimestamp(int(ts), tz=dt.timezone.utc).strftime("%Y-%m-%d") if ts else "?"
        hn_url = f"https://news.ycombinator.com/item?id={iid}"

        # If we hit a comment, climb up `parent` pointers (up to 6 hops) so we can show the root thread title
        root_title = engine.clean_text(item.get("title"), 160)
        cur = item
        for _ in range(6):
            if root_title or not cur.get("parent"):
                break
            p_item = json.loads(engine.http_get(f"{base}/item/{cur['parent']}.json", engine.cfg))
            if not p_item:
                break
            root_title = engine.clean_text(p_item.get("title"), 160)
            cur = p_item

        text_snip = engine.clean_text(item.get("text"), 210)
        by = item.get("by", "unknown")
        engine.trace_note(
            f"exact HN item ID #{iid:,} of {max_id:,} ({itype} from {date_s}, accepted on attempt {attempt})"
        )
        if itype == "comment":
            title_out = f"Comment by {by} ({date_s}) on: {root_title or 'HN Thread'}"
            target_url = hn_url
        else:
            title_out = f"{root_title or hn_url} ({date_s})"
            target_url = item.get("url") or hn_url

        return {
            "source_id": source["id"],
            "source_name": f"HN All-Time ID #{iid:,} ({date_s} · {itype})",
            "title": title_out,
            "url": target_url,
            "discussion_url": hn_url,
            "summary": text_snip or f"HN {itype} #{iid:,} ({date_s}) · by {by}",
            "listed_by_api": True,
        }
    raise RuntimeError("No active HN item hit within max exact-ID attempts")


def draw_from_github_alltime_id(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Exact repository integer ID rejection sampling (`GET /repositories/{id}`).

    Unlike `/repositories?since={id}` (which suffers from the inspection paradox: repos preceded by
    large deleted/private ID gaps get proportionally higher weight), probing exact `id` guarantees
    strictly uniform `1 / N_public` probability across every public GitHub repository since 2007.
    """
    icfg = engine.cfg["samplers"]["id_roulette"]
    ttl = int(engine.cfg["cache"]["ttl_sec"])

    def _fetch_gh_max() -> int:
        u = "https://api.github.com/search/repositories?q=created:>2026-01-01&sort=updated&order=desc&per_page=1"
        d = json.loads(engine.http_get(u, engine.cfg, accept="application/vnd.github+json"))
        return int(d["items"][0]["id"])

    max_id = _cached_max_int(
        engine._cdir / "github_max_repo_id.txt",
        ttl,
        _fetch_gh_max,
        int(icfg.get("github_fallback_max_id", 1460000000)),
        engine.write_atomic,
    )

    max_tries = int(icfg.get("github_max_attempts", 10))
    base = source["url"].rstrip("/")

    for attempt in range(1, max_tries + 1):
        rid = engine.rng.randint(1, max_id)
        status, _, _, raw_b = engine.http_fetch_bytes(
            f"{base}/{rid}",
            engine.cfg,
            accept="application/vnd.github+json",
            guard_private=True,
        )
        if status == 404 or status == 451:
            engine.trace_reject("private / deleted / non-existent GitHub repo ID")
            continue
        if status == 403 or status == 429:
            raise RuntimeError("GitHub REST API rate limit reached (set GITHUB_TOKEN for 5,000 req/hr)")
        if status >= 400:
            engine.trace_reject(f"GitHub API HTTP {status}")
            continue
        repo = json.loads(raw_b.decode("utf-8", errors="replace"))
        if not repo.get("html_url"):
            continue
        full_name = repo.get("full_name", f"repo-{rid}")
        desc = engine.clean_text(repo.get("description"), 200)
        fork_tag = " [fork]" if repo.get("fork") else ""
        engine.trace_note(
            f"exact GitHub repository ID #{rid:,} of ~{max_id:,} (accepted on attempt {attempt}, zero star/gap bias)"
        )
        return {
            "source_id": source["id"],
            "source_name": f"GitHub All-Time ID #{rid:,}",
            "title": f"{full_name}{fork_tag}",
            "url": repo["html_url"],
            "summary": desc or f"Public GitHub repository #{rid:,} ({full_name}).",
            "listed_by_api": True,
        }
    raise RuntimeError(f"No public GitHub repository hit in {max_tries} exact-ID probes (1..{max_id:,})")


def draw_from_wikimedia_commons(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    u = (
        f"{source['url']}?action=query&generator=random&grnnamespace=6&grnlimit=1"
        f"&prop=info|imageinfo&inprop=url&iiprop=extmetadata|mime&format=json"
    )
    data = json.loads(engine.http_get(u, engine.cfg, accept="application/json"))
    pages = (data.get("query") or {}).get("pages") or {}
    if not pages:
        raise RuntimeError("Wikimedia Commons returned no random file")
    p = next(iter(pages.values()))
    title = engine.clean_text(p.get("title"), 180)
    fullurl = p.get("fullurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
    ii = (p.get("imageinfo") or [{}])[0]
    mime = ii.get("mime", "media")
    ext = ii.get("extmetadata") or {}
    desc = engine.clean_text((ext.get("ImageDescription") or {}).get("value"), 180)
    dt_orig = engine.clean_text((ext.get("DateTimeOriginal") or {}).get("value"), 40)
    meta_s = " · ".join(x for x in [mime, dt_orig, desc] if x)
    engine.trace_note("Wikimedia Commons uniform random namespace-6 file across 110M+ uploads")
    return {
        "source_id": source["id"],
        "source_name": f"Wikimedia Commons ({mime})",
        "title": title,
        "url": fullurl,
        "summary": engine.clean_text(meta_s, 240),
        "listed_by_api": True,
    }


def draw_from_wikidata(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    u = f"{source['url']}?action=query&list=random&rnnamespace=0&rnlimit=1&format=json"
    qid = json.loads(engine.http_get(u, engine.cfg, accept="application/json"))["query"]["random"][0]["title"]
    if engine.verify_mode == "raw":
        return {
            "source_id": source["id"],
            "source_name": f"Wikidata Entity ({qid})",
            "title": qid,
            "url": f"https://www.wikidata.org/wiki/{qid}",
            "summary": "",
        }
    edata = json.loads(
        engine.http_get(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json", engine.cfg, accept="application/json")
    )
    ent = (edata.get("entities") or {}).get(qid) or {}
    labels = ent.get("labels") or {}
    descs = ent.get("descriptions") or {}
    lbl_obj = labels.get("en") or labels.get("zh") or next(iter(labels.values()), {})
    dsc_obj = descs.get("en") or descs.get("zh") or next(iter(descs.values()), {})
    lbl = engine.clean_text(lbl_obj.get("value"), 160) or qid
    dsc = engine.clean_text(dsc_obj.get("value"), 200)
    sitelinks = ent.get("sitelinks") or {}
    wiki_url = None
    if sitelinks:
        sl = sitelinks.get("enwiki") or sitelinks.get("zhwiki") or next(iter(sitelinks.values()), {})
        wiki_url = sl.get("url")
    wd_url = f"https://www.wikidata.org/wiki/{qid}"
    engine.trace_note(f"Wikidata uniform random entity {qid} across 115M+ structured items")
    return {
        "source_id": source["id"],
        "source_name": f"Wikidata Entity ({qid})",
        "title": f"{lbl} ({qid})",
        "url": wiki_url or wd_url,
        **({"discussion_url": wd_url} if wiki_url else {}),
        "summary": dsc or f"Wikidata structured entity {qid}.",
        "listed_by_api": True,
    }


def draw_from_camera_filename(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Rolls default camera filenames (`IMG_0412`, `DSC09592`, `MVI_1932` ...) at a uniform search offset."""
    prefixes = list(engine.cfg["samplers"]["id_roulette"].get("camera_prefixes") or ["IMG_", "DSC_", "DSC0", "DSCN", "MVI_"])
    for attempt in range(1, 7):
        tag = f"{engine.rng.choice(prefixes)}{engine.rng.randint(1, 9999):04d}"
        if engine.verify_mode == "raw":
            return {
                "source_id": source["id"],
                "source_name": f"Camera Filename ({tag})",
                "title": tag,
                "url": f"https://commons.wikimedia.org/w/index.php?search={urllib.parse.quote(tag)}&ns6=1",
                "summary": "",
            }
        u0 = f"{source['url']}?action=query&list=search&srnamespace=6&srsearch={urllib.parse.quote(tag)}&srlimit=1&format=json"
        d0 = json.loads(engine.http_get(u0, engine.cfg, accept="application/json"))
        total = int((d0.get("query", {}).get("searchinfo") or {}).get("totalhits") or 0)
        if total <= 0:
            engine.trace_reject("unused camera filename number")
            continue
        off = engine.rng.randint(0, min(total - 1, 9999))
        u1 = f"{source['url']}?action=query&list=search&srnamespace=6&srsearch={urllib.parse.quote(tag)}&srlimit=1&sroffset={off}&format=json"
        hits = (json.loads(engine.http_get(u1, engine.cfg, accept="application/json")).get("query") or {}).get("search") or []
        if not hits:
            continue
        hit = hits[0]
        ftitle = engine.clean_text(hit.get("title"), 180)
        snip = engine.clean_text(hit.get("snippet"), 200)
        furl = f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(ftitle.replace(' ', '_'))}"
        engine.trace_note(
            f"camera filename '{tag}' matched {total:,} raw upload(s); drew uniform offset #{off + 1} on attempt {attempt}"
        )
        return {
            "source_id": source["id"],
            "source_name": f"Camera Filename Roulette · {tag}",
            "title": ftitle,
            "url": furl,
            "summary": f"[Raw Camera Upload '{tag}'] {snip or ftitle}",
            "listed_by_api": True,
        }
    raise RuntimeError("No raw camera upload matched sampled filenames")


# ---------------------------------------------------------------------------
# 4. Pool `time-capsule`: Internet Archive, Pre-SEO Wayback & Historic Books
# ---------------------------------------------------------------------------


def _load_ia_year_counts(engine: Any, base_url: str, start_year: int) -> list[tuple[int, int]]:
    cfile = engine._cdir / "ia_year_counts_v1.json"
    ttl = int(engine.cfg["cache"]["ttl_sec"])
    cur_year = dt.date.today().year
    with _IA_YEAR_LOCK:
        if cfile.exists() and (time.time() - cfile.stat().st_mtime) < ttl:
            try:
                rows = [(int(y), int(n)) for y, n in json.loads(cfile.read_text(encoding="utf-8")) if int(n) > 0]
                if rows:
                    return rows
            except Exception:
                pass

        years = list(range(start_year, cur_year + 1))

        def _count_year(y: int) -> tuple[int, int]:
            q = (
                f"publicdate:[{y}-01-01T00:00:00Z TO {y}-12-31T23:59:59Z] AND "
                f"mediatype:(texts OR audio OR movies OR software OR image) AND NOT collection:(inlibrary OR printdisabled)"
            )
            u = f"{base_url}?q={urllib.parse.quote(q)}&rows=0&output=json"
            try:
                n = int(json.loads(engine.http_get(u, engine.cfg, timeout=8.0))["response"]["numFound"])
                return (y, n)
            except Exception:
                return (y, 0)

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            counts = [pair for pair in ex.map(_count_year, years) if pair[1] > 0]

        if counts:
            try:
                engine.write_atomic(cfile, json.dumps(counts))
            except OSError:
                pass
            return counts
    # Fallback approximate weights if parallel count lookup fails
    return [(y, max(1, (y - 1995) * 100000)) for y in range(start_year, cur_year + 1)]


def draw_from_internet_archive(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Two-stage count-weighted stratified draw across 82M+ Internet Archive items.

    Apache Solr on archive.org hashes `sort[]=random` to a static constant and caps `start` at 10,000.
    To sample fairly without bias toward quiet early years:
    1. Pick upload year `y` weighted by exact yearly item count `C_y`;
    2. Sample `m` random 6-hour windows in `y`, fetch their exact item counts `n_j`, pick a window
       weighted by `n_j`, and draw a uniform index `0 .. min(n_j - 1, 9999)`.
    """
    tcfg = engine.cfg["samplers"]["time_capsule"]
    base = source["url"]
    year_counts = _load_ia_year_counts(engine, base, int(tcfg.get("ia_start_year", 1998)))
    total_vault = sum(n for _, n in year_counts)

    years = [y for y, _ in year_counts]
    y_weights = [n for _, n in year_counts]
    chosen_year = engine.rng.choices(years, weights=y_weights, k=1)[0]

    t_start = dt.datetime(chosen_year, 1, 1, tzinfo=dt.timezone.utc)
    now_utc = dt.datetime.now(dt.timezone.utc)
    t_end = min(dt.datetime(chosen_year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc), now_utc - dt.timedelta(hours=12))
    span_hours = max(6, int((t_end - t_start).total_seconds() // 3600))
    win_h = max(1, int(tcfg.get("ia_window_hours", 6)))
    n_win = max(2, int(tcfg.get("ia_window_samples", 5)))

    def _window_query(w0: dt.datetime, hours: float) -> tuple[str, int]:
        w1 = w0 + dt.timedelta(hours=hours)
        s0 = w0.strftime("%Y-%m-%dT%H:%M:%SZ")
        s1 = w1.strftime("%Y-%m-%dT%H:%M:%SZ")
        q = (
            f"publicdate:[{s0} TO {s1}] AND "
            f"mediatype:(texts OR audio OR movies OR software OR image) AND NOT collection:(inlibrary OR printdisabled)"
        )
        u = f"{base}?q={urllib.parse.quote(q)}&rows=0&output=json"
        try:
            cnt = int(json.loads(engine.http_get(u, engine.cfg, timeout=8.0))["response"]["numFound"])
            return (q, cnt)
        except Exception:
            return (q, 0)

    offsets_h = [engine.rng.randint(0, max(0, span_hours - win_h)) for _ in range(n_win)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_win) as ex:
        win_results = list(ex.map(lambda h: _window_query(t_start + dt.timedelta(hours=h), win_h), offsets_h))

    non_empty = [(q, c) for q, c in win_results if c > 0]
    if not non_empty:
        raise RuntimeError(f"Sampled Internet Archive time windows in {chosen_year} were empty")

    chosen_q, win_count = engine.rng.choices(non_empty, weights=[c for _, c in non_empty], k=1)[0]
    idx = engine.rng.randint(0, min(win_count - 1, 9999))
    u_pick = (
        f"{base}?q={urllib.parse.quote(chosen_q)}&fl[]=identifier,title,mediatype,year,creator,description"
        f"&rows=1&start={idx}&output=json"
    )
    docs = json.loads(engine.http_get(u_pick, engine.cfg, timeout=8.0))["response"].get("docs") or []
    if not docs:
        raise RuntimeError("Internet Archive returned empty doc at sampled offset")
    doc = docs[0]
    ident = doc["identifier"]
    title = engine.clean_text(doc.get("title") or ident, 180)
    mtype = doc.get("mediatype", "item")
    yr = doc.get("year") or chosen_year
    creator = doc.get("creator")
    if isinstance(creator, list):
        creator = ", ".join(str(x) for x in creator[:2])
    desc = doc.get("description")
    if isinstance(desc, list):
        desc = " ".join(str(x) for x in desc)
    meta_s = " · ".join(str(x) for x in [mtype, yr, creator, desc] if x)
    engine.trace_note(
        f"Internet Archive stratified uniform draw across {total_vault:,} items: "
        f"year {chosen_year} → count-weighted {win_h}h window ({win_count:,} items) → offset #{idx + 1}"
    )
    return {
        "source_id": source["id"],
        "source_name": f"Internet Archive ({mtype} · uploaded {chosen_year})",
        "title": title,
        "url": f"https://archive.org/details/{urllib.parse.quote(ident)}",
        "summary": engine.clean_text(meta_s, 240),
        "listed_by_api": True,
    }


def draw_from_wayback_early_web(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Samples random domains + historical dates (`1997–2015`) for pre-SEO Wayback Machine snapshots."""
    tcfg = engine.cfg["samplers"]["time_capsule"]
    y_min = int(tcfg.get("wayback_min_year", 1997))
    y_max = int(tcfg.get("wayback_max_year", 2015))
    batch_n = 1 if engine.verify_mode == "raw" else int(tcfg.get("wayback_batch_size", 10))

    # Draw uniform candidate domains from the Tranco 1M pool (via engine helper)
    tranco_src = {"url": "https://tranco-list.eu/api/lists/date/latest"}
    pool = engine.load_tranco_pool(tranco_src)
    sampled_doms = [dom for _, dom in engine.rng.sample(pool, k=min(batch_n, len(pool)))]

    d_start = dt.date(y_min, 1, 1).toordinal()
    d_end = dt.date(y_max, 12, 31).toordinal()

    for attempt, dom in enumerate(sampled_doms, 1):
        rand_date = dt.date.fromordinal(engine.rng.randint(d_start, d_end)).strftime("%Y%m%d")
        if engine.verify_mode == "raw":
            return {
                "source_id": source["id"],
                "source_name": f"Wayback Time Capsule ({rand_date[:4]})",
                "title": f"{dom} ({rand_date[:4]})",
                "url": f"https://web.archive.org/web/{rand_date}/{dom}",
                "summary": "",
            }
        u = f"{source['url']}?url={urllib.parse.quote(dom)}&timestamp={rand_date}"
        try:
            resp = json.loads(engine.http_get(u, engine.cfg, timeout=7.0, accept="application/json"))
            closest = ((resp.get("archived_snapshots") or {}).get("closest")) or {}
            snap_ts = str(closest.get("timestamp") or "")
            snap_url = str(closest.get("url") or "").replace("http://web.archive.org/", "https://web.archive.org/")
            if not (closest.get("available") and snap_url and len(snap_ts) >= 8):
                engine.trace_reject("domain has no Wayback snapshot")
                continue
            snap_year = int(snap_ts[:4])
            if snap_year > y_max:
                engine.trace_reject(f"earliest snapshot is post-{y_max} ({snap_year})")
                continue
            fmt_date = f"{snap_ts[:4]}-{snap_ts[4:6]}-{snap_ts[6:8]}"
            engine.trace_note(
                f"Wayback snapshot from {fmt_date} for '{dom}' accepted on candidate #{attempt} (window {y_min}–{y_max})"
            )
            return {
                "source_id": source["id"],
                "source_name": f"Wayback Time Capsule ({fmt_date})",
                "title": f"{dom} — Archived {fmt_date}",
                "url": snap_url,
                "summary": f"Pre-SEO Wayback Machine snapshot of {dom} captured on {fmt_date}.",
                "listed_by_api": True,
            }
        except Exception:
            engine.trace_reject("Wayback API timeout / error")
            continue
    raise RuntimeError(f"No pre-{y_max} Wayback Machine snapshot found among {len(sampled_doms)} sampled domains")


def draw_from_gutenberg_exact(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Exact integer ebook ID rejection sampling (`1 .. max_id ~ 80,000`) on Project Gutenberg."""
    icfg = engine.cfg["samplers"]["id_roulette"]
    ttl = int(engine.cfg["cache"]["ttl_sec"])

    def _fetch_gb_max() -> int:
        html_s = engine.http_get("https://www.gutenberg.org/ebooks/search/?sort_order=release_date", engine.cfg, timeout=8.0).decode(
            "utf-8", errors="ignore"
        )
        ids = [int(x) for x in re.findall(r"/ebooks/(\d+)", html_s)]
        return max(ids) if ids else 0

    max_id = _cached_max_int(
        engine._cdir / "gutenberg_max_id.txt",
        ttl,
        _fetch_gb_max,
        int(icfg.get("gutenberg_fallback_max_id", 80000)),
        engine.write_atomic,
    )
    if engine.verify_mode == "raw":
        gid = engine.rng.randint(1, max_id)
        return {
            "source_id": source["id"],
            "source_name": f"Project Gutenberg Ebook #{gid:,}",
            "title": f"Project Gutenberg Ebook #{gid}",
            "url": f"https://www.gutenberg.org/ebooks/{gid}",
            "summary": "",
        }

    max_tries = int(icfg.get("gutenberg_max_attempts", 10))
    base = source["url"].rstrip("/")
    for attempt in range(1, max_tries + 1):
        gid = engine.rng.randint(1, max_id)
        url = f"{base}/{gid}"
        status, final_url, ctype, raw_b = engine.http_fetch_bytes(
            url, engine.cfg, timeout=7.0, browser_ua=True, guard_private=True
        )
        if status != 200:
            engine.trace_reject(f"unassigned Gutenberg ID (HTTP {status})")
            continue
        page_s = engine.decode_html(raw_b, ctype)
        m = re.search(r"<title[^>]*>(.*?)</title>", page_s, re.I | re.S)
        raw_title = engine.clean_text(m.group(1) if m else "", 180)
        title = re.sub(r"\s*\|\s*Project Gutenberg\s*$", "", raw_title, flags=re.I) or f"Ebook #{gid}"
        if "no ebook" in title.lower():
            engine.trace_reject("unassigned Gutenberg ID")
            continue
        engine.trace_note(f"exact Project Gutenberg ebook ID #{gid:,} of {max_id:,} (accepted on attempt {attempt})")
        return {
            "source_id": source["id"],
            "source_name": f"Project Gutenberg Ebook #{gid:,}",
            "title": title,
            "url": final_url,
            "summary": f"Public-domain book #{gid:,} in Project Gutenberg: {title}",
            "verified": True,
        }
    raise RuntimeError("No assigned Project Gutenberg ebook hit within max attempts")


def draw_from_openlibrary_exact(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Exact Open Library Work ID rejection sampling (`OL1W .. OL34000000W`)."""
    icfg = engine.cfg["samplers"]["id_roulette"]
    max_id = int(icfg.get("openlibrary_max_id", 34000000))
    if engine.verify_mode == "raw":
        olid = engine.rng.randint(1, max_id)
        return {
            "source_id": source["id"],
            "source_name": f"Open Library Work OL{olid}W",
            "title": f"OL{olid}W",
            "url": f"https://openlibrary.org/works/OL{olid}W",
            "summary": "",
        }

    max_tries = int(icfg.get("openlibrary_max_attempts", 10))
    for attempt in range(1, max_tries + 1):
        olid = engine.rng.randint(1, max_id)
        api_u = f"https://openlibrary.org/works/OL{olid}W.json"
        status, _, _, raw_b = engine.http_fetch_bytes(api_u, engine.cfg, timeout=7.0, accept="application/json", guard_private=True)
        if status != 200:
            engine.trace_reject(f"unassigned Open Library ID (HTTP {status})")
            continue
        data = json.loads(raw_b.decode("utf-8", errors="replace"))
        if not isinstance(data, dict) or not data.get("title"):
            engine.trace_reject("redirected / tombstone Open Library work")
            continue
        title = engine.clean_text(data.get("title"), 180)
        desc = data.get("description")
        if isinstance(desc, dict):
            desc = desc.get("value")
        subjects = ", ".join(str(s) for s in (data.get("subjects") or [])[:5])
        first_pub = data.get("first_publish_date") or ""
        meta_s = " · ".join(x for x in [first_pub, engine.clean_text(str(desc or ""), 160), subjects] if x)
        engine.trace_note(f"exact Open Library work OL{olid}W of ~{max_id:,} (accepted on attempt {attempt})")
        return {
            "source_id": source["id"],
            "source_name": f"Open Library · OL{olid}W",
            "title": title,
            "url": f"https://openlibrary.org/works/OL{olid}W",
            "summary": engine.clean_text(meta_s, 240) or f"Open Library work OL{olid}W.",
            "listed_by_api": True,
        }
    raise RuntimeError("No valid Open Library work hit within max attempts")


# ---------------------------------------------------------------------------
# 5. Pool `earth-dartboard`: Archimedes Spherical Coordinates & 415M Wildlife
# ---------------------------------------------------------------------------


def random_spherical_coord(rng: Any) -> tuple[float, float]:
    """Exact uniform point on sphere S^2 via Archimedes' theorem: sin(lat) ~ Uniform(-1, 1)."""
    u = rng.uniform(-1.0, 1.0)
    lat = math.degrees(math.asin(u))
    lon = rng.uniform(-180.0, 180.0)
    return lat, lon


def draw_from_spherical_earth(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Throws equal-area spherical darts on Earth until hitting documented land/coastal life or places."""
    ecfg = engine.cfg["samplers"]["earth_dartboard"]
    radius_km = int(ecfg.get("geosearch_radius_km", 100))
    max_tries = int(ecfg.get("max_ocean_attempts", 12))

    if engine.verify_mode == "raw":
        lat, lon = random_spherical_coord(engine.rng)
        return {
            "source_id": source["id"],
            "source_name": f"Spherical Earth Dart ({lat:+.3f}°, {lon:+.3f}°)",
            "title": f"Earth Coordinate ({lat:+.4f}°, {lon:+.4f}°)",
            "url": f"https://www.openstreetmap.org/?mlat={lat:.5f}&mlon={lon:.5f}#map=9/{lat:.5f}/{lon:.5f}",
            "summary": "Equal-area spherical coordinate dart (lat = arcsin(u)).",
        }

    for attempt in range(1, max_tries + 1):
        lat, lon = random_spherical_coord(engine.rng)
        # 1) Try Wikipedia GeoSearch within 10km first for human settlements / landmarks
        w_url = (
            f"https://en.wikipedia.org/w/api.php?action=query&list=geosearch"
            f"&gscoord={lat:.5f}|{lon:.5f}&gsradius=10000&gslimit=20&format=json"
        )
        try:
            w_hits = (json.loads(engine.http_get(w_url, engine.cfg, timeout=6.0)).get("query") or {}).get("geosearch") or []
        except Exception:
            w_hits = []
        if w_hits:
            picked = engine.rng.choice(w_hits)
            ptitle = engine.clean_text(picked.get("title"), 180)
            dist_m = int(picked.get("dist") or 0)
            purl = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(ptitle.replace(' ', '_'))}"
            engine.trace_note(
                f"spherical equal-area dart ({lat:+.3f}°, {lon:+.3f}°) hit Wikipedia landmark {dist_m}m away on throw #{attempt}"
            )
            return {
                "source_id": source["id"],
                "source_name": f"Earth Dart ({lat:+.2f}°, {lon:+.2f}°) · Landmark",
                "title": f"{ptitle} ({lat:+.2f}°, {lon:+.2f}°)",
                "url": purl,
                "summary": f"Landmark {dist_m:,}m from equal-area spherical dart ({lat:+.4f}°, {lon:+.4f}°).",
                "listed_by_api": True,
            }

        # 2) Otherwise check citizen-science wild organism sightings within `radius_km`
        iu = f"{source['url']}?lat={lat:.4f}&lng={lon:.4f}&radius={radius_km}&per_page=30"
        try:
            i_res = json.loads(engine.http_get(iu, engine.cfg, timeout=7.0)).get("results") or []
        except Exception:
            i_res = []
        if i_res:
            ob = engine.rng.choice(i_res)
            taxon = ob.get("taxon") or {}
            sci = taxon.get("name") or ob.get("species_guess") or "Unidentified Organism"
            common = taxon.get("preferred_common_name")
            label = f"{common} ({sci})" if common else sci
            place = ob.get("place_guess") or f"{lat:+.2f}°, {lon:+.2f}°"
            obs_date = ob.get("observed_on") or ""
            uri = ob.get("uri") or f"https://www.inaturalist.org/observations/{ob['id']}"
            engine.trace_note(
                f"spherical equal-area dart ({lat:+.3f}°, {lon:+.3f}°) hit wildlife in '{place}' within {radius_km}km on throw #{attempt}"
            )
            return {
                "source_id": source["id"],
                "source_name": f"Earth Dart ({lat:+.2f}°, {lon:+.2f}°) · {place}",
                "title": f"{label} — {place}",
                "url": uri,
                "summary": engine.clean_text(
                    f"[Spherical Dart ({lat:+.3f}°, {lon:+.3f}°)] Observed {obs_date} at {place}. {ob.get('description') or ''}",
                    240,
                ),
                "listed_by_api": True,
            }

        engine.trace_reject("open ocean / uninhabited dart")

    raise RuntimeError(f"All {max_tries} equal-area Earth darts landed in open ocean / uninhabited expanses")


def draw_from_inaturalist_exact(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Exact observation ID rejection sampling (`1 .. max_id ~ 415M+`) on iNaturalist."""
    icfg = engine.cfg["samplers"]["id_roulette"]
    ttl = int(engine.cfg["cache"]["ttl_sec"])
    base = source["url"].rstrip("/")

    def _fetch_inat_max() -> int:
        d = json.loads(engine.http_get(f"{base}?per_page=1&order=desc&order_by=id", engine.cfg, timeout=7.0))
        return int(d["results"][0]["id"])

    max_id = _cached_max_int(
        engine._cdir / "inaturalist_max_id.txt",
        ttl,
        _fetch_inat_max,
        int(icfg.get("inaturalist_fallback_max_id", 415000000)),
        engine.write_atomic,
    )
    if engine.verify_mode == "raw":
        oid = engine.rng.randint(1, max_id)
        return {
            "source_id": source["id"],
            "source_name": f"iNaturalist Exact ID #{oid:,}",
            "title": f"iNaturalist Observation #{oid}",
            "url": f"https://www.inaturalist.org/observations/{oid}",
            "summary": "",
        }

    max_tries = int(icfg.get("inaturalist_max_attempts", 12))
    for attempt in range(1, max_tries + 1):
        oid = engine.rng.randint(1, max_id)
        status, _, _, raw_b = engine.http_fetch_bytes(
            f"{base}/{oid}", engine.cfg, timeout=7.0, accept="application/json", guard_private=True
        )
        if status != 200:
            engine.trace_reject("deleted / non-existent iNaturalist ID")
            continue
        results = (json.loads(raw_b.decode("utf-8", errors="replace")).get("results")) or []
        if not results:
            engine.trace_reject("deleted / private iNaturalist observation")
            continue
        ob = results[0]
        taxon = ob.get("taxon") or {}
        sci = taxon.get("name") or ob.get("species_guess") or "Unknown Organism"
        common = taxon.get("preferred_common_name")
        label = f"{common} ({sci})" if common else sci
        place = ob.get("place_guess") or "Earth"
        obs_date = ob.get("observed_on") or "?"
        uri = ob.get("uri") or f"https://www.inaturalist.org/observations/{oid}"
        engine.trace_note(f"exact iNaturalist observation #{oid:,} of {max_id:,} (accepted on attempt {attempt})")
        return {
            "source_id": source["id"],
            "source_name": f"iNaturalist ID #{oid:,} ({obs_date})",
            "title": f"{label} · {place}",
            "url": uri,
            "summary": engine.clean_text(f"[{obs_date} · {place}] {ob.get('description') or label}", 240),
            "listed_by_api": True,
        }
    raise RuntimeError("No public iNaturalist observation hit within max attempts")


# ---------------------------------------------------------------------------
# 6. Pool `link-walk`: Multi-Hop Outbound External-Link Markov Surfer
# ---------------------------------------------------------------------------


def _extract_outbound_links(page_html: str, base_url: str, engine: Any, skip_top10k: bool) -> list[str]:
    """Extracts external HTTP(S) links deduplicated to 1 ticket per `site_key`."""
    if skip_top10k:
        engine.ensure_upstream_lists()
    origin_host = (urllib.parse.urlsplit(base_url).hostname or "").lower()
    origin_site = engine.site_key(origin_host) if origin_host else ""

    by_site: dict[str, list[str]] = {}
    for m in re.finditer(r'<a\b[^>]+href=["\']([^"\'#\s]+)["\']', page_html, re.I):
        raw_href = m.group(1).strip()
        full = urllib.parse.urljoin(base_url, raw_href)
        parts = urllib.parse.urlsplit(full)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            continue
        host = parts.hostname.lower()
        site = engine.site_key(host)
        if not site or site == origin_site:
            continue
        if skip_top10k and (site in engine.big_tech_top10k or engine.registrable_domain(host) in engine.big_tech_top10k):
            continue
        by_site.setdefault(site, []).append(strip_utm(full))

    # Fairness: 1 lottery ticket per distinct external site, picking uniformly among links to that site
    return [engine.rng.choice(urls) for urls in by_site.values()]


def draw_from_indieweb_walk(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Walks `hops` outbound external links starting from a random IndieWeb / Wiby / CN Indie seed."""
    lcfg = engine.cfg["samplers"]["link_walk"]
    target_hops = max(1, int(lcfg.get("hops", 2)))
    skip_hubs = bool(lcfg.get("skip_top10k_hubs", True))
    per_hop = max(2, int(lcfg.get("links_probed_per_hop", 6)))

    if engine.verify_mode == "raw":
        return draw_from_indieblog(source, engine, verify=False)

    seed_drawers = [
        lambda: draw_from_indieblog({"id": "seed", "name": "IndieBlog", "url": "https://indieblog.page/random"}, engine, True),
        lambda: draw_from_neocities(
            {"id": "seed", "name": "Neocities", "url": "https://neocities.org/browse?sort_by=random"}, engine, True
        ),
        lambda: draw_from_cn_indie_blogs(
            {
                "id": "seed",
                "name": "CN Indie",
                "url": "https://raw.githubusercontent.com/timqian/chinese-independent-blogs/master/blogs-original.csv",
            },
            engine,
            True,
        ),
    ]
    engine.rng.shuffle(seed_drawers)

    for seed_fn in seed_drawers:
        try:
            seed_pick = seed_fn()
        except Exception:
            continue

        cur_url = seed_pick["url"]
        cur_live: dict[str, Any] = seed_pick
        visited_sites = {engine.site_key(urllib.parse.urlsplit(cur_url).hostname or "")}
        trail = [cur_url]

        for _hop in range(target_hops):
            try:
                status, final_u, ctype, raw_b = engine.http_fetch_bytes(
                    cur_url, engine.cfg, timeout=6.0, browser_ua=True, guard_private=True
                )
                if status != 200 or "html" not in ctype.lower():
                    break
                html_s = engine.decode_html(raw_b, ctype)
            except Exception:
                break

            out_links = [
                u for u in _extract_outbound_links(html_s, final_u, engine, skip_hubs)
                if engine.site_key(urllib.parse.urlsplit(u).hostname or "") not in visited_sites
            ]
            if not out_links:
                break
            engine.rng.shuffle(out_links)
            next_live = engine.first_verified_batch(out_links[:per_hop])
            if not next_live:
                break
            cur_url = strip_utm(next_live["url"])
            cur_live = next_live
            visited_sites.add(engine.site_key(urllib.parse.urlsplit(cur_url).hostname or ""))
            trail.append(cur_url)

        hops_done = len(trail) - 1
        if hops_done >= 1:
            chain_str = " → ".join(trail)
            engine.trace_note(f"Markov outbound link walk ({hops_done} hop(s), 1 ticket/site): {chain_str}")
            return {
                "source_id": source["id"],
                "source_name": f"IndieWeb Link Walk ({hops_done}-hop surfer)",
                "title": cur_live["title"],
                "url": cur_url,
                "summary": f"[Walked from {urllib.parse.urlsplit(trail[0]).hostname}] {cur_live.get('summary', '')}",
                "verified": True,
            }

    raise RuntimeError("Could not complete at least 1 outbound external-link hop from sampled seeds")


SAMPLERS_V2_HANDLERS = {
    "wikipedia_global": draw_from_wikipedia_global,
    "crossref_random": draw_from_crossref,
    "openalex_random": draw_from_openalex,
    "indieblog_random": draw_from_indieblog,
    "neocities_random": draw_from_neocities,
    "useless_web": draw_from_useless_web,
    "foreverblog_random": draw_from_foreverblog,
    "cn_indie_blogs": draw_from_cn_indie_blogs,
    "hn_alltime_id": draw_from_hn_alltime_id,
    "github_alltime_id": draw_from_github_alltime_id,
    "wikimedia_commons_random": draw_from_wikimedia_commons,
    "wikidata_random": draw_from_wikidata,
    "camera_filename_roulette": draw_from_camera_filename,
    "internet_archive_random": draw_from_internet_archive,
    "wayback_early_web": draw_from_wayback_early_web,
    "gutenberg_exact_id": draw_from_gutenberg_exact,
    "openlibrary_exact_id": draw_from_openlibrary_exact,
    "spherical_earth_dart": draw_from_spherical_earth,
    "inaturalist_exact_id": draw_from_inaturalist_exact,
    "indieweb_random_walk": draw_from_indieweb_walk,
}
