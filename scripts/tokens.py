#!/usr/bin/env python3
"""BPE Tokenizer Vocabulary & Multilingual Lexical Collision Engine.

Turns real LLM tokenizer tables (`o200k_base` 200k BPE vocab / `cl100k_base`) and Wiktionary
editions into mathematically fair, CSPRNG-driven concept dice and cross-corpus collision samplers:

1. Surface-form deduplication (`NFKC` + `.strip()` + `.casefold()`):
   Raw BPE tables encode common English words 4–6 times (`"apple"`, `" apple"`, `"Apple"`,
   `" APPLE"`), while CJK / Arabic / Cyrillic morphemes often appear once. Deduplicating surface
   forms gives strictly 1 lottery ticket per distinct normalized token.
2. Whole-word & cross-script parity:
   Space-prefixed alphabetic tokens (`len >= 3`) and CJK/ideographic tokens (`len >= 1`) are kept
   on equal footing; `same_script_pair_prob` prevents minority scripts ($p_s$) from suffering
   quadratic $p_s^2$ extinction when colliding token pairs in monolingual search indexes, while
   still rolling `(1 - p)` wild cross-script / bilingual collisions.
3. Rank-free collision offsets:
   Matching documents are sampled uniformly across the result set (`sample=1&seed=...` on OpenAlex,
   `sample=1` on CrossRef, random `sroffset` on Wikipedia, random `start` on Internet Archive,
   random `page/slot` on HN Algolia) rather than taking BM25 rank #1.
"""

from __future__ import annotations

import base64
import json
import os
import threading
import time
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Any

_TOKEN_LOCK = threading.Lock()
_DECK_MEMO: dict[str, dict[str, Any]] = {}

# Built-in multilingual emergency fallback if a machine is completely offline without a cached .tiktoken
_OFFLINE_SEED_WORDS: list[tuple[int, str, str]] = [
    (101, "fermentation", "LATIN"), (102, "submarine", "LATIN"), (103, "rheology", "LATIN"),
    (104, "monastery", "LATIN"), (105, "oscillator", "LATIN"), (106, "cartography", "LATIN"),
    (107, "archipelago", "LATIN"), (108, "alchemy", "LATIN"), (109, "mycelium", "LATIN"),
    (110, "pendulum", "LATIN"), (111, "lichen", "LATIN"), (112, "typewriter", "LATIN"),
    (201, "花生", "CJK"), (202, "地震", "CJK"), (203, "修道院", "CJK"), (204, "琥珀", "CJK"),
    (205, "潮汐", "CJK"), (206, "算盘", "CJK"), (301, "маяк", "CYRILLIC"), (302, "степь", "CYRILLIC"),
    (401, "إسطرلاب", "ARABIC"), (402, "واحة", "ARABIC"), (501, "मानसून", "DEVANAGARI"),
    (601, "蜃気楼", "CJK"), (701, "달팽이", "HANGUL"), (801, "מבוך", "HEBREW"),
]

# Script -> candidate Wikipedia language editions with approximate article weights (in thousands)
SCRIPT_WIKI_EDITIONS: dict[str, list[tuple[str, int]]] = {
    "LATIN": [
        ("en", 7260), ("de", 3020), ("fr", 2690), ("es", 2040), ("it", 1920),
        ("pt", 1150), ("pl", 1660), ("nl", 2190), ("sv", 2610), ("id", 730),
        ("vi", 1295), ("tr", 640), ("cs", 570), ("fi", 595), ("hu", 560),
    ],
    "CJK": [("zh", 1566), ("ja", 1528)],
    "KANA": [("ja", 1528)],
    "HANGUL": [("ko", 710)],
    "CYRILLIC": [("ru", 2050), ("uk", 1380), ("sr", 710), ("bg", 305), ("kk", 240)],
    "ARABIC": [("ar", 1270), ("fa", 1040), ("ur", 220)],
    "DEVANAGARI": [("hi", 166), ("mr", 100), ("ne", 34)],
    "HEBREW": [("he", 380)],
    "GREEK": [("el", 250)],
    "BENGALI": [("bn", 170)],
    "GEORGIAN": [("ka", 182)],
    "TAMIL": [("ta", 175)],
    "THAI": [("th", 174)],
    "ARMENIAN": [("hy", 320)],
}

# Wiktionary editions with approximate entry weights (in thousands)
WIKTIONARY_EDITIONS: list[tuple[str, str, int]] = [
    ("en", "English Wiktionary", 8200),
    ("fr", "French Wiktionnaire", 6500),
    ("mg", "Malagasy Wiktionary", 5000),
    ("zh", "Chinese Wiktionary", 2100),
    ("ru", "Russian Wiktionary", 1400),
    ("de", "German Wiktionary", 1150),
    ("es", "Spanish Wikcionario", 950),
    ("sv", "Swedish Wiktionary", 950),
    ("el", "Greek Wiktionary", 860),
    ("pl", "Polish Wikisłownik", 820),
    ("nl", "Dutch WikiWoordenboek", 800),
    ("ku", "Kurdish Wiktionary", 750),
    ("it", "Italian Wikizionario", 600),
    ("fi", "Finnish Wikisanakirja", 550),
    ("ja", "Japanese Wiktionary", 460),
    ("tr", "Turkish Vikisözlük", 450),
    ("ta", "Tamil Wiktionary", 430),
    ("ko", "Korean Wiktionary", 400),
    ("vi", "Vietnamese Wiktionary", 350),
    ("pt", "Portuguese Wikcionário", 340),
    ("ar", "Arabic Wiktionary", 150),
    ("hi", "Hindi Wiktionary", 190),
]


def detect_script(text: str) -> str:
    """Classifies a token by its first alphabetic/ideographic character, or EMOJI_SYMBOL."""
    for ch in text:
        if ch.isalpha():
            name = unicodedata.name(ch, "OTHER")
            head = name.split(" ", 1)[0]
            if head in ("HIRAGANA", "KATAKANA"):
                return "KANA"
            if head == "CJK":
                return "CJK"
            return head
    for ch in text:
        cat = unicodedata.category(ch)
        if cat.startswith("S"):
            return "EMOJI_SYMBOL"
        if cat.startswith("N"):
            return "NUMERIC"
    return "PUNCT_OTHER"


def _parse_tiktoken_text(raw_text: str) -> dict[str, Any]:
    """Parses `.tiktoken` lines (`<base64> <rank>`) into raw, all-printable, and whole-word decks."""
    raw_entries: list[tuple[int, str, str]] = []
    all_dedup: dict[str, tuple[int, str, str]] = {}
    words_dedup: dict[str, tuple[int, str, str]] = {}

    for line in raw_text.splitlines():
        parts = line.strip().split()
        if len(parts) != 2:
            continue
        b64_s, rank_s = parts
        try:
            rank = int(rank_s)
            raw_b = base64.b64decode(b64_s)
        except Exception:
            continue

        try:
            decoded = raw_b.decode("utf-8")
            is_utf8 = True
        except UnicodeDecodeError:
            decoded = "0x" + raw_b.hex()
            is_utf8 = False

        raw_entries.append((rank, decoded, "RAW_BYTES" if not is_utf8 else detect_script(decoded)))
        if not is_utf8:
            continue

        had_leading_space = decoded.startswith(" ")
        norm = unicodedata.normalize("NFKC", decoded).strip()
        if not norm or len(norm) > 40:
            continue
        if any(unicodedata.category(c).startswith("C") for c in norm):
            continue

        script = detect_script(norm)
        fold_key = norm.casefold()

        # Prefer keeping space-prefixed / clean lowercase canonical form when deduplicating
        prev = all_dedup.get(fold_key)
        if prev is None or (had_leading_space and prev[0] > rank):
            all_dedup[fold_key] = (rank, norm, script)

        # Whole-word / standalone morpheme check for search-collision fairness:
        if all(c.isalpha() or unicodedata.category(c).startswith("M") for c in norm):
            is_word = (
                (script == "CJK" and len(norm) >= 1)
                or (script in ("KANA", "HANGUL", "THAI") and len(norm) >= 2)
                or (had_leading_space and len(norm) >= 3)
            )
            if is_word and fold_key not in words_dedup:
                words_dedup[fold_key] = (rank, norm, script)

    all_list = sorted(all_dedup.values(), key=lambda x: x[0])
    words_list = sorted(words_dedup.values(), key=lambda x: x[0])

    by_script_all: dict[str, list[tuple[int, str, str]]] = {}
    for item in all_list:
        by_script_all.setdefault(item[2], []).append(item)

    by_script_words: dict[str, list[tuple[int, str, str]]] = {}
    for item in words_list:
        by_script_words.setdefault(item[2], []).append(item)

    return {
        "raw_id": raw_entries,
        "all": all_list,
        "words": words_list,
        "by_script_all": by_script_all,
        "by_script_words": by_script_words,
    }


def load_token_deck(engine: Any) -> dict[str, Any]:
    """Loads (and caches on disk + memory) the BPE tokenizer vocabulary."""
    tcfg = engine.cfg["samplers"]["token_collision"]
    enc_name = re_sub_safe(tcfg.get("encoding_name", "o200k_base"))
    memo_key = f"{engine._cdir}::{enc_name}"
    if memo_key in _DECK_MEMO:
        return _DECK_MEMO[memo_key]

    with _TOKEN_LOCK:
        if memo_key in _DECK_MEMO:
            return _DECK_MEMO[memo_key]

        cdir: Path = engine._cdir
        raw_cache = cdir / f"tiktoken_{enc_name}.tiktoken"
        parsed_cache = cdir / f"tiktoken_parsed_{enc_name}_v1.json"
        ttl = int(tcfg.get("cache_ttl_sec", 2592000))
        dl_timeout = float(tcfg.get("download_timeout_sec", 90.0))

        # Fast-path: load pre-parsed deduplicated token deck (< 0.1s) when raw_id is not needed
        need_raw = getattr(engine, "_need_raw_tokens", False)
        if not need_raw and parsed_cache.exists() and (time.time() - parsed_cache.stat().st_mtime) < ttl:
            try:
                saved = json.loads(parsed_cache.read_text(encoding="utf-8"))
                all_l = [(int(r), str(t), str(s)) for r, t, s in saved["all"]]
                words_l = [(int(r), str(t), str(s)) for r, t, s in saved["words"]]
                by_all: dict[str, list[tuple[int, str, str]]] = {}
                for it in all_l:
                    by_all.setdefault(it[2], []).append(it)
                by_w: dict[str, list[tuple[int, str, str]]] = {}
                for it in words_l:
                    by_w.setdefault(it[2], []).append(it)
                deck = {
                    "encoding": str(saved.get("encoding") or enc_name),
                    "raw_id": all_l,
                    "all": all_l,
                    "words": words_l,
                    "by_script_all": by_all,
                    "by_script_words": by_w,
                }
                _DECK_MEMO[memo_key] = deck
                return deck
            except Exception:
                pass

        raw_text = ""
        source_label = enc_name
        if raw_cache.exists() and (time.time() - raw_cache.stat().st_mtime) < ttl:
            try:
                raw_text = raw_cache.read_text(encoding="utf-8")
            except Exception:
                raw_text = ""

        if not raw_text:
            urls = [tcfg.get("encoding_url"), tcfg.get("fallback_encoding_url")]
            for idx, u in enumerate([x for x in urls if x]):
                try:
                    raw_bytes = engine.http_get(u, engine.cfg, timeout=dl_timeout)
                    candidate = raw_bytes.decode("utf-8", errors="strict")
                    if len(candidate.splitlines()) > 10_000:
                        raw_text = candidate
                        if idx > 0:
                            source_label = f"{enc_name}-fallback"
                            engine.warnings.append(
                                f"primary tokenizer '{enc_name}' timed out; used fallback BPE table"
                            )
                        else:
                            try:
                                engine.write_atomic(raw_cache, raw_text)
                            except OSError:
                                pass
                        break
                except Exception:
                    continue

        if not raw_text and raw_cache.exists():
            try:
                raw_text = raw_cache.read_text(encoding="utf-8")
                engine.warnings.append(f"using stale cached tokenizer '{enc_name}'")
            except Exception:
                raw_text = ""

        if raw_text:
            deck = _parse_tiktoken_text(raw_text)
            deck["encoding"] = source_label
            try:
                engine.write_atomic(
                    parsed_cache,
                    json.dumps(
                        {"encoding": source_label, "all": deck["all"], "words": deck["words"]},
                        ensure_ascii=False,
                    ),
                )
            except OSError:
                pass
        else:
            engine.warnings.append("BPE tokenizer download unavailable; using built-in multilingual seed table")
            by_sc: dict[str, list[tuple[int, str, str]]] = {}
            for it in _OFFLINE_SEED_WORDS:
                by_sc.setdefault(it[2], []).append(it)
            deck = {
                "encoding": "offline-multilingual-seed",
                "raw_id": list(_OFFLINE_SEED_WORDS),
                "all": list(_OFFLINE_SEED_WORDS),
                "words": list(_OFFLINE_SEED_WORDS),
                "by_script_all": by_sc,
                "by_script_words": by_sc,
            }

        _DECK_MEMO[memo_key] = deck
        return deck


def re_sub_safe(val: str) -> str:
    return "".join(c if c.isalnum() or c in "_-" else "_" for c in str(val))


def draw_one_token(
    deck: dict[str, Any],
    rng: Any,
    *,
    scope: str = "all",
    balance: str = "uniform_token",
    force_script: str | None = None,
) -> tuple[int, str, str]:
    """Draws one (token_id, text, script) according to `scope` and `balance`."""
    if scope == "raw_id":
        return rng.choice(deck["raw_id"])

    by_script = deck["by_script_words"] if scope == "words" else deck["by_script_all"]
    flat = deck["words"] if scope == "words" else deck["all"]

    if force_script and by_script.get(force_script):
        return rng.choice(by_script[force_script])

    if balance == "uniform_script" and by_script:
        # Filter to scripts with at least 5 tokens so stray singletons don't take 1/20th of all draws
        viable = [sc for sc, items in by_script.items() if len(items) >= 5] or list(by_script.keys())
        chosen_sc = rng.choice(viable)
        return rng.choice(by_script[chosen_sc])

    return rng.choice(flat)


def draw_token_tuple(
    deck: dict[str, Any],
    rng: Any,
    *,
    arity: int = 2,
    scope: str = "all",
    balance: str = "uniform_token",
    same_script_prob: float = 0.0,
) -> list[dict[str, Any]]:
    """Draws `arity` distinct tokens without replacement."""
    arity = max(1, min(int(arity), 8))
    picked: list[tuple[int, str, str]] = []
    seen_texts: set[str] = set()

    first = draw_one_token(deck, rng, scope=scope, balance=balance)
    picked.append(first)
    seen_texts.add(first[1].casefold())

    for _ in range(arity - 1):
        for _attempt in range(20):
            force_sc = first[2] if (same_script_prob > 0 and rng.random() < same_script_prob) else None
            cand = draw_one_token(deck, rng, scope=scope, balance=balance, force_script=force_sc)
            if cand[1].casefold() not in seen_texts:
                picked.append(cand)
                seen_texts.add(cand[1].casefold())
                break

    return [{"token_id": tid, "token": txt, "script": sc} for tid, txt, sc in picked]


def roll_pure_tokens(
    engine: Any,
    rng: Any,
    *,
    count: int = 6,
    arity: int = 2,
    scope: str = "all",
    balance: str = "uniform_token",
) -> dict[str, Any]:
    """Standalone `--tokens` mode: pure hardware-random token synthesis from the 200k BPE table."""
    if scope == "raw_id":
        engine._need_raw_tokens = True
        _DECK_MEMO.clear()
    deck = load_token_deck(engine)
    vocab_size = len(deck["raw_id"] if scope == "raw_id" else (deck["words"] if scope == "words" else deck["all"]))
    scripts_map = deck["by_script_words"] if scope == "words" else deck["by_script_all"]
    combos = [
        draw_token_tuple(deck, rng, arity=arity, scope=scope, balance=balance, same_script_prob=0.0)
        for _ in range(max(1, min(count, 200)))
    ]
    return {
        "encoding": deck["encoding"],
        "scope": scope,
        "balance": balance,
        "vocab_size": vocab_size,
        "distinct_scripts": len(scripts_map),
        "arity": arity,
        "count": len(combos),
        "combinations": [
            {
                "n": idx,
                "label": " × ".join(f"{t['token']} (#{t['token_id']} · {t['script']})" for t in tup),
                "formula": " + ".join(t["token"] for t in tup),
                "tokens": tup,
            }
            for idx, tup in enumerate(combos, 1)
        ],
    }


# ---------------------------------------------------------------------------
# Live Pool Collision Samplers (`token-collision` pool)
# ---------------------------------------------------------------------------


def _pair_for_collision(engine: Any, rng: Any) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    deck = load_token_deck(engine)
    tcfg = engine.cfg["samplers"]["token_collision"]
    scope = str(tcfg.get("vocab_scope", "words"))
    balance = str(tcfg.get("token_balance", "uniform_token"))
    same_p = float(tcfg.get("same_script_pair_prob", 0.75))
    tup = draw_token_tuple(deck, rng, arity=2, scope=scope, balance=balance, same_script_prob=same_p)
    if len(tup) < 2:
        tup = tup * 2
    return tup[0], tup[1], deck


def _format_pair_tag(t1: dict[str, Any], t2: dict[str, Any]) -> str:
    return f"「{t1['token']}」(#{t1['token_id']} {t1['script']}) × 「{t2['token']}」(#{t2['token_id']} {t2['script']})"


def _pick_wiki_lang_for_script(script: str, rng: Any) -> str:
    choices = SCRIPT_WIKI_EDITIONS.get(script) or SCRIPT_WIKI_EDITIONS["LATIN"]
    langs = [c[0] for c in choices]
    weights = [c[1] for c in choices]
    return rng.choices(langs, weights=weights, k=1)[0]


def draw_bpe_wikipedia_collision(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Collides two CSPRNG BPE tokens across multilingual Wikipedia using a uniform `sroffset`."""
    rng = engine.rng
    tcfg = engine.cfg["samplers"]["token_collision"]
    if engine.verify_mode == "raw":
        t1, t2, deck = _pair_for_collision(engine, rng)
        lang = _pick_wiki_lang_for_script(t1["script"], rng)
        q = urllib.parse.quote(f'"{t1["token"]}" "{t2["token"]}"')
        return {
            "source_id": source["id"],
            "source_name": f"BPE Token Collision ({deck['encoding']} · {lang}.wiki)",
            "title": _format_pair_tag(t1, t2),
            "url": f"https://{lang}.wikipedia.org/w/index.php?search={q}",
            "summary": f"Raw BPE token collision pair from {len(deck['words']):,} surface-deduplicated words.",
        }

    max_tries = int(tcfg.get("max_collision_attempts", 6))
    for attempt in range(1, max_tries + 1):
        t1, t2, deck = _pair_for_collision(engine, rng)
        primary_lang = _pick_wiki_lang_for_script(t1["script"], rng)
        langs_to_try = [primary_lang] + (["en"] if primary_lang != "en" and t1["script"] == "LATIN" else [])
        q_str = f'"{t1["token"]}" "{t2["token"]}"'

        for lang in langs_to_try:
            api = f"https://{lang}.wikipedia.org/w/api.php"
            p1 = f"?action=query&list=search&srsearch={urllib.parse.quote(q_str)}&srlimit=1&format=json"
            data1 = json.loads(engine.http_get(api + p1, engine.cfg, accept="application/json"))
            total = int((data1.get("query", {}).get("searchinfo") or {}).get("totalhits") or 0)
            if total <= 0:
                continue
            offset = rng.randint(0, min(total - 1, 9999))
            p2 = f"?action=query&list=search&srsearch={urllib.parse.quote(q_str)}&srlimit=1&sroffset={offset}&format=json"
            data2 = json.loads(engine.http_get(api + p2, engine.cfg, accept="application/json"))
            hits = (data2.get("query") or {}).get("search") or []
            if not hits:
                continue
            hit = hits[0]
            title = engine.clean_text(hit.get("title"), 180)
            snippet = engine.clean_text(hit.get("snippet"), 220)
            page_url = f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
            engine.trace_note(
                f"token pair {_format_pair_tag(t1, t2)} matched {total:,} article(s) on {lang}.wikipedia.org; "
                f"drew uniform offset #{offset + 1} on attempt {attempt}"
            )
            return {
                "source_id": source["id"],
                "source_name": f"BPE Collision · {lang}.wikipedia ({t1['token']} × {t2['token']})",
                "title": f"{title} [{t1['token']} × {t2['token']}]",
                "url": page_url,
                "summary": f"[Token Collision {_format_pair_tag(t1, t2)}] {snippet}",
                "listed_by_api": True,
            }
        engine.trace_reject("zero-hit token pair on Wikipedia")

    raise RuntimeError("No Wikipedia article matched any of the sampled BPE token pairs")


def draw_bpe_openalex_collision(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Collides two CSPRNG BPE tokens across 260M OpenAlex works (falling back to 165M CrossRef DOIs)."""
    rng = engine.rng
    tcfg = engine.cfg["samplers"]["token_collision"]
    if engine.verify_mode == "raw":
        t1, t2, deck = _pair_for_collision(engine, rng)
        q = urllib.parse.quote(f"{t1['token']} {t2['token']}")
        return {
            "source_id": source["id"],
            "source_name": f"BPE Scholarly Collision ({deck['encoding']})",
            "title": _format_pair_tag(t1, t2),
            "url": f"https://openalex.org/works?page=1&filter=default.search%3A{q}",
            "summary": f"Raw BPE token collision pair for scholarly graph search.",
        }

    max_tries = int(tcfg.get("max_collision_attempts", 6))
    oa_key = os.environ.get("OPENALEX_API_KEY", "").strip()
    key_param = f"&api_key={urllib.parse.quote(oa_key)}" if oa_key else ""

    for attempt in range(1, max_tries + 1):
        t1, t2, _ = _pair_for_collision(engine, rng)
        q_raw = f"{t1['token']} {t2['token']}"
        seed = rng.randint(1, 2_000_000_000)

        # Try OpenAlex server-side uniform sample over full-text matches first
        try:
            u = f"https://api.openalex.org/works?search={urllib.parse.quote(q_raw)}&sample=1&seed={seed}{key_param}"
            data = json.loads(engine.http_get(u, engine.cfg, accept="application/json"))
            results = data.get("results") or []
            if results:
                w = results[0]
                title = engine.clean_text(w.get("display_name") or w.get("title"), 180) or w.get("id", "Untitled Work")
                yr = w.get("publication_year") or "?"
                w_url = w.get("doi") or (w.get("primary_location") or {}).get("landing_page_url") or w.get("id")
                engine.trace_note(
                    f"token pair {_format_pair_tag(t1, t2)} sampled uniformly (seed={seed}) on OpenAlex (attempt {attempt})"
                )
                return {
                    "source_id": source["id"],
                    "source_name": f"BPE × OpenAlex ({t1['token']} × {t2['token']})",
                    "title": f"{title} ({yr})",
                    "url": str(w_url),
                    "summary": f"[Scholarly Token Collision {_format_pair_tag(t1, t2)}] {w.get('type', 'work')} · {yr}",
                    "listed_by_api": True,
                }
            engine.trace_reject("zero-hit token pair on OpenAlex")
            continue
        except Exception:
            # Rate limit or network error on OpenAlex -> seamless CrossRef uniform sample fallback
            u_cr = f"https://api.crossref.org/works?query={urllib.parse.quote(q_raw)}&sample=1"
            cr = json.loads(engine.http_get(u_cr, engine.cfg, accept="application/json"))
            items = (cr.get("message") or {}).get("items") or []
            if items:
                it = items[0]
                t_list = it.get("title") or []
                title = engine.clean_text(t_list[0] if t_list else it.get("DOI"), 180)
                doi_url = it.get("URL") or f"https://doi.org/{it.get('DOI', '')}"
                engine.trace_note(
                    f"OpenAlex unavailable/budgeted; CrossRef uniform sample matched {_format_pair_tag(t1, t2)} (attempt {attempt})"
                )
                return {
                    "source_id": source["id"],
                    "source_name": f"BPE × CrossRef ({t1['token']} × {t2['token']})",
                    "title": title,
                    "url": doi_url,
                    "summary": f"[CrossRef Token Collision {_format_pair_tag(t1, t2)}] {it.get('type', 'work')} · {it.get('publisher', '')}",
                    "listed_by_api": True,
                }
            engine.trace_reject("zero-hit token pair on CrossRef")

    raise RuntimeError("No scholarly work matched any of the sampled BPE token pairs")


def draw_bpe_archive_collision(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Collides two CSPRNG BPE tokens across 82M+ Internet Archive items using uniform `start` offset."""
    rng = engine.rng
    tcfg = engine.cfg["samplers"]["token_collision"]
    if engine.verify_mode == "raw":
        t1, t2, deck = _pair_for_collision(engine, rng)
        q = urllib.parse.quote(f'"{t1["token"]}" "{t2["token"]}"')
        return {
            "source_id": source["id"],
            "source_name": f"BPE × Internet Archive ({deck['encoding']})",
            "title": _format_pair_tag(t1, t2),
            "url": f"https://archive.org/search?query={q}",
            "summary": "Raw BPE token collision pair for Internet Archive.",
        }

    max_tries = int(tcfg.get("max_collision_attempts", 6))
    base = source["url"]
    for attempt in range(1, max_tries + 1):
        t1, t2, _ = _pair_for_collision(engine, rng)
        q = (
            f'("{t1["token"]}" AND "{t2["token"]}") AND '
            f"mediatype:(texts OR audio OR movies OR software) AND NOT collection:(inlibrary OR printdisabled)"
        )
        u0 = f"{base}?q={urllib.parse.quote(q)}&rows=0&output=json"
        n_found = int(json.loads(engine.http_get(u0, engine.cfg))["response"]["numFound"])
        if n_found <= 0:
            engine.trace_reject("zero-hit token pair on Internet Archive")
            continue
        idx = rng.randint(0, min(n_found - 1, 9999))
        u1 = (
            f"{base}?q={urllib.parse.quote(q)}&fl[]=identifier,title,mediatype,year,description"
            f"&rows=1&start={idx}&output=json"
        )
        docs = json.loads(engine.http_get(u1, engine.cfg))["response"].get("docs") or []
        if not docs:
            continue
        doc = docs[0]
        ident = doc["identifier"]
        title = engine.clean_text(doc.get("title") or ident, 180)
        desc = doc.get("description")
        if isinstance(desc, list):
            desc = " ".join(str(x) for x in desc)
        mtype = doc.get("mediatype", "item")
        yr = doc.get("year") or "?"
        engine.trace_note(
            f"token pair {_format_pair_tag(t1, t2)} matched {n_found:,} Internet Archive item(s); "
            f"drew uniform offset #{idx + 1} on attempt {attempt}"
        )
        return {
            "source_id": source["id"],
            "source_name": f"BPE × Internet Archive ({t1['token']} × {t2['token']})",
            "title": f"{title} ({mtype}, {yr})",
            "url": f"https://archive.org/details/{urllib.parse.quote(ident)}",
            "summary": f"[Archive Collision {_format_pair_tag(t1, t2)}] {engine.clean_text(desc, 180) or mtype}",
            "listed_by_api": True,
        }

    raise RuntimeError("No Internet Archive item matched any of the sampled BPE token pairs")


def draw_bpe_hn_collision(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Collides two CSPRNG BPE tokens across 19 years of Hacker News stories & discussions via Algolia."""
    rng = engine.rng
    tcfg = engine.cfg["samplers"]["token_collision"]
    if engine.verify_mode == "raw":
        t1, t2, deck = _pair_for_collision(engine, rng)
        q = urllib.parse.quote(f"{t1['token']} {t2['token']}")
        return {
            "source_id": source["id"],
            "source_name": f"BPE × HN History ({deck['encoding']})",
            "title": _format_pair_tag(t1, t2),
            "url": f"https://hn.algolia.com/?q={q}",
            "summary": "Raw BPE token collision pair for Hacker News 19-year archive.",
        }

    max_tries = max(12, int(tcfg.get("max_collision_attempts", 6)) * 2)
    deck = load_token_deck(engine)
    for attempt in range(1, max_tries + 1):
        # HN is overwhelmingly Latin/English+code; sample uniformly from all word tokens first, then Latin
        force = "LATIN" if attempt > 2 else None
        tid1, w1, sc1 = draw_one_token(deck, rng, scope="words", force_script=force)
        tid2, w2, sc2 = draw_one_token(deck, rng, scope="words", force_script=sc1 if rng.random() < 0.85 else force)
        if w1.casefold() == w2.casefold():
            continue
        t1 = {"token_id": tid1, "token": w1, "script": sc1}
        t2 = {"token_id": tid2, "token": w2, "script": sc2}
        q = urllib.parse.quote(f'"{w1}" "{w2}"')
        u0 = f"{source['url']}?query={q}&hitsPerPage=50&page=0"
        d0 = json.loads(engine.http_get(u0, engine.cfg, accept="application/json"))
        nb = int(d0.get("nbHits") or 0)
        if nb <= 0:
            engine.trace_reject("zero-hit token pair on HN archive")
            continue
        cap = min(nb, 1000)
        idx = rng.randint(0, cap - 1)
        page, slot = divmod(idx, 50)
        data = d0 if page == 0 else json.loads(
            engine.http_get(f"{source['url']}?query={q}&hitsPerPage=50&page={page}", engine.cfg)
        )
        hits = data.get("hits") or []
        if not hits:
            continue
        hit = hits[min(slot, len(hits) - 1)]
        oid = hit.get("objectID")
        hn_url = f"https://news.ycombinator.com/item?id={oid}"
        raw_title = hit.get("title") or hit.get("story_title") or "HN Discussion"
        is_comment = "comment" in (hit.get("_tags") or [])
        title_str = (
            f"Comment by {hit.get('author', '?')} on: {engine.clean_text(raw_title, 140)}"
            if is_comment
            else engine.clean_text(raw_title, 180)
        )
        target = hn_url if is_comment else (hit.get("url") or hit.get("story_url") or hn_url)
        yr = (hit.get("created_at") or "")[:10]
        snip = engine.clean_text(hit.get("comment_text") or "", 160)
        meta_prefix = f"[{yr} · {_format_pair_tag(t1, t2)}]"
        engine.trace_note(
            f"token pair {_format_pair_tag(t1, t2)} matched {nb:,} HN items; drew uniform rank #{idx + 1} on attempt {attempt}"
        )
        return {
            "source_id": source["id"],
            "source_name": f"BPE × HN Archive ({w1} × {w2})",
            "title": title_str or hn_url,
            "url": target,
            "discussion_url": hn_url,
            "summary": f"{meta_prefix} {snip}".strip(),
            "listed_by_api": True,
        }

    raise RuntimeError("No HN item matched any of the sampled BPE token pairs")


def draw_wiktionary_collision(source: dict[str, Any], engine: Any, verify: bool) -> dict[str, Any]:
    """Draws two independent random dictionary lemmas across 22 entry-weighted Wiktionary editions."""
    rng = engine.rng
    codes = [x[0] for x in WIKTIONARY_EDITIONS]
    names = {x[0]: x[1] for x in WIKTIONARY_EDITIONS}
    weights = [x[2] for x in WIKTIONARY_EDITIONS]

    chosen_langs = rng.choices(codes, weights=weights, k=2)
    lemmas: list[tuple[str, str, str, str]] = []
    for code in chosen_langs:
        api = f"https://{code}.wiktionary.org/w/api.php?action=query&generator=random&grnnamespace=0&grnlimit=1&prop=extracts&exintro=1&explaintext=1&exchars=180&format=json"
        data = json.loads(engine.http_get(api, engine.cfg, accept="application/json"))
        pages = (data.get("query") or {}).get("pages") or {}
        page = next(iter(pages.values()), {})
        word = engine.clean_text(page.get("title"), 80) or "?"
        gloss = engine.clean_text(page.get("extract"), 110)
        url = f"https://{code}.wiktionary.org/wiki/{urllib.parse.quote(word.replace(' ', '_'))}"
        lemmas.append((code, word, gloss, url))

    (c1, w1, g1, u1), (c2, w2, g2, u2) = lemmas[0], lemmas[1]
    engine.trace_note(
        f"entry-weighted Wiktionary pair across {len(WIKTIONARY_EDITIONS)} editions: "
        f"{c1}:'{w1}' ({names[c1]}) × {c2}:'{w2}' ({names[c2]})"
    )
    g_part = " | ".join(x for x in [f"{c1}: {g1}" if g1 else f"{c1}: {w1}", f"{c2}: {g2}" if g2 else f"{c2}: {w2}"])
    return {
        "source_id": source["id"],
        "source_name": f"Wiktionary Lemma Collision ({c1}:{w1} × {c2}:{w2})",
        "title": f"「{w1}」({c1}) × 「{w2}」({c2})",
        "url": u1,
        "discussion_url": u2,
        "summary": f"[Lexical Pair — Partner lemma: {u2}] {engine.clean_text(g_part, 210)}",
        "listed_by_api": True,
    }


TOKEN_HANDLERS = {
    "bpe_wikipedia_collision": draw_bpe_wikipedia_collision,
    "bpe_openalex_collision": draw_bpe_openalex_collision,
    "bpe_archive_collision": draw_bpe_archive_collision,
    "bpe_hn_collision": draw_bpe_hn_collision,
    "wiktionary_collision": draw_wiktionary_collision,
}
