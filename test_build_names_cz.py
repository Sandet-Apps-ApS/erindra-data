"""Unit tests for the Czech (SÚKL DLP) name list. Run: python -m unittest test_build_names_cz"""
import io
import unittest
import zipfile

import build_names as b

LP = ("KOD_SUKL;H;NAZEV;SILA;FORMA;REG;DODAVKY\n"
      "1;;CONCERTA;18MG;TBL PRO;R;1\n"
      "2;;PARALEN;500MG;TBL NOB;R;1\n"
      "3;;ATORVASTATIN RATIOPHARM GMBH;10MG;TBL FLM;R;1\n"
      "4;;SORTIS;10MG;TBL FLM;R;0\n"
      "5;;SORTIS;20MG;TBL FLM;R;1\n"
      "6;;STARE;10MG;TBL;C;1\n"
      "7;;YASMINELLE;0,02MG/3MG;TBL FLM;R;1\n"
      "8;;NEDODAVANO;1MG;TBL;R;0\n"
      "9;;PARALEN GRIP CHŘIPKA A BOLEST;500MG;POR GRA SOL;R;1\n"
      "10;;EUTHYROX;100MCG;TBL NOB;R;1\n"
      "11;;ARNICA BOIRON;5CH;GRA;R;1\n")
LATKY = ("KOD_LATKY;NAZEV_INN;NAZEV_EN;NAZEV;ZAV\n"
         "10;METHYLPHENIDATI HYDROCHLORIDUM;METHYLPHENIDATE HYDROCHLORIDE;METHYLFENIDÁT-HYDROCHLORID;\n"
         "11;PARACETAMOLUM;PARACETAMOL;PARACETAMOL;\n"
         "12;ATORVASTATINUM CALCICUM TRIHYDRICUM;ATORVASTATIN CALCIUM TRIHYDRATE;ATORVASTATIN VÁPENATÁ SŮL TRIHYDRÁT;\n"
         "15;LEVOTHYROXINUM NATRICUM;LEVOTHYROXINE SODIUM;SODNÁ SŮL LEVOTHYROXINU;\n"
         "16;ARNICA MONTANA - DILUTIO HOMEOPATHICA;ARNICA;ARNIKA;\n"
         "13;DROSPIRENONUM;DROSPIRENONE;DROSPIRENON;\n14;ETHINYLESTRADIOLUM;ETHINYLESTRADIOL;ETHINYLESTRADIOL;\n")
SLOZENI = ("KOD_SUKL;KOD_LATKY;SQ;S;AMNT_OD;AMNT;UN\n"
           "1;10;1;L;;18;MG\n10;15;1;L;;100;MCG\n11;16;1;L;;5;CH\n2;11;1;L;;500;MG\n3;12;1;L;;10;MG\n5;12;1;L;;20;MG\n7;13;1;L;;3;MG\n7;14;2;L;;0,02;MG\n")


def make_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("dlp_lecivepripravky.csv", LP.encode("cp1250"))
        z.writestr("dlp_lecivelatky.csv", LATKY.encode("cp1250"))
        z.writestr("dlp_slozeni.csv", SLOZENI.encode("cp1250"))
    return buf.getvalue()


class CZNames(unittest.TestCase):
    def test_names(self):
        got = dict(b.cz_pairs_from_zip(make_zip()))
        self.assertEqual(got["Concerta"], "Methylfenidát")
        self.assertEqual(got["Paralen"], "Paracetamol")
        self.assertIsNone(got["Atorvastatin"])
        self.assertEqual(got["Sortis"], "Atorvastatin")
        self.assertIsNone(got["Yasminelle"])
        self.assertNotIn("Stare", got)
        self.assertNotIn("Nedodavano", got)
        self.assertIn("Paralen Grip Chřipka A Bolest", got)
        self.assertEqual(got["Euthyrox"], "Levothyroxine")
        self.assertNotIn("Arnica Boiron", got)  # homeopathic


if __name__ == "__main__":
    unittest.main()
