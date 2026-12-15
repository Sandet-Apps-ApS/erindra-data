"""Unit tests for the Australian (PBS) name list. Run: python -m unittest test_build_names_au"""
import unittest

import build_names as b

CSV = """li_item_id,drug_name,li_drug_name,li_form,schedule_form,brand_name,program_code
1,Atorvastatin,Atorvastatin,Tablet 20 mg,x,Lipitor,GE
2,Atorvastatin,Atorvastatin,Tablet 20 mg,x,APO-Atorvastatin,GE
3,Atorvastatin,Atorvastatin,Tablet 20 mg,x,Atorvastatin Sandoz,GE
4,Lisdexamfetamine,Lisdexamfetamine,Capsule 30 mg,x,Vyvanse,GE
5,Levonorgestrel with ethinylestradiol,x,Tablet,x,Levlen ED,GE
6,Methylphenidate hydrochloride,x,Tablet,x,Ritalin 10,GE
"""


class AUNames(unittest.TestCase):
    def test_names(self):
        got = dict(b.au_pairs_from_csv(CSV))
        self.assertEqual(got["Lipitor"], "Atorvastatin")
        self.assertIsNone(got["Atorvastatin"])
        self.assertNotIn("APO-Atorvastatin", got)
        self.assertNotIn("Atorvastatin Sandoz", got)
        self.assertEqual(got["Vyvanse"], "Lisdexamfetamine")
        self.assertIsNone(got["Levlen ED"])
        self.assertEqual(got["Ritalin"], "Methylphenidate")


if __name__ == "__main__":
    unittest.main()
