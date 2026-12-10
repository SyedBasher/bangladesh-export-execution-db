"""Tests for cached retrieval and for the gate that must pass before scaling.

Retrieval is tested with a fake session rather than a network, so the caching, resumability
and provenance behaviour is asserted deterministically. The reconciliation gate is tested
mostly on the ways it must refuse to pass.
"""
from pathlib import Path

import pandas as pd
import pytest

from beod.tariffs import (
    CachingFetcher, QueryPlan, TariffStatus, build_plan, diagnose, load_benchmark,
    manifest_summary, reconcile,
)

FIXTURE = Path(__file__).parent / "fixtures" / "wits_trains_sample.xml"


class FakeResponse:
    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text


class FakeSession:
    """Records every call so the tests can assert on what was and was not requested."""

    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def get(self, url, timeout=None, headers=None):
        self.calls.append(url)
        return self.responses.get(url, FakeResponse(404))


def _plans():
    return build_plan(reporters=["918", "840"], products=["610910"], years=[2021, 2022])


# ------------------------------------------------------------------ query planning


def test_plan_is_one_request_per_reporter_product_not_per_year():
    plans = build_plan(reporters=["918", "840"], products=["610910", "620342"],
                       years=[2018, 2019, 2020, 2021, 2022])
    assert len(plans) == 4
    assert all(p.year_from == 2018 and p.year_to == 2022 for p in plans)


def test_plan_urls_are_distinct_and_keys_are_stable():
    plans = _plans()
    assert len({p.url for p in plans}) == len(plans)
    assert plans[0].cache_key == QueryPlan(**{**plans[0].__dict__}).cache_key


# ---------------------------------------------------------------------- retrieval


def test_responses_are_archived_with_a_hash_and_a_timestamp(tmp_path: Path):
    plans = _plans()
    body = FIXTURE.read_text(encoding="utf-8")
    session = FakeSession({plans[0].url: FakeResponse(200, body)})
    f = CachingFetcher(cache_dir=tmp_path, session_factory=lambda: session,
                       delay_seconds=0, _sleep=lambda s: None)
    manifest = f.fetch(plans)

    entry = manifest[plans[0].cache_key]
    assert entry["status"] == 200
    assert len(entry["sha256"]) == 64
    assert entry["bytes"] == len(body.encode("utf-8"))
    assert entry["retrieved_at"].endswith("+00:00")
    assert (tmp_path / entry["file"]).read_text(encoding="utf-8") == body


def test_a_404_is_recorded_as_a_finding_and_not_retried(tmp_path: Path):
    plans = _plans()
    session = FakeSession({})           # every key 404s
    f = CachingFetcher(cache_dir=tmp_path, session_factory=lambda: session,
                       delay_seconds=0, _sleep=lambda s: None)
    f.fetch(plans)
    assert len(session.calls) == len(plans)

    session2 = FakeSession({})
    f2 = CachingFetcher(cache_dir=tmp_path, session_factory=lambda: session2,
                        delay_seconds=0, _sleep=lambda s: None)
    f2.fetch(plans)
    assert session2.calls == []          # nothing re-requested


def test_a_network_failure_is_retried_on_the_next_run(tmp_path: Path):
    plans = _plans()[:1]

    class Failing:
        calls = []

        def get(self, url, timeout=None, headers=None):
            Failing.calls.append(url)
            raise ConnectionError("reset by peer")

    f = CachingFetcher(cache_dir=tmp_path, session_factory=Failing,
                       delay_seconds=0, _sleep=lambda s: None)
    manifest = f.fetch(plans)
    assert manifest[plans[0].cache_key]["status"] == 0
    assert "ConnectionError" in manifest[plans[0].cache_key]["error"]

    session = FakeSession({plans[0].url: FakeResponse(200, "<x/>")})
    f2 = CachingFetcher(cache_dir=tmp_path, session_factory=lambda: session,
                        delay_seconds=0, _sleep=lambda s: None)
    f2.fetch(plans)
    assert session.calls == [plans[0].url]   # the failure was picked up again


def test_refresh_re_requests_everything(tmp_path: Path):
    plans = _plans()[:1]
    body = FIXTURE.read_text(encoding="utf-8")
    first = FakeSession({plans[0].url: FakeResponse(200, body)})
    CachingFetcher(cache_dir=tmp_path, session_factory=lambda: first,
                   delay_seconds=0, _sleep=lambda s: None).fetch(plans)
    second = FakeSession({plans[0].url: FakeResponse(200, body)})
    CachingFetcher(cache_dir=tmp_path, session_factory=lambda: second,
                   delay_seconds=0, _sleep=lambda s: None).fetch(plans, refresh=True)
    assert second.calls == [plans[0].url]


def test_rate_limit_sleeps_between_requests_but_not_before_the_first(tmp_path: Path):
    plans = _plans()
    slept = []
    session = FakeSession({p.url: FakeResponse(200, "<x/>") for p in plans})
    f = CachingFetcher(cache_dir=tmp_path, session_factory=lambda: session,
                       delay_seconds=1.5, _sleep=slept.append)
    f.fetch(plans)
    assert slept == [1.5] * (len(plans) - 1)


def test_parse_cached_reads_the_archive_and_keeps_provenance(tmp_path: Path):
    plans = _plans()[:1]
    body = FIXTURE.read_text(encoding="utf-8")
    session = FakeSession({plans[0].url: FakeResponse(200, body)})
    f = CachingFetcher(cache_dir=tmp_path, session_factory=lambda: session,
                       delay_seconds=0, _sleep=lambda s: None)
    f.fetch(plans)
    d = f.parse_cached(destination_lookup={"918": (918, "EUN"), "840": (842, "USA")})
    assert not d.empty
    assert (d["source_url"] == plans[0].url).all()
    assert d["response_sha256"].str.len().eq(64).all()


def test_manifest_summary_reports_what_a_release_note_needs(tmp_path: Path):
    plans = _plans()
    session = FakeSession({plans[0].url: FakeResponse(200, "<x/>")})
    f = CachingFetcher(cache_dir=tmp_path, session_factory=lambda: session,
                       delay_seconds=0, _sleep=lambda s: None)
    s = manifest_summary(f.fetch(plans))
    assert s["requests_recorded"] == len(plans)
    assert s["responses_archived"] == 1
    assert s["by_status"]["404"] == len(plans) - 1


# -------------------------------------------------------------- reconciliation gate


def _engine(rates):
    return pd.DataFrame([{
        "hs6": hs6, "destination_code": 918, "year": 2022,
        "applicable_rate_pct": r, "applicable_status": TariffStatus.OBSERVED.value,
    } for hs6, r in rates.items()])


def _benchmark(rates):
    return pd.DataFrame([{
        "hs6": hs6, "destination_code": 918, "year": 2022, "beneficiary_iso3": "BGD",
        "published_rate_pct": r, "source": "EU_TARIC",
        "source_url": "https://ec.europa.eu/taxation_customs/dds2/taric/",
        "retrieved_at": "2026-09-23T00:00:00+00:00",
    } for hs6, r in rates.items()])


def test_agreement_passes_the_gate():
    eng = _engine({"610910": 0.0, "620342": 0.0, "420221": 0.0})
    ben = _benchmark({"610910": 0.0, "620342": 0.0, "420221": 0.0})
    _, res = reconcile(eng, ben)
    assert res.passed and res.compared == 3 and res.mismatched == 0


def test_a_single_material_disagreement_fails_the_gate():
    eng = _engine({"610910": 0.0, "620342": 0.0})
    ben = _benchmark({"610910": 0.0, "620342": 9.6})
    _, res = reconcile(eng, ben)
    assert not res.passed
    assert res.mismatched == 1
    assert res.worst_offenders[0]["hs6"] == "620342"
    assert res.max_abs_difference_pp == pytest.approx(9.6)


def test_rounding_is_tolerated_and_the_tolerance_is_tight():
    eng = _engine({"610910": 12.0})
    ben = _benchmark({"610910": 12.1})
    _, res = reconcile(eng, ben)
    assert res.passed
    _, strict = reconcile(eng, ben, tolerance_pp=0.05)
    assert not strict.passed


def test_an_empty_comparison_is_not_a_pass():
    """The failure mode that would otherwise let a broken chain through unnoticed."""
    eng = _engine({})
    ben = _benchmark({"610910": 0.0})
    _, res = reconcile(eng, ben)
    assert not res.passed
    assert res.compared == 0
    assert "not a pass" in res.note


def test_rows_the_engine_declined_to_resolve_are_not_counted_as_mismatches():
    eng = pd.DataFrame([{
        "hs6": "610910", "destination_code": 918, "year": 2022,
        "applicable_rate_pct": None,
        "applicable_status": TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED.value,
    }])
    ben = _benchmark({"610910": 0.0})
    _, res = reconcile(eng, ben)
    assert res.mismatched == 0
    assert res.benchmark_only == 1
    assert not res.passed          # still not a pass: nothing was actually compared


def test_benchmark_without_provenance_is_rejected(tmp_path: Path):
    p = tmp_path / "bench.csv"
    pd.DataFrame({"hs6": ["610910"], "destination_code": [918], "year": [2022],
                  "beneficiary_iso3": ["BGD"], "published_rate_pct": [0.0]}).to_csv(p, index=False)
    with pytest.raises(ValueError, match="missing"):
        load_benchmark(p)


def test_diagnose_spots_a_constant_offset():
    eng = _engine({f"6109{i:02d}": 2.5 for i in range(10, 30)})
    ben = _benchmark({f"6109{i:02d}": 0.0 for i in range(10, 30)})
    merged, res = reconcile(eng, ben)
    d = diagnose(merged)
    assert not res.passed
    assert d["constant_offset_suspected"] is True
    assert d["median_difference_pp"] == pytest.approx(2.5)


def test_diagnose_handles_nothing_to_diagnose():
    assert diagnose(pd.DataFrame({"difference_pp": []}))["status"] == "nothing_to_diagnose"
