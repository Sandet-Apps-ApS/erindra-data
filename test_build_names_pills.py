"""Unit tests for the contraceptive-pill mark. Run: python -m unittest test_build_names_pills"""
import io
import unittest
from unittest import mock

import build_global as g
import build_names as b
import test_build_names_ch as ch
import test_build_names_cz as cz
import test_build_names_es as es
import test_build_names_nl as nl
import test_build_names_nz as nz
import test_build_names_pl as pl
import test_build_names_sg as sg


def marked(pairs_fn, *args):
    pills = set()
    names = {b.clean_name(n).casefold() for n, _ in pairs_fn(*args, pills)}
    return pills & names


class Rules(unittest.TestCase):
    def test_atc(self):
        for code in ["G03AA07", "G03AA12", "G03AB08", "G03AC09", "G03AC10", "G03HB01"]:
            self.assertTrue(b.is_pill(atc=code), code)
        # patch, injection, implant, morning-after, ring, coil, menopause
        for code in ["G03AA13", "G03AC06", "G03AC08", "G03AD01", "G02BB01", "G02BA03", "G03FA01", "N06BA04"]:
            self.assertFalse(b.is_pill(atc=code), code)

    def test_substances(self):
        for subs in [["Ethinylestradiol + Levonorgestrel"], ["ethinyl estradiol/norethindrone"], ["Ethinyloestradiol with levonorgestrel"],
                     ["ÉTHINYLESTRADIOL", "GESTODÈNE"], ["ETINILESTRADIOL", "DROSPIRENONA"], ["Ethinylestradiolum + Dezogestrelum"],
                     ["Desogestrel"], ["drospirenone"], ["norgestrel"], ["dienogest/estradiol"], ["drospirenone/estetrol"],
                     ["Estradiol + Nomegestrol"]]:
            self.assertTrue(b.is_pill(substances=subs), subs)
        for subs in [["Ethinylestradiol + Etonogestrel"], ["ethinyl estradiol/norelgestromin"], ["ethinyl estradiol/segesterone"],
                     ["Estradiol + Norethisterone"], ["drospirenone/estradiol"], ["Levonorgestrel"], ["Norethisterone"],
                     ["dienogest"], ["estradiol"], ["estradiol/norethindrone/relugolix"], ["Atorvastatin"], [""], []]:
            self.assertFalse(b.is_pill(substances=subs), subs)

    def test_minipill_strength(self):
        self.assertTrue(b.is_pill(substances=["Norethisterone"], strength="Norethisterone 350microgram tablets"))
        self.assertTrue(b.is_pill(substances=["norethindrone"], strength="0.35 mg"))
        self.assertFalse(b.is_pill(substances=["Norethisterone"], strength="Norethisterone 5mg tablets"))
        self.assertTrue(b.is_pill(substances=["LÉVONORGESTREL"], strength="0,03 mg"))
        self.assertFalse(b.is_pill(substances=["Levonorgestrel"], strength="1.5 mg"))


class Lists(unittest.TestCase):
    def test_marks_in_each_format(self):
        self.assertEqual(marked(nl.b.nl_pairs_from_text, nl.CSV), {"yasmin"})
        self.assertEqual(marked(b.sg_pairs_from_csv, sg.CSV), {"yasmin"})
        self.assertEqual(marked(b.ch_pairs_from_zip, ch.make_zip()), {"microgynon 30"})
        self.assertEqual(marked(b.cz_pairs_from_zip, cz.make_zip()), {"yasminelle"})
        self.assertEqual(marked(b.nz_pairs, nz.XML), {"microgynon"})
        self.assertEqual(marked(b.es_pairs_from_files, io.BytesIO(es.XML), io.BytesIO(es.PA)), {"yasmin"})
        self.assertEqual({n for n in marked(lambda t, p: b.pl_pairs_from_text(t, "2026-12-16", p), pl.CSV)}, {"yasmin"})

    def test_hormone_therapy_with_the_same_substances_is_not_marked(self):
        pills = set()
        b.mark_pill(pills, ["Climen"], atc="G03HB01")
        b.mark_pill(pills, ["Velbienne 1 mg/2 mg"], substances=["dienogest", "estradiol valerate"])
        b.mark_pill(pills, ["Orgametril"], substances=["lynestrenol"])
        b.mark_pill(pills, ["Progyluton"], atc="G03AA06")
        b.mark_pill(pills, ["TWIRLA 3 COUNT WEEKLY PATCH"], substances=["ethinyl estradiol", "levonorgestrel"])
        self.assertEqual(pills, set())
        b.mark_pill(pills, ["Diane"], atc="G03HB01")
        b.mark_pill(pills, ["Qlaira"], substances=["dienogest", "estradiol valerate"])
        self.assertEqual(pills, {"diane", "qlaira"})

    def test_finalize_marks_after_reading_the_pairs(self):
        pills = set()

        def pairs():
            for name, atc in [("Yasmin", "G03AA12"), ("Panodil", "N02BE01")]:
                b.mark_pill(pills, [name], atc=atc)
                yield name, "stof"

        with mock.patch.dict(b.MIN_NAMES, {"dk": 1}):
            names = b.finalize(pairs(), "dk", pills)["names"]
        self.assertEqual(names, [["Panodil", "stof"], ["Yasmin", "stof", "pill"]])

    def test_global_list_keeps_the_mark(self):
        got = g.global_names({"no": [["Yasmin", None, "pill"], ["Paracet", None]], "it": [["Yasmin", None], ["Paracet", None]]})
        self.assertEqual(got, [["Paracet", None], ["Yasmin", None, "pill"]])


if __name__ == "__main__":
    unittest.main()
