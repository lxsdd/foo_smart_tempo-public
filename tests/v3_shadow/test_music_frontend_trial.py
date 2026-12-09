"""A1 dispatch and paired score contract regressions, not host evidence."""
import contextlib
import copy
import hashlib
import io
import unittest
from unittest.mock import patch
import music_frontend_trial as frontend
import music_pulse_research as pulse

def captures():
    def observation(case,kind):
        cid,family=case[:2]
        digest=hashlib.sha256(cid.encode("ascii")).hexdigest()
        result={"case_id":cid,"family":family,"bpm":None,
                "result":"non_scalar_hold" if kind=="non_scalar" else "held_candidate_present"}
        row={"case_id":cid,"family":family,"pcm_sha256":digest,"baseline":result}
        transition={"case_id":cid,"family":family,"pcm_sha256":digest,"after":dict(result)}
        return row,transition
    orig=[]
    for case in frontend.matrix.cases():
        refs=frontend.matrix.reference(case)
        row,t=observation(case,"scalar" if refs else "non_scalar")
        row["strict_layer_outcome"]=None
        orig.append((row,None,None,t,None,None))
    stress=[]
    for case in frontend.prospective.cases():
        kind="non_scalar" if case[1] in frontend.prospective.NON_SCALAR else "scalar"
        row,t=observation(case,kind)
        row.update(reference_kind=kind,strict_pair=None)
        stress.append((row,t,None,None))
    return orig,stress

class FrontendTrialTests(unittest.TestCase):
    def test_cli_dispatch_after_frozen_baseline(self):
        # The former bug overwrote argparse's result in the baseline report.
        # Run the actual entry point with an isolated capture/report boundary.
        # An error in the baseline must prevent research dispatch.
        original,stress=captures()
        for flags,enabled,fail in (([],False,False),(["--frontend-trial"],True,False),
                                  (["--frontend-trial"],False,True)):
            with self.subTest(flags=flags,fail=fail), \
                    patch("sys.argv",["music_pulse_research.py","--cxx","clang++","--jobs","1",*flags]), \
                    patch.object(pulse.subprocess,"run"), \
                    patch.object(pulse,"run_case",side_effect=lambda binary,case:original[int(case[0][3:])]), \
                    patch.object(pulse.prospective,"evaluate",return_value=stress), \
                    patch.object(pulse,"report_baseline",side_effect=ValueError("baseline rejected") if fail else None) as baseline, \
                    patch.object(frontend,"run") as research:
                if fail:
                    with self.assertRaisesRegex(ValueError,"baseline rejected"):
                        pulse.main()
                else:
                    pulse.main()
                baseline.assert_called_once_with(original,stress,pulse.matrix.cases())
                if enabled:
                    research.assert_called_once()
                    args=research.call_args.args
                    self.assertEqual(args[:4],("clang++",1,original,stress))
                    self.assertGreaterEqual(args[4],0.)
                    self.assertIs(args[5],pulse.analyze_pcm)
                else:
                    research.assert_not_called()

    def test_full_cohort_projection_and_distinct_pair_denominator(self):
        original,stress=captures()
        a=frontend.project(original,stress)
        self.assertEqual(len(a),1300)
        b=copy.deepcopy(a)
        b[0]["p4p6"].update(bpm=72.,result="correct")
        b[600]["pair"]="correct_pair"
        b[-1]["p4p6"].update(bpm=100.,result="non_scalar_accept")
        with contextlib.redirect_stdout(io.StringIO()):
            report=frontend.summarize("A1",a,b,1.)
        counts=report["counts"]
        self.assertEqual(counts["original/scalar"]["p4p6_correct"],1)
        self.assertEqual(counts["original/pair_reference"]["pair_correct_pair"],1)
        self.assertEqual(counts["original/pair_reference"].get("p4p6_correct",0),0)
        self.assertEqual(counts["prospective/non_scalar"]["p4p6_non_scalar_accept"],1)
        self.assertEqual(report["paired_vs_A0"]["original/scalar"]["p4p6_held_to_correct"],1)
        b[0]["pcm"]="0"*64
        with self.assertRaisesRegex(ValueError,"paired PCM"):
            frontend.summarize("A1",a,b,1.)

    def test_capture_admission_rejects_bad_identity_and_outcome(self):
        original,stress=captures()
        for mutate in (
            lambda a,b:a.pop(),
            lambda a,b:a[0][0].update(case_id=a[1][0]["case_id"]),
            lambda a,b:a[0][3].update(pcm_sha256="0"*64),
            lambda a,b:a[0][3]["after"].update(family="swing"),
            lambda a,b:a[0][3]["after"].update(result="non_scalar_hold"),
            lambda a,b:a[0][3]["after"].update(result="correct",bpm=None),
            lambda a,b:b[0][0].update(reference_kind="non_scalar"),
            lambda a,b:b[0][0].update(strict_pair="fabricated")):
            a,b=copy.deepcopy((original,stress))
            mutate(a,b)
            with self.assertRaises(ValueError):
                frontend.project(a,b)

if __name__=="__main__":
    unittest.main()
