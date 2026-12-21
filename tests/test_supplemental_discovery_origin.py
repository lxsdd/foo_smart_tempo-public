"""Same-BPM source swaps must change canonical ancestry, not just trace IDs."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_supplemental_discovery_origin import canonical_origins


def fixture(offset=0, kind=2):
    ids = ["c" + str(offset+i) for i in range(8)]
    a, b, c, d, e, f, g, h = ids
    def row(stage, cid=None, parents=(), reason="", **metrics):
        return {"stage": stage, "candidate_id": cid, "parent_candidate_ids": list(parents),
                "reason_code": reason, "metrics": metrics}
    rows = [row("candidate_create", a, bpm=90), row("candidate_create", b, bpm=90),
            row("candidate_transform", c, [a], bpm=90), row("candidate_transform", d, [b], bpm=90),
            row("policy_eligibility", e, [c], bpm=90),
            row("supplemental_diagnostic", f, reason="partial_bar_topk_source", bpm=90),
            row("supplemental_diagnostic", g, reason="partial_bar_topk_source", bpm=90),
            row("supplemental_candidate", h, [f], reason="partial_bar_topk_source", bpm=90)]
    primary = row("primary_select", parents=[c], bpm=90, cluster_bpm=90)
    pointer = row("policy_pointer", parents=[h if kind == 3 else e],
                  reason="pointer_native_supplemental_consistent" if kind == 3 else "pointer_native_fullboard_consistent",
                  initial_fullboard_source_index=0)
    writer = row("writer_resolution", parents=[{1:c, 2:e, 3:h}[kind]], source_kind=kind, source_bpm=90)
    return rows, primary, pointer, writer


class OriginTests(unittest.TestCase):
    def test_trace_id_renaming_does_not_change_origin(self):
        for kind in (1, 2, 3):
            self.assertEqual(canonical_origins(*fixture(0, kind)), canonical_origins(*fixture(100, kind)))

    def test_primary_cluster_swap_same_bpm(self):
        before = canonical_origins(*fixture(100, 1))
        rows, primary, pointer, writer = fixture(100, 1)
        primary["parent_candidate_ids"] = writer["parent_candidate_ids"] = ["c103"]
        self.assertNotEqual(before, canonical_origins(rows, primary, pointer, writer))

    def test_same_fullboard_ordinal_different_cluster(self):
        original = fixture(100, 2)
        changed = deepcopy(original)
        changed[0][4]["parent_candidate_ids"] = ["c103"]
        self.assertNotEqual(canonical_origins(*original), canonical_origins(*changed))

    def test_same_cluster_ordinal_different_raw_source(self):
        original = fixture(100, 2)
        changed = deepcopy(original)
        changed[0][2]["parent_candidate_ids"] = ["c101"]
        self.assertNotEqual(canonical_origins(*original), canonical_origins(*changed))

    def test_same_supplemental_ordinal_different_diagnostic(self):
        original = fixture(100, 3)
        changed = deepcopy(original)
        changed[0][7]["parent_candidate_ids"] = ["c106"]
        self.assertNotEqual(canonical_origins(*original), canonical_origins(*changed))

    def test_invalid_origin_rejected(self):
        for index, parents in ((2, []), (2, ["c100", "c100"]), (4, ["c100"]), (7, ["c104"])):
            changed = fixture(100, 3)
            changed[0][index]["parent_candidate_ids"] = parents
            with self.assertRaises(ValueError):
                canonical_origins(*changed)
        changed = fixture(100, 3)
        changed[0][5]["reason_code"] = "partial_bar_aggregate_source"
        with self.assertRaisesRegex(ValueError, "diagnostic object mismatch"):
            canonical_origins(*changed)
        changed = fixture(100, 1)
        changed[3]["parent_candidate_ids"] = ["c103"]
        with self.assertRaisesRegex(ValueError, "contradicts native selection"):
            canonical_origins(*changed)


if __name__ == "__main__":
    unittest.main()
