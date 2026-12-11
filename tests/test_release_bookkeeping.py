"""The build log and the release manifest must describe only what actually happened and exists."""
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_v04_is_skipped_not_failed_without_priors(tmp_path):
    mod = _script("run_local_build")
    reason = mod.skip_reason("v04", root=tmp_path)
    assert reason and "value_capture_priors.csv" in reason
    priors = tmp_path / "data" / "external" / "value_capture_priors.csv"
    priors.parent.mkdir(parents=True)
    priors.write_text("hs6,prior\n", encoding="utf-8")
    assert mod.skip_reason("v04", root=tmp_path) is None
    assert mod.skip_reason("core", root=tmp_path) is None


def test_manifest_lists_only_existing_files_with_their_hashes(tmp_path):
    mod = _script("write_manifest")
    f = tmp_path / "models" / "qa_report.json"
    f.parent.mkdir(parents=True)
    f.write_bytes(json.dumps({"qa_pass": True}).encode("utf-8"))
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "9.9.9"\n', encoding="utf-8")
    m = mod.build_manifest(tmp_path)
    assert m["beoed_version"] == "v9.9.9"
    assert set(m["files"]) == {"qa"}
    entry = m["files"]["qa"]
    assert entry["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
    assert entry["bytes"] == f.stat().st_size
    assert "advanced_technology" not in json.dumps(m)


def test_manifest_marks_tiers_lists_previews_and_drops_class_samples(tmp_path):
    mod = _script("write_manifest")
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "9.9.9"\n', encoding="utf-8")
    pub = tmp_path / "data" / "public"
    pub.mkdir(parents=True)
    for name in ("beoed_public_latest.parquet", "beoed_public.duckdb",
                 "beoed_public_screening_v02_sample.csv", "beoed_emerging_products_sample.csv"):
        (pub / name).write_bytes(b"x")
    prev = tmp_path / "beoed_emerging_products_preview.csv"
    prev.write_bytes(b"hs6\n1\n")
    m = mod.build_manifest(tmp_path, previews={"emerging_products": prev}, built_utc="2026-12-11T00:00:00+00:00")
    f = m["files"]
    assert m["built_utc"] == "2026-12-11T00:00:00+00:00"
    assert f["public_latest"]["tier"] == "subscriber"
    assert f["public_duckdb"]["tier"] == "subscriber"
    assert f["screening_sample_5000"]["tier"] == "subscriber"
    assert f["preview_emerging_products"] == {"path": "beoed_emerging_products_preview.csv", "bytes": 6,
                                              "sha256": hashlib.sha256(b"hs6\n1\n").hexdigest(),
                                              "tier": "public_release"}
    assert "emerging_products_sample" not in json.dumps(m)
    assert set(e["tier"] for e in f.values()) <= set(m["tiers"])


def test_staged_manifest_describes_the_staged_files_and_is_repeatable(tmp_path):
    import importlib.util as iu
    spec = iu.spec_from_file_location("test_stage_release", ROOT / "tests" / "test_stage_release.py")
    t = iu.module_from_spec(spec)
    spec.loader.exec_module(t)
    stage = t._stage_mod()
    root, out = tmp_path / "repo", tmp_path / "out"
    t._tree(root)
    stage.stage(root, out, commit="x", code_tar=t._code_tar())
    first = (out / "release_manifest.json").read_bytes()
    assert (root / "release_manifest.json").read_bytes() == first
    m = json.loads(first)
    staged_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()}
    for e in m["files"].values():
        if e["tier"] == "public_release" and not e["path"].startswith("data/"):
            assert staged_hashes[e["path"]] == e["sha256"]
    stage.stage(root, out, commit="x", code_tar=t._code_tar())
    assert (out / "release_manifest.json").read_bytes() == first
