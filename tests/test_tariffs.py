"""Tests for the Trade Access & Tariff Engine.

The engine's value rests entirely on refusing to produce a number it cannot support, so
most of what is tested here is refusal: that an unknown legal basis does not become MFN,
that a preference with no evidence of membership does not become a margin, that a code from
another HS revision is dropped rather than approximated, and that a published rate and a
derived measure never meet in the same column.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from beod.tariffs import (
    GraduationScenario, Regime, TariffRecord, TariffStatus, ValueClass,
    assert_no_calculated_in_official, build_applicable_rates, competitor_gaps,
    flag_attractive_but_tariff_constrained, graduation_impact, input_tariff_exposure,
    map_to_beoed_nomenclature, market_access_change, mfn_rates, nomenclature_of,
    parse_wits_sdmx, preference_margin, usable, wits_query_url, worst_competitor_gap,
)

FIXTURE = Path(__file__).parent / "fixtures" / "wits_trains_sample.xml"
RETRIEVED = "2026-09-23T00:00:00+00:00"


def _parsed():
    return parse_wits_sdmx(
        FIXTURE.read_text(encoding="utf-8"), source_url="fixture://wits",
        retrieved_at=RETRIEVED,
        destination_lookup={"918": (918, "EUN"), "840": (842, "USA"),
                            "124": (124, "CAN"), "392": (392, "JPN")},
        beneficiary_for_partner={"L50": "BGD"},
    )


def _concorded():
    d = map_to_beoed_nomenclature(_parsed())
    d = d[usable(d)].copy()
    d["hs6"] = d["hs6_beoed"]
    return d


# --------------------------------------------------------------------------- parsing


def test_parser_reproduces_the_observation_retrieved_from_the_live_endpoint():
    """Series 1 of the fixture is real: USA, World, 010120, 2000, 2.825% simple-average MFN."""
    d = _parsed()
    row = d[(d.reporter_code == "840") & (d.hs6 == "010120") & (d.year == 2000)].iloc[0]
    assert row["rate_ad_valorem_pct"] == pytest.approx(2.825, abs=1e-6)
    assert row["regime"] == Regime.MFN.value
    assert row["hs_nomenclature"] == "HS1996"
    assert row["tariff_lines_mfn"] == 4
    assert row["rate_measure"] == "SimpleAverage"
    assert row["value_class"] == ValueClass.OFFICIAL.value


def test_parser_carries_provenance_on_every_row():
    d = _parsed()
    assert (d["source"] == "WITS_TRAINS").all()
    assert (d["retrieved_at"] == RETRIEVED).all()
    assert (d["source_url"] != "").all()


def test_missing_observation_becomes_a_status_not_a_dropped_row():
    d = _parsed()
    row = d[(d.reporter_code == "124") & (d.hs6 == "871200")].iloc[0]
    assert pd.isna(row["rate_ad_valorem_pct"])
    assert row["status"] == TariffStatus.NO_OBSERVATION.value


def test_unrecognised_tariff_type_is_ambiguous_not_assumed_mfn():
    """A bound rate is not an applied rate; treating it as MFN would be a silent error."""
    d = _parsed()
    row = d[(d.reporter_code == "392") & (d.hs6 == "300490")].iloc[0]
    assert row["regime"] == Regime.UNKNOWN.value
    assert row["status"] == TariffStatus.AMBIGUOUS_MULTIPLE_BASES.value


def test_query_url_uses_the_documented_dimension_order():
    url = wits_query_url("918", "000", "610910", 2018, 2022)
    assert "/.918.000.610910.reported/" in url
    assert "startperiod=2018" in url and "endperiod=2022" in url


# ----------------------------------------------------------------- HS concordance


def test_nomencode_mapping():
    assert nomenclature_of("H4") == "HS2012"
    assert nomenclature_of("H6") == "HS2022"
    assert nomenclature_of("ZZ") is None


def test_rows_from_another_revision_are_dropped_without_a_correspondence_table():
    d = map_to_beoed_nomenclature(_parsed())
    other = d[d["hs_nomenclature"].ne("HS2012")]
    assert len(other) > 0
    assert (other["concordance_status"] == TariffStatus.HS_REVISION_MISMATCH.value).all()
    assert other["hs6_beoed"].isna().all()
    assert not usable(d).loc[other.index].any()


def test_one_to_one_correspondence_is_mapped_and_a_split_is_refused():
    frame = pd.DataFrame({
        "hs6": ["111111", "222222"],
        "hs_nomenclature": ["HS2017", "HS2017"],
    })
    corr = pd.DataFrame({
        "from_nomenclature": ["HS2017", "HS2017", "HS2017"],
        "from_hs6": ["111111", "222222", "222222"],
        "to_nomenclature": ["HS2012", "HS2012", "HS2012"],
        # 222222 splits into two HS2012 codes: there is no defensible single target.
        "to_hs6": ["999999", "888888", "777777"],
    })
    out = map_to_beoed_nomenclature(frame, corr)
    clean = out[out.hs6 == "111111"].iloc[0]
    split = out[out.hs6 == "222222"].iloc[0]
    assert clean["hs6_beoed"] == "999999"
    assert clean["concordance_status"] == TariffStatus.OBSERVED.value
    assert pd.isna(split["hs6_beoed"])
    assert split["concordance_status"] == TariffStatus.HS_CONCORDANCE_AMBIGUOUS.value


# ------------------------------------------------------- applicable-rate resolution


def test_no_preferential_observation_never_falls_back_to_mfn():
    """The single most damaging shortcut available, and the one the engine must refuse."""
    d = _concorded()
    bd = build_applicable_rates(d, "BGD")
    usa = bd[(bd.destination_code == 842) & (bd.hs6 == "610910")]
    assert len(usa) > 0
    assert usa["applicable_rate_pct"].isna().all()
    assert (usa["applicable_status"] == TariffStatus.NO_OBSERVATION.value).all()
    # The MFN rate exists for the same key and must not have leaked across.
    m = mfn_rates(d)
    assert m[(m.destination_code == 842) & (m.hs6 == "610910")]["mfn_rate_pct"].notna().all()


def test_preference_without_evidence_of_membership_is_unverified():
    d = _concorded()
    bd = build_applicable_rates(d, "BGD")
    eu = bd[(bd.destination_code == 918) & (bd.hs6 == "610910")]
    assert (eu["applicable_status"] == TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED.value).all()
    margins = preference_margin(bd, mfn_rates(d))
    assert margins["bd_preference_margin_pp"].isna().all()


def test_preference_with_evidence_produces_a_margin():
    d = _concorded()
    elig = pd.DataFrame({
        "beneficiary_iso3": ["BGD", "BGD"], "scheme_key": ["L50", "L50"],
        "year": [2021, 2022],
        "evidence_url": ["https://example.org/a", "https://example.org/b"],
    })
    bd = build_applicable_rates(d, "BGD", eligibility=elig)
    margins = preference_margin(bd, mfn_rates(d))
    eu = margins[(margins.destination_code == 918) & (margins.year == 2022)].iloc[0]
    assert eu["applicable_rate_pct"] == pytest.approx(0.0)
    assert eu["mfn_rate_pct"] == pytest.approx(12.0)
    assert eu["bd_preference_margin_pp"] == pytest.approx(12.0)
    assert eu["preference_margin_status"] == TariffStatus.OBSERVED.value


def test_contradictory_preferential_rates_are_ambiguous_not_averaged():
    base = {
        "hs6": "610910", "hs_revision": "H4", "destination_code": 918,
        "destination_iso3": "EUN", "beneficiary_iso3": "BGD", "year": 2022,
        "regime": Regime.PREFERENTIAL.value, "rate_measure": "SimpleAverage",
        "status": TariffStatus.OBSERVED.value, "beneficiary_group_code": None,
    }
    d = pd.DataFrame([
        {**base, "rate_ad_valorem_pct": 0.0, "scheme_name": "EBA"},
        {**base, "rate_ad_valorem_pct": 6.5, "scheme_name": "GSP standard"},
    ])
    elig = pd.DataFrame({"beneficiary_iso3": ["BGD", "BGD"],
                         "scheme_key": ["EBA", "GSP standard"],
                         "year": [2022, 2022], "evidence_url": ["u", "u"]})
    out = build_applicable_rates(d, "BGD", eligibility=elig).iloc[0]
    assert pd.isna(out["applicable_rate_pct"])
    assert out["applicable_status"] == TariffStatus.AMBIGUOUS_MULTIPLE_BASES.value
    assert "EBA" in out["applicable_scheme"] and "GSP" in out["applicable_scheme"]


# --------------------------------------------------------------------- indicators


def _bd_and_competitor(bd_rate, comp_rate, dest=918, year=2022):
    key = {"hs6": "610910", "destination_code": dest, "year": year}
    bd = pd.DataFrame([{**key, "applicable_rate_pct": bd_rate,
                        "applicable_status": TariffStatus.OBSERVED.value,
                        "applicable_basis": Regime.PREFERENTIAL.value,
                        "applicable_scheme": "EBA"}])
    comp = pd.DataFrame([{**key, "applicable_rate_pct": comp_rate,
                          "applicable_status": TariffStatus.OBSERVED.value,
                          "applicable_basis": Regime.MFN.value,
                          "applicable_scheme": None}])
    return bd, comp


def test_competitor_gap_sign_means_disadvantage_when_positive():
    bd, comp = _bd_and_competitor(bd_rate=9.6, comp_rate=0.0)
    gaps = competitor_gaps(bd, {"VNM": comp})
    assert gaps["tariff_gap_vs_competitor_pp"].iloc[0] == pytest.approx(9.6)
    bd2, comp2 = _bd_and_competitor(bd_rate=0.0, comp_rate=12.0)
    gaps2 = competitor_gaps(bd2, {"VNM": comp2})
    assert gaps2["tariff_gap_vs_competitor_pp"].iloc[0] == pytest.approx(-12.0)


def test_gap_is_not_computed_against_an_unverified_competitor_rate():
    bd, comp = _bd_and_competitor(bd_rate=0.0, comp_rate=12.0)
    comp["applicable_status"] = TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED.value
    gaps = competitor_gaps(bd, {"VNM": comp})
    assert gaps["tariff_gap_vs_competitor_pp"].isna().all()


def test_worst_competitor_gap_picks_the_binding_rival():
    bd, c1 = _bd_and_competitor(bd_rate=9.6, comp_rate=0.0)
    _, c2 = _bd_and_competitor(bd_rate=9.6, comp_rate=6.0)
    gaps = competitor_gaps(bd, {"VNM": c1, "IND": c2})
    worst = worst_competitor_gap(gaps).iloc[0]
    assert worst["worst_competitor_iso3"] == "VNM"
    assert worst["worst_competitor_gap_pp"] == pytest.approx(9.6)


def test_graduation_loss_defaults_to_mfn_and_says_so():
    margins = pd.DataFrame([{
        "hs6": "610910", "destination_code": 918, "year": 2022,
        "applicable_rate_pct": 0.0, "applicable_status": TariffStatus.OBSERVED.value,
        "mfn_rate_pct": 12.0, "bd_preference_margin_pp": 12.0,
        "preference_margin_status": TariffStatus.OBSERVED.value,
    }])
    sc = GraduationScenario(name="scheduled", graduation_date="2026-11-24",
                            preference_end_date=None, source_url="https://un.example",
                            stated_on="2026-09-23")
    out = graduation_impact(margins, sc).iloc[0]
    assert out["graduation_margin_loss_pp"] == pytest.approx(12.0)
    assert out["post_graduation_basis"] == "assumed_mfn_no_successor_published"
    assert out["graduation_scenario_source"] == "https://un.example"


def test_published_successor_rate_beats_the_mfn_default():
    margins = pd.DataFrame([{
        "hs6": "610910", "destination_code": 918, "year": 2022,
        "applicable_rate_pct": 0.0, "applicable_status": TariffStatus.OBSERVED.value,
        "mfn_rate_pct": 12.0, "bd_preference_margin_pp": 12.0,
        "preference_margin_status": TariffStatus.OBSERVED.value,
    }])
    successor = pd.DataFrame([{"hs6": "610910", "destination_code": 918, "year": 2022,
                               "post_graduation_rate_pct": 9.6}])
    sc = GraduationScenario("s", "2026-11-24", None, "https://un.example", "2026-09-23")
    out = graduation_impact(margins, sc, successor).iloc[0]
    assert out["graduation_margin_loss_pp"] == pytest.approx(9.6)
    assert out["post_graduation_basis"] == "published_successor_rate"


def test_market_access_change_needs_two_adjacent_observed_years():
    d = pd.DataFrame([
        {"hs6": "610910", "destination_code": 918, "year": 2020, "applicable_rate_pct": 0.0,
         "applicable_status": TariffStatus.OBSERVED.value},
        {"hs6": "610910", "destination_code": 918, "year": 2021, "applicable_rate_pct": 6.0,
         "applicable_status": TariffStatus.OBSERVED.value},
        # 2023 is not adjacent to 2021: a coverage gap must not read as a tariff change.
        {"hs6": "610910", "destination_code": 918, "year": 2023, "applicable_rate_pct": 9.0,
         "applicable_status": TariffStatus.OBSERVED.value},
    ])
    out = market_access_change(d).set_index("year")
    assert pd.isna(out.loc[2020, "market_access_change_pp"])
    assert out.loc[2021, "market_access_change_pp"] == pytest.approx(6.0)
    assert pd.isna(out.loc[2023, "market_access_change_pp"])


def test_input_exposure_requires_a_linkage_and_refuses_partial_coverage():
    products = pd.DataFrame({"hs6": ["610910"]})
    assert input_tariff_exposure(products, None, None)["input_exposure_status"].iloc[0] == \
        TariffStatus.SOURCE_NOT_LOADED.value

    link = pd.DataFrame({"output_hs6": ["610910", "610910"],
                         "input_hs6": ["520100", "320416"], "weight": [0.6, 0.4]})
    tariffs = pd.DataFrame({"hs6": ["520100", "320416"], "rate_ad_valorem_pct": [5.0, 10.0]})
    full = input_tariff_exposure(products, link, tariffs).iloc[0]
    assert full["input_tariff_exposure_pct"] == pytest.approx(0.6 * 5 + 0.4 * 10)
    assert full["input_exposure_status"] == TariffStatus.OBSERVED.value

    partial = input_tariff_exposure(products, link, tariffs.iloc[:1]).iloc[0]
    assert pd.isna(partial["input_tariff_exposure_pct"])


def test_input_linkage_weights_must_sum_to_one():
    products = pd.DataFrame({"hs6": ["610910"]})
    link = pd.DataFrame({"output_hs6": ["610910", "610910"],
                         "input_hs6": ["520100", "320416"], "weight": [0.6, 0.6]})
    tariffs = pd.DataFrame({"hs6": ["520100", "320416"], "rate_ad_valorem_pct": [5.0, 10.0]})
    with pytest.raises(ValueError, match="sum to 1"):
        input_tariff_exposure(products, link, tariffs)


def test_attractive_but_constrained_flag_and_unassessed_rows():
    pm = pd.DataFrame({
        "hs6": ["610910", "620342"], "destination_code": [918, 918], "year": [2022, 2022],
        "market_attractiveness": [95.0, 96.0],
        "capability_status": ["established_rca", "established_rca"],
    })
    margins = pd.DataFrame({
        "hs6": ["610910", "620342"], "destination_code": [918, 918], "year": [2022, 2022],
        "applicable_rate_pct": [9.6, 0.0],
        "applicable_status": [TariffStatus.OBSERVED.value] * 2,
        "mfn_rate_pct": [12.0, 12.0], "bd_preference_margin_pp": [2.4, 12.0],
        "preference_margin_status": [TariffStatus.OBSERVED.value] * 2,
    })
    bd = margins.rename(columns={})[["hs6", "destination_code", "year",
                                     "applicable_rate_pct", "applicable_status"]]
    comp = bd.copy()
    comp["applicable_rate_pct"] = [0.0, 0.0]
    comp["applicable_basis"] = Regime.MFN.value
    comp["applicable_scheme"] = None
    gaps = competitor_gaps(bd, {"VNM": comp})
    out = flag_attractive_but_tariff_constrained(pm, margins, gaps,
                                                 attractiveness_percentile=0.0,
                                                 disadvantage_threshold_pp=5.0)
    flagged = out.set_index("hs6")["attractive_but_tariff_constrained"]
    assert bool(flagged.loc["610910"]) is True      # 9.6pp behind Vietnam
    assert bool(flagged.loc["620342"]) is False     # level with Vietnam
    assert (out["tariff_assessment_status"] == TariffStatus.OBSERVED.value).all()


def test_a_product_market_with_no_tariff_data_is_unassessed_not_unconstrained():
    pm = pd.DataFrame({"hs6": ["999999"], "destination_code": [918], "year": [2022],
                       "market_attractiveness": [99.0],
                       "capability_status": ["established_rca"]})
    empty = pd.DataFrame(columns=["hs6", "destination_code", "year", "applicable_rate_pct",
                                  "applicable_status", "mfn_rate_pct",
                                  "bd_preference_margin_pp", "preference_margin_status"])
    out = flag_attractive_but_tariff_constrained(pm, empty, None).iloc[0]
    assert out["tariff_assessment_status"] == TariffStatus.NO_OBSERVATION.value
    assert bool(out["attractive_but_tariff_constrained"]) is False


# ------------------------------------------------------------- official/derived split


def test_calculated_columns_cannot_reach_the_official_table():
    with pytest.raises(ValueError, match="Calculated columns"):
        assert_no_calculated_in_official(["hs6", "rate_ad_valorem_pct",
                                          "bd_preference_margin_pp"])


def test_official_record_rejects_a_calculated_value_class():
    with pytest.raises(ValueError, match="published values only"):
        TariffRecord(hs6="610910", hs_revision="H4", destination_code=918,
                     destination_iso3="EUN", beneficiary_iso3="BGD", year=2022,
                     regime=Regime.MFN, rate_ad_valorem_pct=12.0,
                     rate_measure="SimpleAverage", source="WITS_TRAINS",
                     retrieved_at=RETRIEVED, value_class=ValueClass.CALCULATED)


def test_observed_record_must_carry_a_rate():
    with pytest.raises(ValueError, match="marked observed must carry a rate"):
        TariffRecord(hs6="610910", hs_revision="H4", destination_code=918,
                     destination_iso3="EUN", beneficiary_iso3="BGD", year=2022,
                     regime=Regime.MFN, rate_ad_valorem_pct=None,
                     rate_measure="SimpleAverage", source="WITS_TRAINS",
                     retrieved_at=RETRIEVED)


def test_official_record_requires_provenance():
    with pytest.raises(ValueError, match="source and retrieval time"):
        TariffRecord(hs6="610910", hs_revision="H4", destination_code=918,
                     destination_iso3="EUN", beneficiary_iso3="BGD", year=2022,
                     regime=Regime.MFN, rate_ad_valorem_pct=12.0,
                     rate_measure="SimpleAverage", source="", retrieved_at="")
