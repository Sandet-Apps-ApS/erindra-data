"""Unit tests for the global fallback list. Run: python -m unittest test_build_names_global"""
import unittest

import build_global as g


class GlobalNames(unittest.TestCase):
    def test_names(self):
        lists = {
            "gb": [["Elvanse", "lisdexamfetamine"], ["Calpol", "paracetamol"], ["Paracetamol", None]],
            "dk": [["Elvanse", "lisdexamfetamin"], ["Pinex", "paracetamol"], ["Paracetamol", None]],
            "us": [["ELVANSE", None], ["TYLENOL", "acetaminophen"]],
            "ca": [["Tylenol", "acetaminophen"]],
            "fr": [["Parac\u00e9tamol", None], ["Doliprane", "parac\u00e9tamol"]],
        }
        got = dict(g.global_names(lists))
        self.assertEqual(got["Elvanse"], "lisdexamfetamine")  # gb spelling and English substance
        self.assertEqual(got["Tylenol"], "acetaminophen")  # mixed case from ca beats US capitals
        self.assertIn("Paracetamol", got)  # gb + dk (+ fr without accent)
        self.assertNotIn("Calpol", got)  # only one country
        self.assertNotIn("Doliprane", got)

    def test_codes(self):
        self.assertEqual(len(g.ALL_CODES), 249)
        self.assertTrue(set(g.OWN) <= set(g.ALL_CODES))


if __name__ == "__main__":
    unittest.main()
