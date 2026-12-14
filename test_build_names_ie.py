"""Unit tests for the Irish (HPRA) name list. Run: python -m unittest test_build_names_ie"""
import io
import unittest

import build_names as b

XML = b"""<?xml version="1.0" encoding="utf-8"?>
<Products>
 <Product><ProductName>Tyvense 30 mg capsules, hard</ProductName><MarketInfo>Marketed</MarketInfo>
  <RegistrationStatus>AU</RegistrationStatus>
  <ActiveSubstances><ActiveSubstance>Lisdexamfetamine dimesylate</ActiveSubstance></ActiveSubstances></Product>
 <Product><ProductName>Atorvastatin Teva 20 mg film-coated tablets</ProductName><MarketInfo>Marketed</MarketInfo>
  <RegistrationStatus>AU</RegistrationStatus>
  <ActiveSubstances><ActiveSubstance>Atorvastatin calcium trihydrate</ActiveSubstance></ActiveSubstances></Product>
 <Product><ProductName>Lipitor 20 mg film-coated tablets</ProductName><MarketInfo>Marketed</MarketInfo>
  <RegistrationStatus>AU</RegistrationStatus>
  <ActiveSubstances><ActiveSubstance>Atorvastatin calcium trihydrate</ActiveSubstance></ActiveSubstances></Product>
 <Product><ProductName>Leonore 100 micrograms/20 micrograms coated tablets</ProductName><MarketInfo>Marketed</MarketInfo>
  <RegistrationStatus>AU</RegistrationStatus>
  <ActiveSubstances><ActiveSubstance>Levonorgestrel</ActiveSubstance><ActiveSubstance>Ethinylestradiol</ActiveSubstance></ActiveSubstances></Product>
 <Product><ProductName>ABASAGLAR 100 units/mL solution for injection in a pre-filled pen</ProductName><MarketInfo>Unknown</MarketInfo>
  <RegistrationStatus>AU</RegistrationStatus>
  <ActiveSubstances><ActiveSubstance>Insulin glargine</ActiveSubstance></ActiveSubstances></Product>
 <Product><ProductName>A.Vogel Echinacea oral drops</ProductName><MarketInfo>Marketed</MarketInfo>
  <RegistrationStatus>AU</RegistrationStatus><ActiveSubstances/></Product>
 <Product><ProductName>Gonebrand 5 mg tablets</ProductName><MarketInfo>Not marketed</MarketInfo>
  <RegistrationStatus>AU</RegistrationStatus>
  <ActiveSubstances><ActiveSubstance>Oldstuff</ActiveSubstance></ActiveSubstances></Product>
 <Product><ProductName>0.9 % w/v Sodium Chloride Injection BP</ProductName><MarketInfo>Marketed</MarketInfo>
  <RegistrationStatus>AU</RegistrationStatus>
  <ActiveSubstances><ActiveSubstance>Sodium chloride</ActiveSubstance></ActiveSubstances></Product>
 <Product><ProductName>Docetaxel Mylan</ProductName><MarketInfo>Unknown</MarketInfo>
  <RegistrationStatus>AU</RegistrationStatus>
  <ActiveSubstances><ActiveSubstance>Anhydrous docetaxel</ActiveSubstance></ActiveSubstances></Product>
</Products>"""


class IENames(unittest.TestCase):
    def pairs(self):
        return list(b.ie_pairs(XML))

    def test_names(self):
        got = dict(self.pairs())
        self.assertEqual(got["Tyvense"], "Lisdexamfetamine")
        self.assertEqual(got["Lipitor"], "Atorvastatin")
        self.assertIn("Atorvastatin", got)
        self.assertIn("Leonore", got)
        self.assertIsNone(got["Leonore"])  # two substances
        self.assertIn("Abasaglar", got)
        self.assertIn("A.Vogel Echinacea", got)
        self.assertIn("Sodium chloride", got)
        self.assertIn("Docetaxel", got)

    def test_excludes(self):
        names = {n for n, _ in self.pairs()}
        for gone in ("Atorvastatin Teva", "Gonebrand", "Oldstuff", "Docetaxel Mylan"):
            self.assertNotIn(gone, names)

    def test_clean(self):
        for name, _ in self.pairs():
            self.assertFalse(any(ch.isdigit() for ch in name), name)
            self.assertTrue(name[0].isalpha(), name)
            for w in ("tablets", "capsules", "injection", "drops"):
                self.assertNotIn(w, name.lower(), name)


if __name__ == "__main__":
    unittest.main()
