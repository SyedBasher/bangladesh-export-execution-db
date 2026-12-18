"""The website generator: the example-card rule, digits, and what the pages may say."""
import importlib.util
import json
import re
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts/build_site.py")
build_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_site)


def _preview():
    return pd.DataFrame({
        "market_growth_status": ["stable_base", "small_base", "stable_base", "stable_base"],
        "bd_exports_to_destination_usd": [5.0, 5.0, 0.0, 9.0],
        "market_cagr_5y": [0.30, 0.05, 0.05, 0.09],
    })


def test_example_row_is_the_stable_positive_row_closest_to_the_class_median():
    # Row 1 has an unreliable base and row 2 no Bangladesh exports; of the rest, row 3
    # (9%) is closer to a 5% class median than row 0 (30%), the most extreme row.
    assert build_site.choose_example_row(_preview(), 0.05) == 3


def test_example_row_ties_go_to_the_higher_ranked_row():
    df = _preview()
    df.loc[0, "market_cagr_5y"] = 0.25      # exactly as far above a zero median ...
    df.loc[3, "market_cagr_5y"] = -0.25     # ... as this row is below it
    assert build_site.choose_example_row(df, 0.0) == 0


def test_bangla_digits_in_prose_and_in_data():
    # owner, 17 Dec 2026: "In the Bangla site, numbers should be in Bangla" (tables included; HS codes excepted)
    bn = build_site.Text("bn")
    assert "১২" in bn.prose("perf.body", lift=12)
    assert "২০২৪" in bn.data("example.growth", y0=2019, y1=2024) and "2024" not in bn.data("example.growth", y0=2019, y1=2024)
    assert "2024" in build_site.Text("en").data("example.growth", y0=2019, y1=2024)


def test_strings_files_have_the_same_keys():
    def keys(node, prefix=""):
        if isinstance(node, dict):
            return {k2 for k, v in node.items() for k2 in keys(v, f"{prefix}{k}.")}
        return {prefix}
    en = yaml.safe_load((ROOT / "docs/_data/en.yml").read_text(encoding="utf-8"))
    bn = yaml.safe_load((ROOT / "docs/_data/bn.yml").read_text(encoding="utf-8"))
    bn.pop("countries")
    assert keys(en) == keys(bn)


def test_pages_offer_no_persistence_probability_and_carry_one_accuracy_claim():
    facts = json.loads((ROOT / "docs/_data/site_facts.json").read_text(encoding="utf-8"))
    for lang in ("en", "bn"):
        page = build_site.homepage(build_site.Text(lang), facts)
        assert f'<html lang="{lang}">' in page
        assert 'hreflang="bn"' in page and 'hreflang="en"' in page
        # No model metric other than the one lift statement reaches the homepage.
        assert not re.search(r"AUC|0\.9\d\d|persistence probabilit", page, re.I)
    en = build_site.homepage(build_site.Text("en"), facts)
    lift = round(facts["validation"]["entry_pair_blocked"]["top_5pct_lift"])
    assert f"about {lift} times more likely" in en
    assert "info@mangroveintel.com" in en
    # The ranking is named plainly and its marker leads to the notes that keep the caveat.
    assert "Ranking of markets where entry is likely to last<sup><a" in en
    assert "research.html#validation-notes" in en and "{note}" not in en
    research = build_site.research_page(build_site.Text("en"), facts)
    assert 'id="validation-notes"' in research and "uncorrected for selection" in research
    assert "mangrove-mark" not in en
    assert "Roptani is built on BEOED, the Bangladesh Export Opportunity &amp; Execution Database." in en


def test_sitemap_lists_both_languages_and_every_published_doc_page():
    xml = build_site.sitemap()
    for page in ["", "en/", "research.html", "bn/research.html", "about.html", "bn/about.html"] + build_site.doc_pages():
        assert f"<loc>{build_site.SITE_URL}{page}</loc>" in xml
    assert "WEBSITE_DEPLOY" not in xml
    assert f"Sitemap: {build_site.SITE_URL}sitemap.xml" in build_site.robots()


def test_bangla_is_the_default_landing_page():
    # owner, 18 Dec 2026
    facts = json.loads((ROOT / "docs/_data/site_facts.json").read_text(encoding="utf-8"))
    bn, en = (build_site.homepage(build_site.Text(lang), facts) for lang in ("bn", "en"))
    url = build_site.SITE_URL
    assert f'rel="canonical" href="{url}"' in bn and f'rel="canonical" href="{url}en/"' in en
    for page in (bn, en):
        assert f'hreflang="x-default" href="{url}"' in page
    assert 'location.replace("../"' in build_site.bn_redirect()


def test_bangla_homepage_has_no_western_digits_in_the_example_table():
    facts = json.loads((ROOT / "docs/_data/site_facts.json").read_text(encoding="utf-8"))
    page = build_site.homepage(build_site.Text("bn"), facts)
    table = re.sub(r"<[^>]+>", " ", page[page.index('<table class="example-table">'):page.index("</table>")])
    assert not re.search(r"[0-9]", table)


def test_citation_names_the_version_and_links_to_its_release():
    facts = json.loads((ROOT / "docs/_data/site_facts.json").read_text(encoding="utf-8"))
    cite = build_site.citation_html(facts)
    assert cite.startswith("Basher, S. A. (2026). <em>BEOED") and "(Version 0.3.0) [Data set]" in cite
    assert 'releases/tag/v0.3.0"' in cite


def test_homepage_structured_data_is_valid_json():
    for lang in ("en", "bn"):
        block = build_site.home_jsonld(build_site.Text(lang))
        data = json.loads(block.split(">", 1)[1].rsplit("</script>", 1)[0])
        assert {g["@type"] for g in data["@graph"]} == {"WebSite", "WebPage", "Organization"}
