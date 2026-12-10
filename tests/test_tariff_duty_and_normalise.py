"""Tests for duty-expression parsing and extract normalisation.

The duty parser exists to stop a specific or compound duty becoming a percentage, so most
of these assert that it declines. The normaliser exists to stop a wrongly mapped column
producing a plausible table of wrong numbers, so most of those assert the same.
"""
from pathlib import Path

import pandas as pd
import pytest

from beod.tariffs import (
    ColumnMap, DutyKind, Regime, TariffStatus, inspect, normalise, parse_duty,
    summarise, to_benchmark,
)


# ------------------------------------------------------------------- duty parsing


@pytest.mark.parametrize("expression,expected", [
    ("12.00 %", 12.0),
    ("12 %", 12.0),
    ("0.00 %", 0.0),
    ("9,60 %", 9.6),          # EU comma decimal
    ("  6.5%  ", 6.5),
])
def test_pure_ad_valorem_is_parsed(expression, expected):
    d = parse_duty(expression)
    assert d.kind is DutyKind.AD_VALOREM
    assert d.ad_valorem_pct == pytest.approx(expected)
    assert d.usable


@pytest.mark.parametrize("token", ["Free", "free", "duty free", "Exempt", "NIL"])
def test_free_is_zero_not_missing(token):
    d = parse_duty(token)
    assert d.kind is DutyKind.FREE
    assert d.ad_valorem_pct == 0.0
    assert d.usable


@pytest.mark.parametrize("expression", [
    "20.7 EUR / 100 kg",
    "1.50 EUR/kg",
    "185 EUR / tonne",
])
def test_specific_duty_is_refused_not_coerced(expression):
    """A duty per unit is a different percentage for every consignment."""
    d = parse_duty(expression)
    assert d.kind is DutyKind.SPECIFIC
    assert d.ad_valorem_pct is None
    assert d.status is TariffStatus.SPECIFIC_DUTY_NOT_AD_VALOREM
    assert not d.usable


def test_compound_duty_is_refused_even_though_it_contains_a_percentage():
    d = parse_duty("6.5 % + 20.7 EUR / 100 kg")
    assert d.kind is DutyKind.COMPOUND
    assert d.ad_valorem_pct is None
    assert not d.usable
    assert "unit value" in d.note


@pytest.mark.parametrize("expression,kind", [
    ("12 % MAX 17 EUR / 100 kg", DutyKind.AD_VALOREM_WITH_LIMIT),
    ("10 % MIN 2.2 EUR/kg", DutyKind.AD_VALOREM_WITH_LIMIT),
])
def test_capped_ad_valorem_is_reported_as_capped_and_refused(expression, kind):
    d = parse_duty(expression)
    assert d.kind is kind
    assert d.ad_valorem_pct is None
    assert not d.usable


def test_two_different_percentages_are_ambiguous():
    d = parse_duty("8 % / 12 %")
    assert d.status is TariffStatus.AMBIGUOUS_MULTIPLE_BASES
    assert d.ad_valorem_pct is None


def test_empty_and_unrecognised_are_distinguished():
    assert parse_duty("").status is TariffStatus.NO_OBSERVATION
    assert parse_duty(None).status is TariffStatus.NO_OBSERVATION
    assert parse_duty("see footnote 3").kind is DutyKind.UNPARSED


def test_summary_reports_the_share_that_is_not_ad_valorem():
    s = summarise([parse_duty(x) for x in
                   ["12 %", "Free", "20.7 EUR / 100 kg", "6.5 % + 1 EUR/kg"]])
    assert s["total"] == 4
    assert s["usable_ad_valorem"] == 2
    assert s["share_not_ad_valorem"] == pytest.approx(0.5)


# ------------------------------------------------------------------- normalisation


def _extract(tmp_path: Path, rows) -> Path:
    p = tmp_path / "extract.csv"
    pd.DataFrame(rows).to_csv(p, index=False)
    return p


def _cm():
    return ColumnMap(product_code="Goods code", duty_expression="Duty expression",
                     origin="Geographical area", measure_type="Measure type",
                     valid_from="Start date", valid_to="End date")


def _row(code="6109100010", duty="12.00 %", origin="Erga Omnes",
         measure="Third country duty", start="2020-01-01", end=""):
    return {"Goods code": code, "Duty expression": duty, "Geographical area": origin,
            "Measure type": measure, "Start date": start, "End date": end}


def _norm(path, **kw):
    return normalise(path, _cm(), year=kw.pop("year", 2022), destination_iso3="EUN",
                     destination_code=918, hs_nomenclature="HS2017", source="EU_TARIC",
                     source_url="https://ec.europa.eu/taxation_customs/dds2/taric/", **kw)


def test_erga_omnes_becomes_an_mfn_row(tmp_path: Path):
    out, rep = _norm(_extract(tmp_path, [_row()]))
    r = out.iloc[0]
    assert r["regime"] == Regime.MFN.value
    assert r["beneficiary_iso3"] == "WORLD_MFN"
    assert r["rate_ad_valorem_pct"] == pytest.approx(12.0)
    assert r["hs6"] == "610910"
    assert rep["usable_rows"] == 1


def test_a_named_country_becomes_a_preferential_row_for_that_country(tmp_path: Path):
    out, _ = _norm(_extract(tmp_path, [_row(origin="Bangladesh", duty="Free")]),
                   country_to_iso3={"bangladesh": "BGD"})
    r = out.iloc[0]
    assert r["regime"] == Regime.PREFERENTIAL.value
    assert r["beneficiary_iso3"] == "BGD"
    assert r["rate_ad_valorem_pct"] == 0.0
    assert r["status"] == TariffStatus.OBSERVED.value


def test_a_country_group_leaves_the_beneficiary_unresolved(tmp_path: Path):
    """The TARIC analogue of the WITS beneficiary-group problem, handled the same way."""
    out, rep = _norm(_extract(tmp_path, [_row(origin="GSP+ beneficiaries", duty="Free")]))
    r = out.iloc[0]
    assert r["beneficiary_iso3"] == ""
    assert r["beneficiary_group_code"] == "GSP+ beneficiaries"
    assert r["status"] == TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED.value
    assert rep["unresolved_origin_groups"] == ["GSP+ beneficiaries"]
    assert rep["usable_rows"] == 0


def test_a_quota_or_anti_dumping_measure_is_not_recorded_as_an_ordinary_duty(tmp_path: Path):
    rows = [_row(measure="Tariff quota"), _row(measure="Definitive anti-dumping duty")]
    out, _ = _norm(_extract(tmp_path, rows))
    assert (out["status"] == TariffStatus.AMBIGUOUS_MULTIPLE_BASES.value).all()
    assert out["rate_ad_valorem_pct"].isna().all()


def test_a_measure_that_expired_before_the_year_does_not_apply(tmp_path: Path):
    out, _ = _norm(_extract(tmp_path, [_row(start="2015-01-01", end="2019-12-31")]), year=2022)
    r = out.iloc[0]
    assert r["status"] == TariffStatus.NO_OBSERVATION.value
    assert "ended before" in r["notes"]


def test_a_measure_beginning_mid_year_is_flagged_not_averaged(tmp_path: Path):
    out, _ = _norm(_extract(tmp_path, [_row(start="2022-07-01", end="")]), year=2022)
    r = out.iloc[0]
    assert r["status"] == TariffStatus.OBSERVED.value
    assert "part of the year" in r["notes"]


def test_a_short_product_code_is_refused(tmp_path: Path):
    out, _ = _norm(_extract(tmp_path, [_row(code="6109")]))
    assert out.iloc[0]["status"] == TariffStatus.NO_OBSERVATION.value


def test_a_compound_duty_survives_as_a_row_with_its_expression_and_no_rate(tmp_path: Path):
    out, rep = _norm(_extract(tmp_path, [_row(duty="6.5 % + 20.7 EUR / 100 kg")]))
    r = out.iloc[0]
    assert r["rate_ad_valorem_pct"] is None or pd.isna(r["rate_ad_valorem_pct"])
    assert r["duty_expression_raw"] == "6.5 % + 20.7 EUR / 100 kg"
    assert r["duty_kind"] == DutyKind.COMPOUND.value
    assert r["status"] == TariffStatus.SPECIFIC_DUTY_NOT_AD_VALOREM.value
    assert rep["duty_expressions"]["share_not_ad_valorem"] == pytest.approx(1.0)


def test_a_wrong_column_map_raises_rather_than_producing_a_wrong_table(tmp_path: Path):
    path = _extract(tmp_path, [_row()])
    bad = ColumnMap(product_code="Nope", duty_expression="Duty expression",
                    origin="Geographical area", measure_type="Measure type")
    with pytest.raises(ValueError, match="not in"):
        normalise(path, bad, year=2022, destination_iso3="EUN", destination_code=918,
                  hs_nomenclature="HS2017", source="X", source_url="u")


def test_inspect_proposes_a_column_map_and_names_what_is_missing(tmp_path: Path):
    path = _extract(tmp_path, [_row()])
    info = inspect(path)
    proposed = info["proposed_column_map"]
    assert proposed["duty_expression"] == "Duty expression"
    assert proposed["origin"] == "Geographical area"
    assert info["missing_required_roles"] == []
    assert "Goods code" in info["columns"]


def test_benchmark_export_only_carries_usable_rows_for_the_beneficiary(tmp_path: Path):
    rows = [_row(origin="Bangladesh", duty="Free"),
            _row(origin="Bangladesh", duty="6.5 % + 1 EUR/kg", code="6203420000"),
            _row(origin="Erga Omnes", duty="12 %")]
    out, _ = _norm(_extract(tmp_path, rows), country_to_iso3={"bangladesh": "BGD"})
    bench = to_benchmark(out, "BGD")
    assert len(bench) == 1                       # the compound row is excluded
    assert bench.iloc[0]["published_rate_pct"] == 0.0
    assert set(["hs6", "destination_code", "year", "beneficiary_iso3",
                "published_rate_pct", "source", "source_url", "retrieved_at"]).issubset(bench.columns)


def test_an_unsupported_file_type_gives_a_useful_message(tmp_path: Path):
    """Pointing it at an XML API response is an easy mistake and deserves a real answer."""
    p = tmp_path / "response.xml"
    p.write_text("<GenericData/>", encoding="utf-8")
    with pytest.raises(ValueError, match="parse_wits_sdmx"):
        inspect(p)


def test_a_missing_file_is_named(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        inspect(tmp_path / "absent.csv")
