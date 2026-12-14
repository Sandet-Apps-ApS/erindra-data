"""Unit tests for the New Zealand (Pharmac Schedule) name list. Run: python -m unittest test_build_names_nz"""
import unittest

import build_names as b

XML = b"""<?xml version="1.0" encoding="utf-8"?>
<Schedule xmlns="http://schedule.pharmac.govt.nz/2006/07/Schedule">
 <Front><Title>Pharmaceutical Schedule</Title><Published>2026-12-01</Published></Front>
 <Section ID="A"><Name>Alimentary</Name>
  <ATC1 ID="1"><Name>Cardio</Name><ATC2 ID="2"><Name>Lipid</Name><ATC3 ID="3"><Name>Statins</Name>
   <Chemical ID="10"><Name>Atorvastatin</Name>
    <Formulation ID="11" Rank="1" Units="tab"><Name>Tab 20 mg</Name>
     <Brand ID="12"><Name>Lorstat</Name><Pack ID="1"/></Brand>
     <Brand ID="13"><Name>Apo-Atorvastatin</Name><Pack ID="2"/></Brand>
     <Brand ID="14"><Name>Atorvastatin (Mylan)</Name><Pack ID="3"/></Brand>
    </Formulation>
   </Chemical>
   <Chemical ID="20"><Name>Methylphenidate hydrochloride extended-release</Name>
    <Formulation ID="21" Rank="1" Units="tab"><Name>Tab extended-release 18 mg</Name>
     <Brand ID="22"><Name>Concerta</Name></Brand>
     <Brand ID="23"><Name>RUBIFEN SR</Name></Brand>
    </Formulation>
   </Chemical>
   <Chemical ID="30"><Name>Ethinyloestradiol with levonorgestrel</Name>
    <Formulation ID="31" Rank="1" Units="tab"><Name>Tab 20 mcg with 100 mcg</Name>
     <Brand ID="32"><Name>Microgynon 20 ED</Name></Brand>
    </Formulation>
   </Chemical>
  </ATC3></ATC2></ATC1>
 </Section>
 <Section ID="D"><Name>Special Foods</Name>
  <ATC1 ID="5"><Name>Feeds</Name><ATC2 ID="6"><Name>Feeds</Name><ATC3 ID="7"><Name>Feeds</Name>
   <Chemical ID="50"><Name>Enteral feed 1kcal/ml</Name>
    <Formulation ID="51" Rank="1" Units="ml"><Name>Liquid</Name><Brand ID="52"><Name>Ensure</Name></Brand></Formulation>
   </Chemical>
  </ATC3></ATC2></ATC1>
 </Section>
 <Delisted>
  <Chemical ID="90"><Name>Oldchem</Name>
   <Formulation ID="91" Rank="1" Units="tab"><Name>Tab</Name><Brand ID="92"><Name>Gonebrand</Name></Brand></Formulation>
  </Chemical>
 </Delisted>
</Schedule>"""


class NZNames(unittest.TestCase):
    def test_names(self):
        got = dict(b.nz_pairs(XML))
        self.assertIsNone(got["Atorvastatin"])
        self.assertEqual(got["Lorstat"], "Atorvastatin")
        self.assertNotIn("Apo-Atorvastatin", got)
        self.assertNotIn("Atorvastatin (Mylan)", got)
        self.assertEqual(got["Concerta"], "Methylphenidate")
        self.assertIn("Rubifen SR", got)
        self.assertIn("Methylphenidate", got)
        self.assertIn("Microgynon", got)
        self.assertIsNone(got["Microgynon"])  # combination
        self.assertNotIn("Ethinyloestradiol with levonorgestrel", got)
        self.assertNotIn("Gonebrand", got)
        self.assertNotIn("Oldchem", got)
        self.assertNotIn("Ensure", got)
        self.assertNotIn("Enteral feed", got)

    def test_generic(self):
        self.assertEqual(b.nz_generic("Bendroflumethiazide [bendrofluazide]"), "Bendroflumethiazide")
        self.assertEqual(b.nz_generic("Methylphenidate hydrochloride extended-release"), "Methylphenidate")


if __name__ == "__main__":
    unittest.main()
