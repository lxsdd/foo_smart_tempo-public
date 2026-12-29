import unittest
from pathlib import Path
from unittest.mock import patch
import music_veto_ablation as a

class AblationTests(unittest.TestCase):
    def test_exact_two_gate_removal(self):
        text=(Path(__file__).resolve().parent/"rhythm_fusion.hpp").read_text()
        changed=a.ablate(text)
        self.assertEqual(len(text.splitlines())-len(changed.splitlines()),2)
        for gate in a.GATES:
            self.assertNotIn(gate,changed)
            with self.assertRaises(ValueError):
                a.ablate(text.replace(gate,""))
            with self.assertRaises(ValueError):
                a.ablate(text+gate+"\n")
        self.assertIn("inline bool apply_covering_layer_conflict",changed)
        self.assertIn("validate_fusion",changed)

    def test_paired_metric_counts(self):
        case=a.matrix.cases()[0]
        base={"result":"held_candidate_present","bpm":None,"reason":"spectral_cover_grid_conflict"}
        row={"case_id":case[0],"family":case[1],"pcm_sha256":"a"*64,"baseline":base,
             "without_spectral_cover_veto":{"result":"correct","bpm":72.0,"reason":"base_unchanged"}}
        score=a.summarize([row],[case])["straight"]
        self.assertEqual(score["new_correct"],1)
        self.assertEqual(score["new_wrong"],0)
        row["without_spectral_cover_veto"].update(result="wrong_candidate_present",bpm=144.0)
        self.assertEqual(a.summarize([row],[case])["straight"]["new_wrong"],1)
        with self.assertRaises(ValueError):
            a.summarize([], [case])

    def test_no_candidate_mutation_or_unrelated_change(self):
        case=a.matrix.cases()[0]
        base={"result":"held_candidate_present","bpm":None,"reason":"base_unchanged"}
        changed=dict(base,result="correct",bpm=72.0)
        with patch.object(a.matrix,"render",return_value=b"\0"*(2*a.matrix.FRAMES)):
            with patch.object(a,"analyze",side_effect=[(base,(None,"base_unchanged",{(0,1,2):72})),
                                                       (changed,(72,"base_unchanged",{(0,1,2):73}))]):
                with self.assertRaisesRegex(ValueError,"candidate board"):
                    a.paired_case((None,None),case)
            with patch.object(a,"analyze",side_effect=[(base,(None,"base_unchanged",{(0,1,2):72})),
                                                       (changed,(72,"base_unchanged",{(0,1,2):72}))]):
                with self.assertRaisesRegex(ValueError,"unrelated decision"):
                    a.paired_case((None,None),case)

if __name__=="__main__":
    unittest.main()
