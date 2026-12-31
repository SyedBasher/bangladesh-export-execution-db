"""Build the Roptani website pages in docs/.

The site is the repository's docs/ folder, served by GitHub Pages. This script writes

    docs/index.html            Bangla homepage, the default (owner, 18 Dec 2026)
    docs/en/index.html         English homepage
    docs/bn/index.html         sends old /bn/ links to the Bangla homepage
    docs/about.html, docs/bn/about.html   About page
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
    """Strings for one language. Filled-in figures are shown in Bangla digits on Bangla pages, in prose and in
    tables alike (owner, 17 Dec 2026: "In the Bangla site, numbers should be in Bangla"). HS codes are written
    outside these helpers and stay in Western digits, as on customs documents."""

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
        return esc(self.num(self.get(path).format(**vals)))

    def num(self, s) -> str:
        """Bangla digits on Bangla pages; unchanged on English ones."""
        return bn_digits(s) if self.lang == "bn" else str(s)


def page_href(lang: str, root: str, name: str = "") -> str:
    """Address of a page in one language, from a page whose path to docs/ is `root`. Owner, 18 Dec 2026: Bangla is
    the default landing page, so the Bangla homepage is docs/ itself and the English one is en/. The other English
    pages stay in docs/ and the other Bangla pages in bn/, so their old addresses still work."""
    if not name:
        return (root + "en/") if lang == "en" else (root or "./")
    return root + ("" if lang == "en" else "bn/") + name


def paras(value, **vals) -> str:
    """One string or a list of them as paragraphs; a list inside the list becomes bullet points."""
    out = []
    for x in (value if isinstance(value, list) else [value]):
        if isinstance(x, list):
            out.append("<ul>" + "".join(f"<li>{esc(i.format(**vals))}</li>" for i in x) + "</ul>")
        else:
            out.append(f"<p>{esc(x.format(**vals))}</p>")
    return "\n        ".join(out)


def money(t: Text, usd: float) -> str:
    """USD 1.19 billion / USD 298 million / USD 9.4 million (Bangla digits on Bangla pages)."""
    if usd >= 1e9:
        return t.num(t.get("example.billion").format(x=f"{usd / 1e9:.2f}"))
    m = usd / 1e6
    return t.num(t.get("example.million").format(x=f"{m:.0f}" if m >= 100 else f"{m:.1f}"))


def ci(block: dict, key: str, nd: int) -> str:
    return (f'{block[key]:.{nd}f} <span class="ci">[{block[key + "_ci_low"]:.{nd}f}, '
            f'{block[key + "_ci_high"]:.{nd}f}]</span>')


# --------------------------------------------------------------------------- shared chrome

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
         '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
         '  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600'
         '&amp;family=Noto+Serif+Bengali:wght@400;600;700'
         '&amp;family=Source+Serif+4:ital,opsz,wght@0,8..60,400..600;1,8..60,400..600&amp;display=swap" rel="stylesheet" />')


def header(t: Text, root: str, other_lang_href: str) -> str:
    """root: path prefix to docs/ ('' or '../')."""
    home = page_href(t.lang, root)
    # owner, 18 Dec 2026: no links to sections of the homepage; a reader meets them by scrolling
    nav = (f'<a href="{page_href(t.lang, root, "research.html")}">{esc(t.get("nav.research"))}</a>'
           f'<a href="{page_href(t.lang, root, "about.html")}">{esc(t.get("nav.about"))}</a>')
    en_href, bn_href = ("", other_lang_href) if t.lang == "en" else (other_lang_href, "")
    cur = ' aria-current="true"'
    # owner, 17 Dec 2026: the language switch in Jachai's style, a pill with both names written out
    lang = (f'<div class="lang-switch" role="group" aria-label="{esc(t.get("nav.lang_label"))}">'
            f'<a lang="bn" hreflang="bn" href="{bn_href or "#top"}"{cur if t.lang == "bn" else ""}>বাংলা</a>'
            f'<a lang="en" hreflang="en" href="{en_href or "#top"}"{cur if t.lang == "en" else ""}>English</a></div>')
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


def footer(t: Text, f: dict, root: str) -> str:
    page = lambda name: page_href(t.lang, root, name)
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
        <a href="{page("about.html")}">{esc(t.get("nav.about"))}</a>
        <a href="{page("research.html")}">{esc(t.get("nav.research"))}</a>
        <a href="{root}methodology.html">{esc(t.get("footer.methodology"))}</a>
        <a href="{page("privacy.html")}">{esc(t.get("footer.privacy"))}</a>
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
    en_url, bn_url = page_href("en", SITE_URL, path), page_href("bn", SITE_URL, path)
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
  <link rel="alternate" hreflang="x-default" href="{bn_url}" />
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
      var moved = { '#explorer': 'RESEARCH#explorer', '#method': 'RESEARCH#method',
                    '#layers': 'RESEARCH#layers', '#why': '#how', '#full-access': '#access' };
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
        usd=money(t, ex["bd_product_exports_usd"]), n=t.num(ex["bd_product_destinations"]))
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
    url = page_href(t.lang, SITE_URL)
    org = {"@type": "Organization", "@id": MANGROVE_URL + "#org", "name": "Mangrove Intelligence",
           "url": MANGROVE_URL, "logo": MANGROVE_URL + "mangrove-icon-1024.png"}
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
    root = "../" if t.lang == "en" else ""
    other = page_href("bn" if t.lang == "en" else "en", root)
    research = page_href(t.lang, root, "research.html")
    sc, pb = f["scale"], f["validation"]["entry_pair_blocked"]
    lift = round(pb["top_5pct_lift"])
    mail = f"mailto:{CONTACT}?subject=Roptani%20enquiry"
    num = lambda n: t.num(f"{n:,}")

    steps = "\n".join(
        f'        <li><span class="step-n">{bn_digits(i) if t.lang == "bn" else i}</span><h3>{esc(s["title"])}</h3>'
        f'<p class="step-q">{esc(s["question"])}</p><p>{esc(s["text"])}</p></li>'
        for i, s in enumerate(t.get("how.steps"), 1))
    # {note} in a list item becomes a footnote marker linking to the validation notes.
    marker = (f'<sup><a class="note-mark" href="{research}#validation-notes" '
              f'aria-label="{esc(t.get("access.subscriber.note_label"))}" '
              f'title="{esc(t.get("access.subscriber.note_label"))}">*</a></sup>')
    li = lambda items: "".join(f"<li>{esc(x).replace('{note}', marker)}</li>" for x in items)

    return head(t, root, t.get("meta.home_title"), t.get("meta.home_description"), "index",
                OLD_ANCHORS.replace("RESEARCH", research) + home_jsonld(t)) + f"""<body>
{header(t, root, other)}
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
      <div><strong>{t.num(f["year_first"])}&ndash;{t.num(f["year_last"])}</strong><span>{esc(t.get("scale.years"))}</span></div>
    </section>

    <section class="section shell perf" aria-labelledby="perf-title">
      <div class="perf-figure" aria-hidden="true">
        <strong>{t.num(lift)}&times;</strong>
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
        <a class="text-button" href="{research}#validation">{esc(t.get("perf.link"))} &rarr;</a>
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
    </section>
  </main>

{footer(t, f, root)}</body>
</html>
"""


def bn_redirect() -> str:
    """docs/bn/index.html. The Bangla homepage moved to the root on 18 Dec 2026; old links, with their #section, follow."""
    return f"""<!doctype html>
<html lang="bn">
<head>
  <meta charset="utf-8" />
  <title>রপ্তানি (Roptani)</title>
  <link rel="canonical" href="{SITE_URL}" />
  <script>location.replace("../" + location.search + location.hash);</script>
  <meta http-equiv="refresh" content="0; url=../" />
</head>
<body><p><a href="../">রপ্তানির প্রথম পাতা</a></p></body>
</html>
"""


# --------------------------------------------------------------------------- research page

def validation_table(t: Text, f: dict) -> str:
    v, R = f["validation"], lambda k: t.get("rp." + k)
    oot = lambda b, sep: t.num(R("row_out_of_time").format(train=b["train_years"].replace(",", sep), test=b["test_years"]))
    rows = [
        (R("row_entry"), R("row_pair_blocked"), v["entry_pair_blocked"]),
        (R("row_entry"), oot(v["entry_out_of_time"], ", "), v["entry_out_of_time"]),
        (R("row_persistence"), R("row_pair_blocked"), v["persistence_pair_blocked"]),
        (R("row_persistence"), oot(v["persistence_out_of_time"], ","), v["persistence_out_of_time"]),
    ]
    body = "\n".join(
        f'            <tr><td>{esc(m)}</td><td>{esc(d)}</td><td class="num">{t.num(format(b["n_test"], ","))}</td>'
        f'<td class="num">{t.num(ci(b, "auc", 3))}</td><td class="num">{t.num(ci(b, "top_5pct_lift", 2))}</td></tr>'
        for m, d, b in rows)
    return f"""        <div class="table-wrap plain">
          <table class="validation-table">
            <caption class="sr-only">{esc(R("val_caption"))}</caption>
            <thead><tr><th scope="col">{esc(R("col_model"))}</th><th scope="col">{esc(R("col_test"))}</th><th scope="col">{esc(R("col_rows"))}</th><th scope="col">{esc(R("col_auc"))}</th><th scope="col">{esc(R("col_lift"))}</th></tr></thead>
            <tbody>
{body}
            </tbody>
          </table>
        </div>"""


def persistence_note(t: Text, f: dict) -> str:
    p, R = f["validation"]["persistence_out_of_time"], lambda k: t.get("rp." + k)
    if p["top_5pct_lift_ci_low"] < 1 < p["top_5pct_lift_ci_high"]:
        finding = R("persist_ci").format(lo=t.num(f'{p["top_5pct_lift_ci_low"]:.2f}'), hi=t.num(f'{p["top_5pct_lift_ci_high"]:.2f}'))
    else:
        finding = R("persist_small")
    return " ".join([R("persist_weak"), finding, R("persist_tail")])


def citation_html(f: dict) -> str:
    """APA style, linked to the exact release (owner, 18 Dec 2026)."""
    family, given = f["citation"]["author"].split(", ", 1)
    author = f"{family}, " + " ".join(f"{n[0]}." for n in given.split())
    url = f'{RELEASES_URL}/tag/{f["version"]}'
    return (f'{esc(author)} ({f["release_year"]}). <em>{esc(f["citation"]["title"])}</em> (Version {esc(f["version"].lstrip("v"))}) '
            f'[Data set]. Mangrove Intelligence. <a href="{url}">{url}</a>')


def research_page(t: Text, f: dict) -> str:
    """Owner, 17 Dec 2026: the Bangla page was mostly English. Every string is now in en.yml / bn.yml (section rp);
    the citation and the documentation pages it links to stay in English."""
    root = "" if t.lang == "en" else "../"
    other = "bn/research.html" if t.lang == "en" else "../research.html"
    fr, pb = f["firm_registry"], f["validation"]["entry_pair_blocked"]
    R = lambda k: esc(t.get("rp." + k))
    years = {"y0": t.num(f["year_first"]), "y1": t.num(f["year_last"])}
    summary = "        " + paras(t.get("research.summary"), **years)
    note = t.get("research.english_note")
    note = f'\n        <p class="english-note">{esc(note)}</p>' if note else ""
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
    d = root  # documentation pages sit in docs/
    en_doc = "" if t.lang == "en" else ' hreflang="en"'
    methods = "\n".join(f'        <article><span>{t.num(f"{i:02d}")}</span><h3>{esc(m["title"])}</h3><p>{esc(m["text"])}</p></article>'
                        for i, m in enumerate(t.get("rp.method_items"), 1))
    val_intro = paras(t.get("rp.val_intro"), lift=t.num(f'{pb["top_5pct_lift"]:.1f}'), lo=t.num(f'{pb["top_5pct_lift_ci_low"]:.1f}'),
                      hi=t.num(f'{pb["top_5pct_lift_ci_high"]:.1f}'))
    layer = lambda n, key, status, cls, **kw: (f'        <article><span class="version">{t.num(n)}.</span><div><h3>{R(f"layer_{key}_title")}</h3>'
                                            f'<p>{esc(t.get(f"rp.layer_{key}_text").format(**kw))}</p></div>'
                                            f'<span class="status{cls}">{R(status)}</span></article>')
    js = {k: t.get("rp." + k) for k in ("js_unavailable_row", "js_unavailable", "js_count", "js_none", "js_registration")}
    if t.lang == "bn":
        js["digits"] = "bn"

    return head(t, root, t.get("meta.research_title"), t.get("meta.research_description"), "research", extra) + f"""<body>
{header(t, root, other)}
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

    <section id="method" class="section shell">
      <div class="section-head">
        <span class="kicker">{R("method_kicker")}</span>
        <h2>{R("method_h2")}</h2>
        <p>{R("method_intro")}</p>
      </div>
      <div class="method-grid">
{methods}
      </div>
    </section>

    <section id="validation" class="section shell">
      <div class="section-head">
        <span class="kicker">{R("val_kicker")}</span>
        <h2>{R("val_h2")}</h2>
        {val_intro}
      </div>
{validation_table(t, f)}
      <div id="validation-notes">
        <p class="table-note">{R("val_notes")}</p>
        <p class="table-note">{esc(persistence_note(t, f))}</p>
        <p class="table-note">{R("persist_selection")}</p>
      </div>
      <div class="method-actions">
        <a class="primary-button small" href="{d}methodology.html#8-validation"{en_doc}>{R("val_btn_method")}</a>
        <a class="text-button" href="{RELEASES_URL}">{R("val_btn_report")} &#8599;</a>
      </div>
    </section>

    <section id="layers" class="section shell">
      <div class="section-head">
        <span class="kicker">{R("layers_kicker")}</span>
        <h2>{R("layers_h2")}</h2>
        <p>{R("layers_intro")}</p>
      </div>
      <div class="layer-list">
{layer(1, "trade", "status_released", " live", **years)}
{layer(2, "complexity", "status_released", " live")}
{layer(3, "firms", "status_seed", " live", firms=t.num(fr["firms"]), links=t.num(fr["links"]))}
{layer(4, "value", "status_planned", "")}
      </div>
    </section>

    <section id="open-data" class="section shell">
      <div class="section-head">
        <span class="kicker">{R("open_kicker")}</span>
        <h2>{R("open_h2")}</h2>
        <p>{R("open_intro")}</p>
      </div>
      <div class="doc-cols">
        <article>
          <h3>{R("dl_h3")}</h3>
          <ul>
            <li><a href="{RELEASES_URL}">{R("dl_releases")} &#8599;</a></li>
            <li><a href="{REPO_URL}">{R("dl_repo")} &#8599;</a></li>
            <li><a href="{d}user_guide.html"{en_doc}>{R("dl_guide")}</a></li>
          </ul>
        </article>
        <article>
          <h3>{R("doc_h3")}</h3>
          <ul>
            <li><a href="{d}methodology.html"{en_doc}>{R("doc_methodology")}</a></li>
            <li><a href="{d}data_dictionary.html"{en_doc}>{R("doc_dictionary")}</a></li>
            <li><a href="{d}sources_licensing.html"{en_doc}>{R("doc_sources")}</a></li>
            <li><a href="{d}interpretation.html"{en_doc}>{R("doc_interpretation")}</a></li>
            <li><a href="{d}reproducibility.html"{en_doc}>{R("doc_reproducibility")}</a></li>
          </ul>
        </article>
        <article>
          <h3>{R("cite_h3")}</h3>
          <p class="citation" lang="en">{citation_html(f)}</p>
          <p class="table-note">{R("cite_note")}</p>
        </article>
      </div>
    </section>

    <section id="explorer" class="section explorer-section">
      <div class="shell">
        <div class="section-head split">
          <div>
            <span class="kicker">{R("ex_kicker")}</span>
            <h2>{R("ex_h2")}</h2>
          </div>
          <p>{esc(t.get("rp.ex_intro").format(firms=t.num(fr["firms"])))}</p>
        </div>

        <div class="explorer-card" data-text="{esc(json.dumps(js, ensure_ascii=False))}">
          <div class="filters">
            <label for="search">{R("ex_search")}<input id="search" type="search" placeholder="{R("ex_placeholder")}" /></label>
            <label for="district">{R("ex_district")}<select id="district"><option value="">{R("ex_all_districts")}</option></select></label>
            <label for="sector">{R("ex_sector")}<select id="sector"><option value="">{R("ex_all_sectors")}</option></select></label>
            <button id="reset" class="filter-reset" type="button">{R("ex_reset")}</button>
          </div>
          <div class="explorer-meta">
            <span id="resultCount" role="status">{R("ex_loading")}</span>
            <span class="evidence-key"><i aria-hidden="true"></i> {R("ex_evidence")}</span>
          </div>
          <div class="table-wrap" tabindex="0" role="region" aria-label="{R("ex_region")}">
            <table>
              <caption class="sr-only">{R("ex_caption")}</caption>
              <thead><tr><th scope="col">{R("ex_col_company")}</th><th scope="col">{R("ex_col_sector")}</th><th scope="col">{R("ex_col_district")}</th><th scope="col">{R("ex_col_hs4")}</th><th scope="col">{R("ex_col_evidence")}</th></tr></thead>
              <tbody id="firmTable"><tr><td colspan="5">{R("ex_loading_seed")}</td></tr></tbody>
            </table>
          </div>
          <div class="explorer-foot">
            <span>{R("ex_source")}</span>
            <a href="{RAW_URL}data/public/firm_registry/firm_registry_seed.csv">{R("ex_csv_firms")} &#8599;</a>
            <a href="{RAW_URL}data/public/firm_registry/firm_product_links_seed.csv">{R("ex_csv_links")} &#8599;</a>
            <a href="https://edb.epb.gov.bd/">{R("ex_epb")} &#8599;</a>
          </div>
        </div>
      </div>
    </section>
  </main>

{footer(t, f, root)}  <script src="{root}assets/app.js"></script>
</body>
</html>
"""


def _inline(text: str) -> str:
    """**bold**, `code`, [links](address) and the contact address in the prose pages, after escaping."""
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(text))
    out = re.sub(r"`(.+?)`", r"<code>\1</code>", out)
    out = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', out)
    return out.replace(CONTACT, f'<a href="mailto:{CONTACT}">{CONTACT}</a>')


def prose_page(t: Text, f: dict, key: str) -> str:
    """The privacy notice and the About page: key is the section of en.yml / bn.yml and the file name."""
    root = "" if t.lang == "en" else "../"
    other = page_href("bn" if t.lang == "en" else "en", root, f"{key}.html")
    pv = t.get(key)
    body = [f'      <h1>{esc(pv["h1"])}</h1>']
    if pv["updated"]:
        body.append(f'      <p class="doc-updated">{esc(pv["updated"])}</p>')
    body.append(f'      <p>{_inline(pv["intro"])}</p>')
    for sec in pv["sections"]:
        body.append(f'      <h2>{esc(sec["h"])}</h2>')
        body.extend("      <p>" + _inline(x).replace("{root}", root) + "</p>" for x in sec["paras"])
    return head(t, root, t.get(f"meta.{key}_title"), t.get(f"meta.{key}_description"), f"{key}.html") + f"""<body>
{header(t, root, other)}
  <main class="doc-page" id="top">
{chr(10).join(body)}
  </main>

{footer(t, f, root)}</body>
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
         font:17px/1.6 "Source Serif 4", Georgia, "Noto Serif Bengali", serif; }
  main { max-width:560px; padding:40px 24px; }
  .badge { display:block; width:64px; height:64px; border-radius:14px; margin:0 0 22px; }
  h1 { font-weight:400; font-size:1.6rem; line-height:1.3; margin:0 0 .4rem; }
  .btn { font-family:"Inter", system-ui, sans-serif; }
  .bn, .bn h1, .bn .btn { font-family:"Noto Serif Bengali", serif; }
  .bn h1 { font-weight:600; }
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
  <a class="btn" href="/en/">Go to Roptani</a>
  <a class="btn alt" href="https://www.mangroveintel.com/#products">All Mangrove products</a>

  <div class="bn" lang="bn">
    <h1>পাতাটি পাওয়া যায়নি</h1>
    <p>ঠিকানাটি হয়তো ভুল লেখা হয়েছে, অথবা পাতাটি সরানো হয়েছে।</p>
    <a class="btn" href="/">রপ্তানির প্রথম পাতায় যান</a>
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
{header(t, "", "./").replace('href="#top"', 'href="#doc"')}
  <main class="doc-page" id="doc">
    <a class="doc-back" href="research.html">&larr; Research and method</a>
    {{{{ content }}}}
  </main>

{footer(t, f, "")}</body>
</html>
"""


# --------------------------------------------------------------------------- crawler files

# Documentation pages that are not meant for search results.
# Owner, 17 Dec 2026: "decide what to share on the website, what to keep on GitHub, and what not to show at all".
# The website keeps the pages a reader or researcher needs (methodology, data dictionary, sources and licensing,
# interpretation, user guide, reproducibility). Internal and planning notes stay in the repository only; all of
# these are excluded from the Jekyll build in _config.yml as well. See WEBSITE_DEPLOY.md, "What goes where".
NOT_IN_SITEMAP = {"WEBSITE_DEPLOY.md", "commercial_boundary.md", "github_distribution.md", "release_policy.md",
                  "overview.md", "tariff_engine.md", "tariff_feasibility_audit.md", "v01_v04_build_notes.md"}


def doc_pages() -> list[str]:
    """Published Markdown pages (those with front matter), as their .html addresses."""
    out = []
    for md in sorted(DOCS.glob("*.md")):
        if md.name in NOT_IN_SITEMAP or not md.read_text(encoding="utf-8").startswith("---"):
            continue
        out.append(md.stem + ".html")
    return out


def sitemap() -> str:
    pairs = [("en/", "", "1.0"), ("research.html", "bn/research.html", "0.8"), ("about.html", "bn/about.html", "0.5"), ("privacy.html", "bn/privacy.html", "0.2")]
    rows = []
    for en, bn, prio in pairs:
        alt = (f'    <xhtml:link rel="alternate" hreflang="en" href="{SITE_URL}{en}"/>\n'
               f'    <xhtml:link rel="alternate" hreflang="bn" href="{SITE_URL}{bn}"/>\n'
               f'    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE_URL}{bn}"/>\n')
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

- [Home (Bangla)]({SITE_URL})
- [Home (English)]({SITE_URL}en/)
- [About]({SITE_URL}about.html)
- [About (Bangla)]({SITE_URL}bn/about.html)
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
    write(DOCS / "index.html", homepage(bn, facts))
    write(DOCS / "en/index.html", homepage(en, facts))
    write(DOCS / "bn/index.html", bn_redirect())
    write(DOCS / "research.html", research_page(en, facts))
    write(DOCS / "bn/research.html", research_page(bn, facts))
    for key in ("about", "privacy"):
        write(DOCS / f"{key}.html", prose_page(en, facts, key))
        write(DOCS / f"bn/{key}.html", prose_page(bn, facts, key))
    write(DOCS / "404.html", not_found_page())
    write(DOCS / "_layouts/default.html", docs_layout(facts))
    write(DOCS / "sitemap.xml", sitemap())
    write(DOCS / "robots.txt", robots())
    write(DOCS / "llms.txt", llms(en))


if __name__ == "__main__":
    main()
