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
