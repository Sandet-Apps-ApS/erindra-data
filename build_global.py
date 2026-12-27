"""Fælles navneliste til lande uden egen officiel liste.

Bygger én liste af de navne, der står i mindst to af de officielle landelister (internationale
mærker og generiske stoffer), og skriver den som names-<land>.json.gz for alle lande, der ikke har
en egen liste. Appen henter names-<land>.json.gz og kræver, at filens "country" er landets kode,
så hver kopi får sin egen kode. Får et land senere sin egen liste, kommer det på OWN og kopien
erstattes af den rigtige liste.

    python build_global.py --lists . --out-dir global/
"""
from __future__ import annotations

import argparse
import glob
import gzip
import json
import os
import sys
from datetime import date

import build_names as b

# Countries with their own official list (build_names.py). Never overwritten by the global list,
# also not when their own build failed this week (the previous file stays on the release).
OWN = ["dk", "no", "us", "gb", "ca", "ie", "fr", "nz", "it", "es", "au", "pl", "ch", "sg", "cz", "nl"]

# Spelling and substance are taken from the first list that has the name: English, mixed-case
# lists first (RxTerms writes brands in capitals, so the US comes last).
PRIORITY = ["gb", "ie", "au", "nz", "ca", "sg", "ch", "dk", "no", "nl", "it", "es", "fr", "pl", "cz", "us"]

# Every ISO 3166-1 alpha-2 code the app can resolve (NameListCountry.alpha2 in the app).
ALL_CODES = (
    "ad ae af ag ai al am ao aq ar as at au aw ax az ba bb bd be bf bg bh bi bj bl bm bn bo bq br bs "
    "bt bv bw by bz ca cc cd cf cg ch ci ck cl cm cn co cr cu cv cw cx cy cz de dj dk dm do dz ec ee "
    "eg eh er es et fi fj fk fm fo fr ga gb gd ge gf gg gh gi gl gm gn gp gq gr gs gt gu gw gy hk hm "
    "hn hr ht hu id ie il im in io iq ir is it je jm jo jp ke kg kh ki km kn kp kr kw ky kz la lb lc "
    "li lk lr ls lt lu lv ly ma mc md me mf mg mh mk ml mm mn mo mp mq mr ms mt mu mv mw mx my mz na "
    "nc ne nf ng ni nl no np nr nu nz om pa pe pf pg ph pk pl pm pn pr ps pt pw py qa re ro rs ru rw "
    "sa sb sc sd se sg sh si sj sk sl sm sn so sr ss st sv sx sy sz tc td tf tg th tj tk tl tm tn to "
    "tr tt tv tw tz ua ug um us uy uz va vc ve vg vi vn vu wf ws ye yt za zm zw "
).split()

MIN_COUNTRIES = 2
MIN_NAMES = 3000

SOURCE = ("Names compiled from public medicine registers: "
          "Lægemiddelstyrelsen (DK); DMP FEST, NLOD 2.0 (NO); "
          "U.S. National Library of Medicine (NLM), which does not endorse this app (US); "
          "NHS dm+d, Open Government Licence v3.0 (GB); "
          "Health Canada DPD, Open Government Licence - Canada (CA); HPRA, CC BY 4.0 (IE); "
          "Base de données publique des médicaments (FR); Pharmac, CC BY 4.0 (NZ); AIFA, CC BY 4.0 (IT); "
          "Fuente de la información: Agencia Española de Medicamentos y Productos Sanitarios "
          "www.aemps.gob.es (ES); PBS.gov.au (AU); Rejestr Produktów Leczniczych, CC BY 4.0 (PL); "
          "Swissmedic (CH); HSA, Singapore Open Data Licence (SG); "
          "SÚKL, opendata.sukl.gov.cz/podminky-uziti-otevrenych-dat (CZ); "
          "CBG-MEB, www.geneesmiddeleninformatiebank.nl (NL). Updated")


ENGLISH = ["gb", "ie", "au", "nz", "ca", "sg", "ch", "us"]  # substance names in English INN


def global_names(lists: dict[str, list]) -> list[list]:
    """lists: country -> [[name, substance|None], ...]. Keeps names found in at least
    MIN_COUNTRIES countries (compared without case and accents). The spelling comes from the
    highest-ranked list in PRIORITY, the substance from the first English list that has one. A name
    marked as a contraceptive pill in any of the lists keeps the mark."""
    rank = {c: i for i, c in enumerate(PRIORITY)}
    countries: dict[str, set] = {}
    spelling: dict[str, tuple[int, str]] = {}
    subs: dict[str, dict[str, str]] = {}
    pills: set[str] = set()
    for country, names in lists.items():
        r = rank.get(country, len(PRIORITY))
        for name, sub, *marks in names:
            key = b._fold_ascii(name)
            if b.PILL in marks:
                pills.add(key)
            countries.setdefault(key, set()).add(country)
            if key not in spelling or r < spelling[key][0]:
                spelling[key] = (r, name)
            if sub and country in ENGLISH:
                subs.setdefault(key, {})[country] = sub
    out = []
    for key, cs in countries.items():
        if len(cs) < MIN_COUNTRIES:
            continue
        found = subs.get(key, {})
        sub = next((found[c] for c in ENGLISH if c in found), None)
        name = spelling[key][1]
        if sub and b._fold_ascii(sub) == key:
            sub = None
        out.append([name, sub, b.PILL] if key in pills else [name, sub])
    return sorted(out, key=lambda p: p[0].casefold())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", default=".", help="folder with names-<land>.json.gz")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    lists = {}
    for path in sorted(glob.glob(os.path.join(args.lists, "names-*.json.gz"))):
        d = json.load(gzip.open(path))
        if d.get("country") in OWN:
            lists[d["country"]] = d["names"]
    names = global_names(lists)
    print(f"global: {len(names)} navne fra {len(lists)} lister ({' '.join(sorted(lists))})", file=sys.stderr)
    if len(lists) < 8 or len(names) < MIN_NAMES:
        raise SystemExit("global: for få lister eller navne. Udgiver ikke.")
    os.makedirs(args.out_dir, exist_ok=True)
    targets = [c for c in ALL_CODES if c not in OWN]
    for c in targets:
        result = {"country": c, "version": date.today().isoformat(), "source": SOURCE,
                  "source_date": True, "names": names}
        raw = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        payload = gzip.compress(raw, mtime=0)
        if len(payload) > b.MAX_BYTES:
            raise SystemExit(f"global: {len(payload)} bytes > {b.MAX_BYTES}. Udgiver ikke.")
        with open(os.path.join(args.out_dir, f"names-{c}.json.gz"), "wb") as f:
            f.write(payload)
    print(f"global: skrev {len(targets)} filer ({len(payload)} bytes hver) -> {args.out_dir}", file=sys.stderr)


if __name__ == "__main__":
    main()
