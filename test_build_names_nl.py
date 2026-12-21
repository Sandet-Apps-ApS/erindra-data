"""Unit tests for the Dutch (CBG-MEB) name list. Run: python -m unittest test_build_names_nl"""
import unittest

import build_names as b

H = "REGISTRATIENUMMER|SOORT|PRODUCTNAAM|ATC|WERKZAMESTOFFEN\n"
CSV = H + "\n".join([
    "1|RVG |Concerta 18 mg, tabletten met verlengde afgifte|N06BA04 - Methylphenidate|METHYLFENIDAATHYDROCHLORIDE",
    "2|RVG |Atorvastatine Sandoz 10 mg, filmomhulde tabletten|C10AA05 - Atorvastatin|ATORVASTATINE CALCIUM TRIHYDRAAT",
    "3|RVG |Lipitor 20 mg, filmomhulde tabletten|C10AA05 - Atorvastatin|ATORVASTATINE CALCIUM TRIHYDRAAT",
    "4|RVG |Yasmin, filmomhulde tabletten|G03AA12 - Drospirenone and ethinylestradiol|DROSPIRENON#ETHINYLESTRADIOL",
    "5|RVH |Arnica D6, globuli|V60 - x|ARNICA",
    "6|EU/1/04/000|Xylocaine 50 mg/g Zalf, hydrofiele zalf|D04AB01 - Lidocaine|LIDOCAÏNE",
    "7|RVG |Paracetamol Teva 500 mg, tabletten|N02BE01 - Paracetamol|PARACETAMOL",
]) + "\n"


class NLNames(unittest.TestCase):
    def test_names(self):
        got = dict(b.nl_pairs_from_text(CSV))
        self.assertEqual(got["Concerta"], "Methylphenidate")
        self.assertIsNone(got["Atorvastatine"])
        self.assertEqual(got["Lipitor"], "Atorvastatin")
        self.assertIsNone(got["Yasmin"])
        self.assertNotIn("Arnica D6", got)
        self.assertNotIn("Arnica", got)
        self.assertEqual(got["Xylocaine"], "Lidocaine")
        self.assertIsNone(got["Paracetamol"])


if __name__ == "__main__":
    unittest.main()
