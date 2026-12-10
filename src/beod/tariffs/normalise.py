"""Turn a downloaded tariff extract into the engine's canonical shape.

The EU leg is a manual download — TARIC raw data in Excel via CIRCABC, or an Access2Markets
or national export — and every publisher lays its columns out differently. Rather than
hardcode a schema I have not seen, this module is driven by a column map: you tell it which
of your file's columns carry the product code, the duty expression, the origin and the
validity dates, and it does the rest. ``inspect`` prints what a file actually contains and
guesses a mapping, so writing the map is a minute's work rather than a research exercise.

Three things happen here that protect the reconciliation downstream.

Duty expressions are parsed rather than coerced. A compound or specific duty is carried
through with no rate and the status `specific_duty_not_ad_valorem`, because converting one
to a percentage needs a unit value the source does not supply.

Origin is resolved explicitly. A TARIC measure applies to a geographical area, which may be
``erga omnes`` — everyone, and therefore the MFN schedule — or a named country, or a country
group such as the GSP or EBA beneficiaries. Erga omnes becomes an MFN row; a named country
becomes a preferential row for that country; a *group* becomes a preferential row whose
beneficiary is unresolved until the group's membership is evidenced, which is the same rule
the WITS beneficiary groups get.

Validity dates are respected. A measure with an end date before the year being built does
not apply to that year, and one that begins mid-year is flagged rather than averaged.
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .duty import parse_duty, summarise
from .schema import Regime, TariffStatus, ValueClass

# Column roles the normaliser needs. Only the first four are required.
REQUIRED_ROLES = ("product_code", "duty_expression", "origin", "measure_type")
OPTIONAL_ROLES = ("valid_from", "valid_to", "scheme_name", "order_number", "footnote")

# Header fragments seen across TARIC, Access2Markets and national exports. Used only to
# propose a mapping for a human to confirm, never to decide one silently.
_HEADER_HINTS = {
    "product_code": ("goods code", "goods_nomenclature", "commodity", "taric code",
                     "product code", "hs code", "cn code", "tariff line", "code"),
    "duty_expression": ("duty expression", "duty rate", "duty", "rate", "tariff rate",
                        "ad valorem", "measure rate"),
    "origin": ("geographical area", "origin", "country", "country group", "partner",
               "geo area", "beneficiary"),
    "measure_type": ("measure type", "measure", "type", "regime"),
    "valid_from": ("start date", "valid from", "date of effect", "begin"),
    "valid_to": ("end date", "valid to", "expiry", "termination"),
    "scheme_name": ("scheme", "arrangement", "agreement", "preference"),
    "order_number": ("order number", "quota"),
    "footnote": ("footnote", "note", "condition"),
}

# Origin tokens meaning "everyone", i.e. the MFN schedule rather than a preference.
ERGA_OMNES = {"erga omnes", "1011", "all countries", "all third countries", "world", "000"}

# Measure-type tokens that are not a duty on ordinary imports and must not become one.
NON_DUTY_MEASURE_HINTS = (
    "quota", "anti-dumping", "antidumping", "countervailing", "safeguard",
    "prohibition", "restriction", "surveillance", "excise", "vat",
)


@dataclass
class ColumnMap:
    """Which of your file's columns play which role."""
    product_code: str
    duty_expression: str
    origin: str
    measure_type: str
    valid_from: str | None = None
    valid_to: str | None = None
    scheme_name: str | None = None
    order_number: str | None = None
    footnote: str | None = None

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v}


def inspect(path: Path, sheet: str | int = 0, sample_rows: int = 5) -> dict:
    """What is actually in the file, plus a proposed column map to confirm or correct."""
    path = Path(path)
    frame = _read(path, sheet, nrows=200)
    proposal, ambiguous = {}, {}
    for role, hints in _HEADER_HINTS.items():
        matches = [c for c in frame.columns
                   if any(h in str(c).strip().lower() for h in hints)]
        if len(matches) == 1:
            proposal[role] = matches[0]
        elif len(matches) > 1:
            ambiguous[role] = matches
    return {
        "path": str(path),
        "columns": [str(c) for c in frame.columns],
        "row_sample": frame.head(sample_rows).astype(str).to_dict("records"),
        "proposed_column_map": proposal,
        "ambiguous_roles": ambiguous,
        "missing_required_roles": [r for r in REQUIRED_ROLES if r not in proposal],
    }


SUPPORTED_SUFFIXES = {".xlsx", ".xlsm", ".xls", ".csv", ".tsv", ".txt"}


def _read(path: Path, sheet: str | int = 0, nrows: int | None = None) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{path} does not exist")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(
            f"{path.name} has suffix '{suffix}', which this normaliser does not read. "
            f"Supply a tabular extract ({', '.join(sorted(SUPPORTED_SUFFIXES))}) downloaded "
            "from the tariff authority. XML responses from the WITS API are handled by "
            "beod.tariffs.parse_wits_sdmx instead.")
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        return pd.read_excel(path, sheet_name=sheet, dtype=str, nrows=nrows)
    sep = "\t" if suffix == ".tsv" else ","
    return pd.read_csv(path, dtype=str, nrows=nrows, sep=sep)


def _to_hs6(code) -> str | None:
    """TARIC codes are 10 digits, CN 8, HS 6. Take the first six, refuse anything shorter."""
    digits = "".join(ch for ch in str(code or "") if ch.isdigit())
    return digits[:6] if len(digits) >= 6 else None


def _year_applies(valid_from, valid_to, year: int) -> tuple[bool, str]:
    """Does a measure apply for the whole of ``year``?"""
    def _d(v):
        if v in (None, "") or (isinstance(v, float) and np.isnan(v)):
            return None
        text = str(v).strip()
        # ISO first, because a dayfirst parse of 2019-12-31 warns and can misread; only
        # fall back to dayfirst for the DD/MM/YYYY that national extracts often use.
        for kwargs in ({"format": "%Y-%m-%d"}, {"dayfirst": True}):
            try:
                parsed = pd.to_datetime(text, errors="coerce", **kwargs)
                if pd.notna(parsed):
                    return parsed.date()
            except Exception:
                continue
        return None

    start, end = _d(valid_from), _d(valid_to)
    jan, dec = _dt.date(year, 1, 1), _dt.date(year, 12, 31)
    if end is not None and end < jan:
        return False, "measure ended before the year"
    if start is not None and start > dec:
        return False, "measure begins after the year"
    partial = (start is not None and start > jan) or (end is not None and end < dec)
    return True, "applies for part of the year only" if partial else ""


def normalise(path: Path, column_map: ColumnMap, *, year: int, destination_iso3: str,
              destination_code: int, hs_nomenclature: str, source: str, source_url: str,
              sheet: str | int = 0, retrieved_at: str | None = None,
              country_to_iso3: dict[str, str] | None = None) -> tuple[pd.DataFrame, dict]:
    """Normalise an extract into official rows, with a report of what was refused.

    Returns the rows and a summary. Rows that could not be used are *kept*, carrying the
    status that explains why, so that a later reader can see the shape of what was dropped
    instead of wondering why coverage is thin.
    """
    retrieved_at = retrieved_at or _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
    raw = _read(path, sheet)
    cm = column_map
    missing = [c for c in (cm.product_code, cm.duty_expression, cm.origin, cm.measure_type)
               if c not in raw.columns]
    if missing:
        raise ValueError(
            f"columns {missing} are not in {path}. Run inspect() to see what it contains; "
            "a wrong column map produces a plausible table of wrong numbers.")

    country_to_iso3 = {k.strip().lower(): v for k, v in (country_to_iso3 or {}).items()}
    rows, duties = [], []

    for rec in raw.to_dict("records"):
        hs6 = _to_hs6(rec.get(cm.product_code))
        origin_raw = str(rec.get(cm.origin) or "").strip()
        measure = str(rec.get(cm.measure_type) or "").strip()
        duty = parse_duty(rec.get(cm.duty_expression))
        duties.append(duty)

        status = duty.status
        note = duty.note

        if hs6 is None:
            status, note = TariffStatus.NO_OBSERVATION, "product code shorter than HS6"

        # A quota, an anti-dumping duty or a prohibition is not the ordinary rate and must
        # not be recorded as one.
        if any(h in measure.lower() for h in NON_DUTY_MEASURE_HINTS):
            status = TariffStatus.AMBIGUOUS_MULTIPLE_BASES
            note = f"measure type '{measure}' is not an ordinary customs duty"

        applies, period_note = (True, "")
        if cm.valid_from or cm.valid_to:
            applies, period_note = _year_applies(
                rec.get(cm.valid_from) if cm.valid_from else None,
                rec.get(cm.valid_to) if cm.valid_to else None, year)
            if not applies:
                status = TariffStatus.NO_OBSERVATION
                note = period_note
            elif period_note:
                note = f"{note}; {period_note}".strip("; ")

        key = origin_raw.lower()
        if key in ERGA_OMNES:
            regime, beneficiary, group = Regime.MFN, "WORLD_MFN", None
        elif key in country_to_iso3:
            regime, beneficiary, group = Regime.PREFERENTIAL, country_to_iso3[key], None
        else:
            # A country group. Which exporters it covers is a membership question, and
            # until it is evidenced the beneficiary stays unresolved.
            regime, beneficiary, group = Regime.PREFERENTIAL, "", origin_raw
            if status is TariffStatus.OBSERVED:
                status = TariffStatus.SCHEME_ELIGIBILITY_UNVERIFIED
                note = (f"origin '{origin_raw}' is a country group; membership must be "
                        "evidenced before this rate applies to any exporter")

        rows.append({
            "hs6": hs6 or "",
            "hs_nomenclature": hs_nomenclature,
            "destination_code": destination_code,
            "destination_iso3": destination_iso3,
            "beneficiary_iso3": beneficiary,
            "beneficiary_group_code": group,
            "year": year,
            "regime": regime.value,
            "rate_ad_valorem_pct": duty.ad_valorem_pct if status is TariffStatus.OBSERVED else None,
            "rate_measure": "AppliedRate",
            "duty_expression_raw": duty.raw,
            "duty_kind": duty.kind.value,
            "measure_type": measure,
            "scheme_name": (str(rec.get(cm.scheme_name)).strip()
                            if cm.scheme_name and rec.get(cm.scheme_name) else None),
            "effective_from": rec.get(cm.valid_from) if cm.valid_from else None,
            "effective_to": rec.get(cm.valid_to) if cm.valid_to else None,
            "source": source,
            "source_url": source_url,
            "source_vintage": f"{source}:{year}",
            "retrieved_at": retrieved_at,
            "value_class": ValueClass.OFFICIAL.value,
            "status": status.value,
            "notes": note,
        })

    out = pd.DataFrame(rows)
    report = {
        "rows_in": int(len(raw)),
        "rows_out": int(len(out)),
        "duty_expressions": summarise(duties),
        "status_counts": out["status"].value_counts().to_dict() if len(out) else {},
        "regime_counts": out["regime"].value_counts().to_dict() if len(out) else {},
        "unresolved_origin_groups": sorted(
            {g for g in out.get("beneficiary_group_code", pd.Series(dtype=object)).dropna()}),
        "usable_rows": int((out["status"] == TariffStatus.OBSERVED.value).sum()) if len(out) else 0,
    }
    return out, report


def to_benchmark(official: pd.DataFrame, beneficiary_iso3: str) -> pd.DataFrame:
    """Reshape usable rows into the extract the reconciliation gate expects."""
    d = official[official["status"].eq(TariffStatus.OBSERVED.value)
                 & official["beneficiary_iso3"].eq(beneficiary_iso3)].copy()
    return pd.DataFrame({
        "hs6": d["hs6"],
        "destination_code": d["destination_code"],
        "year": d["year"],
        "beneficiary_iso3": d["beneficiary_iso3"],
        "published_rate_pct": d["rate_ad_valorem_pct"],
        "source": d["source"],
        "source_url": d["source_url"],
        "retrieved_at": d["retrieved_at"],
    })
