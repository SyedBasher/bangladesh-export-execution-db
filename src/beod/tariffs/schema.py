"""Canonical record schema for the BEOED Trade Access & Tariff Engine.

The grain is ``hs6 x destination x year x regime``, where a regime is the legal basis on
which a rate applies -- MFN, or a named preference scheme. Keeping the regime in the key
rather than collapsing it is what allows the same product-market to carry an MFN rate, a
Bangladesh applicable rate and several competitors' applicable rates without any of them
overwriting another.

Two rules govern every field here and they are enforced in code rather than by convention.

First, an OFFICIAL value is something a tariff authority published. A CALCULATED value is
something this engine derived from OFFICIAL values. They never share a column. Every row
carries ``value_class``, and the calculated columns are absent from the official record
entirely -- they live on the derived frame produced by ``indicators.py``.

Second, the engine fails closed. Where the applicable treatment is unknown, ambiguous, or
rests on an HS concordance that is not one-to-one, the rate is left missing and a status
code says why. It is never silently replaced by the MFN rate. Assuming MFN is the rate
Bangladesh actually pays would quietly erase the entire preference margin the engine
exists to measure.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ValueClass(str, Enum):
    OFFICIAL = "OFFICIAL"
    CALCULATED = "CALCULATED"


class Regime(str, Enum):
    """The legal basis on which a rate applies."""
    MFN = "MFN"
    PREFERENTIAL = "PREFERENTIAL"
    UNKNOWN = "UNKNOWN"


class TariffStatus(str, Enum):
    """Why a rate is, or is not, usable. Anything other than OBSERVED means do not use."""
    OBSERVED = "observed"
    NO_OBSERVATION = "no_observation"
    AMBIGUOUS_MULTIPLE_BASES = "ambiguous_multiple_bases"
    HS_CONCORDANCE_AMBIGUOUS = "hs_concordance_ambiguous"
    HS_REVISION_MISMATCH = "hs_revision_mismatch"
    SCHEME_ELIGIBILITY_UNVERIFIED = "scheme_eligibility_unverified"
    SOURCE_NOT_LOADED = "source_not_loaded"
    SPECIFIC_DUTY_NOT_AD_VALOREM = "specific_duty_not_ad_valorem"


# Columns that carry a number a tariff authority published. Nothing in this list may ever
# be written by a calculation.
OFFICIAL_RATE_COLUMNS = (
    "rate_ad_valorem_pct",
    "rate_min_pct",
    "rate_max_pct",
    "tariff_lines_total",
    "tariff_lines_preferential",
    "tariff_lines_mfn",
)

# Columns this engine derives. None of these may appear on an official record.
CALCULATED_COLUMNS = (
    "bd_preference_margin_pp",
    "tariff_gap_vs_competitor_pp",
    "worst_competitor_gap_pp",
    "post_graduation_rate_pct",
    "graduation_margin_loss_pp",
    "market_access_change_pp",
    "input_tariff_exposure_pct",
    "attractive_but_tariff_constrained",
)


@dataclass(frozen=True)
class TariffRecord:
    """One official observation: one rate, for one product, market, year and regime."""

    # --- identity -------------------------------------------------------------
    hs6: str
    hs_revision: str                 # H0..H6 as published by the source, never inferred
    destination_code: int            # BEOED/BACI numeric destination
    destination_iso3: str
    beneficiary_iso3: str            # who the rate applies TO (BGD, VNM, IND, ...)
    year: int
    regime: Regime

    # --- the official numbers -------------------------------------------------
    rate_ad_valorem_pct: float | None
    rate_measure: str | None         # SimpleAverage, WeightedAverage, AppliedRate
    rate_min_pct: float | None = None
    rate_max_pct: float | None = None
    tariff_lines_total: int | None = None
    tariff_lines_preferential: int | None = None
    tariff_lines_mfn: int | None = None

    # --- legal basis and validity --------------------------------------------
    scheme_name: str | None = None           # "EU EBA", "US GSP for LDCs", ...
    beneficiary_group_code: str | None = None  # TRAINS group, e.g. L50, A22
    effective_from: str | None = None
    effective_to: str | None = None

    # --- provenance -----------------------------------------------------------
    source: str = ""                 # WITS_TRAINS, UK_TRADE_TARIFF, EU_A2M, ...
    source_url: str = ""
    source_vintage: str = ""         # the source's own release identifier
    retrieved_at: str = ""           # ISO timestamp of retrieval
    value_class: ValueClass = ValueClass.OFFICIAL
    status: TariffStatus = TariffStatus.OBSERVED
    notes: str = ""

    def __post_init__(self):
        if self.value_class is not ValueClass.OFFICIAL:
            raise ValueError(
                "TariffRecord holds published values only. Derived measures belong on the "
                "indicator frame, not on an official record."
            )
        if len(self.hs6) != 6 or not self.hs6.isdigit():
            raise ValueError(f"hs6 must be six digits, got {self.hs6!r}")
        if self.status is TariffStatus.OBSERVED and self.rate_ad_valorem_pct is None:
            raise ValueError(
                "A record marked observed must carry a rate. Use a status that explains "
                "the absence instead of recording a missing rate as observed."
            )
        if not self.source or not self.retrieved_at:
            raise ValueError("Every official record must carry its source and retrieval time.")


# Key of the official table. A row is unique on this tuple; two rates for the same key
# under different schemes are two rows, distinguished by scheme_name.
OFFICIAL_KEY = (
    "hs6", "hs_revision", "destination_code", "beneficiary_iso3",
    "year", "regime", "scheme_name",
)

# Key of the product-market view that joins to the BEOED snapshot.
PRODUCT_MARKET_KEY = ("hs6", "destination_code", "year")


@dataclass(frozen=True)
class GraduationScenario:
    """A dated, sourced assumption about when Bangladesh's preferences change.

    This is deliberately not a constant in the code. As of September 2026 Bangladesh is
    scheduled to graduate from LDC status on 24 November 2026 under General Assembly
    resolution 76/8, but the Committee for Development Policy and ECOSOC have recommended
    an extension of the preparatory period and the General Assembly has not yet acted.
    A number that may change by act of the General Assembly is a scenario with a citation,
    not a fact to bake into an engine.
    """
    name: str
    graduation_date: str             # ISO date the LDC-contingent preferences lapse
    preference_end_date: str | None  # when the scheme itself stops applying, if different
    source_url: str
    stated_on: str                   # when this scenario was recorded
    note: str = ""


def assert_no_calculated_in_official(columns) -> None:
    """Guard used by the writers: a calculated column must never reach the official table."""
    leaked = sorted(set(columns) & set(CALCULATED_COLUMNS))
    if leaked:
        raise ValueError(
            f"Calculated columns present on an official tariff table: {leaked}. "
            "Official and derived values are kept in separate frames by design."
        )
