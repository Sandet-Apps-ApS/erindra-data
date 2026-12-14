"""Unit tests for the Canadian (Health Canada DPD) name list. Run: python -m unittest test_build_names_ca"""
import io
import unittest
import zipfile

import build_names as b

DRUG = '''"1","","Human","02295261","LIPITOR","","N","","1","01-JAN-2024","","Humain","LIPITOR",""
"2","","Human","02295262","APO-ATORVASTATIN","","N","","1","01-JAN-2024","","Humain","APO-ATORVASTATIN",""
"3","","Human","02295263","ADDERALL XR 10MG","","N","","1","01-JAN-2024","","Humain","",""
"4","","Veterinary","02295264","DOGPILL","","N","","1","01-JAN-2024","","Vétérinaire","",""
"5","","Human","02295265","OLDBRAND","","N","","1","01-JAN-2024","","Humain","",""
"6","","Human","02295266","TYLENOL WITH CODEINE NO.3","","N","","2","01-JAN-2024","","Humain","TYLENOL AVEC CODÉINE NO 3",""
"7","","Human","02295267","SANDOZ ATORVASTATIN","","N","","1","01-JAN-2024","","Humain","",""
"8","","Human","02295268","APO-ATORVASTATIN FILM COATED TABLETS","","N","","1","01-JAN-2024","","Humain","",""
"9","","Human","02295269","ATORVASTATIN-10","","N","","1","01-JAN-2024","","Humain","",""
"10","","Human","02295270","0.9% SODIUM CHLORIDE INJECTION","","N","","1","01-JAN-2024","","Humain","",""
'''
STATUS = '''"1","Y","MARKETED","01-JAN-2020","COMMERCIALISÉ","",""
"2","Y","MARKETED","01-JAN-2020","COMMERCIALISÉ","",""
"3","Y","MARKETED","01-JAN-2020","COMMERCIALISÉ","",""
"4","Y","MARKETED","01-JAN-2020","COMMERCIALISÉ","",""
"5","N","MARKETED","01-JAN-2010","COMMERCIALISÉ","",""
"5","Y","CANCELLED POST MARKET","01-JAN-2020","ANNULÉ APRÈS COMMERCIALISATION","",""
"6","Y","MARKETED","01-JAN-2020","COMMERCIALISÉ","",""
"7","Y","MARKETED","01-JAN-2020","COMMERCIALISÉ","",""
"8","Y","MARKETED","01-JAN-2020","COMMERCIALISÉ","",""
"9","Y","MARKETED","01-JAN-2020","COMMERCIALISÉ","",""
"10","Y","MARKETED","01-JAN-2020","COMMERCIALISÉ","",""
'''
INGRED = '''"1","1","ATORVASTATIN (ATORVASTATIN CALCIUM)","","10","MG","","","","","","",""
"2","1","ATORVASTATIN (ATORVASTATIN CALCIUM)","","10","MG","","","","","","",""
"3","2","AMPHETAMINE ASPARTATE","","2.5","MG","","","","","","",""
"5","3","OLDSTUFF","","1","MG","","","","","","",""
"6","4","ACETAMINOPHEN","","300","MG","","","","","","",""
"6","5","CODEINE PHOSPHATE","","30","MG","","","","","","",""
"7","1","ATORVASTATIN (ATORVASTATIN CALCIUM)","","10","MG","","","","","","",""
"8","1","ATORVASTATIN (ATORVASTATIN CALCIUM)","","10","MG","","","","","","",""
"9","1","ATORVASTATIN (ATORVASTATIN CALCIUM)","","10","MG","","","","","","",""
"10","6","SODIUM CHLORIDE","","0.9","%","","","","","","",""
'''


class CANames(unittest.TestCase):
    def pairs(self):
        return list(b.ca_pairs_from_texts(DRUG, STATUS, INGRED))

    def test_brands_generics_and_case(self):
        got = dict(self.pairs())
        self.assertEqual(got["Lipitor"], "Atorvastatin")
        self.assertIn("Atorvastatin", got)
        self.assertEqual(got["Adderall XR"], "Amphetamine Aspartate")
        self.assertIn("Tylenol With Codeine", got)
        self.assertIsNone(got["Tylenol With Codeine"])  # two ingredients: no single substance
        self.assertIn("Tylenol Avec Codéine", got)       # French name differs, kept

    def test_excludes(self):
        names = {n for n, _ in self.pairs()}
        for gone in ("Dogpill", "Oldbrand", "Oldstuff", "Apo-Atorvastatin", "Sandoz Atorvastatin",
                     "Apo-Atorvastatin Film Coated Tablets", "Atorvastatin-10"):
            self.assertNotIn(gone, names)

    def test_no_digits(self):
        for name, _ in self.pairs():
            self.assertFalse(any(ch.isdigit() for ch in name), name)
            self.assertTrue(name[0].isalpha(), name)

    def test_zip(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("drug.txt", DRUG)
            z.writestr("status.txt", STATUS)
            z.writestr("ingred.txt", INGRED)
        self.assertEqual(len(list(b.ca_pairs(buf.getvalue()))), len(self.pairs()))


if __name__ == "__main__":
    unittest.main()
