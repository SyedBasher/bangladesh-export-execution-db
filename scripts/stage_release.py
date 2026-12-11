#!/usr/bin/env python3
"""Stage the files of a release in one folder, ready to be attached to a GitHub Release.

    python scripts/stage_release.py                 # writes release/staged/
    python scripts/stage_release.py --out DIR

Nothing is uploaded. The script stops with an error, and stages nothing, if
  * the QA report is missing or `qa_pass` is not true;
  * any file under data/public/ carries a private column (probabilities, firm matches,
    constraint, selection or tariff fields);
  * any panel for the open extract carries a probability or score column. Panels are
    written through an allow-list: identifiers, the nine model features, realised outcomes.

What is staged is an explicit allowlist (the free tier):
  * a preview of each per-class sample: its top PREVIEW_ROWS (25) rows, ranked within
    class as in the build, as `*_preview.csv`;
  * the complexity tables listed in `ASSET_KEYS`;
  * `release_manifest.json`, rewritten to list the previews with their hashes and every
    other file with its tier (public_release, subscriber, open_extract, repository);
  * the open analytical extract (`OPEN_EXTRACT_NAME`): the three training panels, the
    validation and QA reports, the price index, and the code of the commit being released
    (`git archive`), with its own README, licence note and checksums. Fitted model objects
    (`models/*.pkl`) are never included;
  * `SHA256SUMS` over every staged file.

Never staged: the full public tables (beoed_public_latest.*, beoed_public_screening_v02.*
including its 5,000-row sample, beoed_public.duckdb) and the full per-class samples,
which are subscriber files;
data/private (except the three panels named below), data/raw, the annual
panel files under data/derived/annual, fitted model objects, the tariff layer, and the
EPB-derived firm registry seed (it is in the repository and is not under the CC BY grant).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Columns that must never be published. Same pattern as the Phase 3 boundary check.
PRIVATE = re.compile(
    r"entry_prob|persistence_prob|durable_entry|probability|candidate|match|"
    r"constraint|tariff|selection|mills|rho|_model$|value_capture|"
    r"market_size_pct|market_growth_pct|supplier_openness_pct",
    re.I,
)

# Open-extract panels are filtered through an explicit allow-list: identifiers, the nine
# model features (beod.models.FEATURES) and the realised outcomes. Nothing else is
# written. Separately, staging stops if a source panel carries any probability or score
# column, so a scored panel is refused loudly rather than silently filtered.
PANEL_IDENTIFIERS = ["year", "feature_year", "hs6", "destination_code"]
REALISED_OUTCOMES = [
    "entry_within_3y",                     # entry panel: crossed the threshold in y+1..y+3
    "future_1", "future_2", "future_3",    # Bangladesh's realised exports in y+1..y+3
    "bd_entry", "entered_at_y",            # selection: realised exports at y, and entry
    "persisted", "years_active_in_window", "active_at_endpoint", "active_after_3y",
]
SCORE_COLUMN = re.compile(r"probab|_prob|score|candidate|match|mills|durable", re.I)


def model_features() -> list[str]:
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    from beod.models import FEATURES
    return list(FEATURES)


def panel_allow_list() -> list[str]:
    return PANEL_IDENTIFIERS + model_features() + REALISED_OUTCOMES


def score_columns(paths) -> dict[str, list[str]]:
    """Map each panel that carries a probability or score column to those columns."""
    bad = {}
    for p in paths:
        hits = [c for c in (columns(Path(p)) or []) if SCORE_COLUMN.search(c)]
        if hits:
            bad[str(p)] = hits
    return bad


# Free tier. The per-class samples written by the build (1,000 rows each, ranked within
# class) are subscriber content; the release carries only a preview of each: its first
# PREVIEW_ROWS rows, in the build's within-class order, renamed *_preview.csv. The full
# public tables and the full samples are subscriber files (proposals/subscription_tiers.md)
# and are never attached to a GitHub Release; SUBSCRIBER_ONLY is checked after staging.
PREVIEW_ROWS = 25
ASSET_KEYS = ["complexity", "eci"]
SUBSCRIBER_ONLY = re.compile(
    r"^beoed_public_latest\.|^beoed_public_screening_v02[._]|^beoed_public\.duckdb$|_sample\.csv$", re.I)


def preview_name(sample_name: str) -> str:
    return sample_name.replace("_sample.csv", "_preview.csv")


def write_preview(src: Path, dest: Path, rows: int = PREVIEW_ROWS) -> int:
    """First `rows` rows of a within-class sample, cell text unchanged. Returns the row count."""
    import pandas as pd
    head = pd.read_csv(src, dtype=str, keep_default_na=False).head(rows)
    head.to_csv(dest, index=False, lineterminator="\n")
    return len(head)


# Open extract: (source, path inside the extract).
EXTRACT_PANELS = [
    ("data/private/entry_training_panel.parquet", "panels/entry_training_panel"),
    ("data/private/selection_panel.parquet", "panels/selection_panel"),
    ("data/private/survival_training_panel.parquet", "panels/survival_training_panel"),
]
EXTRACT_FILES = [
    ("models/validation_report.json", "model_outputs/validation_report.json"),
    ("models/qa_report.json", "model_outputs/qa_report.json"),
    ("data/derived/price_index.parquet", "price_index/price_index.parquet"),
    ("release/open_extract/README.md", "README.md"),
    ("release/open_extract/LICENCE.md", "LICENCE.md"),
]


def version(root: Path = ROOT) -> str:
    with (root / "pyproject.toml").open("rb") as f:
        return "v" + tomllib.load(f)["project"]["version"]


def open_extract_name(root: Path = ROOT) -> str:
    return f"beoed_{version(root)}_open_extract.zip"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def columns(path: Path) -> list[str] | None:
    """Column names of a tabular file, or None if the file is not tabular."""
    name = path.name.lower()
    if name.endswith(".parquet"):
        import pyarrow.parquet as pq
        return pq.read_schema(path).names
    if name.endswith(".csv") or name.endswith(".csv.gz"):
        import pandas as pd
        return pd.read_csv(path, nrows=0).columns.tolist()
    if name.endswith(".dta"):
        import pandas as pd
        with pd.read_stata(path, iterator=True) as r:
            return list(r.variable_labels().keys())
    if name.endswith(".duckdb"):
        import duckdb
        con = duckdb.connect(str(path), read_only=True)
        try:
            out = []
            for (t,) in con.execute("SELECT table_name FROM duckdb_tables()").fetchall():
                out += [f"{t}.{c}" for (c,) in con.execute(
                    "SELECT column_name FROM duckdb_columns() WHERE table_name = ?", [t]).fetchall()]
            return out
        finally:
            con.close()
    return None


def private_columns(paths) -> dict[str, list[str]]:
    """Map each file that carries a private column to those columns."""
    bad = {}
    for p in paths:
        cols = columns(Path(p))
        hits = [c for c in (cols or []) if PRIVATE.search(c)]
        if hits:
            bad[str(p)] = hits
    return bad


def _manifest_module(root: Path):
    spec = importlib.util.spec_from_file_location("write_manifest", root / "scripts" / "write_manifest.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git_archive(root: Path, commit: str) -> bytes:
    return subprocess.run(["git", "-C", str(root), "archive", "--format=tar", commit],
                          check=True, capture_output=True).stdout


def build_open_extract(root: Path, dest: Path, commit: str = "HEAD", code_tar: bytes | None = None) -> dict:
    """Write the open extract zip. Returns what went into it."""
    import pandas as pd

    bad = score_columns([root / s for s, _ in EXTRACT_PANELS])
    if bad:
        raise SystemExit(f"Open extract refused: probability or score columns in panels: {json.dumps(bad)}")
    allow = panel_allow_list()
    if code_tar is None:
        code_tar = _git_archive(root, commit)
        commit_id = subprocess.run(["git", "-C", str(root), "rev-parse", commit], check=True,
                                   capture_output=True, text=True).stdout.strip()
    else:
        commit_id = commit
    sums, contents, dropped = [], [], {}
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        def add(arcname: str, data: bytes):
            z.writestr(arcname, data)
            sums.append(f"{hashlib.sha256(data).hexdigest()}  {arcname}")
            contents.append(arcname)

        for src, stem in EXTRACT_PANELS:
            panel = pd.read_parquet(root / src)
            keep = [c for c in panel.columns if c in allow]
            missing = [c for c in model_features() if c not in keep]
            if missing:
                raise SystemExit(f"Open extract refused: {src} lacks model features {missing}")
            panel = panel[keep]
            buf = io.BytesIO()
            panel.to_parquet(buf, index=False, compression="zstd")
            add(f"{stem}.parquet", buf.getvalue())
            buf = io.BytesIO()
            panel.to_stata(buf, write_index=False, version=118)
            add(f"{stem}.dta", buf.getvalue())
            dropped[stem] = (keep, [c for c in columns(root / src) if c not in allow])
        lines = ["Columns of each panel in this extract, and the build columns left out of it.",
                 "Kept: identifiers, the nine model features, and realised outcomes (allow-list in",
                 "code/scripts/stage_release.py). Left-out columns are intermediate build fields;",
                 "the code rebuilds them from BACI.", ""]
        for stem, (kept, left) in dropped.items():
            lines += [f"{stem}", f"  kept ({len(kept)}): {', '.join(kept)}",
                      f"  left out ({len(left)}): {', '.join(left) or 'none'}", ""]
        add("panels/COLUMNS.txt", "\n".join(lines).encode("utf-8"))
        for src, arc in EXTRACT_FILES:
            add(arc, (root / src).read_bytes())
        with tarfile.open(fileobj=io.BytesIO(code_tar)) as t:
            for m in t.getmembers():
                if m.isfile():
                    add(f"code/{m.name}", t.extractfile(m).read())
        add("code/COMMIT", (commit_id + "\n").encode())
        z.writestr("SHA256SUMS", "\n".join(sums) + "\n")
    return {"commit": commit_id, "files": contents, "columns_left_out": dropped}


def stage(root: Path, out: Path, commit: str = "HEAD", code_tar: bytes | None = None) -> list[Path]:
    qa = root / "models/qa_report.json"
    if not qa.is_file() or json.loads(qa.read_text(encoding="utf-8")).get("qa_pass") is not True:
        raise SystemExit("Staging refused: QA report missing or qa_pass is not true.")
    public = sorted(p for p in (root / "data/public").rglob("*") if p.is_file())
    bad = private_columns(public)
    if bad:
        raise SystemExit(f"Staging refused: private columns under data/public: {json.dumps(bad)}")
    bad = score_columns([root / s for s, _ in EXTRACT_PANELS])
    if bad:
        raise SystemExit(f"Staging refused: probability or score columns in the extract panels: {json.dumps(bad)}")

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    wm = _manifest_module(root)
    paths = wm.paths
    staged, previews = [], {}
    for key, rel in wm.CLASS_SAMPLES.items():
        src = root / rel
        if src.is_file():
            dest = out / preview_name(src.name)
            if write_preview(src, dest) > PREVIEW_ROWS:
                shutil.rmtree(out)
                raise SystemExit(f"Staging refused: {dest.name} has more than {PREVIEW_ROWS} rows")
            staged.append(dest)
            previews[key] = dest
    for key in ASSET_KEYS:
        src = root / paths[key]
        if src.is_file():
            staged.append(Path(shutil.copy2(src, out / src.name)))
    # The manifest is rewritten to describe this release: previews with their hashes, every
    # other file with its tier. The build time is kept from the manifest the build wrote,
    # so staging twice gives the same file; the repository copy is updated to match.
    existing = root / "release_manifest.json"
    built = json.loads(existing.read_text(encoding="utf-8")).get("built_utc") if existing.is_file() else None
    manifest = wm.build_manifest(root, previews=previews, built_utc=built)
    wm.write(manifest, out / "release_manifest.json", existing)
    staged.append(out / "release_manifest.json")
    leaked = [p.name for p in staged if SUBSCRIBER_ONLY.search(p.name)]
    if leaked:
        shutil.rmtree(out)
        raise SystemExit(f"Staging refused: subscriber files staged: {leaked}")
    extract = out / open_extract_name(root)
    build_open_extract(root, extract, commit=commit, code_tar=code_tar)
    staged.append(extract)
    lines = [f"{sha256(p)}  {p.name}" for p in sorted(staged)]
    (out / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return staged + [out / "SHA256SUMS"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "release" / "staged")
    ap.add_argument("--commit", default="HEAD", help="commit whose code goes into the extract")
    a = ap.parse_args(argv)
    for p in stage(ROOT, a.out, commit=a.commit):
        print(f"{p.stat().st_size:>13,}  {p.name}")


if __name__ == "__main__":
    sys.exit(main())
