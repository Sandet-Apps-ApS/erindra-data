#!/usr/bin/env python3
"""Build the per-country medicine NAME lists the Erindra app suggests from while the user types.

One small gzipped JSON file per country. The phone downloads the whole file for its country and
searches it locally, so nothing the user types ever leaves the phone. The lists carry NAMES (and
the active substance, shown as "contains <substance>") and nothing else: no strength, dose, form
or schedule. The app only ever fills in the name field from a suggestion (MDR fence).

Usage:
  python build_names.py --country dk --medicinpriser medicinpriser.json.gz --out names-dk.json.gz
  python build_names.py --country no --out names-no.json.gz
  python build_names.py --country us --out names-us.json.gz

Sources:
  dk  Lægemiddelstyrelsen / Medicinpriser, via this repo's own medicinpriser.json.gz.
  no  FEST (Direktoratet for medisinske produkter, DMP). Norwegian Licence for Open Government
      Data (NLOD 2.0); the app names the source.
  us  RxTerms (U.S. National Library of Medicine, NLM), derived from RxNorm's Current Prescribable
      Content. Public domain; the app carries NLM's requested statement and never implies an
      endorsement.

Wire format (what the app decodes):
  {"country": "no", "version": "2026-12-01", "source": "...", "names": [["Ritalin", "metylfenidat"], ["Paracet", null], ...]}
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import sys
import zipfile
from datetime import date
from xml.etree.ElementTree import iterparse

UA = {"User-Agent": "erindra-data build (+https://github.com/Sandet-Apps-ApS/erindra-data)"}
MAX_BYTES = 2 * 1024 * 1024
MIN_NAMES = {"dk": 1000, "no": 1000, "us": 2000}  # a list smaller than this means the source changed

SOURCES = {
    "dk": "Lægemiddelstyrelsen / Medicinpriser",
    "no": "Direktoratet for medisinske produkter (DMP), FEST, NLOD 2.0",
    "us": "U.S. National Library of Medicine (NLM), RxTerms",
}

FEST_URL = ("https://www.dmp.no/globalassets/documents/om-oss/distribusjon-av-legemiddeldata/"
            "fest/festfiler/fest251.zip")
RXTERMS_BASE = "https://data.lhncbc.nlm.nih.gov/public/rxterms/release/"

# Manufacturer in quotes: Methylphenidat "Sandoz" -> Methylphenidat.
QUOTED = re.compile(r'\s*["“”][^"“”]*["“”]')
# Trailing route/form group in RxTerms display names: "Ritalin (Oral Pill)" -> "Ritalin".
PAREN_TAIL = re.compile(r"\s*\([^)]*\)\s*$")


def clean_name(name: str) -> str:
    name = QUOTED.sub("", name or "")
    name = re.sub(r"\s+", " ", name).strip(" ,;-")
    return name


def clean_substance(sub: str | None) -> str | None:
    if not sub:
        return None
    s = re.sub(r"\s+", " ", sub).strip()
    low = s.lower()
    # Classifications, not substances: "Kombinationer", "Timolol, kombinationer", "n/a".
    if not s or low in {"n/a", "na", "-"} or "kombination" in low:
        return None
    return low


def finalize(pairs, country: str) -> dict:
    """Dedupe case-insensitively (first spelling wins, a substance fills in if missing), sort."""
    by_key: dict[str, list] = {}
    for name, sub in pairs:
        name = clean_name(name)
        if len(name) < 2:
            continue
        if name.islower():
            name = name[0].upper() + name[1:]  # RxTerms generics: "methylphenidate" -> "Methylphenidate"
        sub = clean_substance(sub)
        if sub and sub == name.lower():
            sub = None  # "Methylphenidat — contains methylphenidat" says nothing
        key = name.casefold()
        if key not in by_key:
            by_key[key] = [name, sub]
        elif by_key[key][1] is None and sub:
            by_key[key][1] = sub
    names = sorted(by_key.values(), key=lambda p: p[0].casefold())
    if len(names) < MIN_NAMES[country]:
        raise SystemExit(f"{country}: kun {len(names)} navne (< {MIN_NAMES[country]}). "
                         "Har kilden ændret format? Udgiver ikke.")
    return {"country": country, "version": date.today().isoformat(),
            "source": SOURCES[country], "names": names}


# --- Danmark -----------------------------------------------------------------------------------

def dk_pairs(medicinpriser_path: str):
    data = json.load(gzip.open(medicinpriser_path))
    for rec in data["records"].values():
        if (rec.get("atc") or "").upper().startswith("Q"):
            continue  # veterinary
        yield rec["navn"], rec.get("aktivstof")


# --- Norge (FEST) ------------------------------------------------------------------------------

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def no_pairs_from_xml(stream):
    """Streams FEST's M30 XML. Each OppfLegemiddelMerkevare (a trade-name entry) holds a Status
    and a LegemiddelMerkevare with Varenavn (the trade name) and Atc (its DN is the substance /
    ATC text in Norwegian). Only active entries (Status V="A") are kept."""
    status = None
    varenavn = None
    atc_dn = None
    depth_in_merkevare = False
    for event, elem in iterparse(stream, events=("start", "end")):
        tag = _local(elem.tag)
        if event == "start":
            if tag == "OppfLegemiddelMerkevare":
                status, varenavn, atc_dn = None, None, None
                depth_in_merkevare = True
            continue
        if not depth_in_merkevare:
            elem.clear()
            continue
        if tag == "Status" and status is None:
            status = elem.get("V")
        elif tag == "Varenavn" and varenavn is None:
            varenavn = (elem.text or "").strip()
        elif tag == "Atc" and atc_dn is None:
            atc_dn = elem.get("DN")
        elif tag == "OppfLegemiddelMerkevare":
            if varenavn and status in (None, "A"):
                yield varenavn, atc_dn
            depth_in_merkevare = False
            elem.clear()


def no_pairs(zip_bytes: bytes):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        xml_names = [n for n in z.namelist() if n.lower().endswith(".xml")]
        if not xml_names:
            raise SystemExit("FEST-zip uden XML-fil.")
        # The full extract is the largest XML in the archive.
        xml_name = max(xml_names, key=lambda n: z.getinfo(n).file_size)
        with z.open(xml_name) as f:
            yield from no_pairs_from_xml(f)


# --- USA (RxTerms) -----------------------------------------------------------------------------

def us_pairs_from_rows(rows):
    """RxTerms rows (dicts keyed by the header). Brand rows name the brand and point at their
    generic via GENERIC_RXCUI; generic rows name the substance. Suppressed/retired rows skipped."""
    rows = [r for r in rows
            if not (r.get("SUPPRESS_FOR") or "").strip() and not (r.get("IS_RETIRED") or "").strip()]
    generic_by_rxcui = {}
    for r in rows:
        if not (r.get("BRAND_NAME") or "").strip():
            generic_by_rxcui[r.get("RXCUI")] = PAREN_TAIL.sub("", r.get("DISPLAY_NAME") or "").strip()
    for r in rows:
        display = PAREN_TAIL.sub("", r.get("DISPLAY_NAME") or "").strip()
        brand = (r.get("BRAND_NAME") or "").strip()
        if brand:
            sub = generic_by_rxcui.get(r.get("GENERIC_RXCUI"))
            yield (display or brand), sub
        elif display:
            yield display, None


def us_pairs(zip_bytes: bytes):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        txt = [n for n in z.namelist()
               if re.search(r"RxTerms\d+\.txt$", n, re.IGNORECASE)]
        if not txt:
            raise SystemExit(f"RxTerms-zip uden RxTerms<dato>.txt: {z.namelist()}")
        with z.open(txt[0]) as f:
            text = io.TextIOWrapper(f, encoding="utf-8", errors="replace")
            yield from us_pairs_from_rows(csv.DictReader(text, delimiter="|"))


def latest_rxterms_url(session) -> str:
    """RxTerms is published monthly as RxTerms<YYYYMM>.zip. Try this month and back a year."""
    y, m = date.today().year, date.today().month
    for _ in range(13):
        url = f"{RXTERMS_BASE}RxTerms{y:04d}{m:02d}.zip"
        r = session.head(url, headers=UA, timeout=30, allow_redirects=True)
        if r.status_code == 200:
            return url
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    raise SystemExit("Fandt ingen RxTerms-udgivelse det seneste år.")


def download(session, url: str) -> bytes:
    r = session.get(url, headers=UA, timeout=600)
    r.raise_for_status()
    return r.content


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", required=True, choices=["dk", "no", "us"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--medicinpriser", help="dk: path to medicinpriser.json.gz")
    ap.add_argument("--source-file", help="no/us: a local zip instead of downloading")
    ap.add_argument("--plain", action="store_true", help="write plain JSON (for the app bundle)")
    args = ap.parse_args()

    if args.country == "dk":
        if not args.medicinpriser:
            raise SystemExit("--medicinpriser kræves for dk")
        pairs = dk_pairs(args.medicinpriser)
    else:
        if args.source_file:
            blob = open(args.source_file, "rb").read()
        else:
            import requests
            s = requests.Session()
            url = FEST_URL if args.country == "no" else latest_rxterms_url(s)
            print(f"Henter {url}", file=sys.stderr)
            blob = download(s, url)
        pairs = no_pairs(blob) if args.country == "no" else us_pairs(blob)

    result = finalize(pairs, args.country)
    raw = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    payload = raw if args.plain else gzip.compress(raw, mtime=0)
    if len(payload) > MAX_BYTES:
        raise SystemExit(f"{args.country}: {len(payload)} bytes > {MAX_BYTES}. Udgiver ikke.")
    with open(args.out, "wb") as f:
        f.write(payload)
    print(f"{args.country}: {len(result['names'])} navne, {len(payload)} bytes -> {args.out}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
