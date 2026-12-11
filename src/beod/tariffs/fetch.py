"""Production retrieval for the tariff engine: cached, resumable, and byte-level provenance.

Three properties matter more here than speed. The raw response is archived before anything
parses it, so a released figure can always be traced back to the bytes a publisher served
rather than to a parser's interpretation of them. Retrieval is resumable, because a full
extraction is thousands of requests and a failure at request 2,700 should not discard the
first 2,699. And it is rate limited by default, because the publishers are public
institutions serving this for free.

The cache manifest records the URL, the retrieval timestamp, the SHA-256 of the response
body, its size and the HTTP status. That manifest is what makes a release reproducible: the
same manifest and the same parser produce the same table, and a changed hash on a re-run is
a visible event rather than a silent revision.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence

import pandas as pd

from .sources import parse_wits_sdmx, wits_query_url


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


@dataclass
class QueryPlan:
    """One retrieval unit. Kept explicit so a plan can be reviewed before it is run."""
    url: str
    reporter: str
    partner: str
    product: str
    year_from: int
    year_to: int
    label: str = ""

    @property
    def cache_key(self) -> str:
        return hashlib.sha256(self.url.encode("utf-8")).hexdigest()[:24]


def build_plan(reporters: Sequence[str], products: Sequence[str], years: Sequence[int],
               partner: str = "000", datatype: str = "reported",
               chunk_products: bool = True) -> list[QueryPlan]:
    """Enumerate the queries a pilot or a production run needs.

    One request per reporter-product pair covering the whole year range, rather than one per
    reporter-product-year: WITS returns a year range in a single response, and asking for
    them separately multiplies the request count by the number of years for no extra data.
    """
    plans = []
    y0, y1 = min(years), max(years)
    product_list = list(products) if chunk_products else [""]
    for reporter in reporters:
        for product in product_list:
            url = wits_query_url(reporter, partner, product, y0, y1, datatype)
            plans.append(QueryPlan(url=url, reporter=reporter, partner=partner,
                                   product=product, year_from=y0, year_to=y1,
                                   label=f"{reporter}/{product or 'ALL'}/{y0}-{y1}"))
    return plans


@dataclass
class CachingFetcher:
    """Fetches a plan, archiving every raw response and skipping what is already held.

    ``session_factory`` exists so the retrieval logic can be tested without a network: pass
    anything exposing ``get(url, timeout=..., headers=...)`` that returns an object with
    ``status_code`` and ``text``.
    """
    cache_dir: Path
    delay_seconds: float = 1.0
    timeout: int = 120
    # No contact address is built in. Set BEOED_CONTACT to add one to the request header.
    user_agent: str | None = None
    session_factory: Callable[[], object] | None = None
    manifest_name: str = "manifest.json"
    _sleep: Callable[[float], None] = field(default=time.sleep, repr=False)

    def __post_init__(self):
        if self.user_agent is None:
            contact = os.environ.get("BEOED_CONTACT", "").strip()
            self.user_agent = ("BEOED tariff engine (research"
                               + (f"; contact {contact}" if contact else "") + ")")
        self.cache_dir = Path(self.cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @property
    def manifest_path(self) -> Path:
        return self.cache_dir / self.manifest_name

    def load_manifest(self) -> dict:
        if self.manifest_path.exists():
            return json.loads(self.manifest_path.read_text(encoding="utf-8"))
        return {}

    def _write_manifest(self, manifest: dict) -> None:
        self.manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True),
                                      encoding="utf-8")

    def _session(self):
        if self.session_factory is not None:
            return self.session_factory()
        import requests  # imported lazily so the module imports without network libs
        s = requests.Session()
        s.headers.update({"Accept": "application/xml", "User-Agent": self.user_agent})
        return s

    def fetch(self, plans: Iterable[QueryPlan], refresh: bool = False) -> dict:
        """Retrieve everything in ``plans``, returning the updated manifest.

        A 404 from WITS means the key carries no data, which is a finding rather than a
        failure, so it is recorded in the manifest and not retried on the next run. Other
        errors are recorded without a body so that a later run picks them up again.
        """
        manifest = self.load_manifest()
        session = self._session()
        first = True
        for plan in plans:
            key = plan.cache_key
            if not refresh and key in manifest and manifest[key].get("status") in (200, 404):
                continue
            if not first:
                self._sleep(self.delay_seconds)
            first = False

            entry = {"url": plan.url, "label": plan.label, "reporter": plan.reporter,
                     "partner": plan.partner, "product": plan.product,
                     "year_from": plan.year_from, "year_to": plan.year_to,
                     "retrieved_at": _now()}
            try:
                r = session.get(plan.url, timeout=self.timeout,
                                headers={"Accept": "application/xml",
                                         "User-Agent": self.user_agent})
                entry["status"] = int(getattr(r, "status_code", 0))
                if entry["status"] == 200:
                    # Archive the bytes the publisher served, untouched. Writing decoded
                    # text would re-encode it and, on Windows, turn every newline into
                    # CRLF, so the file on disk would no longer match its recorded hash.
                    body = getattr(r, "content", None)
                    if not isinstance(body, (bytes, bytearray)):
                        body = str(r.text).encode("utf-8")
                    body = bytes(body)
                    path = self.cache_dir / f"{key}.xml"
                    path.write_bytes(body)
                    entry["sha256"] = hashlib.sha256(body).hexdigest()
                    entry["bytes"] = len(body)
                    entry["file"] = path.name
                elif entry["status"] == 404:
                    entry["note"] = "no data for this key"
            except Exception as exc:  # network failures are transient; record and move on
                entry["status"] = 0
                entry["error"] = f"{type(exc).__name__}: {exc}"
            manifest[key] = entry
            self._write_manifest(manifest)
        return manifest

    def parse_cached(self, destination_lookup: dict[str, tuple[int, str]] | None = None,
                     beneficiary_for_partner: dict[str, str] | None = None) -> pd.DataFrame:
        """Parse every archived response into official rows, carrying its own provenance."""
        manifest = self.load_manifest()
        frames = []
        for entry in manifest.values():
            if entry.get("status") != 200 or not entry.get("file"):
                continue
            path = self.cache_dir / entry["file"]
            if not path.exists():
                continue
            raw = path.read_bytes()
            if entry.get("sha256") and hashlib.sha256(raw).hexdigest() != entry["sha256"]:
                raise ValueError(
                    f"{path.name} does not match the SHA-256 recorded when it was fetched. "
                    "The archive has been altered; re-fetch with --refresh rather than "
                    "parse bytes whose provenance is broken.")
            got = parse_wits_sdmx(
                raw,
                source_url=entry["url"],
                retrieved_at=entry.get("retrieved_at", ""),
                destination_lookup=destination_lookup,
                beneficiary_for_partner=beneficiary_for_partner,
            )
            if not got.empty:
                got["response_sha256"] = entry.get("sha256", "")
                frames.append(got)
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def manifest_summary(manifest: dict) -> dict:
    """What a run achieved, in the terms a release note needs."""
    statuses: dict[str, int] = {}
    for e in manifest.values():
        statuses[str(e.get("status"))] = statuses.get(str(e.get("status")), 0) + 1
    got = [e for e in manifest.values() if e.get("status") == 200]
    return {
        "requests_recorded": len(manifest),
        "by_status": statuses,
        "responses_archived": len(got),
        "bytes_archived": sum(int(e.get("bytes", 0)) for e in got),
        "distinct_response_hashes": len({e.get("sha256") for e in got if e.get("sha256")}),
        "earliest_retrieval": min((e.get("retrieved_at", "") for e in manifest.values()), default=""),
        "latest_retrieval": max((e.get("retrieved_at", "") for e in manifest.values()), default=""),
    }
