"""Build the Roptani website pages in docs/.

The site is the repository's docs/ folder, served by GitHub Pages. This script writes

    docs/index.html            English homepage
    docs/bn/index.html         Bangla homepage
    docs/research.html         English research page
    docs/bn/research.html      Bangla research page (Bangla summary, English detail)
    docs/_layouts/default.html header and footer of the documentation pages
    docs/sitemap.xml, docs/robots.txt, docs/llms.txt   files for search engines
    docs/_data/site_facts.json every figure the pages show, with its source file

No figure is typed into a page by hand. The facts are read from the build outputs:

    models/qa_report.json                      products, markets, product-market pairs
    models/validation_report.json              the holdout results
    release/staged/beoed_established_product_market_gaps_preview.csv   the example card
    data/public/beoed_public_screening_v02.parquet   class median growth, to choose the
                                               example row (aggregate only; no row of
                                               the subscriber table reaches the site)
    config/build.yml, CITATION.cff, docs/assets/firm_*.json

Those outputs are local files and are not committed, so the facts are saved in
docs/_data/site_facts.json. `--render-only` rebuilds the pages from that file and the two
strings files (docs/_data/en.yml, docs/_data/bn.yml) without needing the build outputs;
use it after editing text.

    .venv\\Scripts\\python.exe scripts/build_site.py
    .venv\\Scripts\\python.exe scripts/build_site.py --render-only

This script reads the data, the models and the release files. It changes none of them.
"""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DATA = DOCS / "_data"
FACTS_FILE = DATA / "site_facts.json"

SITE_URL = "https://roptani.mangroveintel.com/"
MANGROVE_URL = "https://www.mangroveintel.com/"
REPO_URL = "https://github.com/SyedBasher/bangladesh-export-execution-db"
RELEASES_URL = REPO_URL + "/releases"
CONTACT = "info@mangroveintel.com"
BING_SITE_VERIFICATION = "BD57F69964DA4F7EDF5FB7E5C8319AEC"  # Bing Webmaster Tools; keep it
RAW_URL = "https://raw.githubusercontent.com/SyedBasher/bangladesh-export-execution-db/main/"

EXAMPLE_PREVIEW = "release/staged/beoed_established_product_market_gaps_preview.csv"
EXAMPLE_CLASS = "established_product_market_gap"
FULL_TABLE = "data/public/beoed_public_screening_v02.parquet"

# Shared Tag Manager container for Mangrove Intelligence sites. GitHub Pages cannot add it at the
# edge, so the standard snippet goes into every page.
GTM_ID = "GTM-THQ56J67"
GTM_HEAD = ("  <!-- Google Tag Manager -->\n  <script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':"
            "new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],j=d.createElement(s),"
            "dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;"
            f"f.parentNode.insertBefore(j,f);}})(window,document,'script','dataLayer','{GTM_ID}');</script>\n")
GTM_BODY = (f'  <noscript><iframe src="https://www.googletagmanager.com/ns.html?id={GTM_ID}" height="0" width="0" '
            'style="display:none;visibility:hidden"></iframe></noscript>\n')

# Shared product list (C:\\Mangrove\\Sites\\_shared\\footer_links.md), Lookout first, Roptani left out.
PRODUCTS = [
    ("Lookout", "লুকআউট (Lookout)", "https://lookoutbd.com/"),
    ("Graduate Navigator", "গ্র্যাজুয়েট নেভিগেটর", "https://graduate.mangroveintel.com/"),
    ("Financial Literacy", "আর্থিক সাক্ষরতা", "https://finlit.mangroveintel.com/"),
    ("Jachai", "যাচাই", "https://jachai.mangroveintel.com/"),
    ("Forecast Lab", "ফোরকাস্ট ল্যাব (অর্থনীতির পূর্বাভাস)", "https://forecast.mangroveintel.com/"),
    ("Stress Index", "অর্থনৈতিক চাপ সূচক", "https://stressindex.mangroveintel.com/"),
    ("Amdani", "আমদানি", "https://amdani.mangroveintel.com/"),
]

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


# --------------------------------------------------------------------------- facts

def choose_example_row(preview, class_median_growth: float):
    """The example-card rule. From the free preview of one class: keep rows with a
    reliable market base in which Bangladesh already sells something, then take the row
    whose five-year growth is closest to the median of the whole class. Ties go to the
    row ranked higher in the preview. Returns the row's position label."""
    ok = preview[
        (preview["market_growth_status"] == "stable_base")
        & (preview["bd_exports_to_destination_usd"] > 0)
        & preview["market_cagr_5y"].notna()
    ]
    if ok.empty:
        raise SystemExit("No preview row has a stable market base and positive Bangladesh exports.")
    distance = (ok["market_cagr_5y"] - class_median_growth).abs()
    return distance.sort_values(kind="stable").index[0]


def _holdout(block: dict) -> dict:
    keys = ["auc", "auc_ci_low", "auc_ci_high", "top_5pct_lift", "top_5pct_lift_ci_low",
            "top_5pct_lift_ci_high", "train_years", "test_years", "n_test"]
    return {k: block[k] for k in keys}


def collect_facts() -> dict:
    import pandas as pd

    cfg = yaml.safe_load((ROOT / "config/build.yml").read_text(encoding="utf-8"))["project"]
    qa = json.loads((ROOT / "models/qa_report.json").read_text(encoding="utf-8"))
    val = json.loads((ROOT / "models/validation_report.json").read_text(encoding="utf-8"))
    cff = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "release_manifest.json").read_text(encoding="utf-8"))
    if not qa.get("qa_pass"):
        raise SystemExit("qa_report.json does not say qa_pass: true; not building the site from it.")

    summary = qa["public_summary"]
    entry, persistence = val["entry_probability_3y"], val["persistence_probability_3y"]

    preview = pd.read_csv(ROOT / EXAMPLE_PREVIEW, dtype={"hs6": str})
    full = pd.read_parquet(ROOT / FULL_TABLE, columns=["screening_class", "market_growth_status", "market_cagr_5y"])
    cls = full[(full["screening_class"] == EXAMPLE_CLASS) & (full["market_growth_status"] == "stable_base")]
    growth = cls["market_cagr_5y"]
    row = preview.loc[choose_example_row(preview, float(growth.median()))]
    if row["screening_class"] != EXAMPLE_CLASS:
        raise SystemExit("The preview file does not hold the expected screening class.")
    latest_year = int(row["year"])

    firms = json.loads((DOCS / "assets/firm_registry.json").read_text(encoding="utf-8"))
    links = json.loads((DOCS / "assets/firm_product_links.json").read_text(encoding="utf-8"))

    return {
        "note": "Written by scripts/build_site.py from the build outputs. Do not edit by hand.",
        "version": cfg["release"],
        "baci_release": str(cfg["baci_version"]),
        "hs_revision": manifest["hs_revision"],
        "year_first": int(min(cfg["years"])),
        "year_last": int(max(cfg["years"])),
        "release_year": int(str(manifest["built_utc"])[:4]),
        "scale": {
            "source": "models/qa_report.json, public_summary",
            "products": int(summary["hs6_count"]),
            "markets": int(summary["destination_count"]),
            "pairs": int(summary["row_count"]),
        },
        "validation": {
            "source": "models/validation_report.json",
            "entry_out_of_time": _holdout(entry["latest_holdout"]),
            "entry_pair_blocked": _holdout(entry["pair_blocked_holdout"]),
            "persistence_out_of_time": _holdout(persistence["latest_holdout"]),
            "persistence_pair_blocked": _holdout(persistence["pair_blocked_holdout"]),
        },
        "example": {
            "source": EXAMPLE_PREVIEW,
            "rule": "stable market base, positive Bangladesh exports, five-year growth closest to the class median",
            "class_median_growth": float(growth.median()),
            "class_growth_q25": float(growth.quantile(0.25)),
            "class_growth_q75": float(growth.quantile(0.75)),
            "class_rows_stable_base": int(len(cls)),
            "preview_growth_min": float(preview["market_cagr_5y"].min()),
            "preview_growth_max": float(preview["market_cagr_5y"].max()),
            "preview_rank": int(preview.index.get_loc(row.name)) + 1,
            "growth_basis": "nominal: current US dollars, base year to latest year, not deflated",
            "year": latest_year,
            "base_year": latest_year - 5,
            "hs6": str(row["hs6"]).zfill(6),
            "product_name": str(row["product_name"]),
            "destination_name": str(row["destination_name"]),
            "iso3": str(row["iso3"]),
            "destination_market_usd": float(row["destination_market_usd"]),
            "market_cagr_5y": float(row["market_cagr_5y"]),
            "market_growth_status": str(row["market_growth_status"]),
            "bd_market_share": float(row["bd_market_share"]),
            "bd_exports_to_destination_usd": float(row["bd_exports_to_destination_usd"]),
            "bd_product_exports_usd": float(row["bd_product_exports_usd"]),
            "bd_product_destinations": int(row["bd_product_destinations"]),
            "capability_status": str(row["capability_status"]),
            "screening_class": str(row["screening_class"]),
        },
        "firm_registry": {"source": "docs/assets/firm_registry.json, firm_product_links.json",
                          "firms": len(firms), "links": len(links)},
        "citation": {
            "source": "CITATION.cff",
            "author": f'{cff["authors"][0]["family-names"]}, {cff["authors"][0]["given-names"]}',
            "title": cff["title"],
        },
    }


# --------------------------------------------------------------------------- helpers

def esc(s) -> str:
    return html.escape(str(s), quote=True)


def bn_digits(s) -> str:
    return str(s).translate(BN_DIGITS)


class Text:
    """Strings for one language. `prose` converts filled-in figures to Bangla digits on
    Bangla pages; `data` leaves them in Western digits (tables and figures)."""

    def __init__(self, lang: str):
        self.lang = lang
        self.s = yaml.safe_load((DATA / f"{lang}.yml").read_text(encoding="utf-8"))

    def get(self, path: str):
        node = self.s
        for part in path.split("."):
            node = node[part]
        return node

    def prose(self, path: str, **vals) -> str:
        if self.lang == "bn":
            vals = {k: bn_digits(v) for k, v in vals.items()}
        return esc(self.get(path).format(**vals))

    def data(self, path: str, **vals) -> str:
        return esc(self.get(path).format(**vals))


def money(t: Text, usd: float) -> str:
    """USD 1.19 billion / USD 298 million / USD 9.4 million. Western digits (data)."""
    if usd >= 1e9:
        return t.get("example.billion").format(x=f"{usd / 1e9:.2f}")
    m = usd / 1e6
    return t.get("example.million").format(x=f"{m:.0f}" if m >= 100 else f"{m:.1f}")


def ci(block: dict, key: str, nd: int) -> str:
    return (f'{block[key]:.{nd}f} <span class="ci">[{block[key + "_ci_low"]:.{nd}f}, '
            f'{block[key + "_ci_high"]:.{nd}f}]</span>')


# --------------------------------------------------------------------------- shared chrome

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
         '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
         '  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400..600'
         '&amp;family=Noto+Serif+Bengali:wght@400;600;700&amp;family=Sora:wght@400;500;600&amp;display=swap" rel="stylesheet" />')


def header(t: Text, root: str, home: str, other_lang_href: str, on_home: bool) -> str:
    """root: path prefix to docs/ ('' or '../'); home: this language's homepage."""
    sec = "" if on_home else home
    research = "research.html"
    nav = (f'<a href="{sec}#how">{esc(t.get("nav.how"))}</a>'
           f'<a href="{sec}#access">{esc(t.get("nav.access"))}</a>'
           f'<a href="{research}">{esc(t.get("nav.research"))}</a>')
    en_href, bn_href = ("", other_lang_href) if t.lang == "en" else (other_lang_href, "")
    cur = ' aria-current="true"'
    lang = (f'<div class="lang-switch" role="group" aria-label="{esc(t.get("nav.lang_label"))}">'
            f'<a lang="en" hreflang="en" href="{en_href or "#top"}"{cur if t.lang == "en" else ""}>EN</a>'
            f'<span aria-hidden="true">|</span>'
            f'<a lang="bn" hreflang="bn" href="{bn_href or "#top"}"{cur if t.lang == "bn" else ""}>বাংলা</a></div>')
    return GTM_BODY + f"""  <a class="skip-link" href="#top">{esc(t.get("nav.skip"))}</a>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <a class="brand-home" href="{home}" aria-label="{esc(t.get("nav.home_label"))}">
          <img class="brand-badge" src="{root}assets/logo/roptani-badge-256.png" width="56" height="56" alt="" />
          <span class="brand-name">{esc(t.get("nav.brand"))}</span>
        </a>
        <a class="brand-by" href="{MANGROVE_URL}">{esc(t.get("footer.product"))}</a>
      </div>
      <nav aria-label="{esc(t.get("nav.primary_label"))}">{nav}</nav>
      {lang}
      <details class="nav-toggle">
        <summary aria-label="{esc(t.get("nav.menu_label"))}">{esc(t.get("nav.menu"))}</summary>
        <div class="nav-panel"><a href="{home}">{esc(t.get("nav.home"))}</a>{nav}<a href="{MANGROVE_URL}">{esc(t.get("footer.mangrove"))}</a></div>
      </details>
    </div>
  </header>
"""


def footer(t: Text, f: dict, root: str, home: str) -> str:
    products = " · ".join(f'<a href="{url}">{esc(en if t.lang == "en" else bn)}</a>' for en, bn, url in PRODUCTS)
    return f"""  <footer>
    <div class="shell footer-grid">
      <div>
        <p class="footer-brand"><strong>{esc(t.get("nav.brand"))}</strong> · <a href="{MANGROVE_URL}">{esc(t.get("footer.product"))}</a></p>
        <p>{esc(t.get("footer.beoed_line"))}</p>
        <p>{esc(t.get("footer.independent"))}</p>
      </div>
      <div>
        <p class="footer-head">{esc(t.get("footer.products_title"))}</p>
        <p class="footer-products">{products}</p>
      </div>
      <div class="footer-links">
        <a href="research.html">{esc(t.get("nav.research"))}</a>
        <a href="{root}methodology.html">{esc(t.get("footer.methodology"))}</a>
        <a href="privacy.html">{esc(t.get("footer.privacy"))}</a>
        <a href="{REPO_URL}">GitHub</a>
        <a href="mailto:{CONTACT}">{CONTACT}</a>
      </div>
    </div>
  </footer>
"""


def head(t: Text, root: str, title: str, description: str, page: str, extra: str = "") -> str:
    """page: 'index', 'research' or a file name such as 'privacy.html'. Canonical and hreflang
    links use the custom domain."""
    path = {"index": "", "research": "research.html"}.get(page, page)
    en_url, bn_url = SITE_URL + path, SITE_URL + "bn/" + path
    canonical = en_url if t.lang == "en" else bn_url
    return f"""<!doctype html>
<html lang="{t.lang}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
{GTM_HEAD}  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}" />
  <meta name="theme-color" content="#F6F8FB" />
  <meta name="msvalidate.01" content="{BING_SITE_VERIFICATION}" />
  <link rel="canonical" href="{canonical}" />
  <link rel="alternate" hreflang="en" href="{en_url}" />
  <link rel="alternate" hreflang="bn" href="{bn_url}" />
  <link rel="alternate" hreflang="x-default" href="{en_url}" />
  <link rel="icon" href="{root}assets/favicon.ico" sizes="48x48" />
  <link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml" />
  <link rel="icon" href="{root}assets/favicon-32.png" type="image/png" sizes="32x32" />
  <link rel="apple-touch-icon" href="{root}assets/apple-touch-icon.png" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="Roptani" />
  <meta property="og:locale" content="{'en_GB' if t.lang == 'en' else 'bn_BD'}" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{canonical}" />
  <meta property="og:image" content="{SITE_URL}assets/social-card.png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="{esc(t.get("meta.social_alt"))}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(title)}" />
  <meta name="twitter:description" content="{esc(description)}" />
  <meta name="twitter:image" content="{SITE_URL}assets/social-card.png" />
  {FONTS}
  <link rel="stylesheet" href="{root}assets/site.css" />
{extra}</head>
"""


# --------------------------------------------------------------------------- homepage

# Sections that lived on the old one-page site and are now on the research page.
OLD_ANCHORS = """  <script>
    (function () {
      var moved = { '#explorer': 'research.html#explorer', '#method': 'research.html#method',
                    '#layers': 'research.html#layers', '#why': '#how', '#full-access': '#access' };
      var to = moved[location.hash];
      if (to) { location.replace(to); }
    })();
  </script>
"""


def example_card(t: Text, f: dict) -> str:
    ex = f["example"]
    country = ex["destination_name"]
    if t.lang == "bn":
        country = t.s.get("countries", {}).get(ex["iso3"], country)
    short = ex["product_name"].split(":")[0].strip()
    cap = t.get("example.capability_values")[ex["capability_status"]].format(
        usd=money(t, ex["bd_product_exports_usd"]), n=ex["bd_product_destinations"])
    rows = [
        (t.data("example.imports", country=country, year=ex["year"]), esc(money(t, ex["destination_market_usd"]))),
        (t.data("example.growth", y0=ex["base_year"], y1=ex["year"]),
         t.data("example.growth_value", pct=f'{ex["market_cagr_5y"] * 100:.1f}')
         + f' <small>{esc(t.get("example.growth_note"))}</small>'),
        (esc(t.get("example.share")),
         t.data("example.share_value", share=f'{ex["bd_market_share"] * 100:.1f}',
                usd=money(t, ex["bd_exports_to_destination_usd"]))),
        (esc(t.get("example.capability")), esc(cap)),
        (esc(t.get("example.class")), esc(t.get("example.classes")[ex["screening_class"]])),
    ]
    body = "\n".join(f'            <tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in rows)
    hs_note = t.get("example.hs_note")
    sample_url = f'{RELEASES_URL}/download/{f["version"]}/{Path(EXAMPLE_PREVIEW).name}'
    hs_note = f'\n          <p class="example-note">{esc(hs_note)}</p>' if hs_note else ""
    return f"""    <section class="section shell example-section" aria-labelledby="example-title">
      <div class="example-card">
        <div class="example-head">
          <span class="kicker">{esc(t.get("example.kicker"))}</span>
          <h2 id="example-title"><span lang="en">{esc(short)}</span> <span aria-hidden="true">&rarr;</span> {esc(country)}</h2>
          <p class="example-hs" lang="en">HS {esc(ex["hs6"])} · {esc(ex["product_name"])}</p>
        </div>
        <table class="example-table">
          <tbody>
{body}
          </tbody>
        </table>
        <div class="example-foot">
          <p class="example-summary">{esc(t.get("example.summaries")[ex["screening_class"]].format(country=country))}</p>
          <p class="example-note">{esc(t.get("example.disclaimer"))}</p>{hs_note}
          <p class="example-actions"><a class="primary-button" href="{sample_url}">{esc(t.get("example.download"))}</a>
          <a class="text-button" href="{RELEASES_URL}/tag/{esc(f["version"])}">{esc(t.get("example.all_free"))} &#8599;</a></p>
        </div>
      </div>
    </section>
"""


def home_jsonld(t: Text) -> str:
    """Search-engine description of the site and its publisher (homepage only)."""
    url = SITE_URL if t.lang == "en" else SITE_URL + "bn/"
    org = {"@type": "Organization", "@id": MANGROVE_URL + "#org", "name": "Mangrove Intelligence",
           "url": MANGROVE_URL, "logo": MANGROVE_URL + "mangrove-icon-1024.png",
           "sameAs": ["https://x.com/MangroveIntel"]}
    graph = [
        {"@type": "WebSite", "@id": SITE_URL + "#website", "name": "Roptani",
         "alternateName": ["রপ্তানি", "BEOED"], "url": SITE_URL,
         "inLanguage": ["en", "bn"], "publisher": {"@id": MANGROVE_URL + "#org"}},
        {"@type": "WebPage", "@id": url + "#page", "url": url, "name": t.get("meta.home_title"),
         "description": t.get("meta.home_description"), "inLanguage": t.lang,
         "isPartOf": {"@id": SITE_URL + "#website"},
         "primaryImageOfPage": SITE_URL + "assets/social-card.png"},
        org,
    ]
    data = {"@context": "https://schema.org", "@graph": graph}
    return ('  <script type="application/ld+json">\n' + json.dumps(data, indent=2, ensure_ascii=False)
            + "\n  </script>\n")


def homepage(t: Text, f: dict) -> str:
    root = "" if t.lang == "en" else "../"
    other = "bn/" if t.lang == "en" else "../"
    sc, pb = f["scale"], f["validation"]["entry_pair_blocked"]
    lift = round(pb["top_5pct_lift"])
    mail = f"mailto:{CONTACT}?subject=Roptani%20enquiry"
    num = lambda n: f"{n:,}"

    steps = "\n".join(
        f'        <li><span class="step-n">{bn_digits(i) if t.lang == "bn" else i}</span><h3>{esc(s["title"])}</h3>'
        f'<p class="step-q">{esc(s["question"])}</p><p>{esc(s["text"])}</p></li>'
        for i, s in enumerate(t.get("how.steps"), 1))
    # {note} in a list item becomes a footnote marker linking to the validation notes.
    marker = (f'<sup><a class="note-mark" href="research.html#validation-notes" '
              f'aria-label="{esc(t.get("access.subscriber.note_label"))}" '
              f'title="{esc(t.get("access.subscriber.note_label"))}">*</a></sup>')
    li = lambda items: "".join(f"<li>{esc(x).replace('{note}', marker)}</li>" for x in items)

    return head(t, root, t.get("meta.home_title"), t.get("meta.home_description"), "index",
                OLD_ANCHORS + home_jsonld(t)) + f"""<body>
{header(t, root, "./", other, True)}
  <main id="top">
    <section class="hero shell">
      <h1>{esc(t.get("hero.h1"))}</h1>
      <p class="lede">{esc(t.get("hero.lede"))}</p>
      <div class="hero-actions">
        <a class="primary-button" href="#access">{esc(t.get("hero.cta_free"))}</a>
        <a class="secondary-button" href="{mail}">{esc(t.get("hero.cta_contact"))}</a>
      </div>
    </section>

{example_card(t, f)}

    <section class="metrics shell" aria-label="{esc(t.get("scale.label"))}">
      <div><strong>{num(sc["products"])}</strong><span>{esc(t.get("scale.products"))}</span></div>
      <div><strong>{num(sc["markets"])}</strong><span>{esc(t.get("scale.markets"))}</span></div>
      <div><strong>{num(sc["pairs"])}</strong><span>{esc(t.get("scale.pairs"))}</span></div>
      <div><strong>{f["year_first"]}&ndash;{f["year_last"]}</strong><span>{esc(t.get("scale.years"))}</span></div>
    </section>

    <section class="section shell perf" aria-labelledby="perf-title">
      <div class="perf-figure" aria-hidden="true">
        <strong>{lift}&times;</strong>
        <span>{esc(t.get("perf.figure_caption"))}</span>
        <div class="perf-bars">
          <div><i style="width:{100 / lift:.1f}%"></i><em>{esc(t.get("perf.bar_average"))}</em></div>
          <div><i class="top" style="width:100%"></i><em>{esc(t.get("perf.bar_top"))}</em></div>
        </div>
      </div>
      <div class="perf-copy">
        <h2 id="perf-title">{esc(t.get("perf.h2"))}</h2>
        <p>{t.prose("perf.body", lift=lift)}</p>
        <p class="caveat">{esc(t.get("perf.caveat"))}</p>
        <a class="text-button" href="research.html#validation">{esc(t.get("perf.link"))} &rarr;</a>
      </div>
    </section>

    <section id="how" class="section how-section" aria-labelledby="how-title">
      <div class="shell">
        <h2 id="how-title">{esc(t.get("how.h2"))}</h2>
        <ol class="steps">
{steps}
        </ol>
        <div class="planned-step">
          <span class="planned-tag">{esc(t.get("how.planned_label"))}</span>
          <h3>{esc(t.get("how.planned_title"))}</h3>
          <p>{esc(t.get("how.planned_text"))}</p>
        </div>
      </div>
    </section>

    <section id="access" class="section shell" aria-labelledby="access-title">
      <h2 id="access-title">{esc(t.get("access.h2"))}</h2>
      <div class="access-cols">
        <article class="tier free">
          <h3>{esc(t.get("access.free.title"))}</h3>
          <ul>{li(t.get("access.free.items"))}</ul>
          <p class="tier-links"><a class="text-button" href="{RELEASES_URL}">{esc(t.get("access.free.button"))} &#8599;</a>
          <a class="text-button" href="{root}methodology.html">{esc(t.get("access.free.methodology_link"))} &rarr;</a></p>
        </article>
        <article class="tier subscriber">
          <h3>{esc(t.get("access.subscriber.title"))}</h3>
          <ul>{li(t.get("access.subscriber.items"))}</ul>
        </article>
        <article class="tier commissioned">
          <h3>{esc(t.get("access.commissioned.title"))}</h3>
          <ul>{li(t.get("access.commissioned.items"))}</ul>
          <p class="tier-planned">{esc(t.get("access.commissioned.planned"))}</p>
        </article>
      </div>
      <div class="contact-band">
        <p>{esc(t.get("access.contact_text"))}</p>
        <a class="primary-button" href="{mail}">{esc(t.get("access.contact_button"))}</a>
      </div>
    </section>
  </main>

{footer(t, f, root, "./")}</body>
</html>
"""


# --------------------------------------------------------------------------- research page

def validation_table(f: dict) -> str:
    v = f["validation"]
    rows = [
        ("Entry", "Pair-blocked: product-market pairs held out", v["entry_pair_blocked"]),
        ("Entry", f'Out-of-time: trained on {v["entry_out_of_time"]["train_years"].replace(",", ", ")}, '
                  f'tested on {v["entry_out_of_time"]["test_years"]}', v["entry_out_of_time"]),
        ("Persistence", "Pair-blocked: product-market pairs held out", v["persistence_pair_blocked"]),
        ("Persistence", f'Out-of-time: trained on {v["persistence_out_of_time"]["train_years"]}, '
                        f'tested on {v["persistence_out_of_time"]["test_years"]}', v["persistence_out_of_time"]),
    ]
    body = "\n".join(
        f'            <tr><td>{m}</td><td>{d}</td><td class="num">{b["n_test"]:,}</td>'
        f'<td class="num">{ci(b, "auc", 3)}</td><td class="num">{ci(b, "top_5pct_lift", 2)}</td></tr>'
        for m, d, b in rows)
    return f"""        <div class="table-wrap plain">
          <table class="validation-table">
            <caption class="sr-only">Holdout results for the entry and persistence models</caption>
            <thead><tr><th scope="col">Model</th><th scope="col">Test</th><th scope="col">Test rows</th><th scope="col">AUC [95% interval]</th><th scope="col">Top-5% lift [95% interval]</th></tr></thead>
            <tbody>
{body}
            </tbody>
          </table>
        </div>"""


def persistence_note(f: dict) -> str:
    p = f["validation"]["persistence_out_of_time"]
    if p["top_5pct_lift_ci_low"] < 1 < p["top_5pct_lift_ci_high"]:
        finding = (f'Its out-of-time lift interval ({p["top_5pct_lift_ci_low"]:.2f} to '
                   f'{p["top_5pct_lift_ci_high"]:.2f}) includes 1, so the test cannot show that its top-ranked '
                   f'entries last more often than average.')
    else:
        finding = "Its test rests on one training cohort and under a thousand test rows."
    return ("The persistence model is weaker and rests on far fewer cases. " + finding +
            " Persistence probabilities are therefore not offered in any tier. * The ranking of markets where "
            "entry is likely to last (the durable-entry ranking) is uncorrected for selection: it uses the "
            "persistence model fitted on realised entrants alone.")


def research_page(t: Text, f: dict) -> str:
    root = "" if t.lang == "en" else "../"
    other = "bn/research.html" if t.lang == "en" else "../research.html"
    home = "./"
    fr, cit, pb = f["firm_registry"], f["citation"], f["validation"]["entry_pair_blocked"]
    years = {"y0": f["year_first"], "y1": f["year_last"]}
    if t.lang == "bn":
        years = {k: bn_digits(v) for k, v in years.items()}
    summary = "\n".join(f"        <p>{esc(p.format(**years))}</p>" for p in t.get("research.summary"))
    note = t.get("research.english_note")
    note = f'\n        <p class="english-note">{esc(note)}</p>' if note else ""
    citation = (f'{esc(cit["author"])} ({f["release_year"]}). <em>{esc(cit["title"])}</em>, {esc(f["version"])} '
                f'[dataset]. Mangrove Intelligence. <a href="{REPO_URL}">{REPO_URL}</a>')
    jsonld = {
        "@context": "https://schema.org", "@type": "Dataset",
        "name": "Bangladesh Export Opportunity & Execution Database (BEOED)",
        "alternateName": ["BEOED", "Roptani"],
        "description": ("The research dataset behind Roptani. It links destination-product market structure, "
                        "historical export entry and persistence, revealed capability and product-space adjacency, "
                        "and observed firm-product registrations from the Export Promotion Bureau. Built from "
                        f'CEPII BACI {f["baci_release"]} ({f["hs_revision"]}, {f["year_first"]}-{f["year_last"]}).'),
        "url": SITE_URL + "research.html", "sameAs": REPO_URL, "version": f["version"],
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "temporalCoverage": f'{f["year_first"]}/{f["year_last"]}',
        "spatialCoverage": {"@type": "Place", "name": "Bangladesh"},
        "isAccessibleForFree": True,
        "creator": {"@type": "Person", "name": "Syed Basher", "url": "https://syedbasher.github.io"},
        "publisher": {"@type": "Organization", "name": "Mangrove Intelligence", "url": MANGROVE_URL},
        "isBasedOn": [
            {"@type": "Dataset", "name": f'CEPII BACI {f["baci_release"]} ({f["hs_revision"]})',
             "description": ("Bilateral trade flows by exporter, importer and 6-digit Harmonized System product, "
                             "reconciled by CEPII from UN Comtrade reports."),
             "url": "https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37",
             "creator": {"@type": "Organization", "name": "CEPII", "url": "https://www.cepii.fr/"},
             "license": "https://www.etalab.gouv.fr/wp-content/uploads/2018/11/open-licence.pdf"},
            {"@type": "Dataset", "name": "Bangladesh Export Promotion Bureau Exporter Database",
             "description": "Registry of Bangladeshi exporting firms and the products they export, maintained by the Export Promotion Bureau.",
             "url": "https://edb.epb.gov.bd/",
             "creator": {"@type": "GovernmentOrganization", "name": "Export Promotion Bureau, Bangladesh",
                         "url": "https://epb.gov.bd/"}}],
    }
    extra = ('  <script type="application/ld+json">\n' + json.dumps(jsonld, indent=2, ensure_ascii=False)
             + "\n  </script>\n")
    en = "" if t.lang == "en" else ' lang="en"'
    d = root  # documentation pages sit in docs/

    return head(t, root, t.get("meta.research_title"), t.get("meta.research_description"), "research", extra) + f"""<body>
{header(t, root, home, other, False)}
  <main id="top">
    <section class="research-hero shell">
      <div>
        <h1>{esc(t.get("research.h1"))}</h1>
        <div class="research-summary">
{summary}{note}
        </div>
      </div>
      <img class="research-badge" src="{root}assets/logo/roptani-badge.svg" width="128" height="128" alt="{esc(t.get("meta.logo_alt"))}" />
    </section>

    <div{en}>
    <section id="method" class="section shell">
      <div class="section-head">
        <span class="kicker">Method</span>
        <h2>Designed to be auditable.</h2>
        <p>Manufactured variables are useful only if a user can reconstruct what went into them and distinguish prediction from causal evidence.</p>
      </div>
      <div class="method-grid">
        <article><span>01</span><h3>Versioned inputs</h3><p>Core trade statistics are pinned to a single CEPII BACI vintage rather than mixing revisions across years.</p></article>
        <article><span>02</span><h3>Embargoed validation</h3><p>Entry and persistence models are tested on later cohorts separated from training by the full outcome window, and again on held-out product-destination pairs.</p></article>
        <article><span>03</span><h3>Evidence labels</h3><p>Observed, derived, model-estimated and unknown fields remain distinguishable throughout the database.</p></article>
        <article><span>04</span><h3>Interpretation limits</h3><p>Scores are diagnostics, not causal estimates, guarantees, credit ratings or investment recommendations.</p></article>
      </div>
    </section>

    <section id="validation" class="section shell">
      <div class="section-head">
        <span class="kicker">Validation</span>
        <h2>What the tests show.</h2>
        <p>The homepage statement comes from the first row: on product-market pairs held out of training, the top 5 percent of the entry model's ranking saw Bangladesh enter {pb["top_5pct_lift"]:.1f} times as often as average (95% interval {pb["top_5pct_lift_ci_low"]:.1f} to {pb["top_5pct_lift_ci_high"]:.1f}). These are historical tests. They describe ranking on past data and guarantee nothing about any one market.</p>
      </div>
{validation_table(f)}
      <p class="table-note" id="validation-notes">Intervals are bootstrap intervals that resample whole product-market pairs. The out-of-time tests rest on a single test year, so the intervals show sampling error within that year, not variation between years. {persistence_note(f)}</p>
      <div class="method-actions">
        <a class="primary-button small" href="{d}methodology.html#8-validation">Validation design in the methodology</a>
        <a class="text-button" href="{RELEASES_URL}">Full validation report, in the open extract &#8599;</a>
      </div>
    </section>

    <section id="layers" class="section shell">
      <div class="section-head">
        <span class="kicker">Architecture</span>
        <h2>One database, four evidence layers.</h2>
        <p>Every layer carries provenance and an explicit distinction between observed, derived, model-estimated and unknown information.</p>
      </div>
      <div class="layer-list">
        <article><span class="version">Layer</span><div><h3>Trade core</h3><p>Year &times; HS6 &times; destination; BACI {f["year_first"]}&ndash;{f["year_last"]}; market structure, Bangladesh experience, historical entry and persistence.</p></div><span class="status live">released</span></article>
        <article><span class="version">Layer</span><div><h3>Complexity</h3><p>RCA, PCI/ECI and product-space density from BACI. The tariff engine is a separate pilot that has not passed its reconciliation gate and is not released.</p></div><span class="status live">released</span></article>
        <article><span class="version">Layer</span><div><h3>Firm registry</h3><p>Observed EPB firm-product registrations, factory locations and evidence grades. A seed of {fr["firms"]} firms and {fr["links"]} observed firm-product links.</p></div><span class="status live">seed live</span></article>
        <article><span class="version">Layer</span><div><h3>Value capture</h3><p>Documented sector priors for imported inputs, domestic value added, labour, energy and financing intensity. Not built: no documented priors yet.</p></div><span class="status">planned</span></article>
      </div>
    </section>

    <section id="open-data" class="section shell">
      <div class="section-head">
        <span class="kicker">Open data</span>
        <h2>The open extract, citation and documentation.</h2>
        <p>The free tier is attached to the GitHub Release under CC BY 4.0: a 25-row preview of each screening class, the complexity tables and the open analytical extract, which holds the model panels, the validation and QA reports, the price index and the code.</p>
      </div>
      <div class="doc-cols">
        <article>
          <h3>Download</h3>
          <ul>
            <li><a href="{RELEASES_URL}">Free tier and open extract (GitHub Releases) &#8599;</a></li>
            <li><a href="{REPO_URL}">Code repository &#8599;</a></li>
            <li><a href="{d}user_guide.html">User guide</a></li>
          </ul>
        </article>
        <article>
          <h3>Documentation</h3>
          <ul>
            <li><a href="{d}methodology.html">Methodology</a></li>
            <li><a href="{d}data_dictionary.html">Data dictionary</a></li>
            <li><a href="{d}sources_licensing.html">Sources and licensing</a></li>
            <li><a href="{d}interpretation.html">How to read the numbers</a></li>
            <li><a href="{d}reproducibility.html">Reproducibility</a></li>
          </ul>
        </article>
        <article>
          <h3>Cite</h3>
          <p class="citation">{citation}</p>
          <p class="table-note">Roptani is the product name. BEOED remains the name of the research dataset for citation. Please also cite CEPII BACI.</p>
        </article>
      </div>
    </section>

    <section id="explorer" class="section explorer-section">
      <div class="shell">
        <div class="section-head split">
          <div>
            <span class="kicker">Firm registry explorer</span>
            <h2>Observed firm&ndash;product evidence.</h2>
          </div>
          <p>This seed is intentionally narrow. An EPB registration is evidence of a public product link&mdash;not proof of current capacity, scale, certification or destination served.</p>
        </div>

        <div class="explorer-card">
          <div class="filters">
            <label for="search">Search<input id="search" type="search" placeholder="Company or HS code&hellip;" /></label>
            <label for="district">District<select id="district"><option value="">All districts</option></select></label>
            <label for="sector">Sector<select id="sector"><option value="">All sectors</option></select></label>
            <button id="reset" class="filter-reset" type="button">Reset</button>
          </div>
          <div class="explorer-meta">
            <span id="resultCount" role="status">Loading&hellip;</span>
            <span class="evidence-key"><i aria-hidden="true"></i> Evidence A = directly observed public registry link</span>
          </div>
          <div class="table-wrap" tabindex="0" role="region" aria-label="Firm registry table">
            <table>
              <caption class="sr-only">Bangladeshi exporters and their observed HS4 product registrations</caption>
              <thead><tr><th scope="col">Company</th><th scope="col">Sector</th><th scope="col">District</th><th scope="col">Observed HS4</th><th scope="col">Evidence</th></tr></thead>
              <tbody id="firmTable"><tr><td colspan="5">Loading public seed&hellip;</td></tr></tbody>
            </table>
          </div>
          <div class="explorer-foot">
            <span>Source: Bangladesh Export Promotion Bureau public Exporter Database &middot; retrieved 3 Sep 2026. Registrations are recorded at HS4; a few are published at HS8 and are shown truncated to HS4. Not covered by BEOED's CC BY 4.0 grant: reuse is subject to EPB's terms.</span>
            <a href="{RAW_URL}data/public/firm_registry/firm_registry_seed.csv">CSV firms &#8599;</a>
            <a href="{RAW_URL}data/public/firm_registry/firm_product_links_seed.csv">CSV links &#8599;</a>
          </div>
        </div>
      </div>
    </section>
    </div>
  </main>

{footer(t, f, root, home)}  <script src="{root}assets/app.js"></script>
</body>
</html>
"""


# --------------------------------------------------------------------------- privacy and 404

def _inline(text: str) -> str:
    """**bold**, `code` and the contact address in privacy text, after escaping."""
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(text))
    out = re.sub(r"`(.+?)`", r"<code>\1</code>", out)
    return out.replace(CONTACT, f'<a href="mailto:{CONTACT}">{CONTACT}</a>')


def privacy_page(t: Text, f: dict) -> str:
    root = "" if t.lang == "en" else "../"
    other = "bn/privacy.html" if t.lang == "en" else "../privacy.html"
    pv = t.get("privacy")
    body = [f'      <h1>{esc(pv["h1"])}</h1>', f'      <p class="doc-updated">{esc(pv["updated"])}</p>',
            f'      <p>{_inline(pv["intro"])}</p>']
    for sec in pv["sections"]:
        body.append(f'      <h2>{esc(sec["h"])}</h2>')
        body.extend(f"      <p>{_inline(x)}</p>" for x in sec["paras"])
    return head(t, root, t.get("meta.privacy_title"), t.get("meta.privacy_description"), "privacy.html") + f"""<body>
{header(t, root, "./", other, False)}
  <main class="doc-page" id="top">
{chr(10).join(body)}
  </main>

{footer(t, f, root, "./")}</body>
</html>
"""


def not_found_page() -> str:
    """docs/404.html, from the shared template in Roptani's colours. GitHub Pages serves it for
    any missing address, at any depth, so every link and asset is absolute."""
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex" />
<title>Page not found · পাতাটি পাওয়া যায়নি</title>
<link rel="icon" href="/assets/favicon.ico" sizes="48x48" />
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml" />
""" + FONTS.replace("\n  ", "\n") + """
<style>
  :root { --ink:#13365F; --muted:#4f6474; --accent:#0F5A43; --bg:#F6F8FB; --line:#dde3e6; }
  * { box-sizing:border-box; }
  body { margin:0; min-height:100vh; display:flex; align-items:center; justify-content:center;
         background:var(--bg); color:var(--ink);
         font:17px/1.6 "Sora", system-ui, -apple-system, "Segoe UI", "Noto Serif Bengali", sans-serif; }
  main { max-width:560px; padding:40px 24px; }
  .badge { display:block; width:64px; height:64px; border-radius:14px; margin:0 0 22px; }
  h1 { font-family:"Fraunces", Georgia, serif; font-weight:600; font-size:1.6rem; line-height:1.3; margin:0 0 .4rem; }
  .bn h1 { font-family:"Noto Serif Bengali", serif; }
  p { color:var(--muted); margin:0 0 1rem; }
  .bn { margin-top:2rem; padding-top:1.5rem; border-top:1px solid var(--line); }
  a.btn { display:inline-block; min-height:44px; padding:10px 18px; margin:6px 8px 0 0;
          border-radius:6px; background:var(--accent); color:#fff; text-decoration:none; }
  a.alt { background:transparent; color:var(--accent); border:1px solid var(--accent); }
  .contact { font-size:.95rem; margin-top:1.5rem; }
  .contact a { color:var(--accent); }
</style>
</head>
<body>
<main>
  <img class="badge" src="/assets/logo/roptani-badge-256.png" width="64" height="64" alt="Roptani" />
  <h1>This page does not exist</h1>
  <p>The address may be mistyped, or the page may have moved.</p>
  <a class="btn" href="/">Go to Roptani</a>
  <a class="btn alt" href="https://www.mangroveintel.com/#products">All Mangrove products</a>

  <div class="bn" lang="bn">
    <h1>পাতাটি পাওয়া যায়নি</h1>
    <p>ঠিকানাটি হয়তো ভুল লেখা হয়েছে, অথবা পাতাটি সরানো হয়েছে।</p>
    <a class="btn" href="/bn/">রপ্তানির প্রথম পাতায় যান</a>
  </div>

  <p class="contact"><a href="mailto:info@mangroveintel.com">info@mangroveintel.com</a> · <a href="https://www.mangroveintel.com/">Mangrove Intelligence</a></p>
</main>
</body>
</html>
"""


# --------------------------------------------------------------------------- docs layout

def docs_layout(f: dict) -> str:
    """Jekyll layout for the Markdown documentation pages (English, in docs/)."""
    t = Text("en")
    page = head(t, "", "{{ page.title }} | Roptani", "{{ page.description | default: site.description }}", "index")
    # Documentation pages have no Bangla twin and their own URL: drop the homepage's
    # canonical, hreflang and og:url lines.
    page = "\n".join(line for line in page.split("\n")
                     if 'rel="canonical"' not in line and "hreflang" not in line and "og:url" not in line)
    page = page.replace('og:type" content="website"', 'og:type" content="article"')
    own = SITE_URL.rstrip("/") + "{{ page.url }}"
    page = page.replace('  <meta name="theme-color"',
                        f'  <link rel="canonical" href="{own}" />\n  <meta name="theme-color"', 1)
    page = page.replace('  <meta property="og:image" ',
                        f'  <meta property="og:url" content="{own}" />\n  <meta property="og:image" ', 1)
    return page + f"""<body>
{header(t, "", "./", "bn/", False).replace('href="#top"', 'href="#doc"')}
  <main class="doc-page" id="doc">
    <a class="doc-back" href="research.html">&larr; Research and method</a>
    {{{{ content }}}}
  </main>

{footer(t, f, "", "./")}</body>
</html>
"""


# --------------------------------------------------------------------------- crawler files

# Documentation pages that are not meant for search results.
NOT_IN_SITEMAP = {"WEBSITE_DEPLOY.md"}  # excluded from the Jekyll build in _config.yml


def doc_pages() -> list[str]:
    """Published Markdown pages (those with front matter), as their .html addresses."""
    out = []
    for md in sorted(DOCS.glob("*.md")):
        if md.name in NOT_IN_SITEMAP or not md.read_text(encoding="utf-8").startswith("---"):
            continue
        out.append(md.stem + ".html")
    return out


def sitemap() -> str:
    pairs = [("", "bn/", "1.0"), ("research.html", "bn/research.html", "0.8"), ("privacy.html", "bn/privacy.html", "0.2")]
    rows = []
    for en, bn, prio in pairs:
        alt = (f'    <xhtml:link rel="alternate" hreflang="en" href="{SITE_URL}{en}"/>\n'
               f'    <xhtml:link rel="alternate" hreflang="bn" href="{SITE_URL}{bn}"/>\n'
               f'    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE_URL}{en}"/>\n')
        for loc in (en, bn):
            rows.append(f"  <url>\n    <loc>{SITE_URL}{loc}</loc>\n{alt}    <priority>{prio}</priority>\n  </url>")
    for page in doc_pages():
        rows.append(f"  <url>\n    <loc>{SITE_URL}{page}</loc>\n    <priority>0.5</priority>\n  </url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(rows) + "\n</urlset>\n")


def robots() -> str:
    return ("# Roptani (roptani.mangroveintel.com). All public pages may be crawled,\n"
            "# including by AI search and answer engines.\n"
            "User-agent: *\nAllow: /\n\n"
            f"Sitemap: {SITE_URL}sitemap.xml\n")


def llms(t: Text) -> str:
    docs = "\n".join(f"- [{page}]({SITE_URL}{page})" for page in doc_pages())
    return f"""# Roptani

> {t.get("meta.home_description")}

Roptani (রপ্তানি, Bangla for "export") is a Mangrove Intelligence product ({MANGROVE_URL}).
It is built on BEOED, the Bangladesh Export Opportunity & Execution Database, an open research
dataset ({REPO_URL}). The site is in English and Bangla. Contact: {CONTACT}.

## Main pages

- [Home (English)]({SITE_URL})
- [Home (Bangla)]({SITE_URL}bn/)
- [Research and method]({SITE_URL}research.html)
- [Research and method (Bangla)]({SITE_URL}bn/research.html)

## Documentation

{docs}

## Data

- [Public releases]({RELEASES_URL})
"""


# --------------------------------------------------------------------------- main

def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    print("wrote", path.relative_to(ROOT).as_posix())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--render-only", action="store_true",
                    help="rebuild the pages from docs/_data/site_facts.json without reading the build outputs")
    args = ap.parse_args()

    if args.render_only:
        facts = json.loads(FACTS_FILE.read_text(encoding="utf-8"))
    else:
        facts = collect_facts()
        write(FACTS_FILE, json.dumps(facts, indent=2, ensure_ascii=False) + "\n")

    en, bn = Text("en"), Text("bn")
    write(DOCS / "index.html", homepage(en, facts))
    write(DOCS / "bn/index.html", homepage(bn, facts))
    write(DOCS / "research.html", research_page(en, facts))
    write(DOCS / "bn/research.html", research_page(bn, facts))
    write(DOCS / "privacy.html", privacy_page(en, facts))
    write(DOCS / "bn/privacy.html", privacy_page(bn, facts))
    write(DOCS / "404.html", not_found_page())
    write(DOCS / "_layouts/default.html", docs_layout(facts))
    write(DOCS / "sitemap.xml", sitemap())
    write(DOCS / "robots.txt", robots())
    write(DOCS / "llms.txt", llms(en))


if __name__ == "__main__":
    main()
