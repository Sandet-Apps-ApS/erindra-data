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
  TRUD_API_KEY=... python build_names.py --country gb --out names-gb.json.gz
  python build_names.py --country ca --out names-ca.json.gz
  python build_names.py --country ie --out names-ie.json.gz
  python build_names.py --country fr --out names-fr.json.gz

Sources:
  dk  Lægemiddelstyrelsen / Medicinpriser, via this repo's own medicinpriser.json.gz.
  no  FEST (Direktoratet for medisinske produkter, DMP). Norwegian Licence for Open Government
      Data (NLOD 2.0); the app names the source.
  us  RxTerms (U.S. National Library of Medicine, NLM), derived from RxNorm's Current Prescribable
      Content. Public domain; the app carries NLM's requested statement and never implies an
      endorsement.
  gb  NHS Dictionary of Medicines and Devices (dm+d), NHS Business Services Authority, fetched
      from NHS England's TRUD (item 24, free account + API key in TRUD_API_KEY). Open Government
      Licence v3.0; the app names the source and the licence.
  ca  Health Canada, Drug Product Database (DPD), marketed products extract (allfiles.zip). Open
      Government Licence – Canada; the app names the source and the licence.
  ie  Health Products Regulatory Authority (HPRA), list of authorised human medicines
      (latestHumanlist.xml, updated daily). CC BY 4.0 (data.gov.ie); the app names the source.
  fr  Base de données publique des médicaments (BDPM: ANSM, HAS, UNCAM), CIS_bdpm.txt and
      CIS_COMPO_bdpm.txt. Licence BDPM / Licence Ouverte: cite the source and the update date,
      never imply endorsement. Only medicines with an active authorisation that are marketed.

Wire format (what the app decodes):
  {"country": "no", "version": "2026-12-01", "source": "...", "names": [["Ritalin", "metylfenidat"], ["Paracet", null], ...]}
Contraceptive pills carry a third element, "pill": ["Yasmin", "drospirenon og etinyløstradiol", "pill"].
The app only uses it to list pills first when the user has chosen "P-piller". App versions from
before the mark read the first two elements and ignore it.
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
from xml.etree import ElementTree
from xml.etree.ElementTree import iterparse

UA = {"User-Agent": "erindra-data build (+https://github.com/Sandet-Apps-ApS/erindra-data)"}
MAX_BYTES = 2 * 1024 * 1024
MIN_NAMES = {"dk": 1000, "no": 1000, "us": 2000, "gb": 2000, "ca": 2000, "ie": 1000, "fr": 2000, "nz": 800, "it": 2000, "es": 2000, "au": 800,
             "pl": 2000, "ch": 2000, "sg": 1000, "cz": 2000, "nl": 2000}  # a list smaller than this means the source changed

SOURCES = {
    "dk": "Lægemiddelstyrelsen / Medicinpriser",
    "no": "Direktoratet for medisinske produkter (DMP), FEST, NLOD 2.0",
    "us": "U.S. National Library of Medicine (NLM), RxTerms",
    "gb": "NHS Business Services Authority, dm+d, Open Government Licence v3.0",
    "ca": "Health Canada, Drug Product Database, Open Government Licence - Canada",
    "ie": "Health Products Regulatory Authority (HPRA), CC BY 4.0",
    "fr": "Base de données publique des médicaments (ANSM, HAS, UNCAM)",
    "nz": "Pharmac, Pharmaceutical Schedule, CC BY 4.0",
    "it": "Agenzia Italiana del Farmaco (AIFA), CC BY 4.0",
    "au": "PBS.gov.au (Pharmaceutical Benefits Scheme, Australian Government Department of Health, Disability and Ageing)",
    "pl": "Rejestr Produktów Leczniczych, Centrum e-Zdrowia (dane.gov.pl), CC BY 4.0",
    "ch": "Swissmedic, Schweizerisches Heilmittelinstitut (opendata.swiss)",
    "cz": "Zdroj dat: SÚKL (Státní ústav pro kontrolu léčiv), podmínky užití: opendata.sukl.gov.cz/podminky-uziti-otevrenych-dat",
    "nl": "Bron: College ter Beoordeling van Geneesmiddelen (CBG-MEB), Geneesmiddeleninformatiebank, www.geneesmiddeleninformatiebank.nl",
    "sg": "Health Sciences Authority (HSA), data.gov.sg, Singapore Open Data Licence",
    "es": "Fuente de la información: Agencia Española de Medicamentos y Productos Sanitarios www.aemps.gob.es",
}

# Sources whose terms ask for the update date next to the attribution (BDPM, AEMPS aviso legal).
SOURCE_DATE = {"fr", "es"}

FEST_URL = ("https://www.dmp.no/globalassets/documents/om-oss/distribusjon-av-legemiddeldata/"
            "fest/festfiler/fest251.zip")
RXTERMS_BASE = "https://data.lhncbc.nlm.nih.gov/public/rxterms/release/"
DPD_MARKETED_URL = ("https://www.canada.ca/content/dam/hc-sc/documents/services/"
                    "drug-product-database/allfiles.zip")
HPRA_HUMAN_URL = "https://assets.hpra.ie/products/xml/latestHumanlist.xml"
BDPM_BASE = "https://base-donnees-publique.medicaments.gouv.fr/download/file/"
AIFA_CONFEZIONI_URL = "https://drive.aifa.gov.it/farmaci/confezioni_fornitura.csv"
AEMPS_PRESCRIPCION_URL = "https://listadomedicamentos.aemps.gob.es/prescripcion.zip"
PBS_API = "https://data-api.health.gov.au/pbs/api/v3"
# PBS' own key for unregistered public users (shared, one request per 20 s). PBS_API_KEY overrides it.
PBS_PUBLIC_KEY = "2384af7c667342ceb5a736fe29f1dc6b"
PL_RPL_CSV = "https://api.dane.gov.pl/resources/65520,wykaz-produktow-leczniczych-plik-w-formacie-csv/file"
SWISSMEDIC_OGD = "https://ogd.swissmedic.cloud/ogd-arzneimittel/Daten/OGD.zip"
SUKL_DLP_PAGE = "https://opendata.sukl.gov.cz/katalog-otevrenych-dat/databaze-lecivych-pripravku-dlp"
CBG_METADATA = "https://www.geneesmiddeleninformatiebank.nl/metadata.csv"
SG_DATASET = "https://api-open.data.gov.sg/v1/public/api/datasets/d_767279312753558cbf19d48344577084/poll-download"
PHARMAC_ARCHIVE = "https://schedule.pharmac.govt.nz/pub/schedule/archive/"
TRUD_DMD_RELEASES = "https://isd.digital.nhs.uk/trud/api/v1/keys/{key}/items/24/releases?latest"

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


# --- Contraceptive pills -------------------------------------------------------------------------

PILL = "pill"
# Hormonal contraceptives taken as tablets: combined (G03AA, G03AB) except the patch (G03AA13), and
# the progestogen-only tablets in G03AC (not implants or injections). Morning-after pills (G03AD),
# rings and coils are left out. G03HB01 is Diane and its copies, sold in the same 21-day packs.
PILL_ATC = re.compile(r"G03AA(?!13)\d\d|G03AB\d\d|G03AC(01|02|03|09|10)|G03HB01")
ATC5 = re.compile(r"[A-Z]\d\d[A-Z]{2}\d\d")
# For sources without ATC codes. Matched without accents, so one stem covers every language.
_ETHINYLESTRADIOL = re.compile(r"a?eth?inyl[ -]?o?estradiol|etinil[ -]?estradiol|etinyl[ -]?o?stradiol|aethinylestradiol")
_PILL_PROGESTOGEN = re.compile(r"(?<!eto)norgestrel|de[sz]ogestrel|gestoden|drospiren|norgestimat|noreth?ister|"
                               r"norethindron|noretindron|dienogest|lynestren|linestren|chlormadin|clormadin|"
                               r"[ck]yproteron|ciproteron|eth?[iy]nodiol|nomegestrol")
_PILL_WITH_ESTRADIOL = re.compile(r"dienogest|nomegestrol")
# Same active substances as a pill, but hormone therapy or treatment of bleeding: Climen shares its
# ATC code with Diane, the dienogest ones share their substances with Qlaira, Orgametril is
# lynestrenol 5 mg, Progyluton and the femhrt copies are hormone therapy, Twirla is a patch.
_NOT_PILLS = re.compile(r"(climen|climodien|lafamme|velbienne|mevaren|orgametril|progyluton|femhrt|"
                        r"fyavolv|jinteli|jevantique|twirla)\b")
_PILL_ALONE = re.compile(r"de[sz]ogestrel|drospiren|(?<!levo)norgestrel|eth?[iy]nodiol|lynestrenol")
_NORETHISTERONE = re.compile(r"noreth?ister|norethindron|noretindron")
_MICRO = r"\s*(mcg|micro|mikro|µg|μg|ug)"


def is_pill(atc: str = "", substances=(), strength: str = "") -> bool:
    """Is this product a contraceptive pill? The ATC code decides when the source has one, else the
    active substances. Norethisterone and levonorgestrel alone are pills only in the minipill
    strength (0.35 mg and 0.03 mg): the higher ones are other medicines or morning-after pills."""
    m = ATC5.match((atc or "").strip().upper())
    if m:
        return bool(PILL_ATC.fullmatch(m.group(0)))
    subs = sorted({_fold_ascii(x).strip() for x in substances if x and x.strip()})
    # One text may hold several substances ("Ethinylestradiol + Levonorgestrel").
    subs = [p.strip() for x in subs for p in re.split(r"\+|/|&|;|,|\b(?:with|and)\b", x) if p.strip()]
    text = " + ".join(subs)
    if _ETHINYLESTRADIOL.search(text):
        return bool(_PILL_PROGESTOGEN.search(text))
    if "estetrol" in text:
        return "drospiren" in text
    if "estradiol" in text:
        return len(subs) == 2 and bool(_PILL_WITH_ESTRADIOL.search(text))
    if len(set(subs)) != 1:
        return False
    if _PILL_ALONE.search(text):
        return True
    low = (strength or "").casefold()
    if _NORETHISTERONE.search(text):
        return bool(re.search(r"(?<![\d.,])(0?[.,]35\s*mg|350" + _MICRO + ")", low))
    if "levonorgestrel" in text:
        return bool(re.search(r"(?<![\d.,])(0?[.,]03\s*mg|30" + _MICRO + ")", low))
    return False


def mark_pill(pills: set | None, names, **product) -> None:
    """Remembers the names of a contraceptive pill, for finalize()."""
    if pills is None or not is_pill(**product):
        return
    names = [clean_name(n).casefold() for n in names if n]
    if not any(_NOT_PILLS.match(n) for n in names):
        pills.update(names)


def finalize(pairs, country: str, pills: set | None = None) -> dict:
    """Dedupe case-insensitively (first spelling wins, a substance fills in if missing), sort.
    `pills` is filled while `pairs` is read, so it is only looked at afterwards."""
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
    for key in pills or ():
        if key in by_key:
            by_key[key].append(PILL)
    names = sorted(by_key.values(), key=lambda p: p[0].casefold())
    if len(names) < MIN_NAMES[country]:
        raise SystemExit(f"{country}: kun {len(names)} navne (< {MIN_NAMES[country]}). "
                         "Har kilden ændret format? Udgiver ikke.")
    result = {"country": country, "version": date.today().isoformat(),
              "source": SOURCES[country], "names": names}
    if country in SOURCE_DATE:
        result["source_date"] = True  # the licence asks for the date next to the source
    return result


# --- Danmark -----------------------------------------------------------------------------------

def dk_pairs(medicinpriser_path: str, pills: set | None = None):
    data = json.load(gzip.open(medicinpriser_path))
    for rec in data["records"].values():
        if (rec.get("atc") or "").upper().startswith("Q"):
            continue  # veterinary
        mark_pill(pills, [rec["navn"]], atc=rec.get("atc") or "")
        yield rec["navn"], rec.get("aktivstof")


# --- Norge (FEST) ------------------------------------------------------------------------------

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def no_pairs_from_xml(stream, pills: set | None = None):
    """Streams FEST's M30 XML. Each OppfLegemiddelMerkevare (a trade-name entry) holds a Status
    and a LegemiddelMerkevare with Varenavn (the trade name) and Atc (its DN is the substance /
    ATC text in Norwegian). Only active entries (Status V="A") are kept."""
    status = None
    varenavn = None
    atc_dn = None
    atc_code = ""
    depth_in_merkevare = False
    for event, elem in iterparse(stream, events=("start", "end")):
        tag = _local(elem.tag)
        if event == "start":
            if tag == "OppfLegemiddelMerkevare":
                status, varenavn, atc_dn, atc_code = None, None, None, ""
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
            atc_code = elem.get("V") or ""
        elif tag == "OppfLegemiddelMerkevare":
            if varenavn and status in (None, "A"):
                mark_pill(pills, [varenavn], atc=atc_code)
                yield varenavn, atc_dn
            depth_in_merkevare = False
            elem.clear()


def no_pairs(zip_bytes: bytes, pills: set | None = None):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        xml_names = [n for n in z.namelist() if n.lower().endswith(".xml")]
        if not xml_names:
            raise SystemExit("FEST-zip uden XML-fil.")
        # The full extract is the largest XML in the archive.
        xml_name = max(xml_names, key=lambda n: z.getinfo(n).file_size)
        with z.open(xml_name) as f:
            yield from no_pairs_from_xml(f, pills)


# --- USA (RxTerms) -----------------------------------------------------------------------------

def us_pairs_from_rows(rows, pills: set | None = None):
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
            mark_pill(pills, [display or brand], substances=[sub or ""], strength=r.get("STRENGTH") or "")
            yield (display or brand), sub
        elif display:
            mark_pill(pills, [display], substances=[display], strength=r.get("STRENGTH") or "")
            yield display, None


def us_pairs(zip_bytes: bytes, pills: set | None = None):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        txt = [n for n in z.namelist()
               if re.search(r"RxTerms\d+\.txt$", n, re.IGNORECASE)]
        if not txt:
            raise SystemExit(f"RxTerms-zip uden RxTerms<dato>.txt: {z.namelist()}")
        with z.open(txt[0]) as f:
            text = io.TextIOWrapper(f, encoding="utf-8", errors="replace")
            yield from us_pairs_from_rows(csv.DictReader(text, delimiter="|"), pills)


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


# --- Storbritannien (dm+d) ---------------------------------------------------------------------

# dm+d AMP availability: 0001 None (normally available), 0002 Restricted availability. Everything
# else (individual patient supply, imported, clinical trial, special, extemp, not available) is out.
GB_AVAILABLE = {"0001", "0002"}
# The first word that carries a digit starts the strength: "Lipitor 20mg tablets" -> "Lipitor".
GB_STRENGTH = re.compile(r"\s+\S*\d.*$")


def _records(stream, record_tag: str):
    """Yields one dict (child tag -> text) per <record_tag> element in a dm+d XML file."""
    for _, elem in iterparse(stream, events=("end",)):
        if _local(elem.tag) == record_tag:
            yield {_local(c.tag): (c.text or "").strip() for c in elem}
            elem.clear()


def _form_tail(vmp_name: str) -> str:
    """The dose-form words after the last word carrying a digit:
    "Atorvastatin 20mg tablets" -> "tablets". Empty when the name has no strength."""
    words = vmp_name.split()
    for i in range(len(words) - 1, -1, -1):
        if any(ch.isdigit() for ch in words[i]):
            return " ".join(words[i + 1:])
    return ""


def gb_trade_name(amp_name: str, vmp_name: str) -> str:
    """AMP name without strength and dose form: "Calpol Infant 120mg/5ml oral suspension" ->
    "Calpol Infant"; "Gaviscon Advance oral suspension" (no digit) -> "Gaviscon Advance" by
    dropping the dose-form words its VMP ends with."""
    name = GB_STRENGTH.sub("", amp_name).strip()
    if name != amp_name.strip():
        return name
    tail = _form_tail(vmp_name)
    if tail and name.lower().endswith(" " + tail.lower()):
        return name[: -len(tail) - 1].strip()
    return name


def gb_pairs_from_files(vtm_stream, vmp_stream, amp_stream, pills: set | None = None):
    """Names from dm+d: every trade name (AMP) that is normally available, plus the generic name
    (VTM) behind it. Devices and appliances have no VTM and are skipped, as are invalid entries."""
    vtm = {r["VTMID"]: r["NM"] for r in _records(vtm_stream, "VTM")
           if r.get("VTMID") and r.get("NM") and not r.get("INVALID")}
    vmp = {}
    for r in _records(vmp_stream, "VMP"):
        if r.get("INVALID") or r.get("VTMID") not in vtm:
            continue
        vmp[r["VPID"]] = (r.get("NM", ""), vtm[r["VTMID"]])
    seen_generic = set()
    for r in _records(amp_stream, "AMP"):
        if r.get("INVALID") or r.get("AVAIL_RESTRICTCD") not in GB_AVAILABLE:
            continue
        v = vmp.get(r.get("VPID"))
        if not v or not r.get("NM"):
            continue
        vmp_name, generic = v
        mark_pill(pills, [generic, gb_trade_name(r["NM"], vmp_name)], substances=[generic], strength=vmp_name)
        if generic not in seen_generic:
            seen_generic.add(generic)
            yield generic, None
        if r["NM"].strip().casefold() == vmp_name.strip().casefold():
            continue  # a generic product: its name is the generic name, already yielded
        name = gb_trade_name(r["NM"], vmp_name)
        if name and name.casefold() != generic.casefold():
            yield name, generic


def _find_member(zips, prefix: str):
    """The dm+d file whose name starts with prefix (f_vtm2_, f_vmp2_, f_amp2_), looking inside
    nested zips too. Returns its bytes."""
    for z in zips:
        for n in z.namelist():
            base = n.rsplit("/", 1)[-1].lower()
            if base.startswith(prefix) and base.endswith(".xml"):
                return z.read(n)
    for z in zips:
        for n in z.namelist():
            if n.lower().endswith(".zip"):
                inner = zipfile.ZipFile(io.BytesIO(z.read(n)))
                found = _find_member([inner], prefix)
                if found is not None:
                    return found
    return None


def gb_pairs(zip_bytes: bytes, pills: set | None = None):
    z = zipfile.ZipFile(io.BytesIO(zip_bytes))
    files = {p: _find_member([z], p) for p in ("f_vtm2_", "f_vmp2_", "f_amp2_")}
    missing = [p for p, b in files.items() if b is None]
    if missing:
        raise SystemExit(f"dm+d-zip mangler {missing}: {z.namelist()[:20]}")
    yield from gb_pairs_from_files(io.BytesIO(files["f_vtm2_"]), io.BytesIO(files["f_vmp2_"]),
                                   io.BytesIO(files["f_amp2_"]), pills)


def latest_dmd_url(session) -> str:
    import os
    key = os.environ.get("TRUD_API_KEY", "").strip()
    if not key:
        raise SystemExit("TRUD_API_KEY mangler (gratis konto på isd.digital.nhs.uk, abonnement på dm+d).")
    r = session.get(TRUD_DMD_RELEASES.format(key=key), headers=UA, timeout=60)
    if r.status_code != 200:
        # Never print the URL: it contains the key.
        raise SystemExit(f"TRUD svarede {r.status_code}. Er API-nøglen gyldig, og abonnerer kontoen på dm+d?")
    releases = r.json().get("releases") or []
    if not releases or not releases[0].get("archiveFileUrl"):
        raise SystemExit("TRUD returnerede ingen dm+d-udgivelse.")
    print(f"dm+d-udgivelse {releases[0].get('releaseDate')}", file=sys.stderr)
    return releases[0]["archiveFileUrl"]


# --- Canada (Health Canada DPD) ----------------------------------------------------------------

# DPD extract layout (Health Canada "Read Me File - DPD Data Extract"): quoted CSV, no header.
DPD_DRUG_COLS = ["DRUG_CODE", "PRODUCT_CATEGORIZATION", "CLASS", "DRUG_IDENTIFICATION_NUMBER",
                 "BRAND_NAME", "DESCRIPTOR", "PEDIATRIC_FLAG", "ACCESSION_NUMBER", "NUMBER_OF_AIS",
                 "LAST_UPDATE_DATE", "AI_GROUP_NO", "CLASS_F", "BRAND_NAME_F", "DESCRIPTOR_F"]
DPD_STATUS_COLS = ["DRUG_CODE", "CURRENT_STATUS_FLAG", "STATUS", "HISTORY_DATE", "STATUS_F",
                   "LOT_NUMBER", "EXPIRATION_DATE"]
DPD_INGRED_COLS = ["DRUG_CODE", "ACTIVE_INGREDIENT_CODE", "INGREDIENT", "INGREDIENT_SUPPLIED_IND",
                   "STRENGTH", "STRENGTH_UNIT"]
# Short all-consonant tokens and these stay upper case: "Adderall XR", "Hyzaar DS", "Ventolin HFA".
CA_KEEP_UPPER = {"HFA", "ODT", "HCT", "HCTZ", "EC", "ER", "XR", "XL", "SR", "CR", "LA", "DS", "PM",
                 "AM", "MR", "IR", "CD", "LP", "ES", "XC", "OD", "II", "III", "IV", "HP", "MAX"}
PAREN_ANY = re.compile(r"\s*\([^)]*\)")


def _dpd_rows(text: str, cols: list[str]):
    for row in csv.reader(io.StringIO(text)):
        if not row:
            continue
        yield {c: (row[i].strip() if i < len(row) else "") for i, c in enumerate(cols)}


def ca_title(name: str) -> str:
    """DPD names are upper case: "APO-ATORVASTATIN" -> "Apo-Atorvastatin", "ADDERALL XR" ->
    "Adderall XR". Mixed-case names are left alone."""
    if not name.isupper():
        return name

    def word(w: str) -> str:
        if w in CA_KEEP_UPPER or (len(w) <= 3 and w.isalpha() and not re.search(r"[AEIOUY]", w)):
            return w
        return w[:1] + w[1:].lower()

    return re.sub(r"[A-ZÀ-Ý][A-ZÀ-Ý']*", lambda m: word(m.group(0)), name)


def _ca_clean(name: str) -> str:
    name = PAREN_ANY.sub("", name or "")
    name = GB_STRENGTH.sub("", name).strip(" ,;-")
    name = re.sub(r"-\d.*$", "", name)  # "ATORVASTATIN-10" -> "ATORVASTATIN"
    if not name[:1].isalpha():
        return ""  # "0.9% SODIUM CHLORIDE ...", "*SARSCOV2 ..." are not names anyone types
    name = re.sub(r"\s+(NO|N[O°]\.?)$", "", name, flags=re.IGNORECASE)  # "... NO 3" -> "..."
    return ca_title(name.strip(" ,;-"))


def _is_house_generic(name: str, substance: str | None) -> bool:
    """"Apo-Atorvastatin", "Sandoz Atorvastatin", "Teva-Atorvastatin": a manufacturer tag in front
    of the substance. The plain substance is listed on its own, so these only crowd the list."""
    if not substance:
        return False
    n, sub = name.casefold(), substance.casefold()
    if n == sub:
        return False
    # "<tag>-<substance>[ <form words>]" or "<tag> <substance>[ ...]", tag one short word.
    m = re.match(r"([^\s-]{1,8})[\s-]+(.*)$", n)
    return bool(m) and m.group(2).startswith(sub)


def ca_pairs_from_texts(drug: str, status: str, ingred: str, pills: set | None = None):
    """Human products whose current status is MARKETED: the brand name (EN and, when it differs,
    FR) with its single active ingredient, plus that ingredient as a name of its own."""
    marketed = {r["DRUG_CODE"] for r in _dpd_rows(status, DPD_STATUS_COLS)
                if r["CURRENT_STATUS_FLAG"].upper() == "Y" and r["STATUS"].upper() == "MARKETED"}
    ingredients: dict[str, list[str]] = {}
    strengths: dict[str, str] = {}
    for r in _dpd_rows(ingred, DPD_INGRED_COLS):
        ing = PAREN_ANY.sub("", r["INGREDIENT"]).strip()
        if ing:
            ingredients.setdefault(r["DRUG_CODE"], []).append(ing)
            strengths[r["DRUG_CODE"]] = f'{r["STRENGTH"]} {r["STRENGTH_UNIT"]}'
    seen_generic = set()
    for r in _dpd_rows(drug, DPD_DRUG_COLS):
        code = r["DRUG_CODE"]
        if code not in marketed or r["CLASS"].casefold() != "human":
            continue
        ings = sorted(set(ingredients.get(code, [])))
        substance = ca_title(ings[0]) if len(ings) == 1 else None
        if substance and not substance[:1].isalpha():
            substance = None
        mark_pill(pills, [substance, _ca_clean(r["BRAND_NAME"]), _ca_clean(r["BRAND_NAME_F"])],
                  substances=ings, strength=strengths.get(code, ""))
        if substance and substance.casefold() not in seen_generic:
            seen_generic.add(substance.casefold())
            yield substance, None
        for raw in (r["BRAND_NAME"], r["BRAND_NAME_F"]):
            name = _ca_clean(raw)
            if len(name) < 2 or _is_house_generic(name, substance):
                continue
            yield name, substance


def ca_pairs(zip_bytes: bytes, pills: set | None = None):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        def read(base: str) -> str:
            hits = [n for n in z.namelist() if n.rsplit("/", 1)[-1].lower() == base]
            if not hits:
                raise SystemExit(f"DPD-zip mangler {base}: {z.namelist()}")
            return z.read(hits[0]).decode("utf-8-sig", errors="replace")
        yield from ca_pairs_from_texts(read("drug.txt"), read("status.txt"), read("ingred.txt"), pills)


# --- Irland (HPRA) ------------------------------------------------------------------------------

# Product names carry strength and form: "Abacavir/Lamivudine Viatris 600 mg/300 mg film-coated
# tablets", "A.Vogel Uva-ursi & Echinacea Cystitis oral drops". Cut at the first dose-form word.
IE_FORM = re.compile(
    r"\s+(film[- ]coated|gastro[- ]resistant|prolonged[- ]release|modified[- ]release|"
    r"orodispersible|effervescent|chewable|dispersible|soluble|hard|soft|"
    r"tablets?|capsules?|caplets?|oral|cream|ointment|gel|solution|suspension|syrup|emulsion|"
    r"powder|granules|concentrate|injection|infusion|eye|ear|nasal|cutaneous|transdermal|"
    r"inhalation|inhaler|pressurised|vaginal|rectal|suppositor(y|ies)|pessar(y|ies)|patch(es)?|"
    r"lozenges?|pastilles?|spray|drops|medicated|lotion|shampoo|mouthwash|kit|"
    r"for|in|pre-filled|prefilled)\b.*$",
    re.IGNORECASE)


IE_SALT = {"hydrochloride", "hydrobromide", "sodium", "potassium", "calcium", "magnesium",
           "sulfate", "sulphate", "maleate", "mesilate", "mesylate", "dimesylate", "besilate",
           "besylate", "tartrate", "citrate", "phosphate", "fumarate", "succinate", "acetate",
           "bromide", "propionate", "dipropionate", "valerate", "furoate", "hyclate", "trihydrate",
           "dihydrate", "monohydrate", "hemihydrate", "sesquihydrate", "anhydrous", "hcl", "as"}


def ie_generic(substance: str) -> str:
    """"Atorvastatin calcium trihydrate" -> "Atorvastatin"; "Sodium chloride" stays."""
    words = PAREN_ANY.sub("", substance).split()
    while len(words) > 1 and words[-1].casefold() in IE_SALT:
        words.pop()
    while len(words) > 1 and words[0].casefold() in {"anhydrous", "hydrated"}:
        words.pop(0)
    g = " ".join(words)
    return g[:1].upper() + g[1:]


def ie_clean(name: str) -> str:
    name = GB_STRENGTH.sub("", (name or "").strip()).strip(" ,;-")
    cut = IE_FORM.sub("", name).strip(" ,;-")
    if len(cut) >= 2:
        name = cut
    if not name[:1].isalpha():
        return ""
    return ca_title(name)  # "ABASAGLAR" -> "Abasaglar"; mixed case left alone


def ie_pairs_from_xml(stream, pills: set | None = None):
    """HPRA's authorised human medicines. Kept: MarketInfo "Marketed" or "Unknown" (centrally
    authorised EU products are mostly "Unknown"); "Not marketed" is left out. A generic named after
    its substance plus a company ("Atorvastatin Teva") collapses to the substance."""
    seen_generic = set()
    for _, elem in iterparse(stream, events=("end",)):
        if _local(elem.tag) != "Product":
            continue
        fields = {}
        subs = []
        for c in elem.iter():
            t = _local(c.tag)
            if t == "ActiveSubstance" and (c.text or "").strip():
                subs.append(c.text.strip())
            elif t in ("ProductName", "MarketInfo", "RegistrationStatus") and t not in fields:
                fields[t] = (c.text or "").strip()
        elem.clear()
        if fields.get("MarketInfo", "").casefold() == "not marketed":
            continue
        if fields.get("RegistrationStatus") and fields["RegistrationStatus"] not in ("AU", "TP"):
            continue  # AU authorised, TP transfer pending; anything else (WI withdrawn ...) out
        substance = subs[0] if len(set(s.casefold() for s in subs)) == 1 else None
        generic = ie_generic(substance) if substance else None
        mark_pill(pills, [generic, ie_clean(fields.get("ProductName", ""))], substances=subs,
                  strength=fields.get("ProductName", ""))
        if generic and generic[:1].isalpha() and generic.casefold() not in seen_generic:
            seen_generic.add(generic.casefold())
            yield generic, None
        name = ie_clean(fields.get("ProductName", ""))
        if len(name) < 2:
            continue
        if generic and name.casefold().startswith(generic.casefold()):
            continue  # "Atorvastatin Teva" — the substance stands on its own
        yield name, generic


def ie_pairs(xml_bytes: bytes, pills: set | None = None):
    yield from ie_pairs_from_xml(io.BytesIO(xml_bytes), pills)


# --- Frankrig (BDPM) ----------------------------------------------------------------------------

# Salt and hydrate words in French substance names: "ATORVASTATINE CALCIQUE TRIHYDRATÉE" ->
# "Atorvastatine", "CHLORHYDRATE DE MÉTHYLPHÉNIDATE" -> "Méthylphénidate".
FR_SALT = {"calcique", "sodique", "potassique", "magnésien", "magnesien", "monosodique",
           "disodique", "trihydraté", "trihydrate", "trihydratée", "dihydraté", "dihydratée",
           "monohydraté", "monohydratée", "hémihydraté", "hemihydrate", "sesquihydraté",
           "anhydre", "base", "(forme", "sel", "hydraté", "hydratée"}
FR_SALT_PREFIX = re.compile(r"^(chlorhydrate|bromhydrate|sulfate|maléate|maleate|mésilate|mesilate|"
                            r"bésilate|besilate|tartrate|citrate|phosphate|fumarate|succinate|"
                            r"acétate|acetate|dimésilate|dimesilate|hyclate|valérate|propionate|"
                            r"dipropionate|furoate|chlorure|bromure)\s+(de\s+|d')", re.IGNORECASE)


def fr_generic(substance: str) -> str:
    s = PAREN_ANY.sub("", substance or "").strip()
    s = FR_SALT_PREFIX.sub("", s)
    words = s.split()
    while len(words) > 1 and words[-1].casefold() in FR_SALT:
        words.pop()
    g = " ".join(words)
    g = g.lower()
    return g[:1].upper() + g[1:]


def _bdpm_rows(text: str):
    for line in text.splitlines():
        if line.strip():
            yield [c.strip() for c in line.split("\t")]


def fr_pairs_from_texts(cis: str, compo: str, pills: set | None = None):
    """Medicines with an active authorisation that are marketed ("Commercialisée"). The name is the
    part of the denomination before the strength and the comma: "DOLIPRANE 1000 mg, comprimé" ->
    "Doliprane". Homeopathic dilutions are left out. Generics named after their substance plus a
    lab ("PARACETAMOL BIOGARAN") collapse to the substance."""
    subs: dict[str, dict[str, list[str]]] = {}
    doses: dict[str, str] = {}
    for r in _bdpm_rows(compo):
        if len(r) < 7 or not r[3]:
            continue
        kind = r[6].upper()  # SA active substance, FT therapeutic fraction (preferred)
        subs.setdefault(r[0], {}).setdefault(kind, []).append(r[3])
        doses[r[0]] = r[4]
    seen_generic = set()
    for r in _bdpm_rows(cis):
        if len(r) < 7:
            continue
        code, denom, statut, etat = r[0], r[1], r[4], r[6]
        if "active" not in statut.casefold() or etat.casefold() != "commercialisée":
            continue
        if "dilution" in denom.casefold():
            continue  # homeopathy: "ARNICA MONTANA BOIRON, degré de dilution compris entre ..."
        comp = subs.get(code, {})
        names = sorted({fr_generic(x) for x in (comp.get("FT") or comp.get("SA") or [])})
        generic = names[0] if len(names) == 1 else None
        if generic and generic[:1].isalpha() and generic.casefold() not in seen_generic:
            seen_generic.add(generic.casefold())
            yield generic, None
        name = denom.split(",", 1)[0]
        name = GB_STRENGTH.sub("", name).strip(" ,;-")
        if not name[:1].isalpha():
            continue
        name = ca_title(name)
        mark_pill(pills, [generic, name], substances=names, strength=doses.get(code, ""))
        if generic and name.casefold().startswith(generic.casefold()):
            continue
        if generic and _fold_ascii(name).startswith(_fold_ascii(generic)):
            continue  # "Paracetamol Biogaran" vs "Paracétamol"
        yield name, generic


def _fold_ascii(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.casefold()) if not unicodedata.combining(c))


def _decode_bdpm(b: bytes) -> str:
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252", errors="replace")


# --- Italien (AIFA) -----------------------------------------------------------------------------

IT_SALT = {"cloridrato", "bromidrato", "sodico", "sodio", "potassico", "potassio", "calcio", "calcico",
           "magnesio", "solfato", "maleato", "mesilato", "dimesilato", "besilato", "tartrato", "citrato",
           "fosfato", "fumarato", "succinato", "acetato", "bromuro", "propionato", "dipropionato",
           "valerato", "furoato", "iclato", "idrato", "monoidrato", "diidrato", "triidrato", "emiidrato",
           "sesquiidrato", "anidro", "sale", "di", "ialuronato"}


def it_generic(substance: str) -> str:
    """"ATORVASTATINA CALCIO TRIIDRATO" -> "Atorvastatina"; "SODIO CLORURO" stays."""
    words = PAREN_ANY.sub("", substance or "").split()
    while len(words) > 1 and words[-1].casefold() in IT_SALT:
        words.pop()
    g = " ".join(words).lower()
    return g[:1].upper() + g[1:]


def it_pairs_from_text(text: str, pills: set | None = None):
    """AIFA's register of medicine packs ("Anagrafica"): products with STATO_AMMINISTRATIVO
    "Autorizzata". Name = DENOMINAZIONE (title-cased), substance = PA_ASSOCIATI when it is one
    substance. Generics named after the substance plus a company ("ATORVASTATINA DOC") collapse
    to the substance."""
    seen_generic = set()
    seen_name = set()
    for r in csv.DictReader(io.StringIO(text), delimiter=";"):
        if (r.get("STATO_AMMINISTRATIVO") or "").strip().casefold() != "autorizzata":
            continue
        denom = (r.get("DENOMINAZIONE") or "").strip()
        pa = (r.get("PA_ASSOCIATI") or "").strip()
        key = (denom, pa)
        if key in seen_name:
            continue  # one row per pack; the name repeats
        seen_name.add(key)
        single = pa and "/" not in pa and pa.upper() not in ("N.D.", "ND")
        generic = it_generic(pa) if single else None
        mark_pill(pills, [generic, _ca_clean(denom)], atc=r.get("CODICE_ATC") or "", substances=[pa])
        if generic and generic[:1].isalpha() and generic.casefold() not in seen_generic:
            seen_generic.add(generic.casefold())
            yield generic, None
        name = _ca_clean(denom)
        if len(name) < 2:
            continue
        if generic and (_fold_ascii(name).startswith(_fold_ascii(generic))
                        or _is_house_generic(name, generic)):
            continue
        yield name, generic


# --- Spanien (AEMPS Nomenclátor de prescripción) -----------------------------------------------

ES_SALT = {"hidrocloruro", "clorhidrato", "bromhidrato", "sodico", "sódico", "sodica", "sódica", "sodio",
           "potasico", "potásico", "potasio", "calcico", "cálcico", "calcica", "cálcica", "calcio",
           "magnesico", "magnésico", "magnesio", "sulfato", "maleato", "mesilato", "dimesilato",
           "besilato", "tartrato", "citrato", "fosfato", "fumarato", "succinato", "acetato", "bromuro",
           "propionato", "dipropionato", "valerato", "furoato", "hiclato", "hidrato", "monohidrato",
           "dihidrato", "trihidrato", "hemihidrato", "sesquihidrato", "anhidro", "anhidra"}
ES_FORM = re.compile(r"\s+(comprimidos?|c[aá]psulas?|soluci[oó]n|suspensi[oó]n|polvo|granulado|jarabe|"
                     r"crema|pomada|gel|parches?|supositorios?|colirio|gotas|inhalador|aerosol|"
                     r"inyectable|sobres?|efg|recubiertos?|bucodispersables?|masticables?|"
                     r"efervescentes?|de|con|para|en)\b.*$", re.IGNORECASE)


def es_generic(substance: str) -> str:
    """"ATORVASTATINA CALCICA TRIHIDRATO" -> "Atorvastatina"; "CLORURO SODICO" stays."""
    words = PAREN_ANY.sub("", substance or "").split()
    while len(words) > 1 and words[-1].casefold() in ES_SALT:
        words.pop()
    g = " ".join(words).lower()
    return g[:1].upper() + g[1:]


def es_clean(name: str) -> str:
    name = GB_STRENGTH.sub("", (name or "").strip()).strip(" ,;-/")
    cut = ES_FORM.sub("", name).strip(" ,;-/")
    if len(cut) >= 2:
        name = cut
    if not name[:1].isalpha():
        return ""
    return ca_title(name)


def es_pairs_from_files(presc_stream, pa_stream, pills: set | None = None):
    """Medicines that are authorised (cod_sitreg 1) and marketed (sw_comercializado 1). The name is
    des_nomco up to the strength or dose form: "CONCERTA 27 mg COMPRIMIDOS ..." -> "Concerta".
    Generics (sw_generico 1, "EFG") collapse to their single active substance."""
    substances = {}
    for rec in _records(pa_stream, "principiosactivos"):
        if rec.get("nroprincipioactivo") and rec.get("principioactivo"):
            substances[rec["nroprincipioactivo"]] = rec["principioactivo"]
    seen_generic = set()
    seen = set()
    for _, elem in iterparse(presc_stream, events=("end",)):
        if _local(elem.tag) != "prescription":
            continue
        f = {}
        pas = []
        for c in elem.iter():
            t = _local(c.tag)
            if t == "cod_principio_activo":
                pas.append((c.text or "").strip())
            elif t in ("des_nomco", "sw_comercializado", "cod_sitreg", "sw_generico") and t not in f:
                f[t] = (c.text or "").strip()
        elem.clear()
        if f.get("cod_sitreg") != "1" or f.get("sw_comercializado") != "1":
            continue
        pas = sorted(set(pas))
        generic = es_generic(substances[pas[0]]) if len(pas) == 1 and pas[0] in substances else None
        if generic and generic[:1].isalpha() and generic.casefold() not in seen_generic:
            seen_generic.add(generic.casefold())
            yield generic, None
        mark_pill(pills, [generic, es_clean(f.get("des_nomco", ""))],
                  substances=[substances.get(p, "") for p in pas], strength=f.get("des_nomco", ""))
        if f.get("sw_generico") == "1" and generic:
            continue  # "ATORVASTATINA CINFA 20 mg ... EFG"
        name = es_clean(f.get("des_nomco", ""))
        if len(name) < 2 or (name, generic) in seen:
            continue
        seen.add((name, generic))
        if generic and (_fold_ascii(name).startswith(_fold_ascii(generic))
                        or _is_house_generic(name, generic)):
            continue
        yield name, generic


def es_pairs(zip_bytes: bytes, pills: set | None = None):
    z = zipfile.ZipFile(io.BytesIO(zip_bytes))
    with z.open("DICCIONARIO_PRINCIPIOS_ACTIVOS.xml") as pa:
        pa_bytes = pa.read()
    with z.open("Prescripcion.xml") as presc:
        yield from es_pairs_from_files(presc, io.BytesIO(pa_bytes), pills)


# --- Australien (PBS) ---------------------------------------------------------------------------
# Permission from PBS (HPP Support, 14/12 2026): reuse incl. commercial, credit PBS.gov.au, no
# implied endorsement. See docs/licenser/. Only PBS-subsidised medicines (no over-the-counter).

def au_pairs_from_csv(text: str, pills: set | None = None):
    """PBS items for one schedule: drug_name (substance) and brand_name. A brand that is the
    substance plus a company ("APO-Atorvastatin", "Atorvastatin Sandoz") collapses to it."""
    seen_generic = set()
    seen = set()
    for r in csv.DictReader(io.StringIO(text)):
        drug = (r.get("drug_name") or "").strip()
        brand = (r.get("brand_name") or "").strip()
        single = drug and not re.search(r"\b(with|and)\b|,|\+|&", drug, re.IGNORECASE)
        generic = nz_generic(drug) if single else None
        mark_pill(pills, [generic, _ca_clean(brand)], substances=[drug], strength=r.get("li_form") or "")
        if generic and generic[:1].isalpha() and generic.casefold() not in seen_generic:
            seen_generic.add(generic.casefold())
            yield generic, None
        name = _ca_clean(brand)
        if len(name) < 2 or (name, generic) in seen:
            continue
        seen.add((name, generic))
        if generic and (_fold_ascii(name).startswith(_fold_ascii(generic))
                        or _is_house_generic(name, generic)):
            continue
        yield name, generic


def au_items_csv(session) -> str:
    import os
    import time
    headers = {**UA, "Subscription-Key": os.environ.get("PBS_API_KEY") or PBS_PUBLIC_KEY}
    r = session.get(f"{PBS_API}/schedules?limit=1", headers=headers, timeout=60)
    r.raise_for_status()
    code = r.json()["data"][0]["schedule_code"]
    print(f"PBS-skema {code}", file=sys.stderr)
    time.sleep(21)  # the public API allows one request per 20 seconds
    r = session.get(f"{PBS_API}/items?schedule_code={code}&limit=100000",
                    headers={**headers, "Accept": "text/csv"}, timeout=300)
    r.raise_for_status()
    return r.content.decode("utf-8-sig")


# --- Polen (Rejestr Produktów Leczniczych) ------------------------------------------------------

PL_SALT = {"hydrochloridum", "hydrobromidum", "natricum", "kalicum", "calcicum", "magnesicum",
           "sulfas", "maleas", "mesilas", "dimesylas", "besilas", "tartras", "citras", "phosphas",
           "fumaras", "succinas", "acetas", "bromidum", "propionas", "dipropionas", "valeras",
           "furoas", "hyclas", "trihydricum", "dihydricum", "monohydricum", "hemihydricum",
           "anhydricum", "hydrochloridi", "natrii", "kalii", "calcii", "magnesii"}
PL_STRENGTH = re.compile(r"(\s+(\d[\d,.]*\s*(mg|mcg|µg|g|ml|j\.?m\.?|%|iu|mikrogram\w*|miligram\w*)?(/\S+)?|forte|mite))+$",
                         re.IGNORECASE)


def pl_generic(latin: str) -> str:
    """"Methylphenidati hydrochloridum" -> "Methylphenidatum"; "Atorvastatinum calcicum" ->
    "Atorvastatinum" (the Latin INN Polish packs print)."""
    words = PAREN_ANY.sub("", latin).split()
    while len(words) > 1 and words[-1].casefold() in PL_SALT:
        words.pop()
    if len(words) == 1 and words[0].endswith("i") and len(words[0]) > 5:
        words[0] = words[0][:-1] + "um"  # genitive left behind by a salt word
    g = " ".join(words)
    return g[:1].upper() + g[1:]


def pl_clean(name: str) -> str:
    """"Medikinet 10 mg" -> "Medikinet"; "Sortis 20" -> "Sortis"; "Euthyrox N 25" -> "Euthyrox N"."""
    name = re.sub(r"\s+", " ", name or "").strip(" ,;-")
    name = PL_STRENGTH.sub("", name).strip(" ,;-")
    if not name[:1].isalpha():
        return ""
    return ca_title(name)


def _latin_stem(g: str) -> str:
    f = _fold_ascii(g)
    return f[:-2] if f.endswith("um") else f


def pl_pairs_from_text(text: str, today: str | None = None, pills: set | None = None):
    """Human medicinal products whose authorisation is open-ended ("Bezterminowe"), unknown or
    not yet expired. Parallel imports (IR) are the same brands and collapse by name. A name that
    is the substance plus a company ("Atorvastatin Teva") collapses to the substance's word."""
    today = today or date.today().isoformat()
    rows = csv.reader(io.StringIO(text), delimiter=";")
    head = next(rows)
    ix = {c: i for i, c in enumerate(head)}
    need = ["Nazwa Produktu Leczniczego", "Nazwa powszechnie stosowana", "Rodzaj preparatu", "Ważność pozwolenia"]
    if any(c not in ix for c in need):
        raise SystemExit(f"pl: kolonner mangler: {[c for c in need if c not in ix]}")
    for r in rows:
        if len(r) < len(head) or r[ix["Rodzaj preparatu"]] != "Ludzki":
            continue
        valid = r[ix["Ważność pozwolenia"]].strip()
        if valid and valid != "Bezterminowe" and valid < today:
            continue
        name = pl_clean(r[ix["Nazwa Produktu Leczniczego"]])
        if len(name) < 2:
            continue
        latin = r[ix["Nazwa powszechnie stosowana"]].strip()
        generic = pl_generic(latin) if latin and "+" not in latin else None
        mark_pill(pills, [name, re.split(r"[\s-]", name)[0] if generic else None], substances=[latin],
                  strength=r[ix["Moc"]] if "Moc" in ix else "")
        if generic:
            stem = _latin_stem(generic)
            first = re.split(r"[\s-]", name)[0]
            if len(stem) >= 5 and _fold_ascii(first).startswith(stem[:len(stem) - 1]):
                yield first, None  # "Atorvastatin Teva" -> "Atorvastatin"
                continue
        yield name, generic


# --- Schweiz (Swissmedic OGD) --------------------------------------------------------------------

CH_STRENGTH = re.compile(r"\s+\d[\d'.,]*\s*(mg|µg|mcg|g|ml|i\.?e\.?|ie|%)(/\S+)?\b.*$", re.IGNORECASE)


def ch_clean(name: str) -> str:
    """"Concerta, Retardtabletten" -> "Concerta"; "Paracetamol-Mepha 500 mg, Filmtabletten" ->
    "Paracetamol-Mepha"; "Microgynon 30, Dragées" -> "Microgynon 30"."""
    name = (name or "").split(", ")[0]
    name = CH_STRENGTH.sub("", re.sub(r"\s+", " ", name)).strip(" ,;-")
    return name if name[:1].isalpha() else ""


def ch_pairs_from_zip(zip_bytes: bytes, pills: set | None = None):
    """Authorised (status Z) human medicines (HAM) from Swissmedic's open data. The substance is
    the ATC level-5 description (English INN), left out for combinations."""
    z = zipfile.ZipFile(io.BytesIO(zip_bytes))

    def records(member, tag):
        for _, el in ElementTree.iterparse(io.BytesIO(z.read(member))):
            if _local(el.tag) == tag:
                yield {_local(c.tag): (c.text or "").strip() for c in el}
                el.clear()

    atc = {}
    for a in records("OGD-ATC-Codes.XML", "ATC"):
        code, desc = a.get("ATC_CODE", ""), a.get("ATC_INDIKATIONS_BESCHREIBUNG", "")
        if len(code) == 7 and desc and not re.search(r"combination|\band\b|,", desc, re.IGNORECASE):
            atc[code] = ie_generic(desc.lower())
    seen_generic = set()
    for p in records("OGD-Praeparate.XML", "PRAEPARAT"):
        if p.get("VERWENDUNG") != "HAM" or p.get("ZULASSUNGSSTATUS") != "Z":
            continue
        name = ch_clean(p.get("PRAEPARATENAME", ""))
        if len(name) < 2:
            continue
        generic = atc.get(p.get("ATC_CODE", ""))
        mark_pill(pills, [name], atc=p.get("ATC_CODE", ""))
        if generic:
            stem = _fold_ascii(generic)
            first = re.split(r"[\s-]", name)[0]
            ff = _fold_ascii(first)
            if len(ff) >= 5 and stem.startswith(ff[:len(ff) - 1]) and len(ff) >= len(stem) - 2:
                mark_pill(pills, [first], atc=p.get("ATC_CODE", ""))
                if ff not in seen_generic:  # "Methylphenidat Sandoz" -> "Methylphenidat"
                    seen_generic.add(ff)
                    yield first, None
                continue
        yield name, generic


# --- Tjekkiet (SÚKL, databáze léčivých přípravků DLP) -------------------------------------------

CZ_SALT = {"hydrochlorid", "hydrobromid", "vápenatá", "sodná", "draselná", "hořečnatá", "sůl", "soli",
           "trihydrát", "dihydrát", "monohydrát", "hemihydrát", "seskvihydrát", "bezvodý", "bezvodá",
           "maleinan", "mesilát", "dimesylát", "besilát", "tartarát", "citrát", "fosfát", "fumarát",
           "sukcinát", "acetát", "sulfát", "bromid", "propionát", "dipropionát", "valerát", "furoát"}


def cz_generic(name: str) -> str:
    """"METHYLFENIDÁT-HYDROCHLORID" -> "Methylfenidát"; "ATORVASTATIN VÁPENATÁ SŮL TRIHYDRÁT" ->
    "Atorvastatin"; "LEVOTHYROXIN SODNÁ SŮL" -> "Levothyroxin"."""
    words = PAREN_ANY.sub("", name).lower().split()
    if words and "-" in words[-1]:
        head, _, tail = words[-1].rpartition("-")
        if tail in CZ_SALT:
            words[-1] = head
    while len(words) > 1 and words[-1] in CZ_SALT:
        words.pop()
    g = " ".join(words)
    return g[:1].upper() + g[1:]


def cz_title(name: str) -> str:
    """"PARALEN GRIP CHŘIPKA A BOLEST" -> "Paralen Grip Chřipka A Bolest" (diacritics too)."""
    if not name.isupper():
        return name

    def word(m):
        w = m.group(0)
        if w in CA_KEEP_UPPER or (len(w) <= 3 and not re.search(r"[AEIOUYÁÉĚÍÓÚŮÝ]", w)):
            return w
        return w[:1] + w[1:].lower()

    return re.sub(r"[^\W\d_]+", word, name)


def cz_pairs_from_zip(zip_bytes: bytes, pills: set | None = None):
    """Registered (REG "R") products with at least one pack supplied lately (DODAVKY "1"). The
    substance is the Czech name of the single active substance; combinations get none."""
    z = zipfile.ZipFile(io.BytesIO(zip_bytes))

    def rows(suffix):
        member = next((n for n in z.namelist() if n.lower().endswith(suffix)), None)
        if member is None:
            raise SystemExit(f"cz: {suffix} mangler i DLP-filen")
        return csv.DictReader(io.StringIO(z.read(member).decode("cp1250", errors="replace")), delimiter=";")

    latky = {}
    english = {}  # every substance in English, also in combinations
    homeopathic = set()
    for r in rows("dlp_lecivelatky.csv"):
        cz, en = (r.get("NAZEV") or "").strip(), (r.get("NAZEV_EN") or "").strip()
        if "homeopath" in (cz + en + (r.get("NAZEV_INN") or "")).casefold():
            homeopathic.add(r["KOD_LATKY"])
        english[r["KOD_LATKY"]] = en or cz
        # One-word Czech names read best ("PARACETAMOL", "METHYLFENIDÁT-HYDROCHLORID"); salts in
        # Czech are genitive phrases ("sodná sůl levothyroxinu"), so use the English INN for those.
        if cz and len(cz.split()) == 1:
            latky[r["KOD_LATKY"]] = cz_generic(cz)
        elif en:
            latky[r["KOD_LATKY"]] = ie_generic(en.lower())
    active: dict[str, set] = {}
    for r in rows("dlp_slozeni.csv"):
        if r.get("S") == "L":
            active.setdefault(r["KOD_SUKL"], set()).add(r["KOD_LATKY"])
    seen = set()
    seen_generic = set()
    for r in rows("dlp_lecivepripravky.csv"):
        if r.get("REG") != "R" or r.get("DODAVKY") != "1":
            continue
        subs = active.get(r["KOD_SUKL"], set())
        if subs & homeopathic:
            continue
        name = cz_title(re.sub(r"\s+", " ", r.get("NAZEV") or "").strip())
        if len(name) < 2 or not name[:1].isalpha():
            continue
        generic = (latky.get(next(iter(subs))) or None) if len(subs) == 1 else None
        mark_pill(pills, [generic, name], substances=[english.get(x, "") for x in subs], strength=r.get("SILA") or "")
        if (name, generic) in seen:
            continue
        seen.add((name, generic))
        if generic and (_fold_ascii(name).startswith(_fold_ascii(generic)) or _is_house_generic(name, generic)):
            if generic.casefold() not in seen_generic:  # "Atorvastatin Ratiopharm GmbH" -> "Atorvastatin"
                seen_generic.add(generic.casefold())
                yield generic, None
            continue
        yield name, generic


def latest_dlp_url(session) -> str:
    r = session.get(SUKL_DLP_PAGE, headers=UA, timeout=60)
    r.raise_for_status()
    found = sorted(set(re.findall(r'(/soubory/SOD(\d{8})/DLP\2\.zip)', r.text)), key=lambda m: m[1])
    if not found:
        raise SystemExit("cz: fandt ingen DLP-fil på SÚKL's side.")
    return "https://opendata.sukl.gov.cz" + found[-1][0]


# --- Holland (CBG-MEB, Geneesmiddeleninformatiebank) ---------------------------------------------

def nl_clean(name: str) -> str:
    """"Concerta 18 mg, tabletten met verlengde afgifte" -> "Concerta"; "Xylocaine 50 mg/g Zalf,
    hydrofiele zalf" -> "Xylocaine"; "Yasmin, filmomhulde tabletten" -> "Yasmin"."""
    name = re.sub(r"\s+", " ", (name or "").split(", ")[0]).strip()
    name = GB_STRENGTH.sub("", name).strip(" ,;-")
    return name if name[:1].isalpha() else ""


def nl_pairs_from_text(text: str, pills: set | None = None):
    """CBG's metadata.csv (pipe-separated): every product registered in the Netherlands, also the
    centrally authorised ones (EU/). Homeopathic registrations (RVH) are left out. The substance is
    the English ATC name when the product has one active substance. A name that is the substance
    plus a company ("Atorvastatine Sandoz") collapses to the Dutch substance word."""
    rows = csv.DictReader(io.StringIO(text), delimiter="|")
    need = ["SOORT", "PRODUCTNAAM", "ATC", "WERKZAMESTOFFEN"]
    if rows.fieldnames is None or any(c not in rows.fieldnames for c in need):
        raise SystemExit(f"nl: kolonner mangler: {rows.fieldnames}")
    seen_generic = set()
    for r in rows:
        if (r.get("SOORT") or "").strip().upper().startswith("RVH"):
            continue
        name = nl_clean(r.get("PRODUCTNAAM") or "")
        if len(name) < 2:
            continue
        atc = (r.get("ATC") or "").strip()
        werk = (r.get("WERKZAMESTOFFEN") or "").strip()
        mark_pill(pills, [name], atc=atc)
        generic = None
        m = re.match(r"([A-Z]\d\d[A-Z]{2}\d\d)\s*-\s*(.+)$", atc)
        if m and werk and "#" not in werk and not re.search(r"combination|\band\b|,", m.group(2), re.IGNORECASE):
            generic = ie_generic(m.group(2).lower())
        if generic:
            first = re.split(r"[\s-]", name)[0]
            ff, stem = _fold_ascii(first), _fold_ascii(generic)
            if len(ff) >= 5 and (ff.startswith(stem) or stem.startswith(ff[:len(ff) - 1])) and len(ff) >= len(stem) - 2:
                mark_pill(pills, [first], atc=atc)
                if ff not in seen_generic:  # "Atorvastatine Sandoz" -> "Atorvastatine"
                    seen_generic.add(ff)
                    yield first, None
                continue
        yield name, generic


# --- Singapore (HSA, data.gov.sg) ----------------------------------------------------------------

SG_FORM = re.compile(r"\s+(extended|prolonged|modified|sustained|controlled|delayed)[- ]release\b.*$",
                     re.IGNORECASE)
SG_EQV = re.compile(r"\s+(eqv\.?|equivalent|equiv\.?)\b.*$", re.IGNORECASE)


def sg_generic(ingredient: str) -> str | None:
    """"Methylphenidate 31.13mg eqv Methylphenidate HCl" -> "Methylphenidate";
    "ATORVASTATIN CALCIUM 21.70mg EQV ATORVASTATIN" -> "Atorvastatin"; combinations -> None."""
    if not ingredient or "&&" in ingredient:
        return None
    s = SG_EQV.sub("", ingredient)
    s = GB_STRENGTH.sub("", s).strip(" ,;-")
    if not s[:1].isalpha():
        return None
    return ie_generic(s.lower())


def sg_pairs_from_csv(text: str, pills: set | None = None):
    """HSA's register of therapeutic products. Product names carry form and strength in capitals
    ("CONCERTA EXTENDED-RELEASE TABLET 36 mg"); these are cut away."""
    for r in csv.DictReader(io.StringIO(text)):
        raw = SG_FORM.sub("", (r.get("Productname") or "").strip())
        name = ie_clean(raw)
        if len(name) < 2:
            continue
        generic = sg_generic(r.get("Activeingredients") or "")
        mark_pill(pills, [generic, name], atc=r.get("ATCCode") or "",
                  substances=(r.get("Activeingredients") or "").split("&&"))
        if generic and (_fold_ascii(name).startswith(_fold_ascii(generic))
                        or _is_house_generic(name, generic)):
            yield generic, None
            continue
        yield name, generic


def sg_csv(session) -> str:
    r = session.get(SG_DATASET, headers=UA, timeout=60)
    r.raise_for_status()
    url = r.json()["data"]["url"]
    print("Henter HSA-listen fra data.gov.sg", file=sys.stderr)
    return download(session, url).decode("utf-8-sig")


# --- New Zealand (Pharmac Pharmaceutical Schedule) ----------------------------------------------

NZ_RELEASE = re.compile(r"\s+(extended|modified|sustained|controlled|prolonged|delayed)[- ]release\b.*$",
                        re.IGNORECASE)


def nz_generic(chemical: str) -> str:
    """"Methylphenidate hydrochloride extended-release" -> "Methylphenidate";
    "Bendroflumethiazide [bendrofluazide]" -> "Bendroflumethiazide"."""
    c = re.sub(r"\s*\[[^\]]*\]", "", chemical)
    c = NZ_RELEASE.sub("", c).strip(" ,;-")
    return ie_generic(c)


def nz_pairs_from_xml(stream, pills: set | None = None):
    """Pharmac's Community Pharmaceutical Schedule (funded medicines): every chemical, plus each
    brand under it. The <Delisted> part is left out. A brand that is just the chemical with a
    company tag ("Apo-Atorvastatin") collapses to the chemical."""
    root = ElementTree.parse(stream).getroot()
    seen_generic = set()
    for section in root:
        if _local(section.tag) != "Section":
            continue  # Front, Delisted
        sname = next((c.text or "" for c in section if _local(c.tag) == "Name"), "")
        if "special food" in sname.casefold():
            continue  # enteral feeds and formulas, not medicines anyone sets a reminder for by name
        for chem in section.iter():
            if _local(chem.tag) != "Chemical":
                continue
            cname = next((c.text or "" for c in chem if _local(c.tag) == "Name"), "").strip()
            single = cname and not re.search(r"\b(with|and)\b|,|\+", cname, re.IGNORECASE)
            generic = nz_generic(cname) if single else None
            if generic and generic[:1].isalpha() and generic.casefold() not in seen_generic:
                seen_generic.add(generic.casefold())
                yield generic, None
            form = ""  # "Tab 350 mcg": the formulation the brands below belong to
            for brand in chem.iter():
                if _local(brand.tag) == "Formulation":
                    form = next((c.text or "" for c in brand if _local(c.tag) == "Name"), "")
                if _local(brand.tag) != "Brand":
                    continue
                bname = next((c.text or "" for c in brand if _local(c.tag) == "Name"), "")
                name = _ca_clean(bname)
                mark_pill(pills, [generic, name], substances=[cname], strength=form)
                if len(name) < 2:
                    continue
                if generic and (name.casefold() == generic.casefold()
                                or name.casefold().startswith(cname.casefold())
                                or _is_house_generic(name, generic)):
                    continue
                yield name, generic


def nz_pairs(xml_bytes: bytes, pills: set | None = None):
    yield from nz_pairs_from_xml(io.BytesIO(xml_bytes), pills)


def latest_pharmac_url(session) -> str:
    """Newest Schedule_<date>.xml whose date has started (Pharmac publishes ~a week ahead)."""
    today = date.today().isoformat()
    for year in (date.today().year, date.today().year - 1):
        r = session.get(f"{PHARMAC_ARCHIVE}{year}/", headers=UA, timeout=60)
        if r.status_code == 404:
            continue
        r.raise_for_status()
        dates = sorted(d for d in set(re.findall(r'href="(?:[^"]*/)?(\d{4}-\d{2}-\d{2})/?"', r.text)) if d <= today)
        if dates:
            d = dates[-1]
            return f"{PHARMAC_ARCHIVE}{year}/{d}/Schedule_{d}.xml"
        print(f"nz: {year}/ gav {r.status_code}, {len(r.text)} tegn: {r.text[:300]!r}", file=sys.stderr)
    raise SystemExit("nz: fandt ingen Pharmac-skemafil.")


def download(session, url: str, tries: int = 3) -> bytes:
    """GET with a short connect timeout and a few retries (government servers time out now and then)."""
    import time
    for attempt in range(1, tries + 1):
        try:
            r = session.get(url, headers=UA, timeout=(30, 600))
            r.raise_for_status()
            return r.content
        except Exception:  # noqa: BLE001 — retried, then re-raised
            if attempt == tries:
                raise
            time.sleep(30 * attempt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", required=True, choices=["dk", "no", "us", "gb", "ca", "ie", "fr", "nz", "it", "es", "au", "pl", "ch", "sg", "cz", "nl"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--medicinpriser", help="dk: path to medicinpriser.json.gz")
    ap.add_argument("--source-file", help="no/us/gb/ca: a local zip, ie/nz: a local XML, instead of downloading")
    ap.add_argument("--plain", action="store_true", help="write plain JSON (for the app bundle)")
    args = ap.parse_args()

    pills: set[str] = set()
    if args.country == "pl":
        import requests
        blob = (open(args.source_file, "rb").read() if args.source_file
                else (print(f"Henter {PL_RPL_CSV}", file=sys.stderr), download(requests.Session(), PL_RPL_CSV))[1])
        pairs = pl_pairs_from_text(blob.decode("utf-8-sig"), pills=pills)
    elif args.country == "ch":
        import requests
        blob = (open(args.source_file, "rb").read() if args.source_file
                else (print(f"Henter {SWISSMEDIC_OGD}", file=sys.stderr), download(requests.Session(), SWISSMEDIC_OGD))[1])
        pairs = ch_pairs_from_zip(blob, pills)
    elif args.country == "nl":
        import requests
        if args.source_file:
            blob = open(args.source_file, "rb").read()
        else:
            print(f"Henter {CBG_METADATA}", file=sys.stderr)
            blob = download(requests.Session(), CBG_METADATA)
        pairs = nl_pairs_from_text(_decode_bdpm(blob).lstrip("\ufeff"), pills)
    elif args.country == "cz":
        import requests
        if args.source_file:
            blob = open(args.source_file, "rb").read()
        else:
            sess = requests.Session()
            url = latest_dlp_url(sess)
            print(f"Henter {url}", file=sys.stderr)
            blob = download(sess, url)
        pairs = cz_pairs_from_zip(blob, pills)
    elif args.country == "sg":
        import requests
        text = (open(args.source_file, encoding="utf-8-sig").read() if args.source_file
                else sg_csv(requests.Session()))
        pairs = sg_pairs_from_csv(text, pills)
    elif args.country == "au":
        import requests
        text = (open(args.source_file, encoding="utf-8-sig").read() if args.source_file
                else au_items_csv(requests.Session()))
        pairs = au_pairs_from_csv(text, pills)
    elif args.country == "it":
        import requests
        if args.source_file:
            blob = open(args.source_file, "rb").read()
        else:
            print(f"Henter {AIFA_CONFEZIONI_URL}", file=sys.stderr)
            blob = download(requests.Session(), AIFA_CONFEZIONI_URL)
        pairs = it_pairs_from_text(_decode_bdpm(blob), pills)
    elif args.country == "fr":
        import requests
        s = requests.Session()
        texts = []
        for f in ("CIS_bdpm.txt", "CIS_COMPO_bdpm.txt"):
            print(f"Henter {BDPM_BASE}{f}", file=sys.stderr)
            texts.append(_decode_bdpm(download(s, BDPM_BASE + f)))
        pairs = fr_pairs_from_texts(*texts, pills)
    elif args.country == "dk":
        if not args.medicinpriser:
            raise SystemExit("--medicinpriser kræves for dk")
        pairs = dk_pairs(args.medicinpriser, pills)
    else:
        if args.source_file:
            blob = open(args.source_file, "rb").read()
        else:
            import requests
            s = requests.Session()
            if args.country == "gb":
                url = latest_dmd_url(s)
                print("Henter dm+d fra TRUD", file=sys.stderr)  # the URL may carry the key
            elif args.country == "es":
                url = AEMPS_PRESCRIPCION_URL
                print(f"Henter {url}", file=sys.stderr)
            elif args.country == "nz":
                url = latest_pharmac_url(s)
                print(f"Henter {url}", file=sys.stderr)
            elif args.country in ("ca", "ie"):
                url = DPD_MARKETED_URL if args.country == "ca" else HPRA_HUMAN_URL
                print(f"Henter {url}", file=sys.stderr)
            else:
                url = FEST_URL if args.country == "no" else latest_rxterms_url(s)
                print(f"Henter {url}", file=sys.stderr)
            try:
                blob = download(s, url)
            except Exception as e:  # noqa: BLE001 — the TRUD archive URL carries the key; never log it
                if args.country == "gb":
                    raise SystemExit(f"dm+d-download fejlede ({type(e).__name__}).") from None
                raise
        pairs = {"no": no_pairs, "us": us_pairs, "gb": gb_pairs, "ca": ca_pairs, "ie": ie_pairs,
                 "nz": nz_pairs, "es": es_pairs}[args.country](blob, pills)

    result = finalize(pairs, args.country, pills)
    raw = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    payload = raw if args.plain else gzip.compress(raw, mtime=0)
    if len(payload) > MAX_BYTES:
        raise SystemExit(f"{args.country}: {len(payload)} bytes > {MAX_BYTES}. Udgiver ikke.")
    with open(args.out, "wb") as f:
        f.write(payload)
    print(f"{args.country}: {len(result['names'])} navne, {sum(len(n) > 2 for n in result['names'])} p-piller, {len(payload)} bytes -> {args.out}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
