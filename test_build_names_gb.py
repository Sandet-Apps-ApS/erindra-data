"""Unit tests for the UK (dm+d) name list. Run: python -m unittest test_build_names_gb"""
import io
import unittest

import build_names as b

VTM = b"""<?xml version="1.0"?><VIRTUAL_THERAPEUTIC_MOIETIES>
<VTM><VTMID>1</VTMID><NM>Atorvastatin</NM></VTM>
<VTM><VTMID>2</VTMID><NM>Lisdexamfetamine</NM></VTM>
<VTM><VTMID>3</VTMID><INVALID>1</INVALID><NM>Oldstuff</NM></VTM>
<VTM><VTMID>4</VTMID><NM>Sodium alginate + Potassium bicarbonate</NM></VTM>
</VIRTUAL_THERAPEUTIC_MOIETIES>"""

VMP = b"""<?xml version="1.0"?><VIRTUAL_MED_PRODUCTS><VMPS>
<VMP><VPID>10</VPID><VTMID>1</VTMID><NM>Atorvastatin 20mg tablets</NM></VMP>
<VMP><VPID>20</VPID><VTMID>2</VTMID><NM>Lisdexamfetamine 30mg capsules</NM></VMP>
<VMP><VPID>30</VPID><VTMID>3</VTMID><NM>Oldstuff 5mg tablets</NM></VMP>
<VMP><VPID>40</VPID><NM>Dressing 10cm x 10cm</NM></VMP>
<VMP><VPID>50</VPID><VTMID>4</VTMID><NM>Sodium alginate 500mg/5ml / Potassium bicarbonate 100mg/5ml oral suspension</NM></VMP>
</VMPS></VIRTUAL_MED_PRODUCTS>"""

AMP = b"""<?xml version="1.0"?><ACTUAL_MEDICINAL_PRODUCTS><AMPS>
<AMP><APID>100</APID><VPID>10</VPID><NM>Lipitor 20mg tablets</NM><AVAIL_RESTRICTCD>0001</AVAIL_RESTRICTCD></AMP>
<AMP><APID>101</APID><VPID>10</VPID><NM>Atorvastatin 20mg tablets</NM><AVAIL_RESTRICTCD>0001</AVAIL_RESTRICTCD></AMP>
<AMP><APID>200</APID><VPID>20</VPID><NM>Elvanse 30mg capsules</NM><AVAIL_RESTRICTCD>0001</AVAIL_RESTRICTCD></AMP>
<AMP><APID>201</APID><VPID>20</VPID><NM>Gonebrand 30mg capsules</NM><AVAIL_RESTRICTCD>0009</AVAIL_RESTRICTCD></AMP>
<AMP><APID>300</APID><VPID>30</VPID><NM>Oldbrand 5mg tablets</NM><AVAIL_RESTRICTCD>0001</AVAIL_RESTRICTCD></AMP>
<AMP><APID>400</APID><VPID>40</VPID><NM>Mepore 10cm x 10cm</NM><AVAIL_RESTRICTCD>0001</AVAIL_RESTRICTCD></AMP>
<AMP><APID>500</APID><VPID>50</VPID><NM>Gaviscon Advance oral suspension</NM><AVAIL_RESTRICTCD>0001</AVAIL_RESTRICTCD></AMP>
<AMP><APID>501</APID><VPID>10</VPID><INVALID>1</INVALID><NM>Invalidbrand 20mg tablets</NM><AVAIL_RESTRICTCD>0001</AVAIL_RESTRICTCD></AMP>
</AMPS></ACTUAL_MEDICINAL_PRODUCTS>"""


class GBNames(unittest.TestCase):
    def pairs(self):
        return list(b.gb_pairs_from_files(io.BytesIO(VTM), io.BytesIO(VMP), io.BytesIO(AMP)))

    def test_brands_and_generics(self):
        got = dict(self.pairs())
        self.assertEqual(got["Lipitor"], "Atorvastatin")
        self.assertEqual(got["Elvanse"], "Lisdexamfetamine")
        self.assertEqual(got["Gaviscon Advance"], "Sodium alginate + Potassium bicarbonate")
        self.assertIn("Atorvastatin", got)
        self.assertIsNone(got["Atorvastatin"])

    def test_excludes_unavailable_invalid_and_devices(self):
        names = {n for n, _ in self.pairs()}
        for gone in ("Gonebrand", "Oldbrand", "Oldstuff", "Mepore", "Invalidbrand"):
            self.assertNotIn(gone, names)

    def test_no_strength_or_form_left(self):
        for name, _ in self.pairs():
            self.assertFalse(any(ch.isdigit() for ch in name), name)
            self.assertNotIn("tablets", name)

    def test_zip_with_nested_zip(self):
        inner = io.BytesIO()
        import zipfile
        with zipfile.ZipFile(inner, "w") as z:
            z.writestr("f_vtm2_3011225.xml", VTM)
            z.writestr("f_vmp2_3011225.xml", VMP)
            z.writestr("f_amp2_3011225.xml", AMP)
        outer = io.BytesIO()
        with zipfile.ZipFile(outer, "w") as z:
            z.writestr("nhsbsa_dmd_1.zip", inner.getvalue())
        self.assertEqual(len(list(b.gb_pairs(outer.getvalue()))), len(self.pairs()))


if __name__ == "__main__":
    unittest.main()
