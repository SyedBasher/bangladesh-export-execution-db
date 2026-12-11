"""Release staging must publish only an allowlist, refuse private columns, and never ship model objects."""
import hashlib
import importlib.util
import io
import json
import shutil
import tarfile
import zipfile
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _stage_mod():
    spec = importlib.util.spec_from_file_location("stage_release", ROOT / "scripts" / "stage_release.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _code_tar() -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        data = b"print('hello')\n"
        info = tarfile.TarInfo("scripts/build_all.py")
        info.size = len(data)
        t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _tree(root: Path, qa_pass=True, public_cols=("year", "hs6", "destination_code")):
    (root / "scripts").mkdir(parents=True)
    shutil.copy(ROOT / "scripts" / "write_manifest.py", root / "scripts" / "write_manifest.py")
    (root / "pyproject.toml").write_text('[project]\nname = "beoed"\nversion = "9.9.9"\n', encoding="utf-8")
    (root / "models").mkdir()
    (root / "models" / "qa_report.json").write_text(json.dumps({"qa_pass": qa_pass}), encoding="utf-8")
    (root / "models" / "validation_report.json").write_text("{}", encoding="utf-8")
    (root / "models" / "entry_probability_3y.pkl").write_bytes(b"model")
    for d in ("data/public", "data/private", "data/derived", "release/open_extract"):
        (root / d).mkdir(parents=True)
    pd.DataFrame({c: [1] for c in public_cols}).to_parquet(root / "data/public/beoed_public_latest.parquet")
    pd.DataFrame({c: [1] for c in public_cols}).to_csv(root / "data/public/beoed_emerging_products_sample.csv", index=False)
    pd.DataFrame({c: [1] for c in public_cols}).to_csv(root / "data/public/beoed_public_screening_v02_sample.csv", index=False)
    from beod.models import FEATURES
    panel = pd.DataFrame({"year": [2015], "hs6": ["610910"], "entry_within_3y": [0],
                          "prod_usd": [5.0], **{f: [0.1] for f in FEATURES}})
    for name in ("entry_training_panel", "selection_panel", "survival_training_panel"):
        panel.to_parquet(root / f"data/private/{name}.parquet")
    pd.DataFrame({"hs6": ["610910"], "entry_probability_3y": [0.4]}).to_parquet(
        root / "data/private/product_market_latest.parquet")
    pd.DataFrame({"year": [2015], "price_index": [1.0]}).to_parquet(root / "data/derived/price_index.parquet")
    (root / "release/open_extract/README.md").write_text("readme", encoding="utf-8")
    (root / "release/open_extract/LICENCE.md").write_text("licence", encoding="utf-8")
    (root / "release_manifest.json").write_text(json.dumps({"qa_pass": qa_pass}), encoding="utf-8")


def test_private_columns_are_flagged(tmp_path):
    mod = _stage_mod()
    f = tmp_path / "x.parquet"
    pd.DataFrame({"hs6": ["1"], "entry_probability_3y": [0.1], "durable_entry_score": [0.1]}).to_parquet(f)
    assert mod.private_columns([f]) == {str(f): ["entry_probability_3y", "durable_entry_score"]}


def test_staging_publishes_only_the_allowlist_and_checksums_it(tmp_path):
    mod = _stage_mod()
    root, out = tmp_path / "repo", tmp_path / "out"
    _tree(root)
    mod.stage(root, out, commit="abc123", code_tar=_code_tar())
    names = sorted(p.name for p in out.iterdir())
    assert names == sorted(["beoed_emerging_products_preview.csv", "release_manifest.json",
                            "beoed_v9.9.9_open_extract.zip", "SHA256SUMS"])
    for line in (out / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == digest
    with zipfile.ZipFile(out / "beoed_v9.9.9_open_extract.zip") as z:
        inside = set(z.namelist())
        assert {"panels/entry_training_panel.parquet", "panels/entry_training_panel.dta",
                "panels/selection_panel.dta", "panels/survival_training_panel.dta",
                "model_outputs/validation_report.json", "model_outputs/qa_report.json",
                "price_index/price_index.parquet", "README.md", "LICENCE.md",
                "code/scripts/build_all.py", "code/COMMIT", "SHA256SUMS"} <= inside
        assert not any(n.endswith(".pkl") or "product_market_latest" in n for n in inside)
        assert z.read("code/COMMIT") == b"abc123\n"


def test_staging_refuses_a_failed_qa(tmp_path):
    mod = _stage_mod()
    _tree(tmp_path / "repo", qa_pass=False)
    with pytest.raises(SystemExit, match="qa_pass"):
        mod.stage(tmp_path / "repo", tmp_path / "out", commit="x", code_tar=_code_tar())
    assert not (tmp_path / "out").exists()


def test_staging_refuses_a_private_column_in_the_public_files(tmp_path):
    mod = _stage_mod()
    _tree(tmp_path / "repo", public_cols=("hs6", "persistence_probability_3y"))
    with pytest.raises(SystemExit, match="persistence_probability_3y"):
        mod.stage(tmp_path / "repo", tmp_path / "out", commit="x", code_tar=_code_tar())
    assert not (tmp_path / "out").exists()


def test_extract_refuses_a_scored_panel(tmp_path):
    mod = _stage_mod()
    root = tmp_path / "repo"
    _tree(root)
    pd.DataFrame({"hs6": ["1"], "entry_probability_3y": [0.2]}).to_parquet(
        root / "data/private/selection_panel.parquet")
    with pytest.raises(SystemExit, match="entry_probability_3y"):
        mod.build_open_extract(root, tmp_path / "x.zip", commit="x", code_tar=_code_tar())


def test_extract_panels_keep_only_the_allow_list(tmp_path):
    from beod.models import FEATURES
    mod = _stage_mod()
    root = tmp_path / "repo"
    _tree(root)
    info = mod.build_open_extract(root, tmp_path / "x.zip", commit="x", code_tar=_code_tar())
    kept, left = info["columns_left_out"]["panels/entry_training_panel"]
    assert "market_cagr_5y_model" in kept and set(FEATURES) <= set(kept)
    assert left == ["prod_usd"]
    with zipfile.ZipFile(tmp_path / "x.zip") as z:
        cols = pd.read_parquet(io.BytesIO(z.read("panels/selection_panel.parquet"))).columns
        assert "prod_usd" not in cols and "entry_within_3y" in cols
        assert "prod_usd" in z.read("panels/COLUMNS.txt").decode()


def test_extract_refuses_a_panel_without_the_model_features(tmp_path):
    mod = _stage_mod()
    root = tmp_path / "repo"
    _tree(root)
    pd.DataFrame({"year": [2015], "hs6": ["1"]}).to_parquet(root / "data/private/survival_training_panel.parquet")
    with pytest.raises(SystemExit, match="lacks model features"):
        mod.build_open_extract(root, tmp_path / "x.zip", commit="x", code_tar=_code_tar())


def test_full_public_tables_are_never_staged(tmp_path):
    """Free/paid split: the full tables and the 5,000-row screening sample are subscriber files."""
    mod = _stage_mod()
    root, out = tmp_path / "repo", tmp_path / "out"
    _tree(root)
    mod.stage(root, out, commit="x", code_tar=_code_tar())
    names = {p.name for p in out.iterdir()}
    assert not any(mod.SUBSCRIBER_ONLY.search(n) for n in names)
    assert "beoed_public_latest.parquet" not in names
    assert "beoed_public_screening_v02_sample.csv" not in names
    for n in ("beoed_public_latest.parquet", "beoed_public_screening_v02.dta",
              "beoed_public.duckdb", "beoed_public_screening_v02_sample.csv"):
        assert mod.SUBSCRIBER_ONLY.search(n)
    assert mod.SUBSCRIBER_ONLY.search("beoed_emerging_products_sample.csv")
    assert not mod.SUBSCRIBER_ONLY.search("beoed_emerging_products_preview.csv")


def test_previews_hold_the_top_rows_of_each_class_sample_unchanged(tmp_path):
    mod = _stage_mod()
    root, out = tmp_path / "repo", tmp_path / "out"
    _tree(root)
    rows = pd.DataFrame({"hs6": [f"{i:06d}" for i in range(100)], "market_attractiveness": range(100, 0, -1)})
    rows.to_csv(root / "data/public/beoed_emerging_products_sample.csv", index=False)
    mod.stage(root, out, commit="x", code_tar=_code_tar())
    prev = pd.read_csv(out / "beoed_emerging_products_preview.csv", dtype=str)
    assert len(prev) == mod.PREVIEW_ROWS == 25
    assert prev["hs6"].tolist() == [f"{i:06d}" for i in range(25)]   # leading zeros kept, order kept
    assert not (out / "beoed_emerging_products_sample.csv").exists()
