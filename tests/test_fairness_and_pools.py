#!/usr/bin/env python3
"""Unit, security-boundary, and statistical fairness test suite for Awesome Luck of the Draw."""

from __future__ import annotations

import base64
import collections
import json
import math
import secrets
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import draw  # noqa: E402
import samplers_v2  # noqa: E402
import tokens  # noqa: E402


class TestRegistryAndConfig(unittest.TestCase):
    def test_sources_and_handlers_complete(self) -> None:
        raw = json.loads((REPO_ROOT / "resources" / "sources.json").read_text(encoding="utf-8"))
        pools = raw["pools"]
        self.assertGreaterEqual(len(pools), 11)

        seen_ids: set[str] = set()
        total_sources = 0
        for pkey, pcfg in pools.items():
            self.assertTrue(pcfg.get("title"), f"Pool {pkey} missing title")
            sources = pcfg.get("sources") or []
            self.assertGreater(len(sources), 0, f"Pool {pkey} has no sources")
            for src in sources:
                total_sources += 1
                sid = src["id"]
                self.assertNotIn(sid, seen_ids, f"Duplicate source id: {sid}")
                seen_ids.add(sid)
                self.assertIn(src["type"], draw.HANDLERS, f"Unregistered handler type '{src['type']}' in {sid}")

        self.assertEqual(total_sources, 40)

    def test_config_default_and_example_merge(self) -> None:
        default_cfg = json.loads((REPO_ROOT / "resources" / "config.default.json").read_text(encoding="utf-8"))
        example_cfg = json.loads((REPO_ROOT / "config.example.json").read_text(encoding="utf-8"))
        merged = draw.deep_merge(default_cfg, example_cfg)
        self.assertIn("token_collision", merged["samplers"])
        self.assertIn("id_roulette", merged["samplers"])
        self.assertIn("time_capsule", merged["samplers"])
        self.assertIn("earth_dartboard", merged["samplers"])
        self.assertIn("link_walk", merged["samplers"])


class TestMathematicalFairness(unittest.TestCase):
    def test_stratified_pool_plan_uniformity(self) -> None:
        rng = secrets.SystemRandom()
        pool_keys = [f"pool-{i}" for i in range(11)]

        # Exact multiple of 11 -> strictly zero variance across pools
        plan_exact: list[str] = []
        while len(plan_exact) < 33:
            b = list(pool_keys)
            rng.shuffle(b)
            plan_exact.extend(b)
        counts_exact = collections.Counter(plan_exact[:33])
        for k in pool_keys:
            self.assertEqual(counts_exact[k], 3)

        # Partial draw (5 of 11) repeated 2,200 times -> expected 1,000 hits per pool
        hits: collections.Counter[str] = collections.Counter()
        trials = 2200
        for _ in range(trials):
            b = list(pool_keys)
            rng.shuffle(b)
            hits.update(b[:5])
        expected = trials * 5 / 11  # 1000.0
        chi2 = sum(((hits[k] - expected) ** 2) / expected for k in pool_keys)
        # For df=10, p=0.001 critical value is 29.59
        self.assertLess(chi2, 29.59, f"Stratified pool selection failed uniformity (chi2={chi2:.2f})")

    def test_spherical_coordinates_equal_area_archimedes(self) -> None:
        rng = secrets.SystemRandom()
        n = 50_000
        sin_bins = [0] * 10  # 10 equal-area latitude bands in sin(lat) in [-1, 1]
        lon_bins = [0] * 12  # 12 equal 30-degree longitude sectors in [-180, 180]

        for _ in range(n):
            lat, lon = samplers_v2.random_spherical_coord(rng)
            self.assertGreaterEqual(lat, -90.0)
            self.assertLessEqual(lat, 90.0)
            self.assertGreaterEqual(lon, -180.0)
            self.assertLessEqual(lon, 180.0)
            s = math.sin(math.radians(lat))
            sb = min(9, max(0, int((s + 1.0) * 5.0)))
            lb = min(11, max(0, int((lon + 180.0) / 30.0)))
            sin_bins[sb] += 1
            lon_bins[lb] += 1

        exp_sin = n / 10.0
        chi2_sin = sum(((c - exp_sin) ** 2) / exp_sin for c in sin_bins)
        # df=9, p=0.001 critical value is 27.88 (naive uniform lat would yield chi2 > 18,000!)
        self.assertLess(chi2_sin, 27.88, f"Spherical latitude is not equal-area (chi2={chi2_sin:.2f}, bins={sin_bins})")

        exp_lon = n / 12.0
        chi2_lon = sum(((c - exp_lon) ** 2) / exp_lon for c in lon_bins)
        self.assertLess(chi2_lon, 31.26, f"Spherical longitude is not uniform (chi2={chi2_lon:.2f})")

    def test_bpe_surface_dedup_and_script_balance(self) -> None:
        raw_tokens = [
            (b"apple", 10),
            (b" apple", 11),
            (b"Apple", 12),
            (b" APPLE", 13),
            (b"apple\n", 14),
            (b" banana", 20),
            (b" submarine", 21),
            (b" monastery", 22),
            (b" pendulum", 23),
            ("花".encode("utf-8"), 30),
            ("花生".encode("utf-8"), 31),
            ("潮汐".encode("utf-8"), 32),
            ("琥珀".encode("utf-8"), 33),
            ("算盘".encode("utf-8"), 34),
            ("ねこ".encode("utf-8"), 40),
            ("바다".encode("utf-8"), 50),
            (" маяк".encode("utf-8"), 60),
            (" واحة".encode("utf-8"), 70),
            (b"\xff\xfe", 99),
        ]
        tiktoken_txt = "\n".join(f"{base64.b64encode(b).decode('ascii')} {r}" for b, r in raw_tokens)
        deck = tokens._parse_tiktoken_text(tiktoken_txt)

        # Raw ID keeps all 19 entries including invalid UTF-8 byte token
        self.assertEqual(len(deck["raw_id"]), 19)

        # Surface deduplication: 4 printable variants of "apple" collapse to strictly 1 ticket;
        # "apple\n" (control char) is dropped
        apple_matches = [t for t in deck["all"] if t[1].casefold() == "apple"]
        self.assertEqual(len(apple_matches), 1)
        self.assertEqual(apple_matches[0][1], "apple")

        # 1-char CJK ideograph ("花") is preserved in `words` alongside space-prefixed Latin/Cyrillic/Arabic
        word_surfaces = {t[1].casefold() for t in deck["words"]}
        self.assertEqual(
            word_surfaces,
            {
                "apple", "banana", "submarine", "monastery", "pendulum",
                "花", "花生", "潮汐", "琥珀", "算盘",
                "ねこ", "바다", "маяк", "واحة",
            },
        )

        # Verify "apple" (which had 4 BPE IDs) has the exact same 1/14 probability as "花" (1 BPE ID)
        rng = secrets.SystemRandom()
        draws = [tokens.draw_one_token(deck, rng, scope="words", balance="uniform_token")[1].casefold() for _ in range(14_000)]
        ctr = collections.Counter(draws)
        self.assertAlmostEqual(ctr["apple"] / 14_000, 1 / 14, delta=0.015)
        self.assertAlmostEqual(ctr["花"] / 14_000, 1 / 14, delta=0.015)

        # Verify `uniform_script` balances viable scripts (>=5 tokens: LATIN=5, CJK=5) 50% / 50%
        sc_draws = [tokens.draw_one_token(deck, rng, scope="words", balance="uniform_script")[2] for _ in range(4_000)]
        sc_ctr = collections.Counter(sc_draws)
        self.assertAlmostEqual(sc_ctr["LATIN"] / 4_000, 0.5, delta=0.04)
        self.assertAlmostEqual(sc_ctr["CJK"] / 4_000, 0.5, delta=0.04)

    def test_order_preserving_concurrent_rejection_no_speed_bias(self) -> None:
        cfg = draw.load_config()
        engine = draw.FilterEngine(cfg)

        def fake_verify(url: str, *, min_chars_override: int | None = None):
            if "dead" in url:
                return None, "HTTP 404"
            if "slow" in url:
                time.sleep(0.035)
            else:
                time.sleep(0.001)
            return {"url": url, "requested_url": url, "title": url, "summary": "ok", "verified": True}, "ok"

        engine.verify_with_reason = fake_verify  # type: ignore[method-assign]
        cands = ["https://slow.example/", "https://fast.example/", "https://dead.example/"]

        wins: collections.Counter[str] = collections.Counter()
        trials = 160
        for _ in range(trials):
            res = engine.first_verified_batch(cands)
            self.assertIsNotNone(res)
            wins[res["url"]] += 1  # type: ignore[index]

        self.assertEqual(wins["https://dead.example/"], 0)
        # Even though slow.example is 35x slower than fast.example, it must win ~50% of draws
        self.assertGreaterEqual(wins["https://slow.example/"], 56, f"Latency bias detected: {wins}")
        self.assertLessEqual(wins["https://slow.example/"], 104, f"Latency bias detected: {wins}")

    def test_ct_asn1_dnsname_parser_and_site_deduplication(self) -> None:
        long_puny = b"xn--bcher-kva-long-internationalized-domain-label-test-12345.example.org"
        self.assertEqual(len(long_puny), 72)  # > 50 bytes (old limit was 0x32 = 50)
        blob = (
            b"\x30\x80"
            + b"\x82" + bytes([11]) + b"example.com"
            + b"\x82" + bytes([13]) + b"*.example.com"
            + b"\x82" + bytes([16]) + b"mail.example.com"
            + b"\x82" + bytes([len(long_puny)]) + long_puny
            # Malformed binary signature accident: length says 20, but bytes after 8th are binary
            + b"\x82" + bytes([20]) + b"fake.com\xff\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a"
        )
        extracted = draw.extract_ct_dns_names(blob)
        self.assertIn("example.com", extracted)
        self.assertIn("mail.example.com", extracted)
        self.assertIn(long_puny.decode("ascii"), extracted)
        self.assertNotIn("fake.com", extracted)

        cfg = draw.load_config()
        engine = draw.FilterEngine(cfg)
        self.assertEqual(engine.site_key("mail.example.com"), "example.com")
        self.assertEqual(engine.site_key("cpanel.example.com"), "example.com")
        if draw.tldextract is not None:
            self.assertEqual(engine.site_key("alice.github.io"), "alice.github.io")
            self.assertEqual(engine.site_key("bob.github.io"), "bob.github.io")

    def test_outbound_link_walk_one_ticket_per_external_site(self) -> None:
        cfg = draw.load_config()
        engine = draw.FilterEngine(cfg)
        engine._lists_loaded = True
        engine.big_tech_top10k = {"google.com", "youtube.com"}

        # 25 sidebar links to noisy-friend.org, 1 link to quiet-friend.net, 3 self-links, 2 big-tech links
        links_html = (
            "".join(f'<a href="https://noisy-friend.org/post-{i}?utm_source=blogroll">P{i}</a>' for i in range(25))
            + '<a href="https://sub.noisy-friend.org/extra">Sub</a>'
            + '<a href="https://quiet-friend.net/hello">Quiet</a>'
            + '<a href="/about">Self rel</a>'
            + '<a href="https://myblog.org/archive">Self abs</a>'
            + '<a href="https://www.google.com/search?q=test">Google</a>'
        )
        out = samplers_v2._extract_outbound_links(links_html, "https://myblog.org/entry", engine, skip_top10k=True)
        self.assertEqual(len(out), 2)
        sites = {engine.site_key(u.split("/")[2]) for u in out}
        self.assertEqual(sites, {"noisy-friend.org", "quiet-friend.net"})
        for u in out:
            self.assertNotIn("utm_source", u)

    def test_wikipedia_global_excludes_aggregate_and_test_rows(self) -> None:
        cfg = draw.load_config()
        with tempfile.TemporaryDirectory() as td:
            cfg["cache"]["dir"] = td
            engine = draw.FilterEngine(cfg)
            fake_payload = json.dumps(
                {
                    "jsondata": {
                        "schema": {"fields": [{"name": "site"}, {"name": "articles"}]},
                        "data": [
                            ["total.wikipedia", 68000000],
                            ["totalactive.wikipedia", 68000000],
                            ["totalclosed.wikipedia", 30],
                            ["test2.wikipedia", 5000],
                            ["en.wikipedia", 7260000],
                            ["zh.wikipedia", 1566000],
                            ["ceb.wikipedia", 6116000],
                        ],
                    }
                }
            ).encode("utf-8")
            engine.http_get = lambda *a, **kw: fake_payload  # type: ignore[assignment]
            eds = samplers_v2._load_wikipedia_editions(engine, "https://commons.wikimedia.org/fake", 100)
            codes = {c for c, _ in eds}
            self.assertEqual(codes, {"en", "zh", "ceb"})


class TestSecurityBoundaries(unittest.TestCase):
    def test_ssrf_ip_guard_and_fake_ip_exemption(self) -> None:
        cfg = draw.load_config()
        # Blocked private / loopback / metadata / NAT64 / IPv4-mapped targets
        for bad_ip in (
            "127.0.0.1",
            "::1",
            "10.0.0.1",
            "172.16.5.4",
            "192.168.1.1",
            "169.254.169.254",
            "::ffff:127.0.0.1",
            "64:ff9b::7f00:1",
            "64:ff9b::a9fe:a9fe",
            "224.0.0.1",
        ):
            self.assertFalse(draw.ip_is_allowed(bad_ip, cfg), f"Private/unsafe IP {bad_ip} must be blocked")

        # Allowed global IPs + Clash Fake-IP default exemption (198.18.0.0/15)
        self.assertTrue(draw.ip_is_allowed("1.1.1.1", cfg))
        self.assertTrue(draw.ip_is_allowed("2606:4700:4700::1111", cfg))
        self.assertTrue(draw.ip_is_allowed("198.18.0.1", cfg))

        # When allowed_private_cidrs is empty, 198.18.0.1 is also blocked
        strict_cfg = draw.deep_merge(cfg, {"http": {"allowed_private_cidrs": []}})
        self.assertFalse(draw.ip_is_allowed("198.18.0.1", strict_cfg))

    def test_control_and_bidi_character_stripping(self) -> None:
        dirty = "Hello \x1b[31mRed\x1b[0m \u202eevil\u202c\x00 World"
        cleaned = draw.clean_text(dirty, 100)
        self.assertNotIn("\x1b", cleaned)
        self.assertNotIn("\u202e", cleaned)
        self.assertNotIn("\x00", cleaned)

    def test_write_atomic_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "atomic.json"
            draw.write_atomic(p, '{"ok": true}')
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"ok": True})

    def test_stdlib_fallback_when_optional_deps_missing(self) -> None:
        orig_tld, orig_traf = draw.tldextract, draw.trafilatura
        try:
            draw.tldextract = None
            draw.trafilatura = None
            cfg = draw.load_config()
            eng = draw.FilterEngine(cfg)
            self.assertTrue(eng.is_clean_domain("sub.example.org", use_upstream=False))
            self.assertFalse(eng.is_clean_domain("localhost", use_upstream=False))
            self.assertEqual(eng.site_key("mail.example.org"), "example.org")
            self.assertEqual(eng.registrable_domain("ww25.sedoparking.com"), "sedoparking.com")
        finally:
            draw.tldextract, draw.trafilatura = orig_tld, orig_traf


if __name__ == "__main__":
    unittest.main(verbosity=2)
