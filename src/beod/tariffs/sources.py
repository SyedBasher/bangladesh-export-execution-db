"""Source adapters for the tariff engine.

Each adapter turns one authoritative publisher's output into official
:class:`~beod.tariffs.schema.TariffRecord` rows. Adapters never calculate, never fill a
gap, and never guess a legal basis: an adapter that cannot establish what a rate is
returns a row with a status explaining why, or returns nothing.

The feasibility audit behind this module is in ``docs/tariff_feasibility_audit.md``.
The short version, verified against the live endpoints in September 2026:

* UNCTAD TRAINS through the World Bank WITS SDMX API returns HS6 MFN rates by reporter and
  year, with the nomenclature (H0..H6), the tariff type, the underlying line counts and the
  min and max rate attached. That is a genuine, machine-readable, authoritative source and
  the :class:`WitsTrainsAdapter` reads it.
* Preferential rates in TRAINS are recorded against *beneficiary groups* -- codes such as
  L50 "LDC 51 Countries" or A22 "GSP for LDC Beneficiaries: USA 2014" -- rather than against
  individual partner countries. Queries keyed on Bangladesh as partner return nothing.
  Establishing the rate Bangladesh actually faces therefore requires two things the API
  alone does not give you: the preferential observation for the right group, and evidence
  that Bangladesh was a member of that group in that year. Until both are supplied the
  engine reports no Bangladesh applicable rate rather than falling back to MFN.
* The EU Access2Markets database and the UK Integrated Online Tariff API publish applicable
  preferential duties directly and are the right second leg. Both are wired here as
  adapters with their retrieval contract specified, so supplying an extract is the only
  remaining step.
"""
from __future__ import annotations

import datetime as _dt
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import pandas as pd

from .concordance import nomenclature_of
from .schema import Regime, TariffStatus, ValueClass

WITS_SDMX_BASE = "https://wits.worldbank.org/API/V1/SDMX/V21/rest/data/DF_WITS_Tariff_TRAINS"
WITS_COUNTRY_LIST = "https://wits.worldbank.org/API/V1/wits/datasource/trn/country/ALL"

_SDMX_NS = {
    "generic": "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/data/generic",
    "message": "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message",
}


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


class TariffSource(Protocol):
    name: str

    def fetch(self, **kwargs) -> pd.DataFrame:  # pragma: no cover - protocol
        ...


def wits_query_url(reporter: str, partner: str, product: str, year_from: int,
                   year_to: int, datatype: str = "reported") -> str:
    """Build a WITS SDMX data URL.

    The key is FREQ.REPORTER.PARTNER.PRODUCTCODE.DATATYPE, confirmed against the
    published data structure for WBG_WITS/TARIFF_TRAINS. An empty segment means "all".
    Partner ``000`` is World, which is how TRAINS carries the MFN schedule.
    """
    key = f".{reporter}.{partner}.{product}.{datatype}"
    return f"{WITS_SDMX_BASE}/{key}/?startperiod={year_from}&endperiod={year_to}"


def parse_wits_sdmx(xml_text: str, *, source_url: str, retrieved_at: str | None = None,
                    destination_lookup: dict[str, tuple[int, str]] | None = None,
                    beneficiary_for_partner: dict[str, str] | None = None) -> pd.DataFrame:
    """Parse an SDMX 2.1 generic-format TRAINS response into official rows.

    Every attribute the structure defines is carried through verbatim. Nothing is filled
    in: an observation without a numeric value becomes a row with a status rather than a
    dropped row, because knowing that a source was queried and returned nothing is itself
    information the engine needs.
    """
    retrieved_at = retrieved_at or _now()
    root = ET.fromstring(xml_text)
    rows = []
    for series in root.iter():
        if not series.tag.endswith("}Series") and series.tag != "Series":
            continue
        key, attrs = {}, {}
        for holder, target in (("SeriesKey", key), ("Attributes", attrs)):
            node = next((c for c in series if c.tag.endswith(holder)), None)
            if node is None:
                continue
            for v in node:
                if v.get("id") is not None:
                    target[v.get("id")] = v.get("value")
        series_attrs = attrs
        for obs in series:
            if not obs.tag.endswith("Obs"):
                continue
            dim = next((c for c in obs if c.tag.endswith("ObsDimension")), None)
            val = next((c for c in obs if c.tag.endswith("ObsValue")), None)
            year = dim.get("value") if dim is not None else None
            raw = val.get("value") if val is not None else None
            # The live service attaches TARIFFTYPE, NOMENCODE and the line counts to each
            # observation (the nomenclature can change from one year to the next within a
            # series); older responses carried them on the series. Read both, with the
            # observation's own value taking precedence.
            attrs = dict(series_attrs)
            obs_attr_node = next((c for c in obs if c.tag.endswith("Attributes")), None)
            if obs_attr_node is not None:
                for v in obs_attr_node:
                    if v.get("id") is not None:
                        attrs[v.get("id")] = v.get("value")

            partner = key.get("PARTNER")
            tariff_type = (attrs.get("TARIFFTYPE") or "").upper()
            regime = (Regime.MFN if tariff_type == "MFN"
                      else Regime.PREFERENTIAL if tariff_type in {"PREF", "PREFERENTIAL"}
                      else Regime.UNKNOWN)

            dest_code, dest_iso = (None, "")
            if destination_lookup and key.get("REPORTER") in destination_lookup:
                dest_code, dest_iso = destination_lookup[key["REPORTER"]]

            # Who the rate applies to. For partner 000 the rate is the MFN schedule and
            # applies to any WTO member without a preference; it is not Bangladesh's rate.
            beneficiary = ""
            if beneficiary_for_partner and partner in beneficiary_for_partner:
                beneficiary = beneficiary_for_partner[partner]
            elif partner == "000":
                beneficiary = "WORLD_MFN"

            try:
                rate = float(raw) if raw not in (None, "") else None
            except ValueError:
                rate = None

            status = TariffStatus.OBSERVED if rate is not None else TariffStatus.NO_OBSERVATION
            if regime is Regime.UNKNOWN and rate is not None:
                status = TariffStatus.AMBIGUOUS_MULTIPLE_BASES

            rows.append({
                "hs6": str(key.get("PRODUCTCODE") or "").zfill(6),
                "nomencode": attrs.get("NOMENCODE"),
                "hs_nomenclature": nomenclature_of(attrs.get("NOMENCODE")),
                "reporter_code": key.get("REPORTER"),
                "destination_code": dest_code,
                "destination_iso3": dest_iso,
                "partner_code": partner,
                "beneficiary_iso3": beneficiary,
                "beneficiary_group_code": partner if partner and not partner.isdigit() else None,
                "year": int(year) if year and str(year).isdigit() else None,
                "regime": regime.value,
                "rate_ad_valorem_pct": rate,
                "rate_measure": attrs.get("OBS_VALUE_MEASURE"),
                "rate_min_pct": _f(attrs.get("MIN_RATE")),
                "rate_max_pct": _f(attrs.get("MAX_RATE")),
                "tariff_lines_total": _i(attrs.get("TOTALNOOFLINES")),
                "tariff_lines_preferential": _i(attrs.get("NBR_PREF_LINES")),
                "tariff_lines_mfn": _i(attrs.get("NBR_MFN_LINES")),
                "scheme_name": None,
                "effective_from": None,
                "effective_to": None,
                "source": "WITS_TRAINS",
                "source_url": source_url,
                "source_vintage": attrs.get("DATASOURCE") or "TRN",
                "retrieved_at": retrieved_at,
                "value_class": ValueClass.OFFICIAL.value,
                "status": status.value,
                "notes": "",
            })
    return pd.DataFrame(rows)


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _i(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


@dataclass
class WitsTrainsAdapter:
    """UNCTAD TRAINS via the World Bank WITS SDMX API.

    Verified reachable in September 2026. Returns the MFN schedule at HS6 by reporter and
    year with the nomenclature and line counts attached. Preferential rates exist in TRAINS
    but are keyed to beneficiary groups, so a Bangladesh-applicable preferential rate is
    not obtainable from a partner-keyed query -- see the module docstring.
    """
    name: str = "WITS_TRAINS"
    timeout: int = 120

    def fetch(self, reporter: str, year_from: int, year_to: int, product: str = "",
              partner: str = "000", datatype: str = "reported",
              destination_lookup: dict[str, tuple[int, str]] | None = None) -> pd.DataFrame:
        import requests  # imported lazily so the module imports without network libs

        url = wits_query_url(reporter, partner, product, year_from, year_to, datatype)
        r = requests.get(url, timeout=self.timeout,
                         headers={"Accept": "application/xml",
                                  "User-Agent": "BEOED tariff engine (research)"})
        if r.status_code == 404:
            # A 404 here means the combination carries no data, which is a finding, not a
            # failure: WITS uses it for empty keys as well as for bad ones.
            return pd.DataFrame()
        r.raise_for_status()
        return parse_wits_sdmx(r.text, source_url=url,
                               destination_lookup=destination_lookup)


@dataclass
class FileAdapter:
    """Reads a extract a person downloaded from a source that has no open API.

    Used for the EU Access2Markets extract and the UK Integrated Online Tariff, and for
    anything else obtained by hand. The contract is the column set below; a file that does
    not carry provenance is rejected rather than loaded, because an applicable preferential
    rate with no source and no retrieval date is exactly the kind of number this engine is
    built to refuse.
    """
    name: str
    required = (
        "hs6", "hs_nomenclature", "destination_iso3", "beneficiary_iso3", "year",
        "regime", "rate_ad_valorem_pct", "scheme_name", "source", "source_url",
        "retrieved_at",
    )

    def fetch(self, path: Path) -> pd.DataFrame:
        path = Path(path)
        if not path.exists():
            return pd.DataFrame()
        d = pd.read_csv(path, dtype={"hs6": str})
        missing = [c for c in self.required if c not in d.columns]
        if missing:
            raise ValueError(
                f"{path} is missing required provenance or rate columns: {missing}. "
                "A preferential rate without its scheme, source and retrieval date cannot "
                "enter the official table."
            )
        d["hs6"] = d["hs6"].astype(str).str.zfill(6)
        d["value_class"] = ValueClass.OFFICIAL.value
        if "status" not in d.columns:
            d["status"] = d["rate_ad_valorem_pct"].notna().map(
                {True: TariffStatus.OBSERVED.value, False: TariffStatus.NO_OBSERVATION.value})
        d["source_vintage"] = d.get("source_vintage", pd.Series([""] * len(d)))
        return d


# Adapters that are specified but whose data must be supplied, because neither publishes a
# key-free bulk API that this engine may lawfully and reliably scrape. Naming them here,
# with their retrieval contract, keeps the gap visible in code rather than in a footnote.
EU_ACCESS2MARKETS = FileAdapter(name="EU_ACCESS2MARKETS")
UK_TRADE_TARIFF = FileAdapter(name="UK_TRADE_TARIFF")
NATIONAL_CUSTOMS = FileAdapter(name="NATIONAL_CUSTOMS")

REGISTRY = {
    "WITS_TRAINS": WitsTrainsAdapter(),
    "EU_ACCESS2MARKETS": EU_ACCESS2MARKETS,
    "UK_TRADE_TARIFF": UK_TRADE_TARIFF,
    "NATIONAL_CUSTOMS": NATIONAL_CUSTOMS,
}
