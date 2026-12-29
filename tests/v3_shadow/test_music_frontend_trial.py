"""A1 dispatch and paired score contract regressions, not host evidence."""
import contextlib
import copy
import hashlib
import io
import json
import unittest
from unittest.mock import patch
import music_frontend_trial as frontend
import music_pulse_research as pulse
import music_late_trial as late
import music_pause_trial as pause
import music_pause_conflict as active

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

class PairPathTests(unittest.TestCase):
    def test_compound_shared_beats_are_not_extra_votes(self):
        from v3_event_ledger import compound_cycles
        def probe(events):
            return compound_cycles(sorted(events),0,120,12000,288000)
        grid = set(range(0,288000,3000))
        self.assertEqual(probe(grid),(0,0))
        for phase in (0,750,1500,3000):
            other = set(range(phase,288000,8000))
            self.assertEqual(probe(grid|other),(6,12))
            self.assertEqual(probe(grid|{t for t in other if t<144000})[0],0)

    def test_indexed_residual_boundaries(self):
        from v3_event_ledger import residual_trains
        import random
        rng = random.Random(731)
        for rate in (16000,44100):
            extent = rate*24
            for bpm in (60,97.49,144,173.013,359):
                period = rate*60/bpm
                tol = min(.020*rate,.08*period)
                raw = sorted({round(k*period/2+delta)
                              for k in range(1,44)
                              for delta in (-tol,0,tol,period/8,period/8+tol)}
                             | {rng.randrange(extent) for _ in range(80)})
                args = (raw,round(period/4),bpm,rate,extent)
                self.assertEqual(residual_trains(*args),residual_trains(*args,indexed=True))

    def test_residual_clock_requires_observed_intervals(self):
        from v3_event_ledger import residual_trains
        def probe(events):
            return residual_trains(events,0,60,1000,24000)
        self.assertEqual(probe(range(0,24000,500)),(0,(0,0,0),(0,0,0)))
        for stride in (3,5):
            for phase in (125,375,625,875):
                events = list(range(phase,24000,stride*500))
                idx = 1 if stride==3 else 2
                self.assertGreater(probe(events)[idx][0],0)
                self.assertEqual(probe(events[::2])[idx][0],0)
                self.assertEqual(probe([t for t in events if t<12000])[idx][0],0)
        self.assertEqual(probe([11875,13375])[1],(0,0,0))
        self.assertEqual(probe([375,1875,6375,7875,12375,13875,18375,19875])[1],(2,4,1))
        self.assertEqual(probe([375,1875,3375,12375,13875,15375])[1],(2,4,2))

    def test_envelope_is_polarity_and_gain_invariant(self):
        from v3_event_ledger import fingerprints
        import struct
        def capture(gain):
            pcm = bytearray(96000)
            for i in range(4000,44000,4000):
                for j in range(120):
                    struct.pack_into("<h",pcm,2*(i+j),gain*(120-j)*(-1)**j)
            envelope = []
            grid = list(range(4000,44000,8000))
            before = fingerprints(pcm,grid,16000,120)
            self.assertEqual(before,fingerprints(pcm,grid,16000,120,envelope))
            levels = []
            fingerprints(pcm,grid,16000,120,level=levels)
            self.assertEqual(len(levels),len(envelope))
            self.assertGreater(len(levels),1)
            self.assertEqual(len(set(v for _,_,v in levels)),1)
            self.assertTrue(envelope)
            return envelope
        self.assertEqual(capture(1),capture(-3))

    def test_delete_beat_keeps_phase_and_period_scope(self):
        from v3_event_ledger import delete_beat_check,transfer_scores
        rows = [(i,i>=24,(float(i%3==1),)) for i in range(48)]
        self.assertEqual(delete_beat_check(rows,transfer_scores(rows)),("peak",(3,1),24,0,0))
        self.assertEqual(delete_beat_check([],[]),("missing",))

    def test_blind_phase_competes_across_periods(self):
        from v3_event_ledger import blind_rotation
        def score(rows):
            return blind_rotation(("held",(),120,rows))
        rows = [(s,p,0.,0.) for s in (3,5) for p in range(s)]
        rows[0] = (3,0,9.,-1.)
        rows[-1] = (5,4,1.,2.)
        self.assertEqual(score(rows)[2],(5,4))
        self.assertEqual(score(rows),score(rows[::-1]))
        rows[1] = (3,1,1.,3.)
        self.assertEqual(score(rows)[0],"tie")
        with self.assertRaises(ValueError):
            score(rows[:-1])
        self.assertEqual(score([]),("missing",))

    def test_rotation_origin_and_abstention(self):
        def observe(origin, scores, bpm=120):
            row=dict(transfer_origin=origin,role_transfer=("held",(),bpm,scores))
            return frontend.rotation_audit(("x","other",120,0),(1.5,0.,"tone"),row)
        scores = [(3,p,float(p==1),1.) for p in range(3)]
        self.assertEqual(observe(9920,scores),"joint")
        self.assertEqual(observe(1920,scores),"shifted")
        self.assertEqual(observe(3920,scores),"unaligned")
        self.assertEqual(observe(9920,scores,60),"other_grid")
        self.assertEqual(observe(9920,[]),"missing")

    def test_timing_pairs_are_source_bound(self):
        held = ("hold","base","proposed",None)
        scalar = ("scalar","metric_phase","proposed",120.)
        pair = ("layers","base","proposed",None)
        records = {(cid,r,p,t): ("single",120.,held,scalar,pair)
                   for cid in frontend.FOCUS for r in (1.5,2.5)
                   for p in (0.,.5) for t in ("soft_pair","moving_pair")}
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(frontend.matched_summary(records),
                             {("single","base","scalar","layers"):144})
            key = next(iter(records))
            records[key] = ("single",120.,held,scalar,("scalar","base","proposed",None))
            with self.assertRaises(ValueError):
                frontend.matched_summary(records)
            del records[key]
            with self.assertRaises(ValueError):
                frontend.matched_summary(records)

    def test_terminal_pair_provenance(self):
        from v3_event_ledger import verify_pair
        d = dict(source=None, bpm=None, route="base")
        pair = (((4,32769,1),120.), ((4,32769,2),80.))
        line = "PREVIEW_PAIR 32769 1 120 32769 2 80"
        self.assertEqual(verify_pair(line,d,pair),pair)
        self.assertIsNone(verify_pair("PREVIEW_PAIR NONE",d,None))
        for bad in (None, "PREVIEW_PAIR NONE", line+" x", line.replace("80","80.001"),
                    line.replace(" 2 ", " 3 ")):
            with self.assertRaises(ValueError):
                verify_pair(bad,d,pair)
        for decision, strict in ((d,None),(d,pair[::-1]),(dict(d,bpm=120),pair)):
            with self.assertRaises(ValueError):
                verify_pair(line,decision,strict)

    def test_transfer_requires_both_roles_and_halves(self):
        from v3_event_ledger import transfer_scores
        for stride in (3,5):
            for phase in range(stride):
                rows = [(i,i>=60,(float(i%2),float(i%stride==phase))) for i in range(120)]
                scores = transfer_scores(rows)
                self.assertEqual([(s,p) for s,p,c,_ in scores if c>0],[(stride,phase)])
                self.assertEqual(transfer_scores(rows[:60]),[])
                self.assertEqual(transfer_scores(rows[::2]),[])
                stationary = [(i,h,(v[0],)) for i,h,v in rows]
                self.assertTrue(all(c==s==0 for _,_,c,s in transfer_scores(stationary)))
                separated = [(i,h,(v[1] if i%2 else 0.,)) for i,h,v in rows]
                self.assertTrue(all(c==0 for _,_,c,_ in transfer_scores(separated)))

    def test_transfer_rotation_balance_and_reversal(self):
        from v3_event_ledger import transfer_scores
        for stride in (3,5):
            # One phase is deliberately overrepresented in both halves.
            rows = [(i,i>=120,(float(i%stride==0),)) for i in range(240)
                    if i%stride==0 or i%120<4*stride]
            def scores(events):
                return [(p,c,s) for k,p,c,s in transfer_scores(events) if k==stride]
            self.assertEqual(scores(rows),[(0,1.,1.)]+[(p,0.,0.) for p in range(1,stride)])
            opposite = [(i,h,(-v if i%2 else v,)) for i,h,(v,) in rows]
            self.assertEqual(scores(opposite)[0],(0,-1.,1.))
            missing = [(i,h,v) for i,h,v in rows if not (h and i%stride==1)]
            self.assertEqual(scores(missing),[])

    def test_transfer_does_not_invent_sources(self):
        from v3_event_ledger import audit_roles, fingerprints
        d = dict(source=None, bpm=None)
        self.assertEqual(audit_roles(b"",d,None,None,{},16000),("no_grid",))
        self.assertEqual(audit_roles(b"",d,(1,2),None,{},16000),("layers",))
        self.assertEqual(fingerprints(bytes(96000),[8000,16000,24000],16000,120),[])
        self.assertEqual(fingerprints(bytes(96000),[8000,32000],16000,120),[])

    def test_absence_is_not_a_pass(self):
        row = dict(verified_preview=dict(bpm=None, route="base"), terminal_pair=None, shadow_probe_state="proposed")
        with self.assertRaises(ValueError):
            frontend.pair_disposition(row)
        row["verified_preview"]["bpm"] = 120
        self.assertEqual(frontend.pair_disposition(row)[0], "scalar")
        row["verified_preview"]["bpm"] = None
        row["terminal_pair"] = (1,2)
        self.assertEqual(frontend.pair_disposition(row)[0], "layers")
        row["terminal_pair"] = None
        row["shadow_probe_state"] = "close_rival"
        self.assertEqual(frontend.pair_disposition(row)[:3], ("hold","base","close_rival"))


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
                    patch.object(pulse,"run_case",side_effect=lambda binary,case,render_pcm:original[int(case[0][3:])]), \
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
                    self.assertIsNot(args[6].__self__, args[7].__self__)
                else:
                    research.assert_not_called()

    def test_baseline_and_replay_pcm(self):
        import tempfile
        from pathlib import Path
        case = pulse.matrix.cases()[0]
        with tempfile.TemporaryDirectory() as work:
            store = pulse.FixtureStore(Path(work)/"pcm", pulse.matrix.render)
            with patch.object(pulse, "analyze_pcm", side_effect=lambda b,p,c:p) as call:
                original = pulse.run_case("baseline", case, store.create)
                replay = pulse.run_case("arm", case, store.read)
            self.assertEqual(call.call_count, 2)
            self.assertEqual(original, replay)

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

    def test_all_configured_capture_arms_and_explicit_r01_comparison(self):
        original,stress=captures()
        sources=[[4,32769,1],[4,32769,2]]
        original[600][0].update(strict_layer_sources=sources,
                                strict_layer_outcome="correct_pair")
        projected=frontend.project(original,stress)
        structures={}
        for arm in ("A0",*(name for name,_ in frontend.ARMS)):
            structures[arm]=frontend.structure_rows(arm,original,stress,projected)
            self.assertEqual(structures[arm][600]["source_arm"],arm)
            self.assertIsNone(structures[arm][0]["source_arm"])
        for bad in ("foreign","R01_PAIR_ONLY","R03_ROLE_CONTEXT_VS_R01"):
            with self.assertRaisesRegex(ValueError,"unknown capture arm"):
                frontend.structure_rows(bad,original,stress,projected)
        name="R03_ROLE_CONTEXT_VS_R01"
        with contextlib.redirect_stdout(io.StringIO()):
            scalar=frontend.summarize(name,projected,projected,1.,reference_arm="R01")
            pair=frontend.summarize_structure(name,structures["R01"],
                         structures["R03_ROLE_CONTEXT"],reference_arm="R01")
        for report in (scalar,pair):
            self.assertEqual(report["reference_arm"],"R01")
            self.assertIn("paired_vs_R01",report)
            self.assertNotIn("paired_vs_A0",report)
        self.assertEqual(pair["counts"]["original/pair_reference"]["source_R03_ROLE_CONTEXT"],1)
        with self.assertRaisesRegex(ValueError,"comparison reference arm"):
            frontend.summarize(name,projected,projected,1.)
        with self.assertRaisesRegex(ValueError,"comparison reference arm"):
            frontend.summarize_structure(name,structures["R01"],structures["R03_ROLE_CONTEXT"])
        with self.assertRaisesRegex(ValueError,"comparison reference arm"):
            frontend.summarize("A1",projected,projected,1.,reference_arm="R01")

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

    def test_r04_hold_consensus_label_blind_ownership_and_conflicts(self):
        def row(bpm=None,proposal=None,scalar=None):
            return dict(p4p6=dict(bpm=bpm,result="held_candidate_present"),
                        scalar=dict(bpm=scalar,result="correct"),proposal=proposal,
                        pair_sources=None,guard=dict(regional=[],rivals=[]))
        base=row()
        a=row(proposal=[4,32769,1],scalar=120.)
        b=row(proposal=[4,32769,2],scalar=120.1)
        decide=frontend.roles.hold_consensus_decision
        before=copy.deepcopy((a,b,base))
        outcome,reason=decide(a,b,base)
        self.assertIs(outcome,a["scalar"])
        self.assertEqual(reason,"hold_recovered")
        self.assertEqual((a,b,base),before)
        # Different labels and reference families never select a tempo.
        a["scalar"]["result"]="wrong_candidate_present"
        a.update(kind="non_scalar",family="tempo_change")
        self.assertEqual(decide(a,b,base)[1],"hold_recovered")
        for field in ("regional","rivals"):
            bad=copy.deepcopy(b);bad["guard"][field]=[1]
            self.assertEqual(decide(a,bad,base)[1],"role_conflict")
        for i in range(3):
            changed=copy.deepcopy((a,b,base));changed[i]["pair_sources"]=[[4,32769,3],[4,32769,4]]
            self.assertEqual(decide(*changed)[1],"pair_evidence")
        for i in range(2):
            changed=copy.deepcopy((a,b,base));changed[i]["proposal"]=None
            self.assertEqual(decide(*changed)[1],"missing_paired_proposal")
        for value in (60.,240.,122.):
            bad=copy.deepcopy(b);bad["scalar"]["bpm"]=value
            self.assertEqual(decide(a,bad,base)[1],"tempo_disagreement")
        bad=copy.deepcopy(b);bad["p4p6"]["bpm"]=60.
        self.assertEqual(decide(a,bad,base)[1],"tempo_disagreement")
        bad=copy.deepcopy(b);bad["scalar"]["bpm"]=None
        self.assertEqual(decide(a,bad,base)[1],"proposal_not_selected")
        for value in (True,0.,float("nan"),float("inf")):
            bad=copy.deepcopy(b);bad["scalar"]["bpm"]=value
            with self.assertRaisesRegex(ValueError,"invalid BPM"):
                decide(a,bad,base)
        a["p4p6"]["bpm"]=137.
        self.assertIs(decide(a,b,base)[0],a["p4p6"])
        self.assertEqual(decide(a,b,base)[1],"incumbent_unchanged")

    def test_r04_hold_consensus_exact_cohort_report(self):
        original,stress=captures()
        projected=frontend.project(original,stress)
        base=frontend.structure_rows("A0",original,stress,projected)
        a,b=[[dict(id=x["id"],family=x["family"],kind=x["kind"],pcm=x["pcm"],
                   p4p6=dict(x["p4p6"]),scalar=dict(x["p4p6"]),
                   proposal=None,pair_sources=None,guard=dict(regional=[],rivals=[]))
              for x in base] for _ in range(2)]
        for rows,serial in ((a,1),(b,2)):
            rows[0].update(proposal=[4,32769,serial],scalar=dict(rows[0]["scalar"],bpm=120.,result="correct"))
            rows[600].update(proposal=[4,32769,serial],scalar=dict(rows[600]["scalar"],bpm=120.,result="wrong_candidate_present"))
        b[600]["pair_sources"]=[[4,32769,3],[4,32769,4]]
        with contextlib.redirect_stdout(io.StringIO()):
            report=frontend.roles.summarize_hold_consensus(a,b,base)
        self.assertEqual(report["cases"],1300)
        self.assertEqual(report["counts"]["scalar"]["consensus_correct"],1)
        self.assertEqual(report["counts"]["pair_reference"]["consensus_hold"],230)
        self.assertEqual(report["counts"]["pair_reference"]["reason_pair_evidence"],1)
        self.assertEqual(report["product_change"],"NONE")
        for changes in ({"pcm":"0"*64},{"kind":"non_scalar"}):
            bad=copy.deepcopy(b);bad[0].update(changes)
            with self.assertRaisesRegex(ValueError,"paired inventory"):
                frontend.roles.summarize_hold_consensus(a,bad,base)

    def test_r05_hold_blocker_diagnostic_inventory_and_ownership(self):
        original,stress=captures()
        projected=frontend.project(original,stress)
        base=frontend.structure_rows("A0",original,stress,projected)
        a,b=[[dict(id=x["id"],family=x["family"],kind=x["kind"],pcm=x["pcm"],
                   p4p6=dict(x["p4p6"]),scalar=dict(x["p4p6"]),
                   proposal=None,pair_sources=None,guard=dict(regional=[],rivals=[]))
              for x in base] for _ in range(2)]
        def traces(rows):
            return [dict(id=x["id"],pcm=x["pcm"],reason="no_observed_pause",
                         proposed=None,selected=None,gap_count=0,role_count=0,
                         eligible_count=0,local_count=0) for x in rows]
        t1,t3=traces(a),traces(b)
        source=[4,32769,1]
        a[0].update(proposal=source,p4p6=dict(a[0]["p4p6"],bpm=100.,result="wrong"),
                    scalar=dict(a[0]["scalar"],bpm=120.,result="correct"))
        t1[0].update(reason="unique_role",proposed=source,selected=source,
                     gap_count=1,role_count=2,eligible_count=1,local_count=1)
        t1[1].update(reason="local_missing",proposed=[4,32769,2],
                     gap_count=1,role_count=1,eligible_count=1)
        snapshot=copy.deepcopy((a,b,base,t1,t3))
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            report=frontend.roles.summarize_hold_blockers(a,b,base,t1,t3)
        self.assertEqual((a,b,base,t1,t3),snapshot)
        self.assertEqual(report["cases"],1300)
        self.assertEqual(report["counts"]["scalar"]["scalar_hold"],779)
        self.assertEqual(report["counts"]["scalar"]["b1b_output_changed"],1)
        self.assertEqual(report["counts"]["scalar"]["scalar_hold_pause_local_missing__no_observed_pause"],1)
        self.assertEqual(report["counts"]["pair_reference"]["cases"],230)
        self.assertEqual(report["counts"]["non_scalar"]["cases"],290)
        self.assertEqual(report["witnesses"],780)
        records=[json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(records[0]["issues"],["b1b_output_changed"])
        self.assertEqual(records[0]["consensus_bpm"],100.)
        self.assertEqual(records[0]["r01_pause"]["selected"],source)
        self.assertEqual(records[1]["r01_pause"]["proposed"],[4,32769,2])
        self.assertIsNone(records[1]["r01_pause"]["selected"])
        self.assertEqual(records[-1],report)
        for bad in (t3[:-1],t3+[t3[0]]):
            with self.assertRaisesRegex(ValueError,"paired inventory"):
                frontend.roles.summarize_hold_blockers(a,b,base,t1,bad)
        for changes,error in (({"pcm":"0"*64},"capture identity"),
                              ({"reason":"forged"},"source/reason"),
                              ({"selected":[4,32769,8]},"source/reason"),
                              ({"local_count":1},"pause inventory")):
            bad=copy.deepcopy(t3);bad[0].update(changes)
            with self.assertRaisesRegex(ValueError,error):
                frontend.roles.summarize_hold_blockers(a,b,base,t1,bad)

    def test_r05_trace_preserves_proposed_vs_selected_and_rejects_projection_tail(self):
        raw=dict(case_id="case",pcm_sha256="a"*64,pause_trial=dict(
            reason="local_missing",proposed=[4,32769,2],source=None,
            gaps=[{}],roles=[dict(gate="eligible",local=False),
                             dict(gate="active_unqualified",local=False)]))
        trace=frontend.roles.pause_trace([(raw,)],[])
        self.assertEqual(trace,[dict(id="case",pcm="a"*64,reason="local_missing",
                                     proposed=[4,32769,2],selected=None,gap_count=1,
                                     role_count=2,eligible_count=1,local_count=0)])
        original,stress=captures()
        projected=frontend.project(original,stress)
        base=frontend.structure_rows("A0",original,stress,projected)
        for args in ((original,stress,projected+[projected[0]],base),
                     (original,stress,projected,base+[base[0]]),
                     (original+[original[0]],stress,projected,base)):
            with self.assertRaisesRegex(ValueError,"role projection extent"):
                frontend.roles.project(*args)

    def test_r03_pair_only_retains_incumbents_and_all_scalar_paths(self):
        original,stress=captures()
        projected=frontend.project(original,stress)
        a,b,c=[frontend.structure_rows(arm,original,stress,projected)
               for arm in ("A0","R01","R03_ROLE_CONTEXT")]
        def pair(rows,i,arm,serial,status="correct_pair"):
            rows[i].update(pair_sources=[[4,32769,serial],[4,32769,serial+1]],
                           pair_status=status,source_arm=arm)
        pair(a,600,"A0",1,"unexpected_pair")
        pair(b,600,"R01",3)
        pair(c,600,"R03_ROLE_CONTEXT",5)
        pair(b,601,"R01",7)
        pair(c,601,"R03_ROLE_CONTEXT",9)
        pair(c,602,"R03_ROLE_CONTEXT",11)
        # Neither correct labels nor the scalar-reference class is a gate.
        pair(c,0,"R03_ROLE_CONTEXT",13,"unexpected_pair")
        # A scalar in any of the three captures and in either output
        # path prevents a new R03 pair. Preserve every original scalar.
        for i,(rows,key) in enumerate(((r,k) for r in (a,b,c)
                                      for k in ("terminal","p4p6")),603):
            pair(c,i,"R03_ROLE_CONTEXT",20+2*(i-603))
            rows[i][key]=dict(rows[i][key],bpm=120.,result="correct")
        before=copy.deepcopy((a,b,c))
        combined=frontend.r03_pair_only(a,b,c)
        self.assertEqual((a,b,c),before)
        self.assertEqual(combined[600],a[600])
        self.assertEqual(combined[601]["pair_sources"],b[601]["pair_sources"])
        self.assertEqual(combined[601]["source_arm"],"R01")
        self.assertEqual(combined[602]["pair_sources"],c[602]["pair_sources"])
        self.assertEqual(combined[602]["source_arm"],"R03_ROLE_CONTEXT")
        self.assertEqual(combined[0]["pair_status"],"unexpected_pair")
        self.assertTrue(all(combined[i]["pair_sources"] is None for i in range(603,609)))
        self.assertTrue(all(x[k]==y[k] for x,y in zip(a,combined) for k in ("terminal","p4p6")))
        with contextlib.redirect_stdout(io.StringIO()):
            report=frontend.summarize_structure("R03_PAIR_ONLY",a,combined)
        self.assertEqual(report["counts"]["original/pair_reference"]["source_R03_ROLE_CONTEXT"],1)
        self.assertEqual(report["counts"]["original/scalar"]["unexpected_pair"],1)
        mutated=copy.deepcopy(combined)
        mutated[602]["p4p6"]=dict(mutated[602]["p4p6"],bpm=120.,result="correct")
        with self.assertRaisesRegex(ValueError,"scalar projection drift"):
            frontend.summarize_structure("R03_PAIR_ONLY",a,mutated)
        for changes,pattern in (({"pcm":"0"*64},"paired identity"),
                                ({"source_arm":"R01"},"foreign source arm")):
            bad=copy.deepcopy(c)
            bad[602].update(changes)
            with self.assertRaisesRegex(ValueError,pattern):
                frontend.r03_pair_only(a,b,bad)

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

    def test_contextual_pause_requires_distinct_pcm_anchors_and_explicit_scope(self):
        from array import array
        import sys
        rate=frontend.matrix.RATE
        a,b=6*rate,10*rate
        ts=[int(t*rate) for t in (4.5,5,5.5,6,10,10.5,11,11.5)]
        samples=array("h",[655])*frontend.matrix.FRAMES
        for t in ts:
            samples[t-512:t+512]=array("h",[983 if t in (a,b) else 9830])*1024
        def pcm_of(x):
            copy=array("h",x)
            if sys.byteorder!="little":
                copy.byteswap()
            return copy.tobytes()
        pcm=pcm_of(samples)
        self.assertEqual(pause.replay_gaps(ts,pcm),[])
        gaps=pause.replay_gaps(ts,pcm,allow_contextual=True)
        self.assertEqual(len(gaps),1)
        self.assertTrue(gaps[0][7])
        events="PAUSE_EVENTS "+str(len(ts))+" "+" ".join(map(str,ts))
        gap="PAUSE_CONTEXT_GAP "+" ".join(map(str,gaps[0][:7]))
        good=["PAUSE_HEADER no_unique_role 1 0 0 0 0 0",events,gap]
        self.assertTrue(pause.admit(good,{},pcm,allow_contextual=True)["gaps"][0]["contextual"])
        with self.assertRaises(ValueError):
            pause.admit(good,{},pcm)
        with self.assertRaises(ValueError):
            pause.admit([good[0],events,gap.replace("PAUSE_CONTEXT_GAP","PAUSE_GAP")],{},pcm,allow_contextual=True)
        with self.assertRaises(ValueError):
            pause.admit(["PAUSE_HEADER no_observed_pause 0 0 0 0 0 0",events],{},pcm,allow_contextual=True)
        loud=array("h",samples)
        loud[8*rate:9*rate]=array("h",[1400])*rate
        self.assertEqual(pause.replay_gaps(ts,pcm_of(loud),allow_contextual=True),[])
        single=array("h",samples)
        for t in ts[1:3]:
            single[t-512:t+512]=array("h",[655])*1024
        self.assertEqual(pause.replay_gaps(ts,pcm_of(single),allow_contextual=True),[])

    def test_active_conflict_exact_sources_and_region_support(self):
        rate=frontend.matrix.RATE
        import math
        def source(serial,bpm,frames):
            period=60.*rate/bpm
            phase=abs(sum(complex(math.cos(2*math.pi*(t%period)/period),
                                  math.sin(2*math.pi*(t%period)/period))
                          for t in frames))/len(frames)
            return f"ACTIVE_SOURCE 32769 {serial} {bpm} {min(1.,len(frames)/(24*bpm/60))} {min(1.,phase)} {len(frames)/len(events)} {len(frames)} "+" ".join(map(str,frames))
        # Two exact frame grids, with a real missing event interval.
        a=[t for t in range(0,24*rate,8000) if not 8*rate<=t<12*rate]
        b=[t for t in range(1000,24*rate,12000) if not 8*rate<=t<12*rate]
        board={(4,32769,1):120.,(4,32769,2):80.}
        events=sorted(set(a)|set(b))
        t=dict(gaps=[dict(begin=8*rate,end=12*rate)],reason="layer_structure_conflict")
        s1,s2=source(1,120.,a),source(2,80.,b)
        regions=pause.spans(t["gaps"])
        joint=[active.joint_frames({"frames":a,"bpm":120.},{"frames":b,"bpm":80.},span) for span in regions]
        first=set(a)
        spectral=[f"ACTIVE_EVENT {t} "+("1 0 0 0 0 0" if t in first else "0 0 0 1 0 0") for t in events]
        edge="ACTIVE_EDGE 32769 1 32769 2 0 0 3 2 2 "+" ".join(f"{n} 1 1" for n in joint)
        head=f"ACTIVE_HEADER 1 1 0 2 1 {len(events)}"
        good=[head,*spectral,s1,s2,edge]
        r=active.admit(good,t,board,events)
        self.assertEqual(r["uncovered"],1)
        self.assertTrue(all(x["sustained"] and x["distinct"] for x in r["edges"][0]["regions"]))
        same=[f"ACTIVE_EVENT {t} 1 0 0 0 0 0" for t in events]
        same_edge="ACTIVE_EDGE 32769 1 32769 2 0 0 3 2 2 "+" ".join(f"{n} 1 0" for n in joint)
        r=active.admit([head,*same,s1,s2,same_edge],t,board,events)
        self.assertTrue(all(x["measured"] and not x["distinct"] for x in r["edges"][0]["regions"]))
        zeros=[f"ACTIVE_EVENT {t} 0 0 0 0 0 0" for t in events]
        unmeasured="ACTIVE_EDGE 32769 1 32769 2 0 0 3 2 2 "+" ".join(f"{n} 0 0" for n in joint)
        self.assertFalse(any(x["measured"] for x in active.admit([head,*zeros,s1,s2,unmeasured],t,board,events)["edges"][0]["regions"]))
        for bad in ([head,*spectral,s2,s1,edge],good[:-1],
                    [head,*spectral,s1,s2,edge.replace("32769 2","32769 9")],
                    [head,*spectral,s1,s2,edge.replace(f"{joint[0]} 1 1",f"{joint[0]+1} 1 1",1)],
                    [f"ACTIVE_HEADER 1 1 0 2 0 {len(events)}",*spectral,s1,s2],
                    [head,*spectral,s1.replace(" 120.0 "," 121.0 ",1),s2,edge],
                    [head,*spectral," ".join(s1.split()[:4]+["0","0","0"]+s1.split()[7:]),s2,edge],
                    [head,*spectral,s1,s2,same_edge],
                    [head,*same,s1,s2,edge],
                    [head,*zeros,s1,s2,edge],
                    [head,*spectral[1:],s1,s2,edge],
                    [head,spectral[1],spectral[0],*spectral[2:],s1,s2,edge],
                    [head,spectral[0].replace("1 0 0 0 0 0","nan 0 0 0 0 0"),*spectral[1:],s1,s2,edge]):
            with self.assertRaises(ValueError):
                active.admit(bad,t,board,events)
        with self.assertRaises(ValueError):
            active.admit(good,dict(t,reason="unique_role"),board,events)
        self.assertEqual(active.split("original\n"+"\n".join(good)+"\nCOMPLETE 384000"),
                         ("original\nCOMPLETE 384000",good))

    def test_spectral_replay_against_original_cpp_kernel(self):
        # Same deterministic comparison on each portable compiler. Compile
        # only the original isolated classifier, not another analyzer.
        from collections import Counter
        import os
        from pathlib import Path
        import random
        import subprocess
        import tempfile
        rng=random.Random(301216)
        rows=[];expected=[];counts=Counter()
        for i in range(600):
            mode=i%6;end=1000
            a=sorted(rng.sample(range(end),rng.randint(16,60)))
            b=sorted(rng.sample(range(end),rng.randint(16,60)))
            if mode==4:
                b=a.copy()
            if mode==5:
                b=b[:3]
            spectra={}
            for t in sorted(set(a)|set(b)):
                if mode==0:
                    flux=[rng.random()*.02 for _ in range(6)]
                    flux[0 if t in a else 3]=1
                elif mode==1:
                    flux=[1,0,0,0,0,0]
                elif mode==2:
                    flux=[0]*6
                else:
                    flux=[rng.random() for _ in range(6)]
                spectra[t]=flux
            result=active.spectral_replay({"frames":a},{"frames":b},(0,end),spectra)
            expected.append(result);counts[result]+=1
            rows.append(f"{end} {len(a)} {len(b)} {len(spectra)}\n"+
                        " ".join(map(str,a))+"\n"+" ".join(map(str,b))+"\n"+
                        "\n".join(str(t)+" "+" ".join(map(repr,f)) for t,f in spectra.items()))
        self.assertEqual(counts,{(True,True):100,(True,False):200,(False,False):300})
        harness=r"""#include "rhythm_layer_signature.hpp"
#include <iostream>
struct Event { std::uint64_t frame; std::array<double,6> flux; };
int main(){
 unsigned n;std::cin>>n;
 while(n--){
  std::uint64_t end;unsigned na,nb,ne;std::cin>>end>>na>>nb>>ne;
  std::vector<std::uint64_t>a(na),b(nb);std::vector<Event>e(ne);
  for(auto&t:a)std::cin>>t;
  for(auto&t:b)std::cin>>t;
  for(auto& x:e){std::cin>>x.frame;for(auto& f:x.flux)std::cin>>f;}
  auto r=smart_tempo::rhythm_layers::layer_separation(a,b,e,0,end);
  std::cout<<r.measured<<' '<<r.distinct<<'\n';
 }
}
"""
        with tempfile.TemporaryDirectory(prefix="st3-spectral-replay-") as work:
            source=Path(work)/"compare.cpp";binary=Path(work)/"compare"
            source.write_text(harness,encoding="utf-8")
            env=dict(os.environ,ASAN_OPTIONS="halt_on_error=1:detect_leaks=1",
                     UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
            subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-Wall","-Wextra","-Wpedantic","-Werror",
                            "-fsanitize=address,undefined","-fno-omit-frame-pointer","-no-pie",
                            "-I",str(Path(__file__).resolve().parent),str(source),"-o",str(binary)],
                           check=True,timeout=90,env=env)
            actual=subprocess.run([str(binary)],input=str(len(rows))+"\n"+"\n".join(rows)+"\n",
                                  text=True,capture_output=True,check=True,timeout=30,env=env)
            self.assertEqual(actual.stderr,"")
            self.assertEqual(actual.stdout.splitlines(),
                             [f"{int(m)} {int(d)}" for m,d in expected])

    def test_pcm_flux_replay_against_original_extractor(self):
        from array import array
        import math
        import os
        from pathlib import Path
        import random
        import subprocess
        import sys
        import tempfile
        import music_pcm_flux_replay as replay
        rng=random.Random(301217)
        frames=frontend.matrix.FRAMES
        samples=array("h")
        for i in range(frames):
            s=i//64000
            if s==0:
                v=0
            elif s==1:
                v=rng.randrange(-32768,32768)
            elif s==2:
                v=round(30000*math.sin(2*math.pi*100*i/16000))
            elif s==3:
                v=round(15000*(math.sin(2*math.pi*600*i/16000)+math.sin(2*math.pi*4000*i/16000)))
            elif s==4:
                v=32767 if i%799==0 else (-32768 if i%793==0 else 0)
            else:
                v=round(16000*math.sin(2*math.pi*3125*i/16000)*((i%8000)/8000))
            samples.append(v)
        if sys.byteorder!="little":
            samples.byteswap()
        pcm=samples.tobytes()
        indices=sorted({1,2,4792,*rng.sample(range(3,4792),597)})
        self.assertEqual(len(indices),600)
        harness=r"""#include "rhythm_features.hpp"
#include <fstream>
#include <iostream>
#include <iomanip>
using namespace smart_tempo::rhythm_r1;
int main(int argc,char** argv){
 if(argc!=2)return 2;
 constexpr unsigned rate=16000,frames=384000;
 std::ifstream in(argv[1],std::ios::binary);
 std::vector<unsigned char> bytes(frames*2);
 if(!in.read(reinterpret_cast<char*>(bytes.data()),bytes.size()))return 3;
 std::vector<float> pcm(frames);
 for(unsigned i=0;i<frames;++i){int q=int(bytes[2*i])+(int(bytes[2*i+1])<<8);if(q>=32768)q-=65536;pcm[i]=float(q)/32768;}
 Extractor ex(rate,1);ex.push(0,pcm.data(),pcm.size());auto f=ex.finish();
 const auto& run=f.runs.at(0);
 std::cout<<std::setprecision(17);
 auto write=[](const char* tag,Frame t,const Band& flux){
  std::cout<<tag<<' '<<t;for(double v:flux)std::cout<<' '<<v;std::cout<<'\n';
 };
 std::size_t i;while(std::cin>>i){const auto& x=run.frames.at(i);write("FEATURE",x.center,x.flux);}
 for(const auto& e:events(run,f.rate,f.hop))write("EVENT",e.frame,e.flux);
}
"""
        with tempfile.TemporaryDirectory(prefix="st3-pcm-flux-") as work:
            source=Path(work)/"compare.cpp";binary=Path(work)/"compare"
            input_file=Path(work)/"input.pcm"
            input_file.write_bytes(pcm);source.write_text(harness,encoding="utf-8")
            env=dict(os.environ,ASAN_OPTIONS="halt_on_error=1:detect_leaks=1",
                     UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
            subprocess.run([os.environ.get("CXX","g++"),"-std=c++17","-O1","-Wall","-Wextra","-Wpedantic","-Werror",
                            "-fsanitize=address,undefined","-fno-omit-frame-pointer","-no-pie",
                            "-I",str(Path(__file__).resolve().parent),str(source),"-o",str(binary)],
                           check=True,timeout=90,env=env)
            actual=subprocess.run([str(binary),str(input_file)],input="\n".join(map(str,indices))+"\n",
                                  text=True,capture_output=True,check=True,timeout=30,env=env)
            self.assertEqual(actual.stderr,"")
        spectra={"FEATURE":{},"EVENT":{}}
        for line in actual.stdout.splitlines():
            tag,t,*flux=line.split()
            self.assertEqual(len(flux),6)
            self.assertNotIn(int(t),spectra[tag])
            spectra[tag][int(t)]=list(map(float,flux))
        self.assertEqual(list(spectra["FEATURE"]),[256+80*i for i in indices])
        self.assertEqual(replay.verify(pcm,spectra["FEATURE"]),600)
        self.assertGreater(len(spectra["EVENT"]),0)
        self.assertEqual(replay.verify(pcm,spectra["EVENT"]),len(spectra["EVENT"]))
        observed=spectra["FEATURE"]
        t=next(t for t,v in observed.items() if max(v)>1e-6)
        mutated=observed[t].copy();mutated[0]+=.001
        for data,rows in ((pcm,{t:mutated}),(pcm,{t+1:observed[t]}),
                          (pcm,{256:[0.]*6}),(pcm[:-2],{}),
                          (bytes(len(pcm)),{t:observed[t]}),(pcm,{t:[float("nan")]*6}),
                          (pcm,dict(reversed(list(observed.items())))),(pcm,{frames:[0.]*6})):
            with self.assertRaises(ValueError):
                replay.verify(data,rows)

    def test_review_ii_new_control_inventory_and_default_pcm(self):
        import music_role_controls as controls
        plans={c[0]:c for c in frontend.matrix.cases()+frontend.prospective.cases()}
        for cid in controls.PHASE_IDS:
            c=plans[cid];original=cid.startswith("m1_")
            render=frontend.matrix.render if original else frontend.prospective.render
            self.assertEqual(render(c),render(c,secondary_offset=0. if original else .07))
            self.assertNotEqual(render(c,secondary_offset=.035),render(c,secondary_offset=.14))
        planned=list(controls.fixtures())
        self.assertEqual(len(planned),36)
        self.assertEqual(len({c[0] for c in planned}),36)
        self.assertEqual(sum(c[3]=="pair_reference" for c in planned),28)
        self.assertEqual(sum(c[3]=="scalar" for c in planned),8)
        pcm=controls.accent_pcm(96.,.045,True,True,False)
        self.assertEqual(pcm,controls.accent_pcm(96.,.045,True,True,False))
        for a,b in ((4.6,7.9),(16.4,19.3)):
            lo,hi=round(a*16000)*2,round(b*16000)*2
            self.assertEqual(pcm[lo:hi],bytes(hi-lo))

    def test_role_context_scoped_replay_and_incumbent(self):
        import music_role_context as roles
        rate=frontend.matrix.RATE
        a=list(range(0,6*rate,rate//2))
        b=list(range(1000,6*rate,3*rate//4))
        events=sorted(set(a)|set(b))
        x=(4,32769,2);y=(4,32769,3)
        sources=[dict(id=x,bpm=120.,frames=a),dict(id=y,bpm=80.,frames=b)]
        self.assertEqual(roles.regional_conflicts(sources,events,[(0,6*rate)]),[[0,list(x),list(y)]])
        self.assertEqual(roles.regional_conflicts(sources,events,[(0,24*rate)]),[])
        prior={"bpm":96.,"result":"correct"}
        trial={"source":list(x),"outcome":{"bpm":192.,"result":"wrong"}}
        self.assertEqual(roles.outcome(prior,trial,{"regional":[],"rivals":[{"source":[0,1,2]}]}),prior)
        self.assertEqual(roles.outcome(prior,trial,{"regional":[[0,list(x),list(y)]],"rivals":[]}),prior)
        self.assertEqual(roles.outcome(prior,trial,{"regional":[],"rivals":[]}),trial["outcome"])
        self.assertEqual(roles.admit(["ROLE_HEADER 0 0"],{"source":None},{},[],[]),{"regional":[],"rivals":[]})
        for rows in (["ROLE_HEADER 1 0","ROLE_REGION 0 32769 2 32769 3"],["ROLE_HEADER 1 0"]):
            with self.assertRaises(ValueError):
                roles.admit(rows,{"source":None},{},[],[])
        self.assertEqual(roles.split("original\nROLE_HEADER 0 0\nCOMPLETE 384000"),
                         ("original\nCOMPLETE 384000",["ROLE_HEADER 0 0"]))
        raw=(4,32769,2);rival=(0,1,2)
        board={raw:192.,rival:96.}
        candidate=dict(source=list(raw),gaps=[dict(begin=8*rate,end=12*rate)])
        # Local IDs are emitted source witnesses. Only their identity domain
        # and the full rival global match support are replayable here.
        matched=[t for t in range(0,24*rate,10000) if not 8*rate<=t<12*rate]
        frames=" ".join(map(str,matched))
        rival_line=f"ROLE_RIVAL 0 1 2 2 {len(matched)} {len(matched)} 2 3 4 5 {frames} {frames}"
        raw_line="ACTIVE_SOURCE 32769 2 192 0 0 0 0"
        good=["ROLE_HEADER 0 1",rival_line]
        result=roles.admit(good,candidate,board,[],[raw_line])
        self.assertEqual(result["rivals"][0]["source"],list(rival))
        for bad in ([good[0],rival_line.replace("0 1 2","0 1 99",1)],
                    [good[0],rival_line.replace("2 3 4 5","1 3 4 5",1)],
                    [good[0],rival_line.rsplit(" ",1)[0]+" 383999"],
                    ["ROLE_HEADER 0 2",rival_line,rival_line],
                    ["ROLE_HEADER 0 1"]):
            with self.assertRaises(ValueError):
                roles.admit(bad,candidate,board,[],[raw_line])
        with self.assertRaises(ValueError):
            roles.admit(good,candidate,{raw:192.,rival:192.},[],[raw_line])

    def test_compound_controls_preserve_all_unmuted_pcm(self):
        controls=active.controls()
        self.assertEqual(len(controls),116)
        self.assertEqual(len({c[0] for _,c in controls}),116)
        pcm=b"\x01\x02"*frontend.matrix.FRAMES
        for v,intervals in ((0,((8,12),)),(1,((5,8),(16,19)))):
            actual=active.mute(pcm,v);last=0
            for a,b in intervals:
                lo,hi=2*a*frontend.matrix.RATE,2*b*frontend.matrix.RATE
                self.assertEqual(actual[last:lo],pcm[last:lo])
                self.assertEqual(actual[lo:hi],bytes(hi-lo));last=hi
            self.assertEqual(actual[last:],pcm[last:])
        with self.assertRaises(ValueError):
            active.mute(pcm,2)
        with self.assertRaises(ValueError):
            active.mute(pcm[:-1],0)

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
