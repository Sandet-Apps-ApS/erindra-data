# erindra-data — Medicinpris-datasæt (offentligt)

Offentligt hosting-repo for Erindra-appens berigelses-datasæt. Kun offentlig myndighedsdata
(Lægemiddelstyrelsen / Medicinpriser) + pipelinen. Ingen app-kode, ingen hemmeligheder.

Appen henter seneste release:
`https://github.com/jesperww/erindra-data/releases/latest/download/medicinpriser.json.gz`

Attribution: Data: Lægemiddelstyrelsen / Medicinpriser.

## Navnelister (navneforslag)

`build_names.py` laver små navnelister, som appen foreslår medicinnavne fra, mens man taster.
Én fil pr. land på release-tagget `navnelister` (aldrig "latest"):

- `names-dk.json.gz` fra Lægemiddelstyrelsen / Medicinpriser (dette repos eget datasæt)
- `names-no.json.gz` fra FEST, Direktoratet for medisinske produkter (DMP), NLOD 2.0
- `names-us.json.gz` fra RxTerms, U.S. National Library of Medicine (NLM). NLM står ikke inde for appen.

Listerne indeholder kun navn og aktivt stof. Telefonen henter hele filen og søger lokalt.
