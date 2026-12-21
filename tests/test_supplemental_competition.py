from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_supplemental_competition import competition


def fixture():
    def row(stage, cid=None, parents=(), reason="", outcome="observed", **metrics):
        return dict(stage=stage, candidate_id=cid, parent_candidate_ids=list(parents),
                    reason_code=reason, outcome=outcome, metrics=metrics)
    return [row("candidate_transform", "c1", bpm=90), row("candidate_transform", "c2", bpm=85),
            row("candidate_transform", "c3", bpm=30),
            row("policy_filter", "c1", reason="policy_rail_allowed", outcome="included", bpm=90, score=90),
            row("policy_filter", "c2", reason="policy_rail_allowed", outcome="included", bpm=85, score=85),
            row("policy_filter", "c3", reason="policy_rail_decisive_veto", outcome="excluded", bpm=30, score=30),
            row("policy_eligibility", "c4", ["c1"], bpm=90, score=.65),
            row("policy_eligibility", "c5", ["c2"], bpm=85, score=.5),
            row("policy_pointer", initial_fullboard_source_index=1),
            row("writer_resolution", parents=["c5"], source_kind=2),
            row("supplemental_diagnostic", "c6", reason="partial_bar_aggregate_source", bpm=90, score=.65,
                comparison_gain=.4, policy_fullboard_source_index=1, policy_fullboard_bpm=85, prior_center_bpm=85)]


class CompetitionTests(unittest.TestCase):
    def test_present_but_not_selected(self):
        result = competition(fixture())[0]
        self.assertEqual(result["same_bpm_fullboard_ordinals"], [0])
        self.assertFalse(result["terminal_fullboard_same_bpm"])
        self.assertAlmostEqual(result["terminal_fullboard_gain"], .15)
        self.assertEqual(result["comparison_gain"], .4)
        self.assertEqual(result["diagnostic_center_distance"], 5)
        self.assertEqual(result["terminal_fullboard_center_distance"], 0)

    def test_rail_excluded_is_not_same_bpm_board_member(self):
        rows = fixture()
        rows[-1]["metrics"]["bpm"] = 30
        result = competition(rows)[0]
        self.assertEqual(result["same_bpm_fullboard_ordinals"], [])
        self.assertEqual(result["same_bpm_rail_excluded_cluster_ordinals"], [2])

    def test_same_bpm_is_not_identity(self):
        rows = fixture()
        rows[-2]["parent_candidate_ids"] = ["c4"]
        result = competition(rows)[0]
        self.assertTrue(result["terminal_fullboard_same_bpm"])
        self.assertEqual(result["terminal_fullboard_gain"], 0)
        self.assertAlmostEqual(result["initial_fullboard_gain"], .15)

    def test_missing_or_forged_rail_fails(self):
        for mutate in (lambda r: r.pop(3), lambda r: r[3].update(outcome="excluded"),
                       lambda r: r[3]["metrics"].update(score=91),
                       lambda r: r[6].update(parent_candidate_ids=["c3"]),
                       lambda r: r[-1]["metrics"].update(policy_fullboard_source_index=0)):
            rows = fixture()
            mutate(rows)
            with self.assertRaises(ValueError):
                competition(rows)

    def test_no_fullboard_writer_has_no_terminal_comparison(self):
        rows = fixture()
        rows[-2]["metrics"]["source_kind"] = 1
        result = competition(rows)[0]
        self.assertIsNone(result["terminal_fullboard_gain"])
        self.assertFalse(result["terminal_fullboard_same_bpm"])


if __name__ == "__main__":
    unittest.main()
