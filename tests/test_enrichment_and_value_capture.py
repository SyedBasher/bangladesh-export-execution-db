from pathlib import Path

import pandas as pd
import pytest

from beod.enrichments import add_v02_enrichments
from beod.value_capture import attach_value_capture, load_value_capture_priors
from beod.firm_registry import write_firm_workbook, sector_groups_for


def _base():
    return pd.DataFrame({
        "hs6": ["010101", "020202"],
        "destination_code": [276, 840],
        "destination_market_usd": [10_000_000.0, 20_000_000.0],
        "bd_exports_to_destination_usd": [50_000.0, 400_000.0],
        # Computed internally by the v0.2 build before enrichment runs.
        "pci": [0.4, -0.2],
        "density_bd": [0.3, 0.1],
    })


def test_external_product_space_does_not_destroy_the_internal_columns(tmp_path: Path):
    """The v0.1.4 build died here: a plain merge renamed pci to pci_x and pci_y."""
    ext = tmp_path / "external"
    ext.mkdir()
    pd.DataFrame({"hs6": ["010101", "020202"], "pci": [9.9, 8.8], "density_bd": [0.99, 0.88]}
                 ).to_csv(ext / "product_space.csv", index=False)
    out = add_v02_enrichments(_base(), ext)
    assert "pci" in out.columns and "pci_external" in out.columns
    assert out.loc[out.hs6.eq("010101"), "pci"].iloc[0] == pytest.approx(0.4)
    assert out.loc[out.hs6.eq("010101"), "pci_external"].iloc[0] == pytest.approx(9.9)
    assert "pci_x" not in out.columns and "pci_y" not in out.columns
    assert out.attrs["external_column_collisions"]["product_space"] == ["pci", "density_bd"]


def test_no_external_sources_is_not_an_error(tmp_path: Path):
    out = add_v02_enrichments(_base(), tmp_path)
    assert (out["tariff_data_status"] == "source_not_loaded").all()
    assert (out["product_space_external_status"] == "source_not_loaded").all()
    assert out["pci"].tolist() == [0.4, -0.2]


def _priors(rows):
    return pd.DataFrame(rows)


def _prior_row(key, dva=0.4, imported=0.5):
    return {
        "mapping_key": key, "mapping_level": "HS2",
        "domestic_value_added_share": dva, "imported_input_share": imported,
        "direct_labor_share": 0.2, "energy_intensity_index": 1.0,
        "credit_intensity_index": 1.0, "source_year": 2022,
        "source_name": "test", "mapping_confidence": "B",
    }


def test_duplicate_hs2_priors_raise_instead_of_multiplying_the_panel():
    """Two rows for one chapter used to silently double the product-market panel."""
    priors = _priors([_prior_row("01"), _prior_row("01", dva=0.9)])
    with pytest.raises(ValueError, match="more than one HS2 row"):
        attach_value_capture(_base(), priors)


def test_value_capture_row_count_is_preserved():
    out = attach_value_capture(_base(), _priors([_prior_row("01"), _prior_row("02")]))
    assert len(out) == 2
    assert out["expected_domestic_value_capture_usd"].iloc[0] == pytest.approx(50_000 * 0.4)


def test_incremental_scenario_answers_the_opportunity_question():
    """Current exports times a DVA share is not what an opportunity database is asked."""
    out = attach_value_capture(_base(), _priors([_prior_row("01"), _prior_row("02")]),
                               benchmark_share=0.01)
    row = out[out.hs6.eq("010101")].iloc[0]
    # 1% of a USD 10m market is 100k; the firm already ships 50k, so the increment is 50k.
    assert row["scenario_export_increment_usd"] == pytest.approx(50_000.0)
    assert row["scenario_incremental_domestic_value_usd"] == pytest.approx(50_000 * 0.4)
    assert row["scenario_benchmark_share"] == pytest.approx(0.01)


def test_increment_is_never_negative_where_share_already_exceeds_the_benchmark():
    out = attach_value_capture(_base(), _priors([_prior_row("01"), _prior_row("02")]),
                               benchmark_share=0.001)
    # 0.1% of USD 20m is 20k against 400k already exported.
    assert (out["scenario_export_increment_usd"] >= 0).all()
    assert out[out.hs6.eq("020202")].iloc[0]["scenario_export_increment_usd"] == 0.0


def test_priors_loader_rejects_out_of_range_shares(tmp_path: Path):
    bad = _priors([_prior_row("01", dva=1.4)])
    path = tmp_path / "value_capture_priors.csv"
    bad.to_csv(path, index=False)
    with pytest.raises(ValueError, match=r"\[0,1\]"):
        load_value_capture_priors(path)


def test_sector_groups_collapse_the_free_text_tags():
    assert sector_groups_for("Leather Shoe;Leather;Leather Gloves") == "Leather & footwear"
    assert sector_groups_for("Complete Bicycle;Bicycle Parts") == "Bicycles & parts"
    assert sector_groups_for("Jute;Jute Goods") == "Jute goods"
    assert sector_groups_for("") == ""


def test_workbook_is_generated_with_every_sheet(tmp_path: Path):
    firms = pd.DataFrame({
        "epb_exporter_id": [1, 2], "company_name": ["A Ltd", "B Ltd"],
        "district": ["Dhaka", "Gazipur"], "sector_group": ["Ceramics", "Jute goods"],
        "source_retrieved_date": ["2026-09-03", "2026-09-03"],
        "multi_chapter_observed": [True, False],
    })
    links = pd.DataFrame({"epb_exporter_id": [1, 2], "hs4": ["6911", "5303"]})
    path = write_firm_workbook(firms, links, tmp_path / "seed.xlsx")
    sheets = pd.ExcelFile(path).sheet_names
    assert sheets == ["Overview", "Firms", "Observed Product Links", "Interpretation", "Provenance"]
    assert len(pd.read_excel(path, sheet_name="Firms")) == 2
