"""Derived market-access measures.

Everything in this module produces CALCULATED values from OFFICIAL inputs, on a frame kept
separate from the official table. Each function returns missing values with a status rather
than a number wherever an input is missing, ambiguous, or drawn from a different
nomenclature, because a preference margin computed against an assumed rate is worse than no
preference margin at all: it looks like evidence.

There is deliberately no composite market-access score. The individual measures each have a
unit and an interpretation -- percentage points of duty -- and collapsing them into an index
would discard exactly that.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .schema import GraduationScenario, Regime, TariffStatus

APPLICABLE_KEY = ["hs6", "destination_code", "year"]


def build_applicable_rates(official: pd.DataFrame, beneficiary_iso3: str,
                           eligibility: pd.DataFrame | None = None) -> pd.DataFrame:
    """Resolve, per product-market-year, the rate a given exporter actually faces.

    The resolution rule is the heart of the engine and it is deliberately strict.

    A preferential rate is used only when there is an official preferential observation for
    this beneficiary *and* the beneficiary's membership of the scheme in that year is
    evidenced in ``eligibility``. Eligibility for a scheme is not the same as the scheme
    being usable -- rules of origin, documentary requirements and product exclusions all sit
    between the two -- so the resolved rate carries ``eligibility_evidence`` recording what
    was actually checked, and the caller can decide how much weight to place on it.

    Where no preferential observation exists the applicable rate is left missing with status
    ``no_observation``. It does *not* fall back to MFN. Bangladesh faces the MFN rate in some
    markets and a preference in others, and assuming the former would erase the margin this
    engine exists to measure while looking like a finding.

    Where two or more preferential observations disagree for the same key, the rate is left
    missing with status ``ambiguous_multiple_bases`` and the competing schemes are listed.
    """
    if official.empty:
        return pd.DataFrame(columns=APPLICABLE_KEY + [
            "applicable_rate_pct", "applicable_basis", "applicable_scheme",
            "applicable_status", "eligibility_evidence"])

    d = official.copy()
    d = d[d["status"].eq(TariffStatus.OBSERVED.value)]

    mine = d[d["beneficiary_iso3"].eq(beneficiary_iso3)
             & d["regime"].eq(Regime.PREFERENTIAL.value)].copy()

    # TRAINS identifies a preference by beneficiary group code (L50, A22) rather than by a
    # scheme name, while a national tariff extract names the scheme. Either identifies the
    # legal basis, so eligibility is matched on whichever the observation carries.
    def _scheme_key(frame: pd.DataFrame) -> pd.Series:
        name = frame["scheme_name"] if "scheme_name" in frame.columns else pd.Series(index=frame.index, dtype=object)
        group = frame["beneficiary_group_code"] if "beneficiary_group_code" in frame.columns else pd.Series(index=frame.index, dtype=object)
        return name.fillna(group).astype("string")

    if not mine.empty:
        mine["scheme_key"] = _scheme_key(mine)

    if eligibility is not None and not mine.empty:
        elig = eligibility.copy()
        if "scheme_key" not in elig.columns:
            elig["scheme_key"] = _scheme_key(elig)
        if "evidence_url" not in elig.columns:
            elig["evidence_url"] = ""
        elig["_ok"] = True
        elig["year"] = pd.to_numeric(elig["year"], errors="coerce").astype("Int64")
        mine["year"] = pd.to_numeric(mine["year"], errors="coerce").astype("Int64")
        mine = mine.merge(
            elig[["beneficiary_iso3", "scheme_key", "year", "_ok", "evidence_url"]].drop_duplicates(
                ["beneficiary_iso3", "scheme_key", "year"]),
            on=["beneficiary_iso3", "scheme_key", "year"], how="left")
        unverified = mine["_ok"].isna()
        mine.loc[unverified, "status"] = TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED.value
        mine["eligibility_evidence"] = mine["evidence_url"].fillna("")
    else:
        mine["eligibility_evidence"] = ""
        if not mine.empty:
            mine["status"] = TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED.value

    rows = []
    grouped = mine.groupby(APPLICABLE_KEY, dropna=False) if not mine.empty else []
    seen = set()
    for keys, g in grouped:
        seen.add(keys)
        verified = g[g["status"].eq(TariffStatus.OBSERVED.value)]
        if verified.empty:
            # A preference exists but membership is not evidenced. The rate is withheld,
            # not carried with a warning label: a number in the rate column gets used.
            rows.append(dict(zip(APPLICABLE_KEY, keys), **{
                "applicable_rate_pct": np.nan,
                "applicable_basis": Regime.UNKNOWN.value,
                "applicable_scheme": "; ".join(sorted(set(g["scheme_key"].dropna().astype(str)))) or None,
                "applicable_status": TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED.value,
                "eligibility_evidence": "",
            }))
            continue
        g = verified
        rates = g["rate_ad_valorem_pct"].dropna().unique()
        if len(rates) == 1:
            rows.append(dict(zip(APPLICABLE_KEY, keys), **{
                "applicable_rate_pct": float(rates[0]),
                "applicable_basis": Regime.PREFERENTIAL.value,
                "applicable_scheme": "; ".join(sorted(set(g["scheme_key"].dropna().astype(str)))) or None,
                "applicable_status": TariffStatus.OBSERVED.value,
                "eligibility_evidence": "; ".join(sorted(set(g["eligibility_evidence"].dropna()))),
            }))
        else:
            rows.append(dict(zip(APPLICABLE_KEY, keys), **{
                "applicable_rate_pct": np.nan,
                "applicable_basis": Regime.UNKNOWN.value,
                "applicable_scheme": "; ".join(sorted(set(g["scheme_key"].dropna().astype(str)))) or None,
                "applicable_status": TariffStatus.AMBIGUOUS_MULTIPLE_BASES.value,
                "eligibility_evidence": "",
            }))

    # Product-markets with an MFN observation but no preferential one for this beneficiary.
    mfn = d[d["regime"].eq(Regime.MFN.value)].drop_duplicates(APPLICABLE_KEY)
    for keys in mfn[APPLICABLE_KEY].itertuples(index=False, name=None):
        if keys in seen:
            continue
        rows.append(dict(zip(APPLICABLE_KEY, keys), **{
            "applicable_rate_pct": np.nan,
            "applicable_basis": Regime.UNKNOWN.value,
            "applicable_scheme": None,
            "applicable_status": TariffStatus.NO_OBSERVATION.value,
            "eligibility_evidence": "",
        }))
    return pd.DataFrame(rows)


def mfn_rates(official: pd.DataFrame) -> pd.DataFrame:
    """The MFN schedule per product-market-year, from official observations only."""
    d = official[official["regime"].eq(Regime.MFN.value)
                 & official["status"].eq(TariffStatus.OBSERVED.value)]
    if d.empty:
        return pd.DataFrame(columns=APPLICABLE_KEY + ["mfn_rate_pct", "mfn_measure"])
    out = (d.groupby(APPLICABLE_KEY, dropna=False)
             .agg(mfn_rate_pct=("rate_ad_valorem_pct", "mean"),
                  mfn_measure=("rate_measure", "first"),
                  mfn_observations=("rate_ad_valorem_pct", "size"))
             .reset_index())
    return out


def preference_margin(applicable: pd.DataFrame, mfn: pd.DataFrame) -> pd.DataFrame:
    """Margin in percentage points: what the preference is worth against the MFN rate.

        bd_preference_margin_pp = mfn_rate_pct - applicable_rate_pct

    Computed only where both legs are official observations for the same product, market
    and year. A positive margin means Bangladesh pays less than a supplier without the
    preference; zero means the preference is worth nothing there, which is a finding in its
    own right and is kept rather than dropped.
    """
    out = applicable.merge(mfn, on=APPLICABLE_KEY, how="outer")
    usable = (out["applicable_status"].eq(TariffStatus.OBSERVED.value)
              & out["applicable_rate_pct"].notna() & out["mfn_rate_pct"].notna())
    out["bd_preference_margin_pp"] = np.where(
        usable, out["mfn_rate_pct"] - out["applicable_rate_pct"], np.nan)
    out["preference_margin_status"] = np.where(
        usable, TariffStatus.OBSERVED.value,
        out["applicable_status"].fillna(TariffStatus.NO_OBSERVATION.value))
    return out


def competitor_gaps(applicable_bd: pd.DataFrame,
                    applicable_competitors: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Bangladesh's duty disadvantage against each named competitor, in percentage points.

        tariff_gap_vs_competitor_pp = bd_applicable_rate - competitor_applicable_rate

    Positive means Bangladesh pays more. The competitor set is a deliberate choice rather
    than every exporter in the market: an average over all suppliers would be dominated by
    countries that ship nothing and would hide the one rival whose access actually binds.
    """
    frames = []
    for iso3, comp in applicable_competitors.items():
        c = comp[APPLICABLE_KEY + ["applicable_rate_pct", "applicable_status",
                                   "applicable_basis", "applicable_scheme"]].copy()
        c = c.rename(columns={
            "applicable_rate_pct": "competitor_rate_pct",
            "applicable_status": "competitor_status",
            "applicable_basis": "competitor_basis",
            "applicable_scheme": "competitor_scheme",
        })
        c["competitor_iso3"] = iso3
        frames.append(c)
    if not frames:
        return pd.DataFrame(columns=APPLICABLE_KEY + ["competitor_iso3"])
    comp = pd.concat(frames, ignore_index=True)

    out = applicable_bd[APPLICABLE_KEY + ["applicable_rate_pct", "applicable_status"]].merge(
        comp, on=APPLICABLE_KEY, how="inner")
    both = (out["applicable_status"].eq(TariffStatus.OBSERVED.value)
            & out["competitor_status"].eq(TariffStatus.OBSERVED.value)
            & out["applicable_rate_pct"].notna() & out["competitor_rate_pct"].notna())
    out["tariff_gap_vs_competitor_pp"] = np.where(
        both, out["applicable_rate_pct"] - out["competitor_rate_pct"], np.nan)
    out["gap_status"] = np.where(both, TariffStatus.OBSERVED.value,
                                 TariffStatus.NO_OBSERVATION.value)
    return out


def worst_competitor_gap(gaps: pd.DataFrame) -> pd.DataFrame:
    """The single competitor against which Bangladesh is worst off in each product-market."""
    d = gaps[gaps["gap_status"].eq(TariffStatus.OBSERVED.value)]
    if d.empty:
        return pd.DataFrame(columns=APPLICABLE_KEY + ["worst_competitor_gap_pp",
                                                      "worst_competitor_iso3"])
    idx = d.groupby(APPLICABLE_KEY)["tariff_gap_vs_competitor_pp"].idxmax()
    out = d.loc[idx, APPLICABLE_KEY + ["tariff_gap_vs_competitor_pp", "competitor_iso3"]]
    return out.rename(columns={"tariff_gap_vs_competitor_pp": "worst_competitor_gap_pp",
                               "competitor_iso3": "worst_competitor_iso3"})


def graduation_impact(margins: pd.DataFrame, scenario: GraduationScenario,
                      post_graduation_rates: pd.DataFrame | None = None) -> pd.DataFrame:
    """What Bangladesh pays once an LDC-contingent preference lapses, under one scenario.

        graduation_margin_loss_pp = post_graduation_rate_pct - applicable_rate_pct

    Where the successor treatment is known -- a standard GSP rate, or a transition
    arrangement published by the granting authority -- supply it in
    ``post_graduation_rates`` and the loss is computed against it. Where it is not known,
    the successor defaults to the MFN rate, which is the legal floor of what an exporter
    with no preference pays, and the row is flagged so that a default is never mistaken for
    a published successor rate.

    The scenario itself carries its own date and citation. Bangladesh's graduation is
    scheduled but has been the subject of an extension recommendation that the General
    Assembly has not yet acted on, so the date belongs in configuration with a source
    attached, not in code.
    """
    out = margins.copy()
    out["graduation_scenario"] = scenario.name
    out["graduation_date"] = scenario.graduation_date
    out["graduation_scenario_source"] = scenario.source_url

    if post_graduation_rates is not None and not post_graduation_rates.empty:
        out = out.merge(post_graduation_rates[APPLICABLE_KEY + ["post_graduation_rate_pct"]],
                        on=APPLICABLE_KEY, how="left")
        out["post_graduation_basis"] = np.where(
            out["post_graduation_rate_pct"].notna(), "published_successor_rate", pd.NA)
    else:
        out["post_graduation_rate_pct"] = np.nan
        out["post_graduation_basis"] = pd.NA

    fallback = out["post_graduation_rate_pct"].isna() & out["mfn_rate_pct"].notna()
    out.loc[fallback, "post_graduation_rate_pct"] = out.loc[fallback, "mfn_rate_pct"]
    out.loc[fallback, "post_graduation_basis"] = "assumed_mfn_no_successor_published"

    computable = (out["preference_margin_status"].eq(TariffStatus.OBSERVED.value)
                  & out["post_graduation_rate_pct"].notna()
                  & out["applicable_rate_pct"].notna())
    out["graduation_margin_loss_pp"] = np.where(
        computable, out["post_graduation_rate_pct"] - out["applicable_rate_pct"], np.nan)
    return out


def restrict_to_competitor_sets(gaps: pd.DataFrame,
                                sets_by_hs6: dict[str, list[str]]) -> pd.DataFrame:
    """Keep each product's gaps only against the competitors chosen for its sector.

    The configuration names a competitor set per sector because the rival that binds in
    jute is not the one that binds in knitwear. A gap against a country outside the
    product's set is dropped rather than left to become the "worst competitor".
    """
    if gaps.empty:
        return gaps
    allowed = {(str(h).zfill(6), c) for h, cs in sets_by_hs6.items() for c in cs}
    keep = [(str(h).zfill(6), c) in allowed
            for h, c in zip(gaps["hs6"], gaps["competitor_iso3"])]
    return gaps.loc[keep].reset_index(drop=True)


def market_access_change(margins_by_year: pd.DataFrame, lag: int = 1) -> pd.DataFrame:
    """Year-on-year movement in the rate Bangladesh faces, in percentage points.

    Positive means access deteriorated. Computed only between two years that are both
    official observations for the same product-market, so a gap in coverage never reads as
    a tariff change.
    """
    d = margins_by_year.sort_values(["hs6", "destination_code", "year"]).copy()
    grp = d.groupby(["hs6", "destination_code"], dropna=False)
    d["_prev_rate"] = grp["applicable_rate_pct"].shift(lag)
    d["_prev_year"] = grp["year"].shift(lag)
    d["_prev_status"] = grp["applicable_status"].shift(lag)
    ok = (d["applicable_status"].eq(TariffStatus.OBSERVED.value)
          & d["_prev_status"].eq(TariffStatus.OBSERVED.value)
          & d["applicable_rate_pct"].notna() & d["_prev_rate"].notna()
          & (d["year"] - d["_prev_year"]).eq(lag))
    d["market_access_change_pp"] = np.where(ok, d["applicable_rate_pct"] - d["_prev_rate"], np.nan)
    d["market_access_change_from_year"] = np.where(ok, d["_prev_year"], np.nan)
    return d.drop(columns=["_prev_rate", "_prev_year", "_prev_status"])


def input_tariff_exposure(output_products: pd.DataFrame,
                          input_linkage: pd.DataFrame | None,
                          bd_import_tariffs: pd.DataFrame | None) -> pd.DataFrame:
    """Duty Bangladesh charges on the inputs an export product uses, weighted by the linkage.

        input_tariff_exposure_pct = sum_i w_i * bd_import_tariff_i

    This is only defensible when someone has supplied an explicit output-to-input mapping
    with weights that sum to one -- from an input-output table, a SAM, or a documented
    bill of materials. Without one the function returns the exposure as missing rather than
    inventing a linkage from HS proximity, because two products sharing an HS chapter tells
    you nothing about whether one is an input to the other.
    """
    out = output_products[["hs6"]].drop_duplicates().copy()
    if input_linkage is None or bd_import_tariffs is None:
        out["input_tariff_exposure_pct"] = np.nan
        out["input_exposure_status"] = TariffStatus.SOURCE_NOT_LOADED.value
        return out

    need = {"output_hs6", "input_hs6", "weight"}
    if not need.issubset(input_linkage.columns):
        raise ValueError(f"input_linkage requires columns {sorted(need)}")

    link = input_linkage.copy()
    link["output_hs6"] = link["output_hs6"].astype(str).str.zfill(6)
    link["input_hs6"] = link["input_hs6"].astype(str).str.zfill(6)
    totals = link.groupby("output_hs6")["weight"].sum()
    bad = totals[(totals - 1.0).abs() > 1e-6]
    if len(bad):
        raise ValueError(
            f"input linkage weights must sum to 1 per output product; {len(bad)} do not, "
            f"first offenders: {list(bad.index[:5])}")

    tar = bd_import_tariffs.rename(columns={"hs6": "input_hs6"}).copy()
    tar["input_hs6"] = tar["input_hs6"].astype(str).str.zfill(6)
    m = link.merge(tar[["input_hs6", "rate_ad_valorem_pct"]], on="input_hs6", how="left")
    m["_w"] = m["weight"] * m["rate_ad_valorem_pct"]
    agg = m.groupby("output_hs6").agg(
        input_tariff_exposure_pct=("_w", "sum"),
        inputs_total=("input_hs6", "size"),
        inputs_with_tariff=("rate_ad_valorem_pct", "count"))
    agg["input_exposure_status"] = np.where(
        agg["inputs_with_tariff"].eq(agg["inputs_total"]),
        TariffStatus.OBSERVED.value, TariffStatus.NO_OBSERVATION.value)
    # An exposure computed over only some of the inputs is not the exposure.
    agg.loc[agg["input_exposure_status"].ne(TariffStatus.OBSERVED.value),
            "input_tariff_exposure_pct"] = np.nan
    return out.merge(agg.reset_index().rename(columns={"output_hs6": "hs6"}),
                     on="hs6", how="left")


def flag_attractive_but_tariff_constrained(
    product_market: pd.DataFrame,
    margins: pd.DataFrame,
    gaps: pd.DataFrame | None = None,
    attractiveness_percentile: float = 0.75,
    disadvantage_threshold_pp: float = 5.0,
) -> pd.DataFrame:
    """Opportunities that look good on demand and capability but are weak on access.

    The flag fires where the product-market sits in the top quantile of BEOED's
    ``market_attractiveness``, the capability screen is not "distant or unobserved", and
    Bangladesh faces a duty disadvantage of at least ``disadvantage_threshold_pp``
    percentage points against the competitor it is worst off against.

    It is a filter for investigation, not a ranking, and it fires only where the tariff
    inputs are official observations: a product-market with no tariff data is not flagged
    as unconstrained, it is simply not assessed, and ``tariff_assessment_status`` says so.
    """
    out = product_market.merge(
        margins[APPLICABLE_KEY + ["applicable_rate_pct", "applicable_status",
                                  "mfn_rate_pct", "bd_preference_margin_pp",
                                  "preference_margin_status"]],
        on=[k for k in APPLICABLE_KEY if k in product_market.columns], how="left")

    if gaps is not None and not gaps.empty:
        out = out.merge(worst_competitor_gap(gaps),
                        on=[k for k in APPLICABLE_KEY if k in out.columns], how="left")
    else:
        out["worst_competitor_gap_pp"] = np.nan
        out["worst_competitor_iso3"] = pd.NA

    attractive = pd.Series(False, index=out.index)
    if "market_attractiveness" in out.columns:
        cut = out["market_attractiveness"].quantile(attractiveness_percentile)
        attractive = out["market_attractiveness"].ge(cut)

    capable = pd.Series(True, index=out.index)
    if "capability_status" in out.columns:
        capable = out["capability_status"].ne("distant_or_unobserved")

    assessed = out["worst_competitor_gap_pp"].notna()
    out["tariff_assessment_status"] = np.where(
        assessed, TariffStatus.OBSERVED.value, TariffStatus.NO_OBSERVATION.value)
    out["attractive_but_tariff_constrained"] = (
        assessed & attractive & capable
        & out["worst_competitor_gap_pp"].ge(disadvantage_threshold_pp))
    return out
