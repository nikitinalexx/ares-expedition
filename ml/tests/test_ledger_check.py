"""A cited ledger row must exist (11/12: L669 was cited by L670 and by code, and was never written).

Why: the citation is a claim about the record, and the record could not confirm it. This test locks the two pieces the check
rests on - the row regex and the citation regex - and the gap register.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import ledger_check  # noqa: E402


class LedgerCheckTest(unittest.TestCase):

    def test_rows_are_read_from_the_table(self):
        directory = tempfile.mkdtemp()
        path = os.path.join(directory, "LEDGER.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("| 1 | first |\n| 2 | second |\nnot a row\n| 3 | third |\n")
        self.assertEqual(ledger_check.rows(path), {1, 2, 3})

    def test_a_citation_is_recognised(self):
        self.assertEqual(ledger_check.CITE.findall("see L669 and L674, not L1234a"), ["669", "674"])

    def test_the_historical_gaps_are_registered(self):
        # every gap that exists today is a number no row ever used; the register must not grow silently
        self.assertIn(90, ledger_check.KNOWN_GAPS)
        self.assertIn(431, ledger_check.KNOWN_GAPS)


if __name__ == "__main__":
    unittest.main()
