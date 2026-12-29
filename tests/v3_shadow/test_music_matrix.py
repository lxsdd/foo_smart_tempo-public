import unittest
from collections import Counter
import music_matrix as m

class MatrixTests(unittest.TestCase):
    def test_frozen_design(self):
        rows = m.cases()
        self.assertEqual(len(rows), 1000)
        self.assertEqual(len({x[0] for x in rows}), 1000)
        self.assertEqual(Counter(x[1] for x in rows), dict.fromkeys(m.FAMILIES, 100))
        self.assertEqual(sum(len(m.reference(c)) == 1 for c in rows), 600)
        self.assertEqual(sum(len(m.reference(c)) == 2 for c in rows), 200)
    def test_deterministic_pcm(self):
        case = m.cases()[0]
        a = m.render(case)
        self.assertEqual(len(a), 2*m.FRAMES)
        self.assertEqual(a, m.render(case))
        self.assertNotEqual(a, m.render(m.cases()[1]))
        self.assertNotEqual(a, m.render(m.cases()[-1]))
    def test_source_and_outcome(self):
        tail = f"\nCOMPLETE {m.FRAMES}"
        good = "SELECT 0 1 2 72 base_unchanged\nCANDIDATE 0 1 2 72"+tail
        self.assertEqual(m.outcome(m.cases()[0], m.parse_receipt(good))["result"], "correct")
        held = "HOLD base_unchanged\nCANDIDATE 0 1 2 72"+tail
        self.assertEqual(m.outcome(m.cases()[0], m.parse_receipt(held))["result"], "held_candidate_present")
        wrong = "SELECT 0 1 3 144 base_unchanged\nCANDIDATE 0 1 2 72\nCANDIDATE 0 1 3 144"+tail
        self.assertEqual(m.outcome(m.cases()[0], m.parse_receipt(wrong))["result"], "wrong_candidate_present")
        for bad in (good.replace("SELECT 0 1 2", "SELECT 0 1 9"),
                    good.replace("CANDIDATE 0 1 2", "CANDIDATE 0 8193 2"),
                    good.replace("CANDIDATE 0 1 2 72", "CANDIDATE 0 1 2 73"),
                    good.replace(tail, "\nCANDIDATE 0 1 2 72"+tail),
                    good.replace(tail, ""), good.replace("72", "nan")):
            with self.assertRaises(ValueError):
                m.parse_receipt(bad)
    def test_summary_rejects_missing_or_duplicate(self):
        expected = m.cases()[:2]
        row = lambda c: {"case_id": c[0], "family": c[1], "result": "correct",
                         "octave_error": False, "pcm_sha256": c[0]}
        rows = [row(c) for c in expected]
        self.assertEqual(m.summarize(rows, expected)["straight"]["cases"], 2)
        for bad in (rows[:1], rows[::-1], [rows[0], rows[0]],
                    [rows[0], dict(rows[1], pcm_sha256=rows[0]["pcm_sha256"])]):
            with self.assertRaises(ValueError):
                m.summarize(bad, expected)

if __name__ == "__main__":
    unittest.main()
