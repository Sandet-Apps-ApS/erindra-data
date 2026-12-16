"""Unit tests for the Polish (Rejestr Produktów Leczniczych) name list. Run: python -m unittest test_build_names_pl"""
import unittest

import build_names as b

H = '"Identyfikator Produktu Leczniczego";"Nazwa Produktu Leczniczego";"Nazwa powszechnie stosowana";"Rodzaj preparatu";"Ważność pozwolenia";"Substancja czynna"\n'
CSV = H + "\n".join([
    '"1";"Concerta";"Methylphenidati hydrochloridum";"Ludzki";"Bezterminowe";"x"',
    '"2";"Medikinet 10 mg";"Methylphenidati hydrochloridum";"Ludzki";"Bezterminowe";"x"',
    '"3";"Sortis 20";"Atorvastatinum";"Ludzki";"";"x"',
    '"4";"Atorvastatin Teva Pharmaceuticals Polska";"Atorvastatinum";"Ludzki";"Bezterminowe";"x"',
    '"5";"Yasmin";"Ethinylestradiolum + Drospirenonum";"Ludzki";"2099-01-01";"x"',
    '"6";"Gammaxx";"Atorvastatinum";"Ludzki";"2020-01-01";"x"',
    '"7";"Vetmedin";"Pimobendanum";"Weterynaryjny";"Bezterminowe";"x"',
    '"8";"Euthyrox N 25";"Levothyroxinum natricum";"Ludzki";"Bezterminowe";"x"',
    '"9";"Elvanse";"Lisdexamfetamini dimesylas";"Ludzki";"2029-05-28";"x"',
]) + "\n"


class PLNames(unittest.TestCase):
    def test_names(self):
        got = dict(b.pl_pairs_from_text(CSV, today="2026-12-16"))
        self.assertEqual(got["Concerta"], "Methylphenidatum")
        self.assertEqual(got["Medikinet"], "Methylphenidatum")
        self.assertEqual(got["Sortis"], "Atorvastatinum")
        self.assertIsNone(got["Atorvastatin"])
        self.assertIsNone(got["Yasmin"])
        self.assertNotIn("Gammaxx", got)  # authorisation expired
        self.assertNotIn("Vetmedin", got)  # veterinary
        self.assertEqual(got["Euthyrox N"], "Levothyroxinum")
        self.assertEqual(got["Elvanse"], "Lisdexamfetaminum")


if __name__ == "__main__":
    unittest.main()
