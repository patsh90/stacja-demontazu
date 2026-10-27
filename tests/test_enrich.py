"""Tests for the Panorama Firm helpers in enrich_contacts.py (T-0006 / T-0009)."""
import random
import sys
import unittest
from pathlib import Path
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import enrich_contacts as e  # noqa: E402
import build_data as b  # noqa: E402

CHALLENGE = ('<html><head><title></title></head><body>'
             'Potwierdź swoją tożsamość captcha</body></html>')
RESULTS = '<html><head><title>Kolekcja</title></head><body>' + 'x' * 40000 + '</body></html>'


class IsChallengeTest(unittest.TestCase):
    def test_detects_the_challenge_page(self):
        self.assertTrue(e.is_challenge(CHALLENGE))

    def test_real_results_are_not_a_challenge(self):
        self.assertFalse(e.is_challenge(RESULTS))

    def test_empty_title_and_small_page_is_a_challenge(self):
        self.assertTrue(e.is_challenge('<html><title></title>' + 'x' * 100))

    def test_empty_body_is_not_a_challenge(self):
        self.assertFalse(e.is_challenge(''))


class BackoffTest(unittest.TestCase):
    def test_stays_within_bounds(self):
        for attempt in range(1, 8):
            delay = e.backoff_seconds(attempt)
            self.assertGreaterEqual(delay, 0.8)   # base 1.0 * 0.8 jitter
            self.assertLessEqual(delay, 3.6)      # cap 3.0 * 1.2 jitter

    def test_grows_before_the_cap(self):
        random.seed(1)
        first = e.backoff_seconds(1, base=1.0, factor=2.0)
        random.seed(1)
        fourth = e.backoff_seconds(4, base=1.0, factor=2.0)
        self.assertLess(first, fourth)


class FetchWithRetriesTest(unittest.TestCase):
    def setUp(self):
        self._sleep = e.time.sleep
        self._get = e._pf_get
        e.time.sleep = lambda *_: None  # do not actually wait in tests

    def tearDown(self):
        e.time.sleep = self._sleep
        e._pf_get = self._get

    def test_retries_past_the_challenge(self):
        pages = iter([CHALLENGE, CHALLENGE, RESULTS])
        calls = {"n": 0}

        def fake(_url):
            calls["n"] += 1
            return next(pages)

        e._pf_get = fake
        self.assertEqual(e.fetch_with_retries("u"), RESULTS)
        self.assertEqual(calls["n"], 3)

    def test_all_challenges_raises_blocked(self):
        e._pf_get = lambda _url: CHALLENGE
        with self.assertRaises(e.FetchFailed) as caught:
            e.fetch_with_retries("u", attempts=3)
        self.assertEqual(caught.exception.reason, "blocked")

    def test_http_error_then_results(self):
        pages = iter([HTTPError("u", 500, "boom", {}, None), RESULTS])

        def fake(_url):
            item = next(pages)
            if isinstance(item, Exception):
                raise item
            return item

        e._pf_get = fake
        self.assertEqual(e.fetch_with_retries("u"), RESULTS)

    def test_all_http_errors_raises_fetch_error(self):
        def fake(url):
            raise HTTPError(url, 500, "boom", {}, None)

        e._pf_get = fake
        with self.assertRaises(e.FetchFailed) as caught:
            e.fetch_with_retries("u", attempts=2)
        self.assertEqual(caught.exception.reason, "fetch error")

    def test_a_read_timeout_is_retried(self):
        pages = iter([TimeoutError("timed out"), RESULTS])

        def fake(_url):
            item = next(pages)
            if isinstance(item, Exception):
                raise item
            return item

        e._pf_get = fake
        self.assertEqual(e.fetch_with_retries("u"), RESULTS)


class PfMatchHelpersTest(unittest.TestCase):
    def test_pf_city_trims_a_stray_house_number(self):
        self.assertEqual(e._pf_city("Przesiadłów /99"), "Przesiadłów")
        self.assertEqual(e._pf_city("Gubin"), "Gubin")
        self.assertEqual(e._pf_city("Wólka - 12a"), "Wólka")

    def test_pf_queries_prefers_a_curly_quoted_brand(self):
        name = ("Pan Krzysztof Ważka prowadzący działalność gospodarczą pod firmą "
                "„AUTOKOMPLEKS” Krzysztof Ważka")
        queries = e._pf_queries(name)
        self.assertEqual(queries[0], "AUTOKOMPLEKS")
        self.assertFalse(any("Pan" in q for q in queries))

    def test_pf_queries_keeps_a_hyphenated_brand(self):
        name = 'PRZEDSIĘBIORSTWO WIELOBRANŻOWE "POL - ZŁOM" SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ'
        queries = e._pf_queries(name)
        self.assertIn("POL-ZŁOM", queries)

    def test_pf_queries_offers_a_de_hyphenated_variant(self):
        name = "MOTO-ROZPĘD ROZPĘDOWSKI SPÓŁKA KOMANDYTOWA"
        queries = e._pf_queries(name)
        self.assertIn("MOTO ROZPĘD ROZPĘDOWSKI", queries)
        self.assertIn("MOTO ROZPĘD", queries)

    def test_pf_queries_drops_legal_boilerplate(self):
        name = ("Zakład Produkcyjno-Handlowo-Usługowy Punkt Kasacji Pojazdów "
                "Bolesław Lemański Spółka z ograniczoną odpowiedzialnością")
        first = e._pf_queries(name)[0]
        self.assertNotIn("Spółka", first)
        self.assertNotIn("Sp", first.split())

    def test_pf_stem_treats_two_cards_of_one_firm_alike(self):
        a = ("/dolnośląskie,oławski,oława,zwierzyniecka,11/"
             "kasacja_pojazdow_i_innego_sprzetu_mechanicznego_s.c.-kddnn_jgz.html")
        b = ("/dolnośląskie,oławski,oława,zwierzyniecka,11/"
             "kasacja_pojazdow_i_innego_sprzetu_mechanicznego_s.c-adntan_jgz.html")
        self.assertEqual(e._pf_stem(a), e._pf_stem(b))

    def test_pf_stem_differs_for_different_firms(self):
        a = "/kujawsko_pomorskie,mogileński,nowa_wieś,86/pol_zlom_spolka_jawna-sleyn_kck.html"
        b = "/śląskie,bielski,jasienica,408/autokompleks_marek_przemyk-abbwxo_prt.html"
        self.assertNotEqual(e._pf_stem(a), e._pf_stem(b))

    def test_pf_address_ok_postcode(self):
        company = {"address": {"postalCode": "55-200", "addressLocality": "Oława"}}
        self.assertTrue(e._pf_address_ok(company, "55-200", "Oława"))
        self.assertFalse(e._pf_address_ok(company, "00-000", "Oława"))

    def test_pf_address_ok_falls_back_to_locality(self):
        company = {"address": {"addressLocality": "Oława"}}
        self.assertTrue(e._pf_address_ok(company, None, "Oława"))
        self.assertIsNone(e._pf_address_ok({}, None, "Oława"))


class PfLookupTest(unittest.TestCase):
    SEARCH = ('<a href="/dolnośląskie,oławski,oława,zwierzyniecka,11/'
              'kasacja_pojazdow_i_innego_sprzetu_mechanicznego_s.c.-kddnn_jgz.html">a</a>'
              '<a href="/dolnośląskie,oławski,oława,zwierzyniecka,11/'
              'kasacja_pojazdow_i_innego_sprzetu_mechanicznego_s.c-adntan_jgz.html">b</a>')

    def setUp(self):
        self._sleep = e.time.sleep
        self._fetch = e.fetch_with_retries
        e.time.sleep = lambda *_: None

    def tearDown(self):
        e.time.sleep = self._sleep
        e.fetch_with_retries = self._fetch

    def _route(self, listing):
        return lambda url: self.SEARCH if "/szukaj" in url else listing

    def test_two_cards_of_one_firm_are_accepted(self):
        listing = ('<script type="application/ld+json">'
                   '{"@type":"LocalBusiness","telephone":"123456789",'
                   '"address":{"postalCode":"55-200","addressLocality":"Oława"}}'
                   '</script>')
        e.fetch_with_retries = self._route(listing)
        out = e.panoramafirm_lookup("Kasacja Pojazdów i Innego Sprzętu Mechanicznego",
                                    "Oława", "Zwierzyniecka 11", postcode="55-200")
        self.assertEqual(out.get("phone"), "123456789")

    def test_address_mismatch_is_rejected(self):
        listing = ('<script type="application/ld+json">'
                   '{"@type":"LocalBusiness","telephone":"123456789",'
                   '"address":{"postalCode":"00-000","addressLocality":"Gdzieś"}}'
                   '</script>')
        e.fetch_with_retries = self._route(listing)
        diag = e.Diagnostics("/tmp/pf_units_diag", "/tmp/pf_units_review.md")
        out = e.panoramafirm_lookup("Kasacja Pojazdów i innego sprzętu", "Oława",
                                    "Zwierzyniecka 11", postcode="55-200", diag=diag,
                                    case={"id": "U1", "name": "x", "city": "Oława",
                                          "street": "Zwierzyniecka 11"})
        self.assertEqual(out, {})
        self.assertTrue(diag.rows)
        self.assertTrue(all(row["reason"] == "address mismatch" for row in diag.rows))


class NeedsOsmFillTest(unittest.TestCase):
    def test_true_when_no_contact_and_not_checked(self):
        self.assertTrue(e.needs_osm_fill({}))
        self.assertTrue(e.needs_osm_fill(None))

    def test_false_when_a_contact_exists(self):
        self.assertFalse(e.needs_osm_fill({"phone": "123"}))
        self.assertFalse(e.needs_osm_fill({"website": "https://x"}))

    def test_false_when_already_checked(self):
        self.assertFalse(e.needs_osm_fill({"_osm_checked": True}))


class MergeContactTest(unittest.TestCase):
    def test_manual_beats_record_and_cache(self):
        phone, website, src = b.merge_contact(
            {"phone": "111222333", "website": "https://a.pl"},
            {"phone": "444555666", "website": "https://b.pl"}, {"phone": "777888999"})
        self.assertEqual(phone, "111222333")
        self.assertEqual(website, "https://a.pl")
        self.assertEqual(src, "manual")

    def test_record_beats_cache(self):
        phone, _, src = b.merge_contact({}, {"phone": "444555666"}, {"phone": "777888999"})
        self.assertEqual(phone, "444555666")
        self.assertEqual(src, "bdo")

    def test_cache_is_the_last_resort(self):
        phone, _, _ = b.merge_contact({}, {}, {"phone": "777888999"})
        self.assertEqual(phone, "777888999")

    def test_no_manual_means_bdo_src(self):
        self.assertEqual(b.merge_contact({}, {}, {})[2], "bdo")


class MergeHoursTest(unittest.TestCase):
    def test_normalize_day_hours(self):
        self.assertEqual(b.normalize_day_hours("8-16"), "0800-1600")
        self.assertEqual(b.normalize_day_hours("8:00-16:00"), "0800-1600")
        self.assertEqual(b.normalize_day_hours("8-12,13-16"), "0800-1200,1300-1600")
        self.assertEqual(b.normalize_day_hours("24h"), "0000-2400")
        self.assertEqual(b.normalize_day_hours("nieczynne"), "")
        self.assertEqual(b.normalize_day_hours("22-02"), "2200-0200")
        self.assertIsNone(b.normalize_day_hours("abc"))

    def test_pretty_day(self):
        self.assertEqual(b.pretty_day("0800-1600"), "8:00-16:00")
        self.assertEqual(b.pretty_day(""), "")

    def test_merge_hours_manual_wins(self):
        manual = {"hours": ["0800-1600"] * 5 + ["0800-1300", ""]}
        record = {"hours": ["0900-1700"] * 7}
        self.assertEqual(b.merge_hours(manual, record), manual["hours"])

    def test_merge_hours_falls_back_to_record(self):
        record = {"hours": ["0900-1700"] * 7}
        self.assertEqual(b.merge_hours({}, record), record["hours"])
        self.assertIsNone(b.merge_hours({}, {}))


class RegisterContactsTest(unittest.TestCase):
    def setUp(self):
        self._ceidg = e.ceidg_lookup
        self._regon = e.regon_lookup

    def tearDown(self):
        e.ceidg_lookup = self._ceidg
        e.regon_lookup = self._regon

    def test_ceidg_returns_a_contact(self):
        e.ceidg_lookup = lambda nip, token: {"phone": "111", "src": "ceidg"}
        result, answered = e.register_contacts({"nip": "123"}, True, False, "t", "", {})
        self.assertEqual(result.get("phone"), "111")
        self.assertTrue(answered)

    def test_no_reply_is_not_answered(self):
        e.ceidg_lookup = lambda nip, token: None
        result, answered = e.register_contacts({"nip": "123"}, True, False, "t", "", {})
        self.assertEqual(result, {})
        self.assertFalse(answered)

    def test_regon_fills_when_ceidg_empty(self):
        e.ceidg_lookup = lambda nip, token: {}
        e.regon_lookup = lambda nip, key: {"website": "https://a.pl", "src": "regon"}
        result, answered = e.register_contacts({"nip": "123"}, True, True, "t", "k", {})
        self.assertEqual(result.get("website"), "https://a.pl")
        self.assertTrue(answered)

    def test_memo_hit_skips_the_call(self):
        calls = {"n": 0}

        def fake(nip, token):
            calls["n"] += 1
            return {}

        e.ceidg_lookup = fake
        memo = {}
        e.register_contacts({"nip": "123"}, True, False, "t", "", memo)
        e.register_contacts({"nip": "123"}, True, False, "t", "", memo)
        self.assertEqual(calls["n"], 1)

    def test_no_nip_is_not_answered(self):
        self.assertEqual(e.register_contacts({}, True, False, "t", "", {}), ({}, False))


class NeedsRegisterFillTest(unittest.TestCase):
    def test_true_without_contact_unless_checked(self):
        self.assertTrue(e.needs_register_fill({}))
        self.assertFalse(e.needs_register_fill({"phone": "1"}))
        self.assertFalse(e.needs_register_fill({"_reg_checked": True}))


if __name__ == "__main__":
    unittest.main()
