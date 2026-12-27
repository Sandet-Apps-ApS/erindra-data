# erindra-data — Medicinpris-datasæt (offentligt)

Offentligt hosting-repo for Erindra-appens berigelses-datasæt. Kun offentlig myndighedsdata
(Lægemiddelstyrelsen / Medicinpriser) + pipelinen. Ingen app-kode, ingen hemmeligheder.

Appen henter seneste release:
`https://github.com/jesperww/erindra-data/releases/latest/download/medicinpriser.json.gz`

Attribution: Data: Lægemiddelstyrelsen / Medicinpriser.

## Navnelister (navneforslag)

`build_names.py` laver små navnelister, som appen foreslår medicinnavne fra, mens man taster.
Én fil pr. land på release-tagget `navnelister` (aldrig "latest"):

P-piller har et tredje felt, `"pill"`, så appen kan vise dem først, når man har valgt P-piller. ATC-koden
afgør det, hvor kilden har en, ellers de aktive stoffer (`is_pill`). Ældre appversioner læser kun de to
første felter.

- `names-dk.json.gz` fra Lægemiddelstyrelsen / Medicinpriser (dette repos eget datasæt)
- `names-no.json.gz` fra FEST, Direktoratet for medisinske produkter (DMP), NLOD 2.0
- `names-us.json.gz` fra RxTerms, U.S. National Library of Medicine (NLM). NLM står ikke inde for appen.
- `names-gb.json.gz` fra NHS Dictionary of Medicines and Devices (dm+d), NHS Business Services Authority,
  Open Government Licence v3.0. Hentes fra NHS Englands TRUD og kræver repo-secret `TRUD_API_KEY`
  (gratis konto på isd.digital.nhs.uk med abonnement på "NHSBSA dm+d"). Uden nøglen springes listen over.
- `names-ca.json.gz` fra Health Canada, Drug Product Database (markedsførte humane produkter),
  Open Government Licence – Canada.
- `names-ie.json.gz` fra Health Products Regulatory Authority (HPRA), godkendte humane lægemidler
  (`latestHumanlist.xml`, opdateres dagligt), CC BY 4.0 via data.gov.ie.
- `names-fr.json.gz` fra Base de données publique des médicaments (ANSM, HAS, UNCAM), kun markedsførte
  lægemidler med aktiv tilladelse. Licence BDPM: kilde og opdateringsdato skal nævnes, ingen antydning af
  anbefaling (appen viser listens dato i kildelinjen).
- `names-nz.json.gz` fra Pharmac, Pharmaceutical Schedule (Community Schedule, tilskudsberettigede
  lægemidler, månedlig XML), CC BY 4.0. Pharmac skal nævnes som kilde (tekst, ikke logo).
- `names-it.json.gz` fra Agenzia Italiana del Farmaco (AIFA), "Anagrafica" over godkendte lægemidler
  (`confezioni_fornitura.csv`, opdateres dagligt), CC BY 4.0. Kun status "Autorizzata".
- `names-es.json.gz` fra AEMPS' Nomenclátor de prescripción (`prescripcion.zip`), kun godkendte og
  markedsførte. Aviso legal kræver ordret "Fuente de la información: Agencia Española de Medicamentos y
  Productos Sanitarios www.aemps.gob.es" og datoen for hentningen (appen viser listens dato).
- `names-au.json.gz` fra PBS' API (`/items` for nyeste skema; PBS' offentlige nøgle, eller repo-secret
  `PBS_API_KEY`). Skriftlig tilladelse fra PBS 14/12 2026 (se `docs/licenser/`): også kommercielt,
  PBS.gov.au som kilde, ingen antydning af anbefaling. Kun tilskudsmedicin; nyt skema den 1. i måneden.
- `names-pl.json.gz` fra Rejestr Produktów Leczniczych (Centrum e-Zdrowia) via dane.gov.pl (CSV,
  dagligt), CC BY 4.0. Kun humane lægemidler med gyldig tilladelse. Aktivt stof er det latinske INN,
  som polske pakninger viser.
- `names-ch.json.gz` fra Swissmedics åbne data (`OGD.zip` via opendata.swiss), vilkår "Open use".
  Kun humane lægemidler med status Z (godkendt). Stof = ATC-navnet (engelsk INN).
- `names-sg.json.gz` fra HSA's "Listing of Registered Therapeutic Products" via data.gov.sg,
  Singapore Open Data Licence (også kommercielt, kilde skal nævnes).
- `names-cz.json.gz` fra SÚKL's lægemiddeldatabase DLP (opendata.sukl.gov.cz). SÚKL's vilkår:
  også kommercielt, SÚKL skal nævnes som kilde, betydningen må ikke ændres, og videregives data,
  skal vilkårene (link) med. Kildeteksten i filen indeholder derfor linket. Kun registrerede
  lægemidler, der er leveret for nylig (DODAVKY 1), uden homøopatika.
- `names-nl.json.gz` fra CBG-MEB's Geneesmiddeleninformatiebank (`metadata.csv`, opdateres hver
  onsdag). Skriftlig tilladelse 21/12 2026 (se `docs/licenser/`): kilden og link til
  www.geneesmiddeleninformatiebank.nl skal nævnes. Uden homøopatiske registreringer (RVH).

Lande uden egen liste får en fælles liste (`build_global.py`): de navne, der står i mindst to af
landelisterne ovenfor (internationale mærker og generiske stoffer), med engelske stofnavne og alle
kilderne nævnt i `source`. Den udgives som `names-<land>.json.gz` for hvert landekode uden egen
liste (appen kræver, at filens `country` er landets kode). Landene med egen liste står i `OWN`.

Listerne indeholder kun navn og aktivt stof. Telefonen henter hele filen og søger lokalt.
