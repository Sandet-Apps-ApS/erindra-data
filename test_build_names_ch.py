"""Unit tests for the Swiss (Swissmedic OGD) name list. Run: python -m unittest test_build_names_ch"""
import io
import unittest
import zipfile

import build_names as b

NS = 'xmlns:n0="http://ccsap.bit.admin.ch/SWISSMEDIC/LIMS_HMIT_KHZ"'


def prep(v, nr, name, atc, status="Z"):
    return (f"<PRAEPARAT><VERWENDUNG>{v}</VERWENDUNG><ZULASSUNGSNUMMER>{nr}</ZULASSUNGSNUMMER>"
            f"<PRAEPARATENAME>{name}</PRAEPARATENAME><ATC_CODE>{atc}</ATC_CODE>"
            f"<ZULASSUNGSSTATUS>{status}</ZULASSUNGSSTATUS></PRAEPARAT>")


def make_zip():
    atc = (f'<n0:SMC_Atc {NS}>'
           "<ATC><ATC_CODE>N06BA04</ATC_CODE><ATC_INDIKATIONS_BESCHREIBUNG>METHYLPHENIDATE</ATC_INDIKATIONS_BESCHREIBUNG></ATC>"
           "<ATC><ATC_CODE>C10AA05</ATC_CODE><ATC_INDIKATIONS_BESCHREIBUNG>ATORVASTATIN</ATC_INDIKATIONS_BESCHREIBUNG></ATC>"
           "<ATC><ATC_CODE>G03AA07</ATC_CODE><ATC_INDIKATIONS_BESCHREIBUNG>LEVONORGESTREL AND ETHINYLESTRADIOL</ATC_INDIKATIONS_BESCHREIBUNG></ATC>"
           "</n0:SMC_Atc>")
    pr = (f'<n0:SMC_Praeparat {NS}>'
          + prep("HAM", 1, "Concerta, Retardtabletten", "N06BA04")
          + prep("HAM", 2, "Methylphenidat Sandoz, Retardtabletten", "N06BA04")
          + prep("HAM", 3, "Paracetamol-Mepha 500 mg, Filmtabletten", "N02BE01")
          + prep("HAM", 4, "Microgynon 30, Dragées", "G03AA07")
          + prep("HAM", 5, "Sortis, Filmtabletten", "C10AA05")
          + prep("TAM", 6, "Vetmedin, Kautabletten", "QC01CE90")
          + prep("HAM", 7, "Alt, Tabletten", "C10AA05", status="B")
          + "</n0:SMC_Praeparat>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("OGD-ATC-Codes.XML", atc)
        z.writestr("OGD-Praeparate.XML", pr)
    return buf.getvalue()


class CHNames(unittest.TestCase):
    def test_names(self):
        got = dict(b.ch_pairs_from_zip(make_zip()))
        self.assertEqual(got["Concerta"], "Methylphenidate")
        self.assertIsNone(got["Methylphenidat"])
        self.assertIn("Paracetamol-Mepha", got)
        self.assertIsNone(got["Microgynon 30"])
        self.assertEqual(got["Sortis"], "Atorvastatin")
        self.assertNotIn("Vetmedin", got)
        self.assertNotIn("Alt", got)


if __name__ == "__main__":
    unittest.main()
