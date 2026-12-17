"""Regression checks. Run with python -m unittest discover -s scripts/full."""

import unittest
from types import SimpleNamespace

import pandas as pd
from rebuild import F, decide
from verify import population


class PopulationTests(unittest.TestCase):
    def setUp(self):
        self.t = pd.DataFrame(
            {"source_id": ["a", "b"], "answer": ["broken: repealed", "still good"], "split": [True, False]}
        )
        self.ref = ["a", "b"]

    def test_valid(self):
        population(self.t, self.ref)

    def test_id_errors(self):
        for ids in (["a"], ["a", "a"], ["a", " "], ["a", "b", "c"], ["a", None]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                x = self.t.reindex(range(len(ids))).assign(source_id=ids)
                population(x, self.ref)

    def test_invalid_answer(self):
        for answer in ("", "Unknown", None, "broken: gone"):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                self.t.at[0, "answer"] = answer
                population(self.t, self.ref)

    def test_non_boolean(self):
        with self.assertRaises(ValueError):
            population(self.t.assign(split="False"), self.ref)


class PriorityTests(unittest.TestCase):
    def classify(self, **updates):
        base = {
            "no_carry": False,
            "index_status": "repealed",
            "reading": "",
            "opus_valid": True,
            "opus_choice": "Y",
            "neon_valid": True,
            "hy4_valid": True,
            "report_issue": "",
            "compiler_note": "",
            "address_state": "moved",
            "successor_words": "",
            "clause_applies": True,
            "corpus": "cfr",
            "corpora": "usc pl",
            "authority": "test",
            "document_type": "standing",
            "edition": "",
            "dated_result": "",
            "date_basis": "",
            "needs_read": False,
            "split": False,
            "hy4_choice": "Y",
            "neon_choice": "Y",
        }
        return decide(SimpleNamespace(**(base | updates)))[0]

    def test_scope(self):
        self.assertEqual(self.classify(), "broken: moved")
        self.assertEqual(self.classify(corpus="usc"), "still good")
        self.assertEqual(self.classify(corpus="usc", no_carry=True), "broken: moved")
        self.assertEqual(self.classify(successor_words="or any successor regulation"), "still good")

    def test_dated(self):
        for typ in ("standing", "rule"):
            self.assertEqual(self.classify(document_type=typ, dated_result="yes"), "broken: moved")
        for typ in ("notice", "guidance", "rule", "preamble"):
            self.assertEqual(
                self.classify(corpus="fr", document_type=typ, dated_result="yes"), "right when written"
            )
            self.assertEqual(
                self.classify(corpus="fr", document_type=typ, dated_result="yes", corpora="fr"), "still good"
            )
            self.assertEqual(
                self.classify(corpus="fr", document_type=typ, edition="no edition"), "broken: no record"
            )

    def test_reader_gate(self):
        self.assertEqual(self.classify(needs_read=True), "right when written")
        self.assertEqual(self.classify(needs_read=True, neon_choice="N", split=True), "right when written")
        for bad in [
            {"opus_choice": "N"},
            {"opus_valid": False},
            {"neon_valid": False, "hy4_valid": False},
            {"neon_choice": "N", "hy4_valid": False},
        ]:
            self.assertEqual(self.classify(needs_read=True, **bad), "broken: moved")
        self.assertEqual(self.classify(reading="yes", opus_choice="N"), "right when written")
        self.assertEqual(self.classify(needs_read=True, reading="no"), "broken: moved")

    def test_missing(self):
        self.assertEqual(self.classify(address_state="gone"), "broken: repealed")
        self.assertEqual(self.classify(address_state="paragraph absent"), "broken: paragraph missing")

    def test_ranges(self):
        from series import witness

        live = {"/us/usc/t29/s206": "Wages", "/us/usc/t29/s208": "Orders"}
        r = SimpleNamespace(
            report_issue="", dead_section="/us/usc/t29/s205", lex_words="29 U.S.C. 205, 206, 208"
        )
        self.assertFalse(witness(r, live))
        r.lex_words = "29 U.S.C. 205, 206 through 208"
        self.assertFalse(witness(r, live))
        r.lex_words = "29 U.S.C. 205 through 208"
        self.assertTrue(witness(r, live))
        r.report_issue = "series"
        r.target_id = "/us/usc/t16/s470a"
        self.assertFalse(witness(r, live))

    def test_reviewed_controls(self):
        b = pd.read_csv(F / "benchmark.csv")
        self.assertEqual(len(b), 202)
        for level in ("low", "medium"):
            pos = b.hy4.eq("Y") & b[level].eq("Y") & b.hy4_valid & b[level + "_valid"]
            self.assertEqual(
                (int(pos.sum()), int(b.loc[pos, "gold"].sum()), int(b.loc[pos, "corrected"].sum())),
                (60, 54, 58),
            )
            self.assertGreaterEqual(b.loc[pos, "corrected"].mean(), 0.95)
        self.assertTrue(pd.read_csv(F / "filter_test.csv").kept.all())


if __name__ == "__main__":
    unittest.main()
