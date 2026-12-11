"""BEOED Trade Access & Tariff Engine.

An additional analytical layer in BEOED, not a separate product. It sits between
destination demand and execution probability in the chain the database is built around:

    product capability -> HS6 -> destination demand -> competition
        -> tariff and preference conditions -> execution probability

It answers whether Bangladesh actually has favourable access to a product-market, how that
compares with the rivals who matter there, and what happens to the advantage when an
LDC-contingent preference lapses. It does not duplicate the trade, product-space,
capability, firm or execution layers; it joins to them on ``hs6 x destination x year``.

The design rule throughout is that a published rate and a derived measure never share a
column, and that an unknown legal basis produces a missing value with a reason rather than
a plausible number. See ``docs/tariff_engine.md`` for the schema and
``docs/tariff_feasibility_audit.md`` for what each source was actually found to provide.
"""
from .schema import (  # noqa: F401
    TariffRecord, GraduationScenario, Regime, TariffStatus, ValueClass,
    OFFICIAL_KEY, PRODUCT_MARKET_KEY, CALCULATED_COLUMNS,
    assert_no_calculated_in_official,
)
from .concordance import (  # noqa: F401
    NOMENCODE_TO_HS, BEOED_NOMENCLATURE, nomenclature_of, load_correspondence,
    map_to_beoed_nomenclature, usable,
)
from .indicators import (  # noqa: F401
    build_applicable_rates, mfn_rates, preference_margin, competitor_gaps,
    worst_competitor_gap, graduation_impact, market_access_change,
    input_tariff_exposure, flag_attractive_but_tariff_constrained,
    restrict_to_competitor_sets,
)
from .sources import (  # noqa: F401
    REGISTRY, WitsTrainsAdapter, FileAdapter, parse_wits_sdmx, wits_query_url,
)
from .fetch import (  # noqa: F401
    QueryPlan, CachingFetcher, build_plan, manifest_summary,
)
from .duty import (  # noqa: F401
    DutyExpression, DutyKind, parse_duty, parse_duty_series, summarise,
)
from .normalise import (  # noqa: F401
    ColumnMap, ERGA_OMNES, REQUIRED_ROLES, OPTIONAL_ROLES, inspect, normalise, to_benchmark,
)
from .reconcile import (  # noqa: F401
    ReconciliationResult, REQUIRED_BENCHMARK_COLUMNS, load_benchmark, reconcile, diagnose,
    RECONCILIATION_LABELS, label_reconciliation,
)

__all__ = [n for n in dir() if not n.startswith("_")]
