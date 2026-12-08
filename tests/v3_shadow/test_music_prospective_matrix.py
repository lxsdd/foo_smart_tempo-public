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
