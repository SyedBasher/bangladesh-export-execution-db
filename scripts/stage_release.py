#!/usr/bin/env python3
"""Stage the files of a release in one folder, ready to be attached to a GitHub Release.

    python scripts/stage_release.py                 # writes release/staged/
    python scripts/stage_release.py --out DIR

Nothing is uploaded. The script stops with an error, and stages nothing, if
  * the QA report is missing or `qa_pass` is not true;
  * any file under data/public/ carries a private column (probabilities, firm matches,
    constraint, selection or tariff fields);
  * any panel in the open extract carries one.

What is staged is an explicit allowlist:
  * the public data files and the complexity tables listed in `ASSET_KEYS`;
  * `release_manifest.json`;
  * the open analytical extract (`OPEN_EXTRACT_NAME`): the three training panels, the
    validation and QA reports, the price index, and the code of the commit being released
    (`git archive`), with its own README, licence note and checksums. Fitted model objects
    (`models/*.pkl`) are never included;
  * `SHA256SUMS` over every staged file.

Never staged: data/private (except the three panels named below), data/raw, the annual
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

# Manifest keys (scripts/write_manifest.py) staged as release assets.
ASSET_KEYS = [
    "public_latest", "public_csv", "public_stata", "public_duckdb",
    "public_screening_v02", "public_screening_v02_csv", "public_screening_v02_stata",
    "public_sample", "sample_established_gaps", "sample_emerging_products",
    "sample_adjacent_manufacturing", "sample_recent_export_signals",
    "sample_process_industry_validation", "sample_advanced_technology_validation",
    "complexity", "eci",
]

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


def _manifest_paths(root: Path) -> dict[str, str]:
    spec = importlib.util.spec_from_file_location("write_manifest", root / "scripts" / "write_manifest.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.paths


def _git_archive(root: Path, commit: str) -> bytes:
    return subprocess.run(["git", "-C", str(root), "archive", "--format=tar", commit],
                          check=True, capture_output=True).stdout


def build_open_extract(root: Path, dest: Path, commit: str = "HEAD", code_tar: bytes | None = None) -> dict:
    """Write the open extract zip. Returns what went into it."""
    import pandas as pd

    bad = private_columns([root / s for s, _ in EXTRACT_PANELS])
    if bad:
        raise SystemExit(f"Open extract refused: private columns in panels: {json.dumps(bad)}")
    if code_tar is None:
        code_tar = _git_archive(root, commit)
        commit_id = subprocess.run(["git", "-C", str(root), "rev-parse", commit], check=True,
                                   capture_output=True, text=True).stdout.strip()
    else:
        commit_id = commit
    sums, contents = [], []
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        def add(arcname: str, data: bytes):
            z.writestr(arcname, data)
            sums.append(f"{hashlib.sha256(data).hexdigest()}  {arcname}")
            contents.append(arcname)

        for src, stem in EXTRACT_PANELS:
            p = root / src
            add(f"{stem}.parquet", p.read_bytes())
            buf = io.BytesIO()
            pd.read_parquet(p).to_stata(buf, write_index=False, version=118)
            add(f"{stem}.dta", buf.getvalue())
        for src, arc in EXTRACT_FILES:
            add(arc, (root / src).read_bytes())
        with tarfile.open(fileobj=io.BytesIO(code_tar)) as t:
            for m in t.getmembers():
                if m.isfile():
                    add(f"code/{m.name}", t.extractfile(m).read())
        add("code/COMMIT", (commit_id + "\n").encode())
        z.writestr("SHA256SUMS", "\n".join(sums) + "\n")
    return {"commit": commit_id, "files": contents}


def stage(root: Path, out: Path, commit: str = "HEAD", code_tar: bytes | None = None) -> list[Path]:
    qa = root / "models/qa_report.json"
    if not qa.is_file() or json.loads(qa.read_text(encoding="utf-8")).get("qa_pass") is not True:
        raise SystemExit("Staging refused: QA report missing or qa_pass is not true.")
    public = sorted(p for p in (root / "data/public").rglob("*") if p.is_file())
    bad = private_columns(public)
    if bad:
        raise SystemExit(f"Staging refused: private columns under data/public: {json.dumps(bad)}")
    bad = private_columns([root / s for s, _ in EXTRACT_PANELS])
    if bad:
        raise SystemExit(f"Staging refused: private columns in the extract panels: {json.dumps(bad)}")

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    paths = _manifest_paths(root)
    staged = []
    for key in ASSET_KEYS:
        src = root / paths[key]
        if src.is_file():
            staged.append(Path(shutil.copy2(src, out / src.name)))
    staged.append(Path(shutil.copy2(root / "release_manifest.json", out / "release_manifest.json")))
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
