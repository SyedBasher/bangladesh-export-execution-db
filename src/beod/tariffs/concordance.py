"""HS revision handling for the tariff engine, with ambiguity treated as a failure.

BEOED's trade core is HS2012 (BACI HS12). Tariff sources publish against whatever
nomenclature the reporting country used in the year in question: UNCTAD TRAINS labels each
observation H0 through H6, meaning HS1988/92, HS1996, HS2002, HS2007, HS2012, HS2017 and
HS2022. A tariff for a 2022 observation is therefore usually an HS2017 or HS2022 code and
cannot simply be pasted onto an HS2012 product.

Most HS6 codes survive a revision unchanged, and for those the mapping is trivial. The ones
that do not are exactly the interesting cases -- new technology, splits of textile and
machinery lines, merges of agricultural residues -- and a many-to-one or one-to-many
correspondence means the tariff on the source code is not the tariff on the target code.
There is no defensible way to average across a split without trade weights that the tariff
source does not provide, and inventing one would put a fabricated rate into a database
whose whole claim is provenance.

This module therefore does three things and refuses to do a fourth. It records which
revision an observation came from, maps codes that are unchanged, and marks everything else
as ambiguous so the engine can drop it with a reason attached. It does not interpolate.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .schema import TariffStatus

# TRAINS NOMENCODE -> the nomenclature it denotes.
NOMENCODE_TO_HS = {
    "H0": "HS1988",
    "H1": "HS1996",
    "H2": "HS2002",
    "H3": "HS2007",
    "H4": "HS2012",
    "H5": "HS2017",
    "H6": "HS2022",
}

BEOED_NOMENCLATURE = "HS2012"


def nomenclature_of(nomencode: str | None) -> str | None:
    if nomencode is None:
        return None
    return NOMENCODE_TO_HS.get(str(nomencode).strip().upper())


def load_correspondence(path: Path) -> pd.DataFrame:
    """Load an official HS correspondence table.

    Expected columns: ``from_nomenclature``, ``from_hs6``, ``to_nomenclature``, ``to_hs6``.
    Use the WCO correspondence tables, or the UN Statistics Division conversion tables,
    which publish these as the authoritative mapping between revisions. The file is not
    shipped with BEOED because it is a third-party product with its own terms; the loader
    exists so that supplying one is the only step required.
    """
    d = pd.read_csv(path, dtype=str)
    need = {"from_nomenclature", "from_hs6", "to_nomenclature", "to_hs6"}
    missing = need - set(d.columns)
    if missing:
        raise ValueError(f"{path} is missing correspondence columns: {sorted(missing)}")
    for c in ("from_hs6", "to_hs6"):
        d[c] = d[c].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(6)
    return d


def _cardinality(corr: pd.DataFrame, source_nom: str, target_nom: str) -> pd.DataFrame:
    """Per source code, how many target codes it maps to and vice versa."""
    sub = corr[(corr["from_nomenclature"] == source_nom)
               & (corr["to_nomenclature"] == target_nom)].copy()
    if sub.empty:
        return sub.assign(n_targets=pd.Series(dtype=int), n_sources=pd.Series(dtype=int))
    sub["n_targets"] = sub.groupby("from_hs6")["to_hs6"].transform("nunique")
    sub["n_sources"] = sub.groupby("to_hs6")["from_hs6"].transform("nunique")
    return sub


def map_to_beoed_nomenclature(
    frame: pd.DataFrame,
    correspondence: pd.DataFrame | None = None,
    hs6_col: str = "hs6",
    nomenclature_col: str = "hs_nomenclature",
    target: str = BEOED_NOMENCLATURE,
) -> pd.DataFrame:
    """Attach ``hs6_beoed`` and a concordance status, refusing to guess.

    Rows already in the target nomenclature pass through. Rows in another revision are
    mapped only where the correspondence is one-to-one in both directions; anything else
    is marked ``hs_concordance_ambiguous`` and carries no target code. Rows in another
    revision with no correspondence supplied are marked ``hs_revision_mismatch``, which is
    a different problem with a different fix and so gets its own code.
    """
    out = frame.copy()
    out[hs6_col] = out[hs6_col].astype(str).str.zfill(6)
    out["hs6_beoed"] = pd.NA
    out["concordance_status"] = TariffStatus.OBSERVED.value
    out["concordance_note"] = ""

    same = out[nomenclature_col].eq(target)
    out.loc[same, "hs6_beoed"] = out.loc[same, hs6_col]

    other = ~same
    if not other.any():
        return out

    if correspondence is None:
        out.loc[other, "concordance_status"] = TariffStatus.HS_REVISION_MISMATCH.value
        out.loc[other, "concordance_note"] = (
            "observation is " + out.loc[other, nomenclature_col].astype(str)
            + f" and no HS correspondence table was supplied to reach {target}"
        )
        return out

    for nom in sorted(out.loc[other, nomenclature_col].dropna().unique()):
        rows = out[nomenclature_col].eq(nom)
        corr = _cardinality(correspondence, nom, target)
        if corr.empty:
            out.loc[rows, "concordance_status"] = TariffStatus.HS_REVISION_MISMATCH.value
            out.loc[rows, "concordance_note"] = f"no {nom} to {target} correspondence rows"
            continue
        one_to_one = corr[(corr["n_targets"] == 1) & (corr["n_sources"] == 1)]
        lookup = dict(zip(one_to_one["from_hs6"], one_to_one["to_hs6"]))
        mapped = out.loc[rows, hs6_col].map(lookup)
        out.loc[rows, "hs6_beoed"] = mapped
        bad = rows & out["hs6_beoed"].isna()
        out.loc[bad, "concordance_status"] = TariffStatus.HS_CONCORDANCE_AMBIGUOUS.value
        out.loc[bad, "concordance_note"] = (
            f"{nom} to {target} correspondence for this code is not one-to-one; "
            "splitting a tariff across a revision boundary would require trade weights the "
            "tariff source does not provide"
        )
    return out


def usable(frame: pd.DataFrame) -> pd.Series:
    """Rows whose product code can be carried into BEOED without inventing anything."""
    return (frame["concordance_status"].eq(TariffStatus.OBSERVED.value)
            & frame["hs6_beoed"].notna())
