"""Isolated composition controls; these do not substitute for audio captures."""
import copy
import contextlib
import io
import unittest
from music_terminal_composition import compose, summarize

A = (4, 32769, 1)
B = (4, 32769, 2)
C = (0, 1, 1)
D = (4, 32769, 3) # same BPM as A, deliberately distinct source
BOARD = {A: 72., B: 144., C: 72., D: 72.}


def profile(anchor):
    return {"incumbent":list(anchor),"candidates":[{"source":list(k),"bpm":b}
            for k,b in BOARD.items() if k[0]==anchor[0]]}


def fixtures(base=None, metric=None, pulse=None, section=None, transition=None, grid=None, layers=None, unresolved=False):
    bpm=None if base is None else BOARD[base]
    raw=(bpm,"base_unchanged",dict(BOARD))
    r=(raw, None if metric is None else (metric,BOARD[metric]),
       None if pulse is None else (pulse,BOARD[pulse]), layers, unresolved)
    p=None if base is None else profile(base)
    active=base or pulse or metric
    return ((r,r),p,None if section is None else (section,BOARD[section]),
            None if active is None else profile(active),transition,
            grid if grid is not None else {"source":None,"bpm":bpm,"route":"base"})


def pause(source=A):
    return {"source":list(source),"proposed":list(source),"reason":"unique_role","gaps":[{}],
            "roles":[{"source":list(source),"bpm":BOARD[source],"gate":"eligible","local":True}]}


def active():
    return {"active_regions":2,"pcm_flux_replay":"PASS_RELATIVE_TO_EMITTED_RAW_EVENTS","pcm_flux_events":100,
            "strict":False,"pulse":False,"fusion":0,"uncovered":0}


class CompositionTests(unittest.TestCase):
    def test_base_selected_exact_source_not_equal_bpm_alias(self):
        out=compose(*fixtures(base=D))
        self.assertEqual(out["baseline"]["source"],list(D))
        self.assertEqual(out["p4p6_grid"]["source"],list(D))
        self.assertEqual(out["pause_gate"],"not_captured")

    def test_base_hold(self):
        out=compose(*fixtures())
        self.assertIsNone(out["baseline"]["bpm"])
        self.assertIsNone(out["p4p6_grid"]["source"])

    def test_metric_preference(self):
        self.assertEqual(compose(*fixtures(metric=A))["p4p6"],{"source":list(A),"bpm":72.,"route":"metric_phase"})

    def test_strict_preference(self):
        self.assertEqual(compose(*fixtures(pulse=A))["p4p6"]["route"],"strict_pulse")

    def test_section_replacement(self):
        out=compose(*fixtures(base=B,section=A))
        self.assertEqual(out["baseline"]["bpm"],144.)
        self.assertEqual(out["p4p6"],{"source":list(A),"bpm":72.,"route":"section"})

    def test_transition_veto(self):
        out=compose(*fixtures(base=A,transition=(A,B,192000)))
        self.assertEqual(out["p4p6"],{"source":None,"bpm":None,"route":"transition_veto"})

    def test_grid_promote(self):
        g={"source":list(A),"bpm":72.,"route":"promote"}
        out=compose(*fixtures(grid=g,unresolved=True))
        self.assertEqual(out["p4p6_grid"],{"source":list(A),"bpm":72.,"route":"grid_promote"})

    def test_grid_veto(self):
        g={"source":list(A),"bpm":None,"route":"veto"}
        self.assertEqual(compose(*fixtures(grid=g))["p4p6_grid"]["route"],"grid_veto")

    def test_existing_scalar_pause_correction(self):
        out=compose(*fixtures(base=B),pause=pause(),active=active())
        self.assertEqual(out["pause_correction"],{"source":list(A),"bpm":72.,"route":"pause_correction"})
        self.assertEqual(out["p4p6"]["source"],list(B))

    def test_pause_no_new_scalar(self):
        out=compose(*fixtures(),pause=pause(),active=active())
        self.assertEqual(out["pause_gate"],"hold_preserved")
        self.assertIsNone(out["pause_correction"]["source"])

    def test_pause_no_override_transition(self):
        out=compose(*fixtures(base=B,transition=(A,B,192000)),pause=pause(),active=active())
        self.assertEqual(out["pause_correction"]["route"],"transition_veto")

    def test_pause_no_override_grid(self):
        for route,bpm in (("promote",72.),("veto",None)):
            out=compose(*fixtures(grid={"source":list(A),"bpm":bpm,"route":route}),pause=pause(B),active=active())
            self.assertEqual(out["pause_correction"],out["p4p6_grid"])
            self.assertEqual(out["pause_gate"],"hold_preserved")

    def test_same_source_no_correction(self):
        out=compose(*fixtures(base=A),pause=pause(),active=active())
        self.assertEqual(out["pause_gate"],"same_source")
        self.assertEqual(out["pause_correction"],out["p4p6_grid"])

    def test_same_bpm_different_source_not_collapsed(self):
        out=compose(*fixtures(base=D),pause=pause(),active=active())
        self.assertEqual(out["pause_correction"]["source"],list(A))
        self.assertEqual(out["pause_correction"]["route"],"pause_correction")

    def test_pause_abstention_preserves_existing(self):
        p={"source":None,"reason":"local_missing"}
        out=compose(*fixtures(base=A),pause=p,active=active())
        self.assertEqual(out["pause_correction"],out["p4p6_grid"])

    def test_reject_foreign_same_bpm_and_forged_bpm(self):
        for p in ([4,32769,99],[4,32769,0],[4,1,1],[True,8193,1]):
            with self.subTest(p=p), self.assertRaises(ValueError):
                compose(*fixtures(grid={"source":p,"bpm":72.,"route":"promote"}))
        with self.assertRaises(ValueError):
            compose(*fixtures(grid={"source":list(A),"bpm":144.,"route":"promote"}))

    def test_reject_multiple_proposals(self):
        with self.assertRaises(ValueError): compose(*fixtures(metric=A,pulse=B))
        with self.assertRaises(ValueError): compose(*fixtures(base=A,pulse=B))
        with self.assertRaises(ValueError): compose(*fixtures(metric=A,grid={"source":list(B),"bpm":144.,"route":"promote"}))
        with self.assertRaises(ValueError): compose(*fixtures(layers=((A,72.),(B,144.)),unresolved=True,grid={"source":list(A),"bpm":72.,"route":"promote"}))

    def test_reject_forged_section_profile(self):
        x=list(fixtures(base=A));x[1]["incumbent"]=list(B)
        with self.assertRaises(ValueError): compose(*x)
        x=list(fixtures(base=A,section=B));x[1]["candidates"]=[r for r in x[1]["candidates"] if r["source"]!=list(B)]
        with self.assertRaises(ValueError): compose(*x)

    def test_reject_forged_transition(self):
        with self.assertRaises(ValueError): compose(*fixtures(base=A,transition=(B,D,192000)))
        with self.assertRaises(ValueError): compose(*fixtures(base=A,transition=(A,B,0)))
        with self.assertRaises(ValueError): compose(*fixtures(transition=(A,B,192000)))

    def test_reject_grid_base_changed(self):
        with self.assertRaises(ValueError): compose(*fixtures(base=B,grid={"source":None,"bpm":72.,"route":"base"}))

    def test_reject_pause_incomplete_and_forged_source(self):
        with self.assertRaises(ValueError): compose(*fixtures(base=B),pause=pause())
        p=pause();p["proposed"]=list(B)
        with self.assertRaises(ValueError): compose(*fixtures(base=B),pause=p,active=active())
        p=pause();p["reason"]="local_missing"
        with self.assertRaises(ValueError): compose(*fixtures(base=B),pause=p,active=active())
        p=pause();p["roles"][0]["local"]=False
        with self.assertRaises(ValueError): compose(*fixtures(base=B),pause=p,active=active())
        p=pause();p["roles"][0]["bpm"]=144.
        with self.assertRaises(ValueError): compose(*fixtures(base=B),pause=p,active=active())

    def test_reject_pause_without_pcm_replay_or_with_conflict(self):
        for field,value in (("strict",True),("pulse",True),("fusion",1),("uncovered",1),
                            ("active_regions",1),("pcm_flux_events",0),("pcm_flux_replay","NOT_RUN")):
            d=active();d[field]=value
            with self.subTest(field=field), self.assertRaises(ValueError):
                compose(*fixtures(base=B),pause=pause(),active=d)

    def test_summary_rejects_missing_cohort(self):
        with self.assertRaises(ValueError): summarize("R01", "original", [])

    def test_summary_preserves_base_grid_and_pause_ledgers(self):
        rows=[]
        for i in range(300):
            d=compose(*fixtures(base=B),pause=pause(),active=active())
            for k in ("baseline","p4p6","p4p6_grid","pause_correction"):
                d[k]["outcome"]="correct" if d[k]["bpm"]==72. else "wrong_candidate_present"
            rows.append({"case_id":f"p5_{i:04}","family":"fixture","pcm_sha256":f"{i:064x}",
                         "pair_reference":False,"before":"wrong_candidate_present",
                         "terminal_grid":{"before":"wrong_candidate_present"},"terminal_composition":d})
        with contextlib.redirect_stdout(io.StringIO()): report=summarize("R01","prospective",rows)
        self.assertEqual(report["by_family"]["all"]["pause_wrong_to_correct"],300)
        for edit in (lambda x:x[0].update(pcm_sha256=x[1]["pcm_sha256"]),
                     lambda x:x[0]["terminal_composition"]["p4p6"].update(outcome="correct"),
                     lambda x:x[0]["terminal_composition"].update(pause_correction=None),
                     lambda x:x[0]["terminal_composition"]["p4p6_grid"].update(bpm=None,outcome="held_candidate_present")):
            bad=copy.deepcopy(rows);edit(bad)
            with self.assertRaises(ValueError): summarize("R01","prospective",bad)

    def test_inputs_not_mutated(self):
        x=fixtures(base=B);p=pause();a=active();before=copy.deepcopy((x,p,a))
        compose(*x,pause=p,active=a)
        self.assertEqual((x,p,a),before)

if __name__=="__main__":
    unittest.main()
