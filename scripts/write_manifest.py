#!/usr/bin/env python3
"""Write release_manifest.json: what the release is, and every file with its size, hash and tier.

Tiers:
  public_release  attached to the GitHub Release (free tier, CC BY 4.0)
  subscriber      full tables, supplied to subscribers; never attached to a release
  open_extract    inside the open analytical extract zip
  repository      committed to the repository (EPB-derived seed; EPB's terms)

The previews are made by scripts/stage_release.py, which calls build_manifest again with
them and the build time recorded here, so the staged manifest describes the release
exactly and staging twice gives the same file.
"""
from pathlib import Path
import datetime
import hashlib
import json
import tomllib
ROOT=Path(__file__).resolve().parents[1]

# Every file the manifest describes, with its tier. The build's full per-class samples
# (CLASS_SAMPLES) are not listed: they are the source of the previews and are not
# distributed as such.
paths={
 'public_latest':'data/public/beoed_public_latest.parquet',
 'public_csv':'data/public/beoed_public_latest.csv.gz',
 'public_stata':'data/public/beoed_public_latest.dta',
 'public_screening_v02':'data/public/beoed_public_screening_v02.parquet',
 'public_screening_v02_csv':'data/public/beoed_public_screening_v02.csv.gz',
 'public_screening_v02_stata':'data/public/beoed_public_screening_v02.dta',
 'screening_sample_5000':'data/public/beoed_public_screening_v02_sample.csv',
 'public_duckdb':'data/public/beoed_public.duckdb',
 'complexity':'data/derived/v02/product_space_latest.parquet',
 'eci':'data/derived/v02/eci_latest.parquet',
 'validation':'models/validation_report.json',
 'qa':'models/qa_report.json',
 'firm_registry':'data/public/firm_registry/firm_registry_seed.csv',
 'firm_product_links':'data/public/firm_registry/firm_product_links_seed.csv',
}
TIER={
 'public_latest':'subscriber', 'public_csv':'subscriber', 'public_stata':'subscriber',
 'public_screening_v02':'subscriber', 'public_screening_v02_csv':'subscriber',
 'public_screening_v02_stata':'subscriber', 'screening_sample_5000':'subscriber',
 'public_duckdb':'subscriber',
 'complexity':'public_release', 'eci':'public_release',
 'validation':'open_extract', 'qa':'open_extract',
 'firm_registry':'repository', 'firm_product_links':'repository',
}
TIER_MEANING={
 'public_release':'attached to the GitHub Release (free tier, CC BY 4.0)',
 'subscriber':'supplied to subscribers through Mangrove Intelligence; not attached to the release',
 'open_extract':'inside the open analytical extract attached to the release',
 'repository':'committed to the repository; EPB-derived, reuse subject to EPB terms',
}
# Sources of the previews (top rows of each screening class, ranked within class).
CLASS_SAMPLES={
 'established_gaps':'data/public/beoed_established_product_market_gaps_sample.csv',
 'emerging_products':'data/public/beoed_emerging_products_sample.csv',
 'adjacent_manufacturing':'data/public/beoed_adjacent_manufacturing_sample.csv',
 'recent_export_signals':'data/public/beoed_recent_export_signals_sample.csv',
 'process_industry_validation':'data/public/beoed_process_industry_validation_sample.csv',
 'advanced_technology_validation':'data/public/beoed_advanced_technology_validation_sample.csv',
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _version(root: Path) -> str:
    with (root / 'pyproject.toml').open('rb') as f:
        return 'v' + tomllib.load(f)['project']['version']


def build_manifest(root: Path = ROOT, previews: dict | None = None, built_utc: str | None = None) -> dict:
    """Only files that exist are listed, each with size, SHA-256 and tier.

    ``previews`` maps a key to a staged preview file; each is listed as a release asset
    (``path`` is its asset name) in tier ``public_release``.
    """
    manifest = {
        'built_utc': built_utc or datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'baci_release': '202601',
        'hs_revision': 'HS2012',
        'beoed_version': _version(root),
        'release_status': ('research release; not a public opportunity ranking; '
                           'the release carries the free tier (25-row previews of each '
                           'screening class, complexity tables, open analytical extract); '
                           'full tables are subscriber-tier; '
                           'tariff layer is a pilot (pilot_unreconciled) and is not released; '
                           'value-capture layer not built (no documented priors)'),
        'tiers': TIER_MEANING,
        'files': {},
    }
    for k, p in sorted((previews or {}).items()):
        p = Path(p)
        manifest['files'][f'preview_{k}'] = {'path': p.name, 'bytes': p.stat().st_size,
                                            'sha256': _sha256(p), 'tier': 'public_release'}
    for k, rel in paths.items():
        p = root / rel
        if p.is_file():
            manifest['files'][k] = {'path': rel, 'bytes': p.stat().st_size, 'sha256': _sha256(p),
                                    'tier': TIER[k]}
    qa = root / 'models/qa_report.json'
    if qa.exists():
        q = json.loads(qa.read_text(encoding='utf-8'))
        manifest['qa_pass'] = q.get('qa_pass')
        manifest['qa_summary'] = {
            'critical_failures': q.get('critical_failures', []),
            'warnings': q.get('warnings', []),
            'public_summary': q.get('public_summary'),
            'v02_summary': q.get('v02_summary'),
            'duckdb_summary': q.get('duckdb_summary'),
            'model_quality_summary': q.get('model_quality_summary'),
        }
    return manifest


def write(manifest: dict, *dests: Path) -> None:
    text = json.dumps(manifest, indent=2) + "\n"
    for d in dests:
        Path(d).write_text(text, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    write(build_manifest(ROOT), ROOT / 'release_manifest.json')
