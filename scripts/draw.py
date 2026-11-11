#!/usr/bin/env python3
"""Configuration-driven true-entropy internet blind-box sampler & filter.

Architecture:
- All filter rules, thresholds, upstream blocklists, and sampler settings live
  in `resources/config.default.json` (overridable via `config.json`,
  `~/.config/luck-of-the-draw/config.json`, or `--config <file>`).
- Uses mature open-source building blocks instead of hand-rolled heuristics:
  1. `tldextract` (Mozilla Public Suffix List + PSL private cloud/CDN suffixes)
  2. `MISP/misp-warninglists` & DNS blocklists (parking NS, DDNS, sinkholes, Top-10k)
  3. `trafilatura` (CommonCrawl/FineWeb-grade boilerplate removal & text extraction)
  4. `httpx` (modern HTTP client with clean redirect & streaming byte-limit control)
  (Gracefully falls back to Python stdlib if optional packages are missing.)
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import copy
import datetime as dt
import html
import ipaddress
import json
import os
import re
import secrets
import socket
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

try:
    import httpx  # type: ignore
except ImportError:
    httpx = None

try:
    import tldextract  # type: ignore
except ImportError:
    tldextract = None

try:
    import trafilatura  # type: ignore
except ImportError:
    trafilatura = None

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_FILE = REPO_ROOT / "resources" / "config.default.json"
DEFAULT_SOURCES_FILE = REPO_ROOT / "resources" / "sources.json"
USER_HOME_CONFIG = Path.home() / ".config" / "luck-of-the-draw" / "config.json"
LOCAL_REPO_CONFIG = REPO_ROOT / "config.json"
RNG = secrets.SystemRandom()


# ---------------------------------------------------------------------------
# Configuration Loading & Deep Merge
# ---------------------------------------------------------------------------


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for k, v in override.items():
        if k.startswith("_"):
            continue
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = deep_merge(merged[k], v)
        else:
            merged[k] = copy.deepcopy(v)
    return merged


def load_config(explicit_path: str | None = None) -> dict[str, Any]:
    cfg = json.loads(DEFAULT_CONFIG_FILE.read_text(encoding="utf-8"))
    for candidate in (USER_HOME_CONFIG, LOCAL_REPO_CONFIG):
        if candidate.exists():
            cfg = deep_merge(cfg, json.loads(candidate.read_text(encoding="utf-8")))
    if explicit_path:
        p = Path(explicit_path).expanduser().resolve()
        cfg = deep_merge(cfg, json.loads(p.read_text(encoding="utf-8")))
    return cfg


def cache_dir(cfg: dict[str, Any]) -> Path:
    d = Path(tempfile.gettempdir()) / cfg["cache"]["dir_name"]
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------------------
# HTTP Layer (`httpx` preferred, stdlib `urllib` fallback)
# ---------------------------------------------------------------------------


class UnsafeTargetError(Exception):
    """Raised when a URL (or a redirect hop) points at a non-public IP address."""


_NET_CACHE: dict[tuple[str, ...], tuple[Any, ...]] = {}


def _allowed_nets(cfg: dict[str, Any] | None) -> tuple[Any, ...]:
    """CIDRs exempt from the non-public check (config: http.allowed_private_cidrs).

    Default exempts 198.18.0.0/15 (RFC 2544): Clash / Mihomo / Surge / sing-box TUN `fake-ip`
    mode answers every DNS query from this range. Python reports it as non-global, which
    would otherwise make every draw fail behind such a proxy.
    """
    cidrs = tuple((cfg or {}).get("http", {}).get("allowed_private_cidrs", ["198.18.0.0/15"]))
    if cidrs not in _NET_CACHE:
        _NET_CACHE[cidrs] = tuple(ipaddress.ip_network(c, strict=False) for c in cidrs)
    return _NET_CACHE[cidrs]


def ip_is_allowed(raw_ip: str, cfg: dict[str, Any] | None = None) -> bool:
    try:
        ip = ipaddress.ip_address(raw_ip.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if any(ip.version == n.version and ip in n for n in _allowed_nets(cfg)):
        return True
    return ip.is_global and not ip.is_multicast


def resolve_allowed_ip(host: str, cfg: dict[str, Any] | None = None) -> str:
    """Resolves `host` once and returns the first allowed address (raises UnsafeTargetError if none).

    Random CT-log / Tranco domains can resolve to 127.0.0.1, RFC 1918 ranges, link-local
    cloud metadata (169.254.169.254), etc. Fetching those would probe the user's own network.
    """
    host = (host or "").strip("[]")
    if not host:
        raise UnsafeTargetError("Empty host")
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError, OSError) as exc:
        raise UnsafeTargetError(f"Cannot resolve {host}: {exc}") from exc
    for info in infos:
        addr = str(info[4][0])
        if ip_is_allowed(addr, cfg):
            return addr
    raise UnsafeTargetError(f"Refusing non-public target: {host}")


def host_is_public(host: str, cfg: dict[str, Any] | None = None) -> bool:
    try:
        resolve_allowed_ip(host, cfg)
        return True
    except UnsafeTargetError:
        return False


def assert_public_url(url: str, cfg: dict[str, Any] | None = None) -> str:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise UnsafeTargetError(f"Unsupported scheme: {url}")
    return resolve_allowed_ip(parts.hostname or "", cfg)


def github_auth_headers(url: str) -> dict[str, str]:
    """Adds GITHUB_TOKEN / GH_TOKEN only for api.github.com (raises the 10 req/min anonymous search limit)."""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if host == "api.github.com" and token:
        return {"Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2022-11-28"}
    return {}


def is_proxied(url: str, *, env_only: bool) -> bool:
    """Whether this request will go through an HTTP/SOCKS proxy.

    Mirrors each client's own rules: httpx (`trust_env`) reads only HTTP(S)_PROXY / ALL_PROXY /
    NO_PROXY env vars (`env_only=True`); urllib also reads the Windows / macOS system proxy settings.
    """
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    proxies = urllib.request.getproxies_environment() if env_only else urllib.request.getproxies()
    if not (proxies.get(parts.scheme) or proxies.get("all")):
        return False
    try:
        bypass = urllib.request.proxy_bypass_environment(host, proxies) if env_only else urllib.request.proxy_bypass(host)
    except Exception:
        bypass = False
    return not bypass


def check_proxied_target(url: str, cfg: dict[str, Any]) -> None:
    """Best-effort guard when a proxy (not us) will resolve and connect.

    We can't pin an IP here: pinning would send `CONNECT <ip>:443`, bypassing the proxy's remote
    DNS and domain-based routing rules (and in regions with DNS poisoning, the local answer may
    be bogus or missing altogether). So a local resolution failure is allowed through (the proxy
    resolves it), but if the local answer is *only* non-public addresses, it's still refused.
    """
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise UnsafeTargetError(f"Unsupported scheme: {url}")
    host = (parts.hostname or "").strip("[]")
    try:
        addrs = [str(i[4][0]) for i in socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)]
    except (socket.gaierror, UnicodeError, OSError):
        return
    if addrs and not any(ip_is_allowed(a, cfg) for a in addrs):
        raise UnsafeTargetError(f"Refusing non-public target: {url}")


def _guard_stdlib_url(url: str, cfg: dict[str, Any]) -> None:
    if is_proxied(url, env_only=False):
        check_proxied_target(url, cfg)
    else:
        assert_public_url(url, cfg)


def _guarded_redirect_handler(cfg: dict[str, Any]) -> urllib.request.HTTPRedirectHandler:
    class _Handler(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
            _guard_stdlib_url(newurl, cfg)
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    return _Handler()


def http_fetch_bytes(
    url: str,
    cfg: dict[str, Any],
    *,
    timeout: float | None = None,
    accept: str = "*/*",
    browser_ua: bool = False,
    max_bytes: int | None = None,
    guard_private: bool = False,
) -> tuple[int, str, str, bytes]:
    """Returns (status_code, final_url, content_type, body_bytes).

    With `guard_private=True` (and config `http.block_private_targets`):
    - Direct hops: resolved exactly once, checked, and the connection is pinned to that IP (TLS
      still verified against the real hostname via SNI). No DNS-rebinding window, no double lookup.
    - Proxied hops (HTTP(S)_PROXY / ALL_PROXY): sent by hostname so the proxy keeps its remote DNS
      and rule-based routing; only a best-effort local check applies (see `check_proxied_target`).
    TUN / fake-ip mode isn't a "proxy" here: it's handled via `http.allowed_private_cidrs`.
    """
    hcfg = cfg["http"]
    tout = timeout if timeout is not None else float(hcfg["timeout_sec"])
    wall_limit = tout * 2  # httpx timeouts are per-operation; also bound total wall time per hop
    base_headers = {
        "User-Agent": hcfg["browser_user_agent"] if browser_ua else hcfg["user_agent"],
        "Accept": accept,
        "Accept-Language": hcfg["accept_language"],
    }
    cap = max_bytes or int(hcfg["max_response_bytes"])
    follow = bool(hcfg["follow_redirects"])
    max_hops = int(hcfg.get("max_redirects", 8))
    guard = guard_private and bool(hcfg.get("block_private_targets", True))

    if httpx is not None:
        current = url
        for _ in range(max_hops + 1):
            target = httpx.URL(current)
            if target.scheme not in ("http", "https"):
                raise UnsafeTargetError(f"Unsupported scheme: {current}")
            headers = {**base_headers, **github_auth_headers(current)}
            extensions: dict[str, Any] = {}
            pinned = False
            if guard and is_proxied(current, env_only=True):
                check_proxied_target(current, cfg)
            elif guard:
                pinned = True
                pinned_ip = resolve_allowed_ip(target.host, cfg)
                headers["Host"] = target.netloc.decode("ascii")
                if target.scheme == "https":
                    extensions["sni_hostname"] = target.host
                target = target.copy_with(host=pinned_ip)
            started = time.monotonic()
            # Fresh client per hop: pooled connections are keyed by IP, so reuse could carry one
            # hostname's TLS session over to a different hostname behind the same IP.
            # A pinned hop was already judged "direct" (NO_PROXY match by hostname); disable env proxies so
            # httpx doesn't re-match NO_PROXY against the IP literal and send it via the proxy anyway.
            with httpx.Client(follow_redirects=False, timeout=tout, trust_env=not pinned) as client:
                with client.stream("GET", target, headers=headers, extensions=extensions) as resp:
                    location = resp.headers.get("location")
                    if follow and resp.is_redirect and location:
                        current = urllib.parse.urljoin(current, location)
                        continue
                    chunks: list[bytes] = []
                    total = 0
                    for chunk in resp.iter_bytes():
                        chunks.append(chunk)
                        total += len(chunk)
                        if total >= cap:
                            break
                        if time.monotonic() - started > wall_limit:
                            raise TimeoutError(f"Body read exceeded {wall_limit:.0f}s: {current}")
                    return (resp.status_code, current, resp.headers.get("content-type", ""), b"".join(chunks))
        raise RuntimeError(f"Too many redirects: {url}")

    # stdlib fallback: check-then-connect (no IP pinning available in urllib).
    if guard:
        _guard_stdlib_url(url, cfg)
    handlers = [_guarded_redirect_handler(cfg)] if guard else []
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={**base_headers, **github_auth_headers(url)})
    with opener.open(req, timeout=tout) as resp:
        return (
            resp.status,
            resp.url,
            resp.headers.get("Content-Type", ""),
            resp.read(cap),
        )


def http_get(url: str, cfg: dict[str, Any], *, timeout: float | None = None, accept: str = "*/*") -> bytes:
    _, _, _, data = http_fetch_bytes(url, cfg, timeout=timeout, accept=accept, max_bytes=25_000_000)
    return data


# ---------------------------------------------------------------------------
# Upstream Warninglists + Public Suffix List + Trafilatura Filter Engine
# ---------------------------------------------------------------------------


class FilterEngine:
    """Config-driven filter engine backed by tldextract (PSL), MISP/DNS lists, and Trafilatura."""

    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.dcfg = cfg["domain_filter"]
        self.ccfg = cfg["content_filter"]
        self._cdir = cache_dir(cfg)
        self._ttl = int(cfg["cache"]["ttl_sec"])

        self._psl = (
            tldextract.TLDExtract(
                include_psl_private_domains=bool(self.dcfg.get("reject_psl_private_domains", True)),
                cache_dir=str(self._cdir / "tldextract"),
            )
            if tldextract is not None and self.dcfg.get("use_public_suffix_list", True)
            else None
        )

        self._lock = threading.Lock()
        self._lists_loaded = False
        self.parking_markers: set[str] = set()
        self.blocked_domains: set[str] = {d.lower() for d in self.dcfg.get("extra_blocked_domains", [])}
        self.blocked_suffixes: tuple[str, ...] = tuple(s.lower() for s in self.dcfg.get("extra_blocked_suffixes", []))
        self.big_tech_top10k: set[str] = set()

    def ensure_upstream_lists(self) -> None:
        if self._lists_loaded:
            return
        with self._lock:
            if self._lists_loaded:
                return
            dyn_suffixes = list(self.blocked_suffixes)

            for entry in self.dcfg.get("upstream_lists", []):
                if not entry.get("enabled", True):
                    continue
                items = self._load_upstream_list(entry)
                role = entry.get("role", "blocked_domain")
                if role == "parking_marker":
                    self.parking_markers.update(x.lstrip(".").lower() for x in items if x)
                elif role == "blocked_suffix":
                    dyn_suffixes.extend(x.lower() if x.startswith(".") else f".{x.lower()}" for x in items if x)
                elif role == "big_tech_top10k":
                    self.big_tech_top10k.update(x.lstrip(".").lower() for x in items if x)
                else:
                    self.blocked_domains.update(x.lstrip(".").lower() for x in items if x)

            self.blocked_suffixes = tuple(dict.fromkeys(dyn_suffixes))
            self._lists_loaded = True

    def _load_upstream_list(self, entry: dict[str, Any]) -> list[str]:
        list_id = re.sub(r"[^a-zA-Z0-9_-]", "_", entry["id"])
        cache_file = self._cdir / f"upstream_{list_id}.json"
        if cache_file.exists() and (time.time() - cache_file.stat().st_mtime) < self._ttl:
            try:
                return json.loads(cache_file.read_text(encoding="utf-8"))
            except Exception:
                pass

        try:
            raw = http_get(entry["url"], self.cfg, timeout=8.0).decode("utf-8", errors="ignore")
            fmt = entry.get("format", "domains_txt")
            parsed: list[str] = []
            if fmt == "misp_json":
                parsed = [str(x).strip().lower() for x in json.loads(raw).get("list", []) if x]
            else:
                # Supports plain domain lists, Adblock/wildcard lists, and /etc/hosts format
                for line in raw.splitlines():
                    s = line.strip().lower()
                    if not s or s.startswith(("#", "!", "[")):
                        continue
                    if s.startswith(("0.0.0.0 ", "127.0.0.1 ")):
                        parts = s.split()
                        s = parts[1] if len(parts) > 1 else ""
                    s = s.lstrip("*.")
                    if s and "." in s:
                        parsed.append(s)
            cache_file.write_text(json.dumps(parsed), encoding="utf-8")
            return parsed
        except Exception:
            return []

    def is_clean_domain(self, raw_domain: str, *, use_upstream: bool = True) -> bool:
        """Validates a candidate domain using Mozilla PSL (`tldextract`) + configured upstream lists."""
        if use_upstream:
            self.ensure_upstream_lists()

        d = raw_domain.lower().strip().strip(".")
        if d.startswith("*."):
            d = d[2:]
        if self.dcfg.get("reject_punycode", True) and "xn--" in d:
            return False

        allowed_subs = set(self.dcfg.get("allowed_subdomains", ["", "www"]))
        blocked_tlds = set(self.dcfg.get("blocked_tlds", []))

        if self._psl is not None:
            ext = self._psl(d)
            if not ext.domain or not ext.suffix:
                return False
            if self.dcfg.get("reject_psl_private_domains", True) and ext.is_private:
                return False
            if ext.subdomain not in allowed_subs:
                return False
            sld = ext.domain
            tld_tail = ext.suffix.rsplit(".", 1)[-1]
            apex = f"{ext.domain}.{ext.suffix}"
        else:
            if d.startswith("www."):
                d = d[4:]
            parts = d.split(".")
            if len(parts) != 2:
                return False
            sld, tld_tail, apex = parts[0], parts[1], d

        if tld_tail in blocked_tlds:
            return False
        if apex in self.blocked_domains or apex in self.parking_markers:
            return False
        if self.dcfg.get("skip_big_tech_top10k", True) and apex in self.big_tech_top10k:
            return False
        if self.blocked_suffixes and apex.endswith(self.blocked_suffixes):
            return False

        min_len = int(self.dcfg.get("min_label_length", 4))
        max_len = int(self.dcfg.get("max_label_length", 28))
        if not (min_len <= len(sld) <= max_len):
            return False
        if sum(c.isdigit() for c in sld) > int(self.dcfg.get("max_digits_in_label", 2)):
            return False

        letters = [c for c in sld if c.isalpha()]
        if len(letters) < min_len:
            return False
        v_ratio = sum(c in "aeiouy" for c in letters) / len(letters)
        if not (float(self.dcfg.get("vowel_ratio_min", 0.2)) <= v_ratio <= float(self.dcfg.get("vowel_ratio_max", 0.85))):
            return False

        max_cons = int(self.dcfg.get("max_consecutive_consonants", 4))
        if max_cons > 0 and re.search(rf"[bcdfghjklmnpqrstvwxz]{{{max_cons + 1},}}", sld):
            return False

        return True

    def registrable_domain(self, host: str) -> str:
        """eTLD+1 via Mozilla PSL (ICANN section), e.g. ww25.sedoparking.com -> sedoparking.com."""
        host = host.lower().strip(".")
        if tldextract is not None:
            if not hasattr(self, "_psl_icann"):
                self._psl_icann = tldextract.TLDExtract(
                    include_psl_private_domains=False, cache_dir=str(self._cdir / "tldextract")
                )
            ext = self._psl_icann(host)
            if ext.domain and ext.suffix:
                return f"{ext.domain}.{ext.suffix}"
        parts = host.split(".")
        return ".".join(parts[-2:]) if len(parts) >= 2 else host

    def verify_and_extract(self, url: str, *, min_chars_override: int | None = None) -> dict[str, Any] | None:
        """Fetches `url`, checks MISP parking markers, and extracts clean main content via Trafilatura."""
        self.ensure_upstream_lists()
        hcfg = self.cfg["http"]
        allowed_codes = set(hcfg.get("allowed_status_codes", [200]))
        allowed_ctypes = tuple(c.lower() for c in hcfg.get("allowed_content_types", ["text/html"]))

        try:
            status, final_url, ctype, raw_bytes = http_fetch_bytes(
                url,
                self.cfg,
                timeout=float(hcfg.get("verify_timeout_sec", 6.0)),
                accept="text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
                browser_ua=True,
                guard_private=True,
            )
        except Exception:
            return None

        if status not in allowed_codes:
            return None
        ctype_low = ctype.lower()
        if not any(ct in ctype_low for ct in allowed_ctypes):
            return None

        final_host = (urllib.parse.urlparse(final_url).hostname or "").lower()
        if final_host:
            # Check both the exact host and its PSL registrable domain, so parked-domain landers
            # like ww25.sedoparking.com / lander.bodis.com match list entries sedoparking.com / bodis.com.
            names = {final_host.removeprefix("www."), self.registrable_domain(final_host)}
            if names & (self.parking_markers | self.blocked_domains):
                return None
            if self.dcfg.get("skip_big_tech_top10k", True) and names & self.big_tech_top10k:
                return None
            if self.blocked_suffixes and any(n.endswith(self.blocked_suffixes) for n in names):
                return None

        page_html = decode_html(raw_bytes, ctype)

        head_lower = page_html[:20_000].lower()
        if self.ccfg.get("check_parking_markers_in_html", True) and self.parking_markers:
            if any(marker in head_lower for marker in self.parking_markers):
                return None

        for phrase in self.ccfg.get("blocked_content_phrases", []):
            if phrase.lower() in head_lower:
                return None

        min_chars = min_chars_override if min_chars_override is not None else int(self.ccfg.get("min_extracted_chars", 260))
        title_cap = int(self.ccfg.get("title_max_chars", 180))
        sum_cap = int(self.ccfg.get("summary_max_chars", 240))
        blocked_titles = {t.lower() for t in self.ccfg.get("blocked_exact_titles", [])}

        # Primary: Trafilatura main-content & metadata extraction
        if trafilatura is not None and self.ccfg.get("extractor", "trafilatura") == "trafilatura":
            doc = trafilatura.bare_extraction(
                page_html,
                url=final_url,
                favor_precision=bool(self.ccfg.get("favor_precision", True)),
                include_comments=bool(self.ccfg.get("include_comments", False)),
                include_tables=bool(self.ccfg.get("include_tables", False)),
                target_language=self.ccfg.get("target_language") or None,
                with_metadata=True,
            )
            if not doc:
                return None
            meta = doc.as_dict() if hasattr(doc, "as_dict") else doc
            text = (meta.get("text") or "").strip()
            if len(text) < min_chars:
                return None
            title = clean_text(meta.get("title") or meta.get("sitename"), title_cap)
            if not title or title.lower() in blocked_titles:
                return None
            summary = clean_text(meta.get("description") or text, sum_cap)
            return {
                "url": final_url,
                "requested_url": url,
                "title": title,
                "summary": summary,
                "language": meta.get("language"),
                "verified": True,
            }

        # Graceful stdlib fallback if trafilatura is not installed
        title_m = re.search(r"<title[^>]*>(.*?)</title>", page_html, re.I | re.S)
        title = clean_text(title_m.group(1), title_cap) if title_m else ""
        if not title or title.lower() in blocked_titles:
            return None
        stripped = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", page_html, flags=re.I | re.S)
        visible = clean_text(stripped, 4000)
        if len(visible) < min_chars:
            return None
        return {
            "url": final_url,
            "requested_url": url,
            "title": title,
            "summary": clean_text(visible, sum_cap),
            "verified": True,
        }

    def first_verified_batch(self, urls: list[str], *, min_chars_override: int | None = None) -> dict[str, Any] | None:
        """Order-preserving rejection sampling: probe concurrently, accept the first pass *by list index*.

        The list is CSPRNG-shuffled, so "first passing candidate in shuffled order" is uniformly
        distributed over all candidates that would pass. That's the same distribution as verifying
        everything and picking at random, and response speed has no influence: if u_1 is slow but
        passes, we wait for it even if u_2 answered instantly. We also stop as soon as the answer
        is decided, instead of waiting for dead IPs to time out.

        Workers are daemon threads, so a hung DNS lookup (getaddrinfo has no timeout) never
        blocks interpreter exit the way ThreadPoolExecutor's atexit join would.
        """
        if not urls:
            return None
        order = list(urls)
        RNG.shuffle(order)  # defensive: callers already shuffle, but correctness must not depend on it

        hcfg = self.cfg["http"]
        workers = min(len(order), int(hcfg.get("max_concurrency", 8)))
        rounds = -(-len(order) // workers)
        deadline = time.monotonic() + float(hcfg.get("verify_timeout_sec", 6.0)) * 2 * rounds + 2.0

        results: list[dict[str, Any] | None] = [None] * len(order)
        done = [threading.Event() for _ in order]
        stop = threading.Event()
        next_idx = iter(range(len(order)))
        idx_lock = threading.Lock()

        def worker() -> None:
            while not stop.is_set():
                with idx_lock:
                    i = next(next_idx, None)
                if i is None:
                    return
                try:
                    results[i] = self.verify_and_extract(order[i], min_chars_override=min_chars_override)
                except Exception:
                    results[i] = None
                finally:
                    done[i].set()

        for _ in range(workers):
            threading.Thread(target=worker, daemon=True).start()

        try:
            for i in range(len(order)):
                # Same shared deadline for every candidate; a candidate not finished by then counts as failed.
                if not done[i].wait(timeout=max(0.0, deadline - time.monotonic())):
                    continue
                if results[i]:
                    return results[i]
        finally:
            stop.set()  # idle workers stop picking up new candidates
        return None


# ---------------------------------------------------------------------------
# Helpers & Pool Samplers
# ---------------------------------------------------------------------------


def clean_text(raw: str | None, max_len: int = 240) -> str:
    if not raw:
        return ""
    unescaped = html.unescape(str(raw))
    stripped = re.sub(r"<[^>]+>", " ", unescaped)
    compact = re.sub(r"\s+", " ", stripped).strip()
    if len(compact) > max_len:
        return compact[: max_len - 1].rstrip() + "…"
    return compact


def decode_html(raw_bytes: bytes, content_type: str) -> str:
    """Charset priority: HTTP Content-Type header > BOM > <meta charset> in first 4 KB > UTF-8."""
    candidates: list[str] = []
    hdr_m = re.search(r"charset=[\"']?([a-zA-Z0-9_.:-]+)", content_type or "", re.I)
    if hdr_m:
        candidates.append(hdr_m.group(1))
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        candidates.append("utf-8-sig")
    elif raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        candidates.append("utf-16")
    meta_m = re.search(rb"<meta[^>]+charset=[\"']?([a-zA-Z0-9_.:-]+)", raw_bytes[:4096], re.I)
    if meta_m:
        candidates.append(meta_m.group(1).decode("ascii", "ignore"))
    candidates.append("utf-8")
    for enc in candidates:
        try:
            return raw_bytes.decode(enc, errors="replace")
        except LookupError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def parse_feed_bytes(data: bytes, cfg: dict[str, Any]) -> list[dict[str, str]]:
    title_cap = int(cfg["content_filter"].get("title_max_chars", 180))
    sum_cap = int(cfg["content_filter"].get("summary_max_chars", 240))
    root = ET.fromstring(data)
    items: list[dict[str, str]] = []

    for elem in root.iter():
        if local_tag(elem.tag) not in ("item", "entry"):
            continue
        title = link = summary = comments = ""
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
                "title": clean_text(title, title_cap) or link,
                "url": link,
                "summary": clean_text(summary, sum_cap),
            }
            if comments and comments != link:
                entry["discussion_url"] = comments
            items.append(entry)
    return items


def draw_from_feed(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    entries = parse_feed_bytes(http_get(source["url"], engine.cfg), engine.cfg)
    if not entries:
        raise RuntimeError(f"Empty feed: {source['url']}")
    RNG.shuffle(entries)
    for pick in entries[:6]:
        if verify:
            live = engine.verify_and_extract(pick["url"], min_chars_override=160)
            if not live:
                continue
            pick["url"] = live["url"]
            pick["verified"] = True
            if not pick.get("title") or pick["title"] == pick.get("url"):
                pick["title"] = live["title"]
        return {"source_id": source["id"], "source_name": source["name"], **pick}
    raise RuntimeError(f"No live verified entries in feed: {source['url']}")


def draw_from_hackernews(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    scfg = engine.cfg["samplers"]["hackernews"]
    bucket = RNG.choice(scfg["buckets"])
    base = source["url"].rstrip("/")
    ids: list[int] = json.loads(http_get(f"{base}/{bucket}.json", engine.cfg))
    limit = int(scfg["max_rank_new"] if bucket == "newstories" else scfg["max_rank_default"])
    ids = ids[:limit]

    for _ in range(6):
        story_id = RNG.choice(ids)
        item = json.loads(http_get(f"{base}/item/{story_id}.json", engine.cfg))
        if not item or item.get("dead") or item.get("deleted"):
            continue
        hn_url = f"https://news.ycombinator.com/item?id={story_id}"
        target_url = item.get("url") or hn_url
        if verify and target_url != hn_url:
            if not engine.verify_and_extract(target_url, min_chars_override=140):
                continue
        score = item.get("score", 0)
        descendants = item.get("descendants", 0)
        return {
            "source_id": source["id"],
            "source_name": f"Hacker News ({bucket.replace('stories', '')})",
            "title": clean_text(item.get("title"), 180),
            "url": target_url,
            "discussion_url": hn_url,
            "summary": clean_text(item.get("text"), 220)
            or f"HN {score} pts · {descendants} comments · by {item.get('by', 'unknown')}",
        }
    raise RuntimeError("Failed to sample active Hacker News item")


def draw_from_github_recent(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    scfg = engine.cfg["samplers"]["github_recent"]
    since = (dt.date.today() - dt.timedelta(days=int(scfg["days_back"]))).isoformat()
    page = RNG.randint(1, int(scfg["max_page"]))
    q = urllib.parse.quote(f"created:>{since} stars:>{int(scfg['min_stars'])}")
    url = f"{source['url']}?q={q}&sort=stars&order=desc&per_page={int(scfg['per_page'])}&page={page}"
    data = json.loads(http_get(url, engine.cfg, accept="application/vnd.github+json"))
    repos = data.get("items") or []
    if not repos:
        raise RuntimeError("No recent GitHub repositories returned")
    repo = RNG.choice(repos)
    lang = repo.get("language") or "Unknown"
    stars = repo.get("stargazers_count", 0)
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": f"{repo['full_name']} (★ {stars} · {lang})",
        "url": repo["html_url"],
        "summary": clean_text(repo.get("description"), 220) or "Newly created breakout open-source repository.",
        "verified": True,
    }


def draw_from_stumbleupon_awesome(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    listing = json.loads(http_get(source["url"], engine.cfg, accept="application/vnd.github+json"))
    txt_files = [
        f for f in listing if isinstance(f, dict) and f.get("name", "").endswith(".txt") and f.get("size", 0) > 64
    ]
    if not txt_files:
        raise RuntimeError("No StumbleUponAwesome topic lists found")

    # Fairness: weight each topic file by its byte size (≈ number of URLs it holds), so every
    # curated site has roughly equal odds. Uniform-by-file made sites in tiny lists far likelier.
    weights = [int(f.get("size", 0)) for f in txt_files]
    for _ in range(4):
        chosen_file = RNG.choices(txt_files, weights=weights, k=1)[0]
        topic = chosen_file["name"].removesuffix(".txt")
        raw_txt = http_get(chosen_file["download_url"], engine.cfg).decode("utf-8", errors="replace")
        rows = [line.strip() for line in raw_txt.splitlines() if line.strip().startswith("http")]
        if not rows:
            continue
        RNG.shuffle(rows)
        if verify:
            urls = [r.split(",", 1)[0].strip() for r in rows[:10]]
            live = engine.first_verified_batch(urls, min_chars_override=180)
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
        parts = [p.strip() for p in rows[0].split(",")]
        return {
            "source_id": source["id"],
            "source_name": f"StumbleUponAwesome · {topic}",
            "title": f"{parts[1] if len(parts) > 1 and parts[1] else parts[0]} ({topic})",
            "url": parts[0],
            "summary": f"Curated site drawn from the Awesome '{topic}' list.",
        }
    raise RuntimeError("Could not draw live URL from StumbleUponAwesome")


def draw_from_marginalia(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    page_html = http_get(source["url"], engine.cfg).decode("utf-8", errors="replace")
    candidates = re.findall(r'href="(https?://[^"#\s]+)"', page_html)
    blocked = tuple(engine.cfg["samplers"]["marginalia"]["excluded_hosts"])
    external = list({u for u in candidates if not any(b in u for b in blocked)})
    if not external:
        raise RuntimeError("No external links found on Marginalia random explore")
    RNG.shuffle(external)
    if verify:
        live = engine.first_verified_batch(external[:8], min_chars_override=200)
        if live:
            return {"source_id": source["id"], "source_name": source["name"], **live}
    return {
        "source_id": source["id"],
        "source_name": source["name"],
        "title": f"Marginalia Small-Web Gem: {external[0]}",
        "url": external[0],
        "summary": "Text-oriented independent website surfaced by Marginalia Search.",
    }


def draw_from_wiby(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    cands: list[str] = []
    for _ in range(5 if verify else 1):
        _, _, _, raw_b = http_fetch_bytes(source["url"], engine.cfg, timeout=6.0, browser_ua=True)
        m = re.search(r"URL=(https?://[^\"'\s>]+)", raw_b.decode("utf-8", errors="replace"), re.I)
        if m:
            cands.append(m.group(1).strip())
    if not cands:
        raise RuntimeError("Wiby /surprise/ returned no target URL")
    if verify:
        live = engine.first_verified_batch(cands, min_chars_override=160)
        if not live:
            raise RuntimeError("Wiby candidates did not pass Trafilatura content filter")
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


def draw_from_wikipedia(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    data = json.loads(http_get(source["url"], engine.cfg, accept="application/json"))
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


def draw_from_arxiv(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    scfg = engine.cfg["samplers"]["arxiv"]
    disciplines = list(source.get("disciplines") or scfg["default_disciplines"])
    RNG.shuffle(disciplines)
    for disc in disciplines[:2]:
        entries = parse_feed_bytes(http_get(f"{source['url'].rstrip('/')}/{disc}", engine.cfg), engine.cfg)
        if entries:
            return {"source_id": source["id"], "source_name": f"arXiv Today ({disc})", "verified": True, **RNG.choice(entries)}
    disc = disciplines[0]
    start = RNG.randint(0, int(scfg["fallback_max_start"]))
    api_url = (
        f"https://export.arxiv.org/api/query?search_query=cat:{disc}.*&sortBy=submittedDate"
        f"&sortOrder=descending&start={start}&max_results=20"
    )
    entries = parse_feed_bytes(http_get(api_url, engine.cfg), engine.cfg)
    if not entries:
        raise RuntimeError("arXiv returned no entries")
    return {"source_id": source["id"], "source_name": f"arXiv Recent ({disc})", "verified": True, **RNG.choice(entries)}


def draw_from_v2ex(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    mode = RNG.choice(["hot", "latest"])
    topics = json.loads(http_get(f"{source['url'].rstrip('/')}/{mode}.json", engine.cfg))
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
        "summary": f"[{replies} 条回复] {snippet}" if snippet else f"{node} 节点 · {replies} 条回复",
        "verified": True,
    }


def draw_from_ct_logs(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    scfg = engine.cfg["samplers"]["ct_log_roulette"]
    cdir = cache_dir(engine.cfg)
    ttl = int(engine.cfg["cache"]["ttl_sec"])
    log_cache = cdir / "ct_usable_logs_v3.json"

    logs: list[dict[str, str]] = []
    if log_cache.exists() and (time.time() - log_cache.stat().st_mtime) < ttl:
        try:
            logs = json.loads(log_cache.read_text(encoding="utf-8"))
        except Exception:
            logs = []

    if not logs:
        data = json.loads(http_get(source["url"], engine.cfg, timeout=8.0))
        substrings = tuple(scfg["preferred_log_substrings"])
        for op in data.get("operators", []):
            for lg in op.get("logs", []):
                u = lg.get("url", "")
                if "usable" in lg.get("state", {}) and any(sub in u for sub in substrings):
                    logs.append({"description": lg.get("description", u), "url": u.rstrip("/")})
        log_cache.write_text(json.dumps(logs), encoding="utf-8")

    RNG.shuffle(logs)
    active_log: dict[str, str] | None = None
    tree_size = 0
    min_ts = int(scfg["min_tree_size"])
    for lg in logs:
        try:
            sth = json.loads(http_get(f"{lg['url']}/ct/v1/get-sth", engine.cfg, timeout=5.0))
            ts = int(sth.get("tree_size", 0))
            if ts >= min_ts:
                active_log, tree_size = lg, ts
                break
        except Exception:
            continue

    if not active_log:
        raise RuntimeError("No active Certificate Transparency log reachable")

    engine.ensure_upstream_lists()
    window_low = max(0, tree_size - int(scfg["recent_window_leaves"]))
    span = int(scfg["entries_per_slice"]) - 1
    offsets = [RNG.randint(window_low, tree_size - span - 10) for _ in range(int(scfg["slices_per_draw"]))]

    def _fetch_slice(pos: int) -> list[str]:
        raw = http_get(f"{active_log['url']}/ct/v1/get-entries?start={pos}&end={pos + span}", engine.cfg, timeout=6.0)
        out: list[str] = []
        for e in json.loads(raw).get("entries", []):
            blob = base64.b64decode(e.get("leaf_input", "")) + base64.b64decode(e.get("extra_data", ""))
            for m in re.finditer(rb"\x82([\x04-\x32])([a-z0-9*.-]{4,50})", blob):
                d = m.group(2)[: m.group(1)[0]].decode("ascii", "ignore").lower().lstrip("*.")
                if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", d) and engine.is_clean_domain(d, use_upstream=False):
                    apex = d[4:] if d.startswith("www.") else d
                    out.append(apex)
        return out

    candidates: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(offsets)) as ex:
        for doms in ex.map(_fetch_slice, offsets):
            for d in doms:
                if d not in candidates and engine.is_clean_domain(d, use_upstream=True):
                    candidates.append(d)

    RNG.shuffle(candidates)
    batch_n = int(scfg["probe_batch_size"])
    hit = engine.first_verified_batch([f"https://{d}/" for d in candidates[:batch_n]])
    if not hit:
        raise RuntimeError(f"CT log sampled {len(candidates)} PSL-clean domains; none passed Trafilatura filter")

    log_short = active_log["description"].replace(" Log", "")
    return {
        "source_id": source["id"],
        "source_name": f"CT Log Roulette · {log_short} ({tree_size:,} certs)",
        "title": hit["title"],
        "url": hit["url"],
        "summary": f"[CA Certificate Log Live Hit] {hit['summary']}",
        "verified": True,
    }


def draw_from_tranco(source: dict[str, Any], engine: FilterEngine, verify: bool) -> dict[str, Any]:
    scfg = engine.cfg["samplers"]["tranco_roulette"]
    r_min, r_max = int(scfg["rank_min"]), int(scfg["rank_max"])
    dl_limit = max(r_max, int(scfg["download_limit"]))
    cache_file = cache_dir(engine.cfg) / f"tranco_{r_min}_{r_max}.txt"
    ttl = int(engine.cfg["cache"]["ttl_sec"])

    pool: list[tuple[int, str]] = []
    if cache_file.exists() and (time.time() - cache_file.stat().st_mtime) < ttl:
        for ln in cache_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            rk, sep, dom = ln.partition(",")
            if sep and rk.isdigit():
                pool.append((int(rk), dom))

    if not pool:
        engine.ensure_upstream_lists()
        meta = json.loads(http_get(source["url"], engine.cfg, timeout=8.0))
        dl_prefix = meta["download"].rsplit("/", 1)[0]
        raw_csv = http_get(f"{dl_prefix}/{dl_limit}", engine.cfg, timeout=15.0).decode("utf-8", errors="ignore")
        lines_to_save: list[str] = []
        for ln in raw_csv.splitlines():
            rk_s, sep, dom = ln.strip().partition(",")
            if not (sep and rk_s.isdigit()):
                continue
            rk = int(rk_s)
            if r_min <= rk <= r_max and engine.is_clean_domain(dom, use_upstream=True):
                pool.append((rk, dom))
                lines_to_save.append(f"{rk},{dom}")
        cache_file.write_text("\n".join(lines_to_save), encoding="utf-8")

    sampled = RNG.sample(pool, k=min(int(scfg["probe_batch_size"]), len(pool)))
    rank_by_dom = {dom: rk for rk, dom in sampled}
    hit = engine.first_verified_batch([f"https://{dom}/" for _, dom in sampled])
    if not hit:
        raise RuntimeError("Tranco sampled domains did not pass Trafilatura filter")

    # Exact lookup by the URL we actually probed (pre-redirect), not substring-matching the final host.
    probed_host = (urllib.parse.urlparse(hit.get("requested_url", hit["url"])).hostname or "").lower()
    matched_rank = rank_by_dom.get(probed_host)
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


def draw_one_from_pool(pool_key: str, pool_cfg: dict[str, Any], engine: FilterEngine, verify_mode: str) -> dict[str, Any]:
    sources = list(pool_cfg.get("sources") or [])
    RNG.shuffle(sources)
    auto_types = set(engine.cfg["samplers"].get("auto_verify_types", []))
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
            do_verify = stype in auto_types

        try:
            result = handler(src, engine, do_verify)
            result["pool"] = pool_key
            result["pool_title"] = pool_cfg["title"]
            return result
        except Exception as exc:
            last_err = exc
            continue
    raise RuntimeError(f"All sources in pool '{pool_key}' failed (last error: {last_err})")


def main() -> int:
    parser = argparse.ArgumentParser(description="Config-driven true-random internet serendipity sampler & filter.")
    parser.add_argument("--count", "-n", type=int, default=3, help="Number of picks to draw (default: 3)")
    parser.add_argument("--pool", "-p", type=str, default="all", help="Comma-separated pool names or 'all'")
    parser.add_argument("--config", "-c", type=str, default=None, help="Path to custom JSON config override file")
    parser.add_argument("--sources", "-s", type=str, default=None, help="Path to custom sources.json file")
    parser.add_argument("--verify", action="store_true", help="Force Trafilatura + MISP live check on every pool")
    parser.add_argument("--no-verify", action="store_true", help="Skip live HTTP verification on curated pools")
    parser.add_argument("--dump-config", action="store_true", help="Print effective merged configuration and exit")
    parser.add_argument("--list-pools", action="store_true", help="List available pools and sources")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args()

    cfg = load_config(args.config)
    if args.dump_config:
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        return 0

    sources_path = Path(args.sources).expanduser().resolve() if args.sources else DEFAULT_SOURCES_FILE
    pools: dict[str, Any] = json.loads(sources_path.read_text(encoding="utf-8"))["pools"]

    if args.list_pools:
        for key, pcfg in pools.items():
            print(f"- {key}: {pcfg['title']}")
            for s in pcfg["sources"]:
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

    engine = FilterEngine(cfg)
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
            pool_exec.submit(draw_one_from_pool, pkey, pools[pkey], engine, verify_mode): idx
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

    stack_info = {
        "http": "httpx" if httpx else "urllib",
        "psl": "tldextract (Mozilla PSL)" if tldextract else "stdlib",
        "extractor": "trafilatura" if trafilatura else "stdlib",
    }

    if args.json:
        print(
            json.dumps(
                {
                    "entropy": "secrets.SystemRandom (OS CSPRNG)",
                    "stack": stack_info,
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

    stack_label = " + ".join(stack_info.values())
    print(f"🎲 Luck of the Draw — {len(results)} Picks (CSPRNG · {stack_label})\n")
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
