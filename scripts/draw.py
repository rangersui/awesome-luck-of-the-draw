#!/usr/bin/env python3
"""True-entropy internet blind-box ("Luck of the Draw") sampler.

Draws serendipitous web content across curated anti-algorithmic pools using
OS hardware entropy (secrets.SystemRandom) — zero third-party dependencies.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import html
import json
import re
import secrets
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

USER_AGENT = "awesome-luck-of-the-draw/1.0 (+https://github.com/awesome-luck-of-the-draw)"
SOURCES_FILE = Path(__file__).resolve().parent.parent / "resources" / "sources.json"
RNG = secrets.SystemRandom()


def http_get(url: str, timeout: float = 10.0, accept: str = "*/*") -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": accept,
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


def draw_from_feed(source: dict[str, Any]) -> dict[str, Any]:
    entries = parse_feed_bytes(http_get(source["url"]))
    if not entries:
        raise RuntimeError(f"Empty feed: {source['url']}")
    pick = RNG.choice(entries)
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        **pick,
    }


def draw_from_hackernews(source: dict[str, Any]) -> dict[str, Any]:
    bucket = RNG.choice(["topstories", "topstories", "showstories", "newstories"])
    base = source["url"].rstrip("/")
    ids: list[int] = json.loads(http_get(f"{base}/{bucket}.json"))
    if bucket == "newstories":
        ids = ids[:100]
    else:
        ids = ids[:80]

    for _ in range(5):
        story_id = RNG.choice(ids)
        item = json.loads(http_get(f"{base}/item/{story_id}.json"))
        if not item or item.get("dead") or item.get("deleted"):
            continue
        hn_url = f"https://news.ycombinator.com/item?id={story_id}"
        target_url = item.get("url") or hn_url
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


def draw_from_github_recent(source: dict[str, Any]) -> dict[str, Any]:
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
    }


def draw_from_stumbleupon_awesome(source: dict[str, Any]) -> dict[str, Any]:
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
        if rows:
            chosen_row = RNG.choice(rows)
            parts = [p.strip() for p in chosen_row.split(",")]
            chosen_url = parts[0]
            site_name = parts[1] if len(parts) > 1 and parts[1] else chosen_url
            awesome_repo = parts[2] if len(parts) > 2 and parts[2].startswith("http") else ""
            result: dict[str, Any] = {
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
            return result
    raise RuntimeError("Could not draw valid URL from StumbleUponAwesome")


def draw_from_marginalia(source: dict[str, Any]) -> dict[str, Any]:
    page_html = http_get(source["url"]).decode("utf-8", errors="replace")
    candidates = re.findall(r'href="(https?://[^"#\s]+)"', page_html)
    blocked = ("marginalia-search.com", "marginalia.nu", "github.com/MarginaliaSearch", "patreon.com")
    external = list({u for u in candidates if not any(b in u for b in blocked)})
    if not external:
        raise RuntimeError("No external links found on Marginalia random explore")
    chosen = RNG.choice(external)
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": f"Marginalia Small-Web Gem: {chosen}",
        "url": chosen,
        "summary": "Text-oriented independent website surfaced by Marginalia Search.",
    }


def draw_from_wikipedia(source: dict[str, Any]) -> dict[str, Any]:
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
    }


def draw_from_arxiv(source: dict[str, Any]) -> dict[str, Any]:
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
                **pick,
            }
    # Weekend fallback via arXiv Atom query API when daily RSS announcement is empty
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
        **pick,
    }


def draw_from_v2ex(source: dict[str, Any]) -> dict[str, Any]:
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
    }


HANDLERS = {
    "feed": draw_from_feed,
    "hackernews": draw_from_hackernews,
    "github_recent": draw_from_github_recent,
    "stumbleupon_awesome": draw_from_stumbleupon_awesome,
    "marginalia_random": draw_from_marginalia,
    "wikipedia_random": draw_from_wikipedia,
    "arxiv_random": draw_from_arxiv,
    "v2ex": draw_from_v2ex,
}


def draw_one_from_pool(pool_key: str, pool_cfg: dict[str, Any]) -> dict[str, Any]:
    sources = list(pool_cfg.get("sources") or [])
    RNG.shuffle(sources)
    last_err: Exception | None = None
    for src in sources:
        handler = HANDLERS.get(src["type"])
        if not handler:
            continue
        try:
            result = handler(src)
            result["pool"] = pool_key
            result["pool_title"] = pool_cfg["title"]
            return result
        except Exception as exc:
            last_err = exc
            continue
    raise RuntimeError(f"All sources in pool '{pool_key}' failed (last error: {last_err})")


def main() -> int:
    parser = argparse.ArgumentParser(description="True-random internet serendipity blind-box sampler.")
    parser.add_argument("--count", "-n", type=int, default=3, help="Number of blind-box picks to draw (default: 3)")
    parser.add_argument(
        "--pool",
        "-p",
        type=str,
        default="all",
        help="Comma-separated pool names (e.g. small-web,geek-opensource) or 'all'",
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
            pool_exec.submit(draw_one_from_pool, pkey, pools[pkey]): idx for idx, pkey in enumerate(draw_plan)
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

    print(f"🎲 Luck of the Draw — {len(results)} True-Random Picks (OS CSPRNG)\n")
    for i, item in enumerate(results, 1):
        print(f"### Pick #{i} · [{item['pool']}] {item['source_name']}")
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
