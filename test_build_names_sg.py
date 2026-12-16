"""Unit tests for the Singapore (HSA) name list. Run: python -m unittest test_build_names_sg"""
import unittest

import build_names as b

CSV = """LicenceNo,Productname,Licenseholder,Approvaldate,Forensicclassification,ATCCode,Dosageform,RouteofAdministration,Manufacturer,Countryofmanufacturer,Activeingredients,Strength
1,CONCERTA EXTENDED-RELEASE TABLET 36 mg,x,1/1/2000,Prescription Only,N06BA04,TABLET,ORAL,x,x,Methylphenidate 31.13mg eqv Methylphenidate HCl,36 mg
2,MEDIKINET MR CAPSULES 40MG,x,1/1/2000,Prescription Only,N06BA04,CAPSULE,ORAL,x,x,Methylphenidate 34.60mg eqv methylphenidate hydrochloride,40 mg
3,LIPITOR TABLET 20 mg,x,1/1/2000,Prescription Only,C10AA05,TABLET,ORAL,x,x,ATORVASTATIN CALCIUM 21.70mg EQV ATORVASTATIN,20 mg
4,ATORVASTATIN SANDOZ FILM COATED TABLET 10MG,x,1/1/2000,Prescription Only,C10AA05,TABLET,ORAL,x,x,Atorvastatin Calcium Trihydrate eqv. Atorvastatin,10 mg
5,YASMIN TABLET,x,1/1/2000,Prescription Only,G03AA12,TABLET,ORAL,x,x,DROSPIRENONE&&ETHINYLESTRADIOL,x
6,Eltroxin Tablet 50mcg,x,1/1/2000,Prescription Only,H03AA01,TABLET,ORAL,x,x,Levothyroxine Sodium,50 mcg
7,PAMOL 650 TABLET 650MG,x,1/1/2000,General Sale List,N02BE01,TABLET,ORAL,x,x,PARACETAMOL,650 mg
"""


class SGNames(unittest.TestCase):
    def test_names(self):
        got = dict(b.sg_pairs_from_csv(CSV))
        self.assertEqual(got["Concerta"], "Methylphenidate")
        self.assertEqual(got["Medikinet MR"], "Methylphenidate")
        self.assertEqual(got["Lipitor"], "Atorvastatin")
        self.assertIsNone(got["Atorvastatin"])
        self.assertNotIn("Atorvastatin Sandoz", got)
        self.assertIsNone(got["Yasmin"])
        self.assertEqual(got["Eltroxin"], "Levothyroxine")
        self.assertEqual(got["Pamol"], "Paracetamol")


if __name__ == "__main__":
    unittest.main()
