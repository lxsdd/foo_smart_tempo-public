"""Prospective corpus and paired reporting controls, no fake audio PASS."""
import hashlib
import unittest
from collections import Counter
import music_matrix as original
import music_prospective_matrix as p

class ProspectiveTests(unittest.TestCase):
    def test_inventory_and_reference_separation(self):
        cases=p.cases()
        self.assertEqual(len(cases),300)
        self.assertEqual(len({x[0] for x in cases}),300)
        self.assertEqual(Counter(x[1] for x in cases),{f:30 for f in p.FAMILIES})
        self.assertFalse(set(p.TEMPI)&set(original.TEMPI))
        for c in cases:
            self.assertEqual(original.reference(p.score_case(c)),() if c[1] in p.NON_SCALAR else (c[2],))

    def test_pcm_is_deterministic_and_family_distinct(self):
        selected=p.cases()[::30]
        hashes=[]
        for c in selected:
            x=p.render(c)
            self.assertEqual(len(x),original.FRAMES*2)
            self.assertEqual(x,p.render(c))
            hashes.append(hashlib.sha256(x).hexdigest())
        self.assertEqual(len(set(hashes)),len(selected))

    def test_late_trial_preserves_independent_grid_and_pair_classification(self):
        from unittest.mock import patch
        case=next(c for c in p.cases() if c[1]=="dual_layer")
        pcm=bytes(original.FRAMES*2)
        digest=hashlib.sha256(pcm).hexdigest()
        outcome=original.outcome(p.score_case(case),(None,"base_unchanged",{}))
        row={"pcm_sha256":digest,"baseline":outcome,"strict_layer_bpms":None,
             "strict_layer_sources":None,"late_trial":{"outcome":outcome}}
        section={"pcm_sha256":digest,"before":outcome,"after":outcome,"source":None}
        transition={"pcm_sha256":digest,"before":outcome,"after":outcome}
        fate={"pcm_sha256":digest}
        conflict={"pcm_sha256":digest,"pair_reference":False,"terminal_grid":{"route":"base"}}
        def analyzer(binary,actual_pcm,scored_case):
            self.assertEqual(actual_pcm,pcm)
            self.assertEqual(scored_case,p.score_case(case))
            return row,None,section,transition,fate,conflict
        with patch.object(p,"render",return_value=pcm):
            result,_,_,grid=p.run_case(None,case,analyzer)
        self.assertIn("late_trial",result)
        self.assertEqual(grid["terminal_grid"],conflict["terminal_grid"])
        self.assertFalse(grid["pair_reference"])
        self.assertTrue(grid["terminal_pair_reference"])
        self.assertNotIn("terminal_pair_reference",conflict)

    def test_summary_rejects_missing_duplicate_and_overlap(self):
        rows=[]
        for i,c in enumerate(p.cases()):
            result=original.outcome(p.score_case(c),(None,"base_unchanged",{}))
            rows.append({"case_id":c[0],"family":c[1],"pcm_sha256":f"{i:064x}",
                         "baseline":result,"before":result,"after":result,"section_source":None,
                         "strict_pair":None,"selected_profile":False})
        report=p.summarize(rows,set())
        self.assertEqual(report["cases"],300)
        for wrong in (rows[:-1],rows[::-1],rows[:-1]+[rows[0]]):
            with self.assertRaises(ValueError):
                p.summarize(wrong,set())
        with self.assertRaises(ValueError):
            p.summarize(rows,{rows[0]["pcm_sha256"]})
        changed=[dict(r) for r in rows]
        changed[0]["section_source"]=[0,1,2]
        with self.assertRaises(ValueError):
            p.summarize(changed,set())
        changed[0]["section_source"]=None
        changed[0]["after"]=dict(changed[0]["after"],result="correct")
        with self.assertRaises(ValueError):
            p.summarize(changed,set())

if __name__=="__main__":
    unittest.main()
