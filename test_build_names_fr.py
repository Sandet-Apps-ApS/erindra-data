"""Unit tests for the French (BDPM) name list. Run: python -m unittest test_build_names_fr"""
import unittest

import build_names as b

T = "\t"
CIS = "\n".join(T.join(r) for r in [
    ["1", "DOLIPRANE 1000 mg, comprimé", "comprimé", "orale", "Autorisation active", "Procédure nationale", "Commercialisée", "01/01/2000", "", "", " SANOFI", "Non"],
    ["2", "PARACETAMOL BIOGARAN 1 g, comprimé", "comprimé", "orale", "Autorisation active", "Procédure nationale", "Commercialisée", "01/01/2000", "", "", " BIOGARAN", "Non"],
    ["3", "RITALINE LP 20 mg, gélule à libération modifiée", "gélule", "orale", "Autorisation active", "Procédure nationale", "Commercialisée", "01/01/2000", "", "", " NOVARTIS", "Non"],
    ["4", "OLDBRAND 5 mg, comprimé", "comprimé", "orale", "Autorisation active", "Procédure nationale", "Non commercialisée", "01/01/2000", "", "", " X", "Non"],
    ["5", "ARNICA MONTANA BOIRON, degré de dilution compris entre 2CH et 30CH", "granules", "orale", "Autorisation active", "Enreg homéo", "Commercialisée", "01/01/2000", "", "", " BOIRON", "Non"],
    ["6", "LEELOO 0,1 mg/0,02 mg, comprimé pelliculé", "comprimé", "orale", "Autorisation active", "Procédure nationale", "Commercialisée", "01/01/2000", "", "", " THERAMEX", "Non"],
    ["7", "TAHOR 20 mg, comprimé pelliculé", "comprimé", "orale", "Autorisation active", "Procédure nationale", "Commercialisée", "01/01/2000", "", "", " VIATRIS", "Non"],
    ["8", "GONE 5 mg, comprimé", "comprimé", "orale", "Autorisation abrogée", "Procédure nationale", "Commercialisée", "01/01/2000", "", "", " X", "Non"],
])
COMPO = "\n".join(T.join(r) for r in [
    ["1", "comprimé", "1", "PARACÉTAMOL", "1000 mg", "un comprimé", "SA", "1"],
    ["2", "comprimé", "1", "PARACÉTAMOL", "1 g", "un comprimé", "SA", "1"],
    ["3", "gélule", "2", "CHLORHYDRATE DE MÉTHYLPHÉNIDATE", "20 mg", "une gélule", "SA", "1"],
    ["6", "comprimé", "3", "LÉVONORGESTREL", "0,1 mg", "un comprimé", "SA", "1"],
    ["6", "comprimé", "4", "ÉTHINYLESTRADIOL", "0,02 mg", "un comprimé", "SA", "2"],
    ["7", "comprimé", "5", "ATORVASTATINE CALCIQUE TRIHYDRATÉE", "21,69 mg", "un comprimé", "SA", "1"],
    ["7", "comprimé", "6", "ATORVASTATINE", "20 mg", "un comprimé", "FT", "1"],
])


class FRNames(unittest.TestCase):
    def pairs(self):
        return list(b.fr_pairs_from_texts(CIS, COMPO))

    def test_names(self):
        got = dict(self.pairs())
        self.assertEqual(got["Doliprane"], "Paracétamol")
        self.assertEqual(got["Ritaline LP"], "Méthylphénidate")
        self.assertEqual(got["Tahor"], "Atorvastatine")
        self.assertIn("Leeloo", got)
        self.assertIsNone(got["Leeloo"])
        for g in ("Paracétamol", "Méthylphénidate", "Atorvastatine"):
            self.assertIn(g, got)

    def test_excludes(self):
        names = {n for n, _ in self.pairs()}
        for gone in ("Paracetamol Biogaran", "Oldbrand", "Arnica Montana Boiron", "Gone"):
            self.assertNotIn(gone, names)

    def test_clean(self):
        for name, _ in self.pairs():
            self.assertFalse(any(ch.isdigit() for ch in name), name)
            self.assertNotIn(",", name)


if __name__ == "__main__":
    unittest.main()
