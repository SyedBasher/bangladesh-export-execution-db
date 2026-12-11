"""Regression tests for the tariff-engine defects found in the Phase 1 review.

Each test here failed against the v0.2.3 code and passes after the fix recorded in
BUILD_STATUS.md ("Phase 4 - tariff engine fixes").
"""
import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

import beod.tariffs as T
from beod.tariffs import (
    CachingFetcher, DutyKind, TariffStatus, build_applicable_rates, build_plan,
    competitor_gaps, map_to_beoed_nomenclature, parse_duty, parse_wits_sdmx, reconcile,
    usable,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).parent / "fixtures" / "wits_trains_sample.xml"
DESTS = {"918": (918, "EUN"), "840": (842, "USA"), "124": (124, "CAN"), "392": (392, "JPN")}


def _pilot_script():
    spec = importlib.util.spec_from_file_location(
        "build_tariffs_pilot", ROOT / "scripts" / "build_tariffs_pilot.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _concorded():
    d = parse_wits_sdmx(FIXTURE.read_text(encoding="utf-8"), source_url="fixture://wits",
                        retrieved_at="2026-09-23T00:00:00+00:00", destination_lookup=DESTS,
                        beneficiary_for_partner={"L50": "BGD"})
    d = map_to_beoed_nomenclature(d)
    d = d[usable(d)].copy()
    d["hs6"] = d["hs6_beoed"]
    return d


# ---------------------------------------------- 1. compound duties in TARIC notation


@pytest.mark.parametrize("expression", [
    "12.8 % + 176.8 EUR DTN",       # TARIC writes the unit as a code, with no slash
    "9 % + 24.2 EUR DTN",
    "4.5 % + 0.3 EUR KGM",
    "8.3 % + EA",                   # agricultural component (Meursing)
    "7.6 % + EA MAX 12.8 % +ADSZ",
])
def test_taric_compound_duties_are_refused(expression):
    d = parse_duty(expression)
    assert d.ad_valorem_pct is None
    assert not d.usable
    assert d.kind in (DutyKind.COMPOUND, DutyKind.AD_VALOREM_WITH_LIMIT)


@pytest.mark.parametrize("expression", ["176.8 EUR DTN", "0.3 EUR KGM", "EUR 2.5 / kg"])
def test_taric_specific_duties_are_specific(expression):
    d = parse_duty(expression)
    assert d.kind is DutyKind.SPECIFIC
    assert d.status is TariffStatus.SPECIFIC_DUTY_NOT_AD_VALOREM


def test_a_percentage_with_unexplained_text_is_not_pure_ad_valorem():
    d = parse_duty("12 % (see note)")
    assert d.ad_valorem_pct is None
    assert not d.usable


# ------------------------------------- 2. unverified preferences carry no rate, and say why


def test_without_an_eligibility_file_a_preferential_rate_is_blanked():
    bd = build_applicable_rates(_concorded(), "BGD")
    eu = bd[(bd.destination_code == 918) & (bd.hs6 == "610910")]
    assert len(eu) > 0
    assert (eu["applicable_status"] == TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED.value).all()
    assert eu["applicable_rate_pct"].isna().all()


def test_with_an_eligibility_file_that_has_no_match_the_reason_is_kept():
    elig = pd.DataFrame({"beneficiary_iso3": ["BGD"], "scheme_key": ["NOT_L50"],
                         "year": [2022], "evidence_url": ["https://example.org"]})
    bd = build_applicable_rates(_concorded(), "BGD", eligibility=elig)
    eu = bd[(bd.destination_code == 918) & (bd.hs6 == "610910")]
    assert len(eu) > 0
    assert (eu["applicable_status"] == TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED.value).all()
    assert eu["applicable_rate_pct"].isna().all()
    assert eu["applicable_scheme"].eq("L50").all()


# ------------------------------------------------ 3. reconciliation labels every rate


def _engine(rates):
    return pd.DataFrame([{"hs6": h, "destination_code": 918, "year": 2022,
                          "applicable_rate_pct": r,
                          "applicable_status": TariffStatus.OBSERVED.value}
                         for h, r in rates.items()])


def _bench(rates):
    return pd.DataFrame([{"hs6": h, "destination_code": 918, "year": 2022,
                          "beneficiary_iso3": "BGD", "published_rate_pct": r,
                          "source": "EU_TARIC", "source_url": "https://x",
                          "retrieved_at": "2026-12-11"} for h, r in rates.items()])


def test_without_a_gate_no_rate_is_labelled_reconciled():
    out = T.label_reconciliation(_engine({"610910": 0.0}), merged=None, passed=None)
    assert out["reconciliation_status"].eq("unreconciled_gate_not_run").all()


def test_a_failed_gate_leaves_every_rate_unreconciled():
    eng = _engine({"610910": 0.0, "620342": 0.0})
    merged, res = reconcile(eng, _bench({"610910": 0.0, "620342": 12.0}))
    assert not res.passed
    out = T.label_reconciliation(eng, merged, res.passed)
    assert out["reconciliation_status"].eq("unreconciled_gate_failed").all()


def test_a_passed_gate_reconciles_only_the_rows_it_compared():
    eng = _engine({"610910": 0.0, "620342": 0.0})
    merged, res = reconcile(eng, _bench({"610910": 0.0}))
    assert res.passed
    out = T.label_reconciliation(eng, merged, res.passed).set_index("hs6")
    assert out.loc["610910", "reconciliation_status"] == "reconciled"
    assert out.loc["620342", "reconciliation_status"] == "unreconciled_not_in_benchmark"


def test_pilot_outputs_carry_the_reconciliation_label_and_layer_status(tmp_path, monkeypatch):
    mod = _pilot_script()
    monkeypatch.setattr(mod, "SNAPSHOT_CANDIDATES", [])   # keep the test off the real build
    monkeypatch.setattr("sys.argv", ["build_tariffs_pilot.py", "--out", str(tmp_path)])
    assert mod.main() == 0
    report = json.loads((tmp_path / "tariff_pilot_report.json").read_text(encoding="utf-8"))
    assert report["layer_status"] == "pilot_unreconciled"
    margins = pd.read_parquet(tmp_path / "tariff_margins.parquet")
    assert margins["reconciliation_status"].eq("unreconciled_gate_not_run").all()


def test_fixture_mode_never_writes_to_the_real_output_folder():
    mod = _pilot_script()
    assert mod.default_out_dir(live=False) != mod.default_out_dir(live=True)
    assert "fixture" in str(mod.default_out_dir(live=False))


# ---------------------------------------------------- 4. --live reads the fetch cache


def test_live_mode_reads_the_fetch_cache_and_makes_no_request(tmp_path, monkeypatch):
    plans = build_plan(reporters=["918"], products=["610910"], years=[2021, 2022])
    body = FIXTURE.read_bytes()

    class R:
        status_code, content = 200, body
        text = body.decode("utf-8")

    f = CachingFetcher(cache_dir=tmp_path, session_factory=lambda: type(
        "S", (), {"get": lambda self, url, timeout=None, headers=None: R()})(),
        delay_seconds=0, _sleep=lambda s: None)
    f.fetch(plans)

    import requests

    def _no_network(*a, **k):
        raise AssertionError("the pilot must read the cache, not the network")

    monkeypatch.setattr(requests, "get", _no_network)
    monkeypatch.setattr(requests.Session, "get", _no_network)
    mod = _pilot_script()
    from beod.config import load_config
    cfg = load_config(ROOT / "config" / "tariffs.yml")
    got = mod.collect(cfg, live=True, cache_dir=tmp_path)
    assert not got.empty
    assert got["response_sha256"].str.len().eq(64).all()


def test_live_mode_reports_why_nothing_could_be_reconciled():
    mod = _pilot_script()
    mfn_only = _concorded()
    mfn_only = mfn_only[mfn_only["regime"].eq("MFN")]
    note = mod.preferential_leg_note(mfn_only, "BGD")
    assert "no preferential" in note.lower()


# ------------------------------------------------- 5. archived bytes match their hash


def test_archived_file_hash_matches_the_manifest_byte_for_byte(tmp_path):
    plans = build_plan(reporters=["918"], products=["610910"], years=[2021, 2022])
    body = "<?xml version='1.0' encoding='utf-8'?>\n<a>\n café\n</a>\n".encode("utf-8")

    class R:
        status_code, content = 200, body
        text = body.decode("utf-8")

    f = CachingFetcher(cache_dir=tmp_path, session_factory=lambda: type(
        "S", (), {"get": lambda self, url, timeout=None, headers=None: R()})(),
        delay_seconds=0, _sleep=lambda s: None)
    entry = f.fetch(plans)[plans[0].cache_key]
    on_disk = (tmp_path / entry["file"]).read_bytes()
    assert on_disk == body
    assert hashlib.sha256(on_disk).hexdigest() == entry["sha256"]
    assert entry["bytes"] == len(body)


# ----------------------------------- 6. concordance note and sector competitor sets


def test_concordance_note_names_the_nomenclature_not_a_pandas_repr():
    frame = pd.DataFrame({"hs6": ["610910", "620342"], "hs_nomenclature": ["HS2017", "HS2022"]})
    out = map_to_beoed_nomenclature(frame)
    assert out.loc[0, "concordance_note"].startswith("observation is HS2017 and")
    assert out.loc[1, "concordance_note"].startswith("observation is HS2022 and")
    assert not out["concordance_note"].str.contains("dtype|Name:").any()


def test_gaps_are_kept_only_for_the_products_own_competitor_set():
    bd = pd.DataFrame({"hs6": ["530310", "610910"], "destination_code": [918, 918],
                       "year": [2022, 2022], "applicable_rate_pct": [0.0, 0.0],
                       "applicable_status": ["observed", "observed"]})
    comp = {iso: bd.assign(applicable_rate_pct=1.0, applicable_basis="MFN",
                           applicable_scheme=None)
            for iso in ("NPL", "KHM", "VNM")}
    gaps = competitor_gaps(bd, comp)
    kept = T.restrict_to_competitor_sets(gaps, {"530310": ["NPL"], "610910": ["VNM", "KHM"]})
    pairs = set(zip(kept["hs6"], kept["competitor_iso3"]))
    assert pairs == {("530310", "NPL"), ("610910", "VNM"), ("610910", "KHM")}


def test_pilot_maps_each_product_to_its_sector_competitors():
    mod = _pilot_script()
    from beod.config import load_config
    sets = mod.competitor_sets_by_hs6(load_config(ROOT / "config" / "tariffs.yml"))
    assert sets["530310"] == ["IND", "NPL", "CHN"]          # Jute
    assert sets["610910"] == ["VNM", "IND", "TUR", "KHM"]   # Knitwear


# ------------------- 7. live WITS responses carry their attributes on each observation


def test_parser_reads_attributes_attached_to_each_observation():
    """A real response (EU, World, 610910, 2018-2022, fetched 2026-12-10) puts TARIFFTYPE,
    NOMENCODE and the line counts on each Obs, not on the Series as the old fixture did."""
    live = Path(__file__).parent / "fixtures" / "wits_trains_live_918_610910.xml"
    d = parse_wits_sdmx(live.read_bytes(), source_url="fixture://live",
                        retrieved_at="2026-12-10T19:59:55+00:00", destination_lookup=DESTS)
    assert len(d) == 5
    assert d["regime"].eq("MFN").all()
    assert d["status"].eq(TariffStatus.OBSERVED.value).all()
    by_year = d.set_index("year")
    assert by_year.loc[2018, "hs_nomenclature"] == "HS2017"
    assert by_year.loc[2022, "hs_nomenclature"] == "HS2022"
    assert by_year.loc[2018, "rate_ad_valorem_pct"] == pytest.approx(12.0)
    assert by_year.loc[2018, "rate_measure"] == "SimpleAverage"
    assert by_year["tariff_lines_total"].notna().all()


# ------------------------------- 8. no personal contact address in the request headers


def test_user_agent_carries_no_contact_unless_one_is_set(tmp_path, monkeypatch):
    monkeypatch.delenv("BEOED_CONTACT", raising=False)
    ua = CachingFetcher(cache_dir=tmp_path).user_agent
    assert "@" not in ua and "contact" not in ua.lower()
    monkeypatch.setenv("BEOED_CONTACT", "team@example.org")
    assert "team@example.org" in CachingFetcher(cache_dir=tmp_path).user_agent
