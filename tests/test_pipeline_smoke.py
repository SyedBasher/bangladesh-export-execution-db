from pathlib import Path
import zipfile
import pandas as pd
import duckdb

from beod.build_core import build_metadata, build_annual_aggregates, build_latest_snapshot
from beod.export_formats import export_public, build_duckdb


def _write_csv(zf, name, rows):
    df = pd.DataFrame(rows)
    zf.writestr(name, df.to_csv(index=False))


def test_mini_pipeline(tmp_path: Path):
    zpath = tmp_path / "BACI_HS12_V202601.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for year, factor in [(2019, 1.0), (2024, 1.5)]:
            rows = [
                {"t": year, "k": "010101", "i": "050", "j": "276", "v": 100*factor, "q": 10*factor},
                {"t": year, "k": "010101", "i": "156", "j": "276", "v": 400*factor, "q": 40*factor},
                {"t": year, "k": "010101", "i": "356", "j": "276", "v": 200*factor, "q": 20*factor},
                {"t": year, "k": "020202", "i": "050", "j": "840", "v": 50*factor, "q": 5*factor},
                {"t": year, "k": "020202", "i": "156", "j": "840", "v": 350*factor, "q": 35*factor},
            ]
            _write_csv(zf, f"BACI_HS12_Y{year}_V202601.csv", rows)
        _write_csv(zf, "country_codes_V202601.csv", [
            {"country_code":"50", "country_name":"Bangladesh", "country_iso3":"BGD"},
            {"country_code":"276", "country_name":"Germany", "country_iso3":"DEU"},
            {"country_code":"840", "country_name":"United States", "country_iso3":"USA"},
            {"country_code":"792", "country_name":"TÃ¼rkiye", "country_iso3":"TUR"},
            {"country_code":"490", "country_name":"Other Asia, nes", "country_iso3":"S19"},
        ])
        _write_csv(zf, "product_codes_HS12_V202601.csv", [
            {"code":"010101", "description":"Illustrative product A"},
            {"code":"020202", "description":"Illustrative product B"},
        ])

    work = tmp_path / "tmp"
    meta = tmp_path / "meta"
    agg = tmp_path / "agg"
    build_metadata(zpath, work, meta)
    countries = pd.read_parquet(meta/'countries.parquet')
    assert countries.loc[countries.country_code.eq(276),'iso3'].iloc[0] == 'DEU'
    assert countries.loc[countries.country_code.eq(792),'country_name'].iloc[0] == 'Türkiye'
    # BACI codes Taiwan as 490 "Other Asia, nes" with ISO S19; the build maps it to TWN.
    assert countries.loc[countries.country_code.eq(490),'iso3'].iloc[0] == 'TWN'
    assert countries.loc[countries.country_code.eq(490),'country_name'].iloc[0] == 'Other Asia, nes'

    build_annual_aggregates(zpath, work, agg, [2019, 2024], bd_code=50, version="202601")
    snap = build_latest_snapshot(agg, tmp_path/"private/latest.parquet", latest_year=2024,
                                 base_year=2019, min_market_usd=1, metadata_dir=meta)
    assert set(snap["hs6"]) == {"010101", "020202"}
    assert "Germany" in set(snap["destination_name"].dropna())
    assert "DEU" in set(snap["iso3"].dropna())
    assert snap["bd_market_share"].between(0, 1).all()
    assert snap["market_attractiveness"].between(0, 100).all()
    # The snapshot must carry the model's own growth column so scoring matches fitting,
    # and that column must stay out of the public release.
    assert "market_cagr_5y_model" in snap.columns

    public = tmp_path / "public"
    export_public(snap, public, sample_rows=10)
    released = pd.read_parquet(public/"beoed_public_latest.parquet")
    assert "market_cagr_5y_model" not in released.columns
    assert "market_cagr_5y" in released.columns
    assert "bd_product_log_exp_imp_ratio" in released.columns
    assert all(len(c) <= 32 for c in released.columns)
    build_duckdb(public, public/"beoed_public.duckdb")
    assert (public/"beoed_public_latest.parquet").exists()
    assert (public/"beoed_public_latest.dta").exists()
    # Portability test: remove the source Parquet; DuckDB must still work.
    (public/"beoed_public_latest.parquet").unlink()
    con = duckdb.connect(str(public/"beoed_public.duckdb"), read_only=True)
    n = con.execute("select count(*) from public_latest").fetchone()[0]
    physical = con.execute("select count(*) from duckdb_tables() where table_name='public_latest'").fetchone()[0]
    con.close()
    assert n == len(snap)
    assert physical == 1


def test_qa_reads_attractiveness_components_from_the_private_snapshot(tmp_path: Path):
    """The sensitivity check must run without the components ever entering the public file."""
    import numpy as np
    from beod.qa import audit_release
    from beod.export_formats import PUBLIC_COLS
    rng = np.random.default_rng(0)
    n = 400
    comps = {c: rng.random(n) for c in ["market_size_pct", "market_growth_pct", "supplier_openness_pct"]}
    assert not set(comps) & set(PUBLIC_COLS)
    pub = pd.DataFrame({
        "year": 2024, "hs6": [f"{i:06d}" for i in range(n)], "destination_code": 1,
        "bd_market_share": 0.0, "bd_exports_to_destination_usd": 0.0,
        "destination_market_usd": 1e7, "iso3": "DEU",
        "destination_name": "Germany", "product_name": "x",
    })
    pub.to_parquet(tmp_path / "pub.parquet", index=False)
    pd.DataFrame(comps).to_parquet(tmp_path / "private.parquet", index=False)
    common = dict(public_path=tmp_path / "pub.parquet", v02_path=None,
                  duckdb_path=tmp_path / "missing.duckdb", annual_bd_flows_path=None,
                  eci_path=None, validation_path=None, min_market_usd=0)
    with_private = audit_release(**common, private_snapshot_path=tmp_path / "private.parquet")
    sens = with_private["public_summary"]["attractiveness_weight_sensitivity"]
    assert sens["status"] == "ok" and sens["components_source"] == "private_snapshot"
    without = audit_release(**common)
    assert without["public_summary"]["attractiveness_weight_sensitivity"]["status"] == "components_missing"
    assert any("weight-sensitivity check did not run" in w for w in without["warnings"])
