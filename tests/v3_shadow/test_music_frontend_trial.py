"""A1 dispatch and paired score contract regressions, not host evidence."""
import contextlib
import copy
import hashlib
import io
import unittest
from unittest.mock import patch
import music_frontend_trial as frontend
import music_pulse_research as pulse
import music_late_trial as late
import music_pause_trial as pause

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
        row["strict_layer_sources"]=None
        orig.append((row,None,None,t,None,None))
    stress=[]
    for case in frontend.prospective.cases():
        kind="non_scalar" if case[1] in frontend.prospective.NON_SCALAR else "scalar"
        row,t=observation(case,kind)
        row.update(reference_kind=kind,strict_pair=None,strict_layer_sources=None)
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

    def test_structure_audit_covers_every_prospective_pair(self):
        original,stress=captures()
        sources=[[4,32769,1],[4,32769,2]]
        scalar=stress[0][0]
        scalar["strict_layer_sources"]=sources
        # Historical prospective v1 intentionally left strict_pair empty
        # outside dual_layer. The new additive audit must count this pair.
        self.assertIsNone(scalar["strict_pair"])
        dual=next(x[0] for x in stress if x[0]["family"]=="dual_layer")
        dual.update(strict_layer_sources=sources,strict_pair="correct_pair")
        projected=frontend.project(original,stress)
        structured=frontend.structure_rows("A0",original,stress,projected)
        with contextlib.redirect_stdout(io.StringIO()):
            report=frontend.summarize_structure("A0",structured,structured)
        c=report["counts"]
        self.assertEqual(c["prospective/scalar"]["unexpected_pair"],1)
        self.assertEqual(c["prospective/pair_reference"]["cases"],30)
        self.assertEqual(c["prospective/pair_reference"]["correct_pair"],1)
        self.assertEqual(c["prospective/pair_reference"]["missing_pair"],29)
        self.assertEqual(c["prospective/non_scalar"]["cases"],90)
        self.assertEqual(c["original/pair_reference"]["missing_pair"],200)

    def test_r01_structure_only_preserves_both_scalar_paths_and_capture_arm(self):
        original,stress=captures()
        projected=frontend.project(original,stress)
        base=frontend.structure_rows("A0",original,stress,projected)
        r01=frontend.structure_rows("R01",original,stress,projected)
        pair_sources=[[4,32769,10],[4,32769,11]]
        def pair(row,status):
            row.update(pair_sources=pair_sources,pair_status=status,source_arm="R01")
        pair(r01[600],"correct_pair")
        pair(r01[601],"unexpected_pair")
        # A selected scalar blocks importing even a seemingly correct pair.
        base[601]["p4p6"]=dict(base[601]["p4p6"],bpm=120.,result="correct")
        # The predicate is label-blind: the same evidence in a scalar class
        # is still admitted to the research role and scored as unexpected.
        pair(r01[0],"unexpected_pair")
        combined=frontend.r01_pair_only(base,r01)
        self.assertEqual(combined[600]["source_arm"],"R01")
        self.assertEqual(combined[600]["pair_sources"],pair_sources)
        self.assertIsNone(combined[601]["pair_sources"])
        self.assertEqual(combined[0]["pair_status"],"unexpected_pair")
        self.assertTrue(all(a[k]==b[k] for a,b in zip(base,combined) for k in ("terminal","p4p6")))
        # Existing A0 pair stays attached to A0 even when R01 offers another.
        base[600].update(pair_sources=[[4,32769,5],[4,32769,6]],
                         pair_status="unexpected_pair",source_arm="A0")
        self.assertEqual(frontend.r01_pair_only(base,r01)[600]["source_arm"],"A0")
        r01[0]["pcm"]="0"*64
        with self.assertRaisesRegex(ValueError,"structure paired identity"):
            frontend.r01_pair_only(base,r01)

    def test_structure_rejects_missing_duplicate_foreign_and_mislabeled_sources(self):
        original,stress=captures()
        projected=frontend.project(original,stress)
        for changes in ({"strict_pair":"correct_pair"},
                        {"strict_layer_sources":[[4,32769,1],[4,32769,1]]},
                        {"strict_layer_sources":[[0,1,1],[4,32769,2]]},
                        {"strict_layer_sources":[[4,32769,True],[4,32769,2]]},
                        {"strict_layer_sources":[[4,32769,1],[4,32769,2]],"strict_pair":"correct_pair"}):
            a,b=copy.deepcopy((original,stress))
            b[0][0].update(changes)
            with self.assertRaises(ValueError):
                frontend.structure_rows("A0",a,b,projected)
        a,b=copy.deepcopy((original,stress))
        a[0][0]["strict_layer_sources"]=[[4,32769,1],[4,32769,2]]
        with self.assertRaisesRegex(ValueError,"structure unexpected pair mislabeled"):
            frontend.structure_rows("A0",a,b,projected)
        with self.assertRaisesRegex(ValueError,"unknown capture arm"):
            frontend.structure_rows("foreign",original,stress,projected)
        base=frontend.structure_rows("A0",original,stress,projected)
        r01=frontend.structure_rows("R01",original,stress,projected)
        r01[0].update(pair_sources=[[4,32769,1],[4,32769,2]],source_arm="A1",pair_status="unexpected_pair")
        with self.assertRaisesRegex(ValueError,"foreign source arm"):
            frontend.r01_pair_only(base,r01)

    def test_late_role_receipt_and_independent_section_replay(self):
        board={(4,32769,1):120.,(4,32769,2):60.}
        local=" ".join(f"{32770+i} 1" for i in range(7))
        def role(serial,bpm,scores):
            return f"LATE_ROLE 32769 {serial} {bpm} eligible 1 .8 1.5 1 7 4 {local} {scores}"
        good=["LATE_HEADER unique_role 2 32769 1",
              role(1,120,".8 .8 .8 .8"),role(2,60,".5 .5 .5 .5")]
        self.assertEqual(late.admit(good,board)["source"],[4,32769,1])
        for bad in ([good[0],good[2],good[1]],good[:-1],
                    [good[0].replace("32769 1","32769 2"),*good[1:]],
                    [good[0],good[1].replace("32770 1","32799 1"),good[2]],
                    [good[0],good[1].replace("120","121",1),good[2]],
                    [good[0],good[1],role(2,60,".79 .79 .79 .79")],
                    [good[0],good[1],role(2,60,".5 .5 .9 .9")]):
            with self.assertRaises(ValueError):
                late.admit(bad,board)
        held=["LATE_HEADER no_unique_role 2 0 0",good[1],
              role(2,60,".5 .5 .9 .9")]
        self.assertIsNone(late.admit(held,board)["source"])
        spread=f"LATE_ROLE 32769 2 60 rate_variation 1 .8 1.5 0 7 0 {local}"
        self.assertEqual(late.admit([good[0],good[1],spread],board)["source"],[4,32769,1])
        with self.assertRaises(ValueError):
            late.admit([good[0],good[1],spread.replace("1 .8","1 .3")],board)
        self.assertEqual(late.split("original\n"+"\n".join(good)+"\nCOMPLETE 384000"),
                         ("original\nCOMPLETE 384000",good))
        with self.assertRaises(ValueError):
            late.split("original\n"+good[1]+"\nCOMPLETE 384000")

    def test_pause_receipt_replays_pcm_and_preserves_competing_role(self):
        from array import array
        import sys
        rate=frontend.matrix.RATE
        a,b=6*rate,10*rate
        radius=int(.045*rate);guard=2*radius
        lo,hi=a+guard,b-guard
        samples=array("h",[3277])*frontend.matrix.FRAMES
        # Leave margins so the entire FFT support inside the quiet interval
        # has low energy. Adjacent event windows remain high-energy.
        samples[a+radius+256:b-radius-256]=array("h",[10])*(b-a-2*radius-512)
        if sys.byteorder!="little":
            samples.byteswap()
        pcm=samples.tobytes()
        peak=pause.pcm_peak(pcm,lo,hi)
        left=pause.pcm_peak(pcm,a-radius,a+radius+1)
        right=pause.pcm_peak(pcm,b-radius,b+radius+1)
        self.assertLessEqual(peak,.1*min(left,right))
        board={(4,32769,1):120.,(4,32769,2):60.}
        gap=f"PAUSE_GAP {a} {b} {lo} {hi} {peak} {left} {right}"
        bins=pause.bin_count(pause.spans([dict(begin=lo,end=hi)]))
        first=f"PAUSE_ROLE 32769 1 120 eligible 1 {bins} "+" ".join([".8"]*bins)
        rival=f"PAUSE_ROLE 32769 2 60 eligible 0 {bins} "+" ".join([".5"]*bins)
        events=f"PAUSE_EVENTS 2 {a} {b}"
        good=["PAUSE_HEADER unique_role 1 2 32769 1 32769 1",events,gap,first,rival]
        self.assertEqual(pause.admit(good,board,pcm)["source"],[4,32769,1])
        for bad in ([good[0],events,gap.replace(str(lo),str(lo+1),1),first,rival],
                    [good[0],events,f"PAUSE_GAP {a} {b} {lo} {hi} 0 {left} {right}",first,rival],
                    [good[0],events,gap,first,rival.replace("32769 2","32769 3")],
                    [good[0],events,gap,first,rival.replace(".5",".79")],
                    [good[0],events,gap,first.replace("eligible 1","eligible 0"),rival],
                    [good[0],gap,first,rival],
                    [good[0],f"PAUSE_EVENTS 3 {a} {b}",gap,first,rival],
                    [good[0],f"PAUSE_EVENTS 2 {b} {a}",gap,first,rival],
                    [good[0],f"PAUSE_EVENTS 2 {a} {a}",gap,first,rival],
                    [good[0],f"PAUSE_EVENTS 2 {a} {frontend.matrix.FRAMES}",gap,first,rival],
                    [good[0],f"PAUSE_EVENTS 3 {a} {(a+b)//2} {b}",gap,first,rival],
                    ["PAUSE_HEADER no_observed_pause 0 0 0 0 0 0",events]):
            with self.assertRaises(ValueError):
                pause.admit(bad,board,pcm)
        held=["PAUSE_HEADER layer_structure_conflict 1 2 32769 1 0 0",events,gap,first,rival]
        self.assertIsNone(pause.admit(held,board,pcm)["source"])
        no_pause="PAUSE_HEADER no_observed_pause 0 0 0 0 0 0"
        self.assertEqual(pause.admit([no_pause,"PAUSE_EVENTS 0"],board,pcm)["gaps"],[])
        self.assertEqual(pause.admit([no_pause,f"PAUSE_EVENTS 3 {a} {(a+b)//2} {b}"],board,pcm)["gaps"],[])
        text="original\n"+"\n".join(good)+"\nCOMPLETE 384000"
        self.assertEqual(pause.split(text),("original\nCOMPLETE 384000",good))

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
