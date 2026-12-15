"""Unit tests for the Italian (AIFA) name list. Run: python -m unittest test_build_names_it"""
import unittest

import build_names as b

H = '"CODICE_AIC";"COD_FARMACO";"COD_CONFEZIONE";"DENOMINAZIONE";"DESCRIZIONE";"CODICE_DITTA";"RAGIONE_SOCIALE";"STATO_AMMINISTRATIVO";"TIPO_PROCEDURA";"FORMA";"CODICE_ATC";"PA_ASSOCIATI";"FORNITURA";"LINK_FI";"LINK_RCP"'


def row(denom, stato, pa):
    return f'"1";"1";"1";"{denom}";"x";1;"Ditta";"{stato}";"P";"Compressa";"A";"{pa}";"F";"";""'


CSV = "\n".join([H,
    row("TACHIPIRINA", "Autorizzata", "PARACETAMOLO"),
    row("TACHIPIRINA", "Autorizzata", "PARACETAMOLO"),
    row("PARACETAMOLO ZENTIVA", "Autorizzata", "PARACETAMOLO"),
    row("TORVAST", "Autorizzata", "ATORVASTATINA CALCIO TRIIDRATO"),
    row("ATORVASTATINA DOC", "Autorizzata", "ATORVASTATINA CALCIO TRIIDRATO"),
    row("YASMIN", "Autorizzata", "DROSPIRENONE/ETINILESTRADIOLO"),
    row("RITALIN", "Autorizzata", "METILFENIDATO CLORIDRATO"),
    row("VECCHIO", "Revocata", "QUALCOSA"),
    row("ELVANSE", "Sospesa", "LISDEXAMFETAMINA DIMESILATO"),
])


class ITNames(unittest.TestCase):
    def test_names(self):
        got = dict(b.it_pairs_from_text(CSV))
        self.assertEqual(got["Tachipirina"], "Paracetamolo")
        self.assertIsNone(got["Paracetamolo"])
        self.assertNotIn("Paracetamolo Zentiva", got)
        self.assertEqual(got["Torvast"], "Atorvastatina")
        self.assertNotIn("Atorvastatina Doc", got)
        self.assertIsNone(got["Yasmin"])
        self.assertEqual(got["Ritalin"], "Metilfenidato")
        self.assertNotIn("Vecchio", got)
        self.assertNotIn("Elvanse", got)


if __name__ == "__main__":
    unittest.main()
