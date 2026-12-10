"""Parsing published duty expressions, and refusing the ones that are not percentages.

A tariff schedule does not publish a number. It publishes an expression, and the expressions
are not all the same kind of thing:

    12.00 %                          a pure ad valorem duty
    Free                             zero
    20.7 EUR / 100 kg                a specific duty, with no percentage at all
    6.5 % + 20.7 EUR / 100 kg        a compound duty
    12 % MAX 17 EUR / 100 kg         ad valorem subject to a ceiling
    10 % MIN 2.2 EUR / kg            ad valorem subject to a floor

Only the first two reduce to a percentage. The rest depend on the unit value of the
consignment: a specific duty of 20.7 euro per 100 kg is a 2 per cent duty on goods worth
1,000 euro per 100 kg and a 20 per cent duty on goods worth 100. Converting one to an ad
valorem equivalent requires a unit value the tariff source does not supply, and doing it
with an assumed unit value would put a fabricated rate into the margin calculation while
looking entirely respectable.

So this module extracts the percentage where one exists and the expression is purely ad
valorem, and otherwise returns no rate together with a status saying which kind of
expression defeated it. That status flows through to `specific_duty_not_ad_valorem` in the
engine, where it stops the row rather than being rounded away. Roughly a tenth of EU
agricultural lines and a scattering of textile lines are compound, so this is not an edge
case to be tidied up later.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from .schema import TariffStatus


class DutyKind(str, Enum):
    FREE = "free"
    AD_VALOREM = "ad_valorem"
    SPECIFIC = "specific"
    COMPOUND = "compound"
    AD_VALOREM_WITH_LIMIT = "ad_valorem_with_limit"
    UNPARSED = "unparsed"
    EMPTY = "empty"


# "Free" and its equivalents across the published schedules this engine reads.
# Percentage-shaped zeros are deliberately absent: "0.00 %" is an ad valorem duty that
# happens to be zero, and reporting it as an ad valorem rate keeps the kind column honest.
_FREE_TOKENS = {"free", "freely", "0", "0.0", "0.00", "nil", "exempt",
                "no duty", "duty free", "duty-free"}

_PERCENT = re.compile(r"(?P<value>\d{1,3}(?:[.,]\d+)?)\s*%")
# A monetary amount per unit: the signature of a specific duty.
_SPECIFIC = re.compile(
    r"(?P<amount>\d+(?:[.,]\d+)?)\s*(?P<currency>EUR|GBP|USD|€|£|\$)\s*/?\s*"
    r"(?P<per>(?:\d+\s*)?(?:kg|kgm|100\s*kg|tonne|t|litre|l|hl|piece|p/st|item|m2|m3|unit)\b)",
    re.IGNORECASE)
_LIMIT = re.compile(r"\b(?P<kind>MAX|MIN|MAXIMUM|MINIMUM)\b", re.IGNORECASE)


@dataclass(frozen=True)
class DutyExpression:
    raw: str
    kind: DutyKind
    ad_valorem_pct: float | None
    status: TariffStatus
    components: tuple = field(default_factory=tuple)
    note: str = ""

    @property
    def usable(self) -> bool:
        """True only when the expression reduces to a percentage without an assumption."""
        return self.status is TariffStatus.OBSERVED and self.ad_valorem_pct is not None


def _number(text: str) -> float:
    # EU schedules use a comma decimal separator; a thousands separator does not occur in
    # a duty rate, so a comma is always decimal here.
    return float(text.replace(",", "."))


def parse_duty(expression) -> DutyExpression:
    """Turn a published duty expression into a percentage, or into a reasoned refusal."""
    if expression is None:
        return DutyExpression("", DutyKind.EMPTY, None, TariffStatus.NO_OBSERVATION,
                              note="no duty expression supplied")
    raw = str(expression).strip()
    if not raw:
        return DutyExpression(raw, DutyKind.EMPTY, None, TariffStatus.NO_OBSERVATION,
                              note="empty duty expression")

    if raw.lower() in _FREE_TOKENS:
        return DutyExpression(raw, DutyKind.FREE, 0.0, TariffStatus.OBSERVED,
                              note="free of duty")

    percents = [_number(m.group("value")) for m in _PERCENT.finditer(raw)]
    specifics = [
        {"amount": _number(m.group("amount")), "currency": m.group("currency"),
         "per": re.sub(r"\s+", " ", m.group("per")).strip().lower()}
        for m in _SPECIFIC.finditer(raw)
    ]
    limit = _LIMIT.search(raw)

    if percents and not specifics and not limit:
        if len(set(percents)) > 1:
            return DutyExpression(
                raw, DutyKind.UNPARSED, None, TariffStatus.AMBIGUOUS_MULTIPLE_BASES,
                components=tuple(percents),
                note="more than one distinct percentage and no rule to choose between them")
        return DutyExpression(raw, DutyKind.AD_VALOREM, percents[0], TariffStatus.OBSERVED)

    if percents and (specifics or limit):
        # A MAX or MIN keyword makes the monetary amount a ceiling or floor on the ad
        # valorem duty, not a component added to it. Both are refused, but the kind is
        # reported accurately because the two behave differently at different unit values.
        kind = DutyKind.AD_VALOREM_WITH_LIMIT if limit else DutyKind.COMPOUND
        return DutyExpression(
            raw, kind, None, TariffStatus.SPECIFIC_DUTY_NOT_AD_VALOREM,
            components=tuple(percents) + tuple(s["amount"] for s in specifics),
            note=("the ad valorem component is qualified by a ceiling or floor" if kind is
                  DutyKind.AD_VALOREM_WITH_LIMIT else
                  "compound duty: the specific component needs a unit value to express as a "
                  "percentage, and the source does not supply one"))

    if specifics:
        return DutyExpression(
            raw, DutyKind.SPECIFIC, None, TariffStatus.SPECIFIC_DUTY_NOT_AD_VALOREM,
            components=tuple(s["amount"] for s in specifics),
            note=f"specific duty per {specifics[0]['per']}; no percentage exists")

    return DutyExpression(raw, DutyKind.UNPARSED, None, TariffStatus.AMBIGUOUS_MULTIPLE_BASES,
                          note="duty expression not recognised; add a pattern rather than "
                               "guessing a rate")


def parse_duty_series(values):
    """Vectorised helper: returns a list of DutyExpression in input order."""
    return [parse_duty(v) for v in values]


def summarise(expressions) -> dict:
    """What a batch of expressions contained, for the run report.

    The share that is not purely ad valorem is the number to watch: a market where a third
    of the lines are compound is one where an ad valorem margin describes two thirds of the
    schedule, and that should be stated rather than discovered later.
    """
    kinds: dict[str, int] = {}
    usable = 0
    for e in expressions:
        kinds[e.kind.value] = kinds.get(e.kind.value, 0) + 1
        usable += bool(e.usable)
    total = len(expressions)
    return {
        "total": total,
        "by_kind": kinds,
        "usable_ad_valorem": usable,
        "share_usable": (usable / total) if total else None,
        "share_not_ad_valorem": ((total - usable) / total) if total else None,
    }
