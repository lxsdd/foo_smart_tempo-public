import copy
from collections import Counter
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import music_matrix_native as m

def manifest(shard=0):
    return {"schema":m.SCHEMA,"shard":shard,"sample_rate":16000,"channels":1,
            "bits_per_sample":16,"frames":384000,"fixture_count":40,
            "fixtures":[{"index":i,"case_id":c[0],"file":f"fixture_{i:03d}.wav",
                         "wav_sha256":f"{i:064x}","pcm_sha256":f"{i+1000:064x}",
                         "pcm16_sha256":f"{i+2000:064x}"}
                        for i,c in enumerate(m.shard_cases(shard),12)]}

class MusicNativeTests(unittest.TestCase):
    def test_partition(self):
        rows=[c for shard in range(m.SHARDS) for c in m.shard_cases(shard)]
        self.assertEqual(len(rows),1000)
        self.assertEqual(set(rows),set(m.matrix.cases()))
        for shard in range(m.SHARDS):
            self.assertEqual(len(m.shard_cases(shard)),40)
            self.assertEqual(len({c[1] for c in m.shard_cases(shard)}),10)
        for bad in (-1,25,True):
            with self.assertRaises(ValueError):
                m.shard_cases(bad)

    def test_batch_slots_and_unchanged_single_shard_protocol(self):
        for batch in range(5):
            slots=[]
            for shard in m.batch_shards(batch):
                old=manifest(shard)
                self.assertEqual(len(m.validate_manifest(old)),40)
                self.assertEqual(old["fixtures"][0]["index"],12)
                current=copy.deepcopy(old)
                current["schema"]=m.BATCH_SCHEMA
                start=m.index_base(shard,m.BATCH_SCHEMA)
                for i,row in enumerate(current["fixtures"],start):
                    row.update(index=i,file=f"fixture_{i:03d}.wav")
                self.assertEqual(len(m.validate_manifest(current)),40)
                slots.extend(r["index"] for r in current["fixtures"])
                if start!=12:
                    current["schema"]=m.SCHEMA
                    with self.assertRaises(ValueError):
                        m.validate_manifest(current)
            self.assertEqual(slots,list(range(12,212)))
        for bad in (-1,5,True):
            with self.assertRaises(ValueError):
                m.batch_shards(bad)

    def test_two_batch_slots_preserve_first_batch_and_refuse_aliases(self):
        slots=[]
        for shard in range(10):
            schema=m.BATCH_SCHEMA if shard<5 else m.EXTENDED_SCHEMA
            valid=manifest(shard);valid["schema"]=schema
            start=m.index_base(shard,schema)
            for i,row in enumerate(valid["fixtures"],start):
                row.update(index=i,file=f"fixture_{i:03d}.wav")
            self.assertEqual(len(m.validate_manifest(valid)),40)
            slots.extend(r["index"] for r in valid["fixtures"])
            if shard>=5:
                wrong=copy.deepcopy(valid);wrong["schema"]=m.BATCH_SCHEMA
                with self.assertRaises(ValueError):
                    m.validate_manifest(wrong)
        self.assertEqual(slots,list(range(12,412)))
        for bad in (0,4,10,24):
            with self.assertRaises(ValueError):
                m.index_base(bad,m.EXTENDED_SCHEMA)

    def test_batch_aggregate_scope_and_mutations(self):
        import score_smart_tempo_v3_music_batch as b
        from hashlib import sha256
        records=[]
        for shard in m.batch_shards(0):
            current=manifest(shard);current["schema"]=m.BATCH_SCHEMA
            for i,row in enumerate(current["fixtures"],m.index_base(shard,m.BATCH_SCHEMA)):
                row.update(index=i,file=f"fixture_{i:03d}.wav",
                           wav_sha256=f"{i:064x}",pcm_sha256=f"{i+1000:064x}",
                           pcm16_sha256=sha256(row["case_id"].encode()).hexdigest())
            digest=sha256(str(shard).encode()).hexdigest()
            cases=[]
            for row,case in zip(current["fixtures"],m.shard_cases(shard)):
                outcome="held" if m.matrix.reference(case) else "non_scalar_hold"
                cases.append({"case_id":case[0],"family":case[1],"pcm16_sha256":row["pcm16_sha256"],
                              "v3_candidate_present":bool(m.matrix.reference(case)),
                              "legacy_outcome":outcome,"v3_outcome":outcome,"research_outcome":outcome,
                              "research_preference_source":None,
                              "pulse_max_bpm_delta":0.,
                              "pulse_research":{"strict":"held_candidate_present" if m.matrix.reference(case) else "non_scalar_hold",
                                  "section":"held_candidate_present" if m.matrix.reference(case) else "non_scalar_hold",
                                  "transition":"held_candidate_present" if m.matrix.reference(case) else "non_scalar_hold",
                                  "strict_source":None,"strict_layer_sources":None,"strict_layer_outcome":None,
                                  "section_source":None,"transition_conflict":None}})
            report={"schema":"smart_tempo_v3_music_native_shard_v1","shard":shard,
                    "manifest_sha256":digest,"qualification_sha":"a"*40,"engine_sha":b.PINNED_ENGINE_SHA,
                    "frontend_arm":b.PINNED_FRONTEND_ARM,
                    "legacy_sha":b.FROZEN_LEGACY_SHA,"run_id":"123","attempt":"1",
                    "cases_per_arch":40,"host_observations":160,"v3_architecture_parity":40,
                    "legacy_architecture_parity":40,"research_is_nonterminal":True,"full_matrix":False,
                    "actual_mutations_rejected":sorted(b.MUTATIONS),
                    "pulse_mutations_rejected":sorted(b.pulse.MUTATIONS),
                    "reports":[{"architecture":a,"cases":copy.deepcopy(cases)} for a in ("x86","x64")]}
            records.append((current,digest,report))
        r=b.aggregate(0,records,"123","1","a"*40)
        self.assertEqual((r["cases_per_arch"],r["host_observations"]),(200,800))
        self.assertEqual(r["pulse_max_architecture_bpm_delta"],0.)
        # The second batch has disjoint original case IDs, carrier hashes
        # and global compiled slots. This is report-contract test data,
        # not actual native observations.
        extended=copy.deepcopy(records)
        for shard,(current,_,report) in enumerate(extended,5):
            current.update(shard=shard,schema=m.EXTENDED_SCHEMA)
            start=m.index_base(shard,m.EXTENDED_SCHEMA)
            for i,(row,case) in enumerate(zip(current["fixtures"],m.shard_cases(shard)),start):
                row.update(index=i,case_id=case[0],file=f"fixture_{i:03d}.wav",
                           wav_sha256=f"{i:064x}",pcm_sha256=f"{i+1000:064x}",
                           pcm16_sha256=sha256(case[0].encode()).hexdigest())
            digest=sha256(str(shard).encode()).hexdigest()
            report.update(shard=shard,manifest_sha256=digest)
            for arch_report in report["reports"]:
                for item,row,case in zip(arch_report["cases"],current["fixtures"],m.shard_cases(shard)):
                    item.update(case_id=case[0],family=case[1],pcm16_sha256=row["pcm16_sha256"])
            extended[shard-5]=(current,digest,report)
        both=records+extended
        joined=b.aggregate_two_batches(both,"123","1","a"*40)
        self.assertEqual((joined["cases_per_arch"],joined["host_observations"]),(400,1600))
        self.assertFalse(joined["full_matrix"])
        self.assertEqual([x["cases_per_arch"] for x in joined["batch_reports"]],[200,200])
        for bad in (both[:-1],both[:5]+both[:5],both[5:]+both[:5]):
            with self.assertRaises(ValueError):
                b.aggregate_two_batches(bad,"123","1","a"*40)
        for key in ("wav_sha256","pcm_sha256","pcm16_sha256"):
            bad=copy.deepcopy(both)
            bad[5][0]["fixtures"][0][key]=bad[0][0]["fixtures"][0][key]
            with self.assertRaises(ValueError):
                b.aggregate_two_batches(bad,"123","1","a"*40)
        bad=copy.deepcopy(both);bad[5][2]["run_id"]="124"
        with self.assertRaises(ValueError):
            b.aggregate_two_batches(bad,"123","1","a"*40)
        for delta in (.21,float("nan"),-1,True):
            bad=copy.deepcopy(records)
            for report in bad[0][2]["reports"]:
                report["cases"][0]["pulse_max_bpm_delta"]=delta
            with self.assertRaises(ValueError):
                b.aggregate(0,bad,"123","1","a"*40)
        bad=copy.deepcopy(records)
        for report in bad[0][2]["reports"]:
            report["cases"][0]["pulse_research"]["transition"]="correct"
        with self.assertRaisesRegex(ValueError,"without measured conflict"):
            b.aggregate(0,bad,"123","1","a"*40)
        for mutate in (lambda x:x.pop(),lambda x:x[1][2].update(run_id="124"),
                       lambda x:x[1][2].update(manifest_sha256="b"*64),
                       lambda x:x[1][2].update(frontend_arm="A0"),
                       lambda x:x[2][2]["actual_mutations_rejected"].pop(),
                       lambda x:x[3][2]["reports"][0]["cases"].pop(),
                       lambda x:x[2][2]["pulse_mutations_rejected"].pop(),
                       lambda x:x[3][2]["reports"][1]["cases"][0]["pulse_research"].update(section_source=[4,32769,2]),
                       lambda x:x[4][2]["reports"][1]["cases"][0].update(research_outcome="correct")):
            bad=copy.deepcopy(records);mutate(bad)
            with self.assertRaises(ValueError):
                b.aggregate(0,bad,"123","1","a"*40)
        # Keep equal family totals but swap two individual outcomes on x64.
        # Aggregate-only parity would accept this compensating discrepancy.
        bad=copy.deepcopy(records)
        left,right=[r["cases"] for r in bad[0][2]["reports"]]
        for rows in (left,right):
            rows[0]["legacy_outcome"]="correct"
        right[0]["legacy_outcome"],right[1]["legacy_outcome"]=right[1]["legacy_outcome"],right[0]["legacy_outcome"]
        self.assertEqual(Counter(x["legacy_outcome"] for x in left),Counter(x["legacy_outcome"] for x in right))
        with self.assertRaisesRegex(ValueError,"per-case architecture mismatch"):
            b.aggregate(0,bad,"123","1","a"*40)
        bad=copy.deepcopy(records)
        for r in bad[0][2]["reports"]:
            r["cases"][0]["v3_outcome"]="non_scalar_hold"
        with self.assertRaisesRegex(ValueError,"reference kind"):
            b.aggregate(0,bad,"123","1","a"*40)
        bad=copy.deepcopy(records)
        bad[0][2]["reports"][1]["cases"][0]["research_preference_source"]=[4,32769,2]
        with self.assertRaisesRegex(ValueError,"per-case architecture mismatch"):
            b.aggregate(0,bad,"123","1","a"*40)

    def test_pulse_pair_source_frames_and_bpm_tolerance(self):
        import project_smart_tempo_v3_music_pulse as p
        key=(4,32769,2)
        candidate={"id":[32769,2],"matched":[100,200],"bpm":120.}
        views=[{"board":[]} for _ in range(8)]
        views[4]["board"]=[candidate,{"id":[32769,3],"matched":[100,200],"bpm":120.}]
        result={"source":None,"receipt":{"views":views,"terminal_view":4}}
        original=(None,None,(key,120.),None,False)
        proof=((original,original),None,None,None,None)
        self.assertEqual(p.compare_proofs(result,result,proof,proof),0.)
        other=copy.deepcopy(result)
        other["receipt"]["views"][4]["board"][0]["bpm"]=120.1
        self.assertAlmostEqual(p.compare_proofs(result,other,proof,proof),.1)
        other["receipt"]["views"][4]["board"][0]["bpm"]=120.21
        with self.assertRaisesRegex(ValueError,"paired BPM"):
            p.compare_proofs(result,other,proof,proof)
        other=copy.deepcopy(result);other["receipt"]["views"][4]["board"][0]["matched"]=[100,201]
        with self.assertRaisesRegex(ValueError,"source/frame"):
            p.compare_proofs(result,other,proof,proof)
        wrong=(None,None,((4,32769,3),120.),None,False)
        with self.assertRaisesRegex(ValueError,"source/frame"):
            p.compare_proofs(result,result,proof,((wrong,wrong),None,None,None,None))
    
    def test_grid_native_proof_rejects_truncation_and_discrete_drift(self):
        import project_smart_tempo_v3_music_pulse as p
        with self.assertRaisesRegex(ValueError,"complete native grid proof"):
            p.grid_signature((None,)*5)
        self.assertIsNone(p.grid_signature((None,)*7))
        source=[4,32769,2]
        trial={"energy":source,"strict":source,"guarded":None,"preserved_pair":True,
               "energy_route":"recommended","strict_gate":"qualified","energy_candidates":[source],
               "edges":[],"frame_witness":None,"grid_roles":None,"grid_reselect":None}
        a=(None,)*6+(trial,)
        b=copy.deepcopy(a);b[6]["strict"]=[4,32769,3]
        with self.assertRaisesRegex(ValueError,"native grid paired source/frame mismatch"):
            p.compare_grid_proofs({}, {},a,b)

    def test_strict_manifest(self):
        valid=manifest()
        self.assertEqual(len(m.validate_manifest(valid)),40)
        mutations=[lambda x:x.update(shard=1),lambda x:x.update(fixture_count=39),
                   lambda x:x["fixtures"].pop(),lambda x:x["fixtures"][0].update(index=0),
                   lambda x:x["fixtures"][0].update(file="../fixture_012.wav"),
                   lambda x:x["fixtures"][0].update(bpm=120),
                   lambda x:x["fixtures"][0].update(pcm_sha256="g"*64),
                   lambda x:x["fixtures"][1].update(pcm16_sha256=x["fixtures"][0]["pcm16_sha256"])]
        for mutate in mutations:
            bad=copy.deepcopy(valid);mutate(bad)
            with self.assertRaises(ValueError):
                m.validate_manifest(bad)

    def test_exact_native_pcm_bridge(self):
        import hashlib
        from generate_smart_tempo_v3_corpus import wav_for, normalized_float32_pcm_sha256
        c=m.shard_cases(0)[0]
        pcm=m.matrix.render(c)
        self.assertEqual(len(pcm),768000)
        wav=wav_for(pcm)
        self.assertEqual(wav[44:],pcm)
        self.assertEqual(len(wav),768044)
        self.assertNotEqual(hashlib.sha256(pcm).hexdigest(),normalized_float32_pcm_sha256(pcm))

    def test_legacy_parity_failure_localizes_admitted_synthetic_observations(self):
        import json
        import score_smart_tempo_v3_music_shard as s
        current=manifest(5);current["schema"]=m.EXTENDED_SCHEMA
        for i,row in enumerate(current["fixtures"],m.index_base(5,m.EXTENDED_SCHEMA)):
            row.update(index=i,file=f"fixture_{i:03d}.wav")
        ids=m.validate_manifest(current)
        # Isolated post-admission gate test, not original-host evidence.
        def selected(cid):
            return {"case_id":cid,"held":False,"bpm":120.,
                    "source":{"source_id":"c5","index":2,"stage":"policy_eligibility"},
                    "sdk_returned_frames":320000,"analysis_consumed_frames":320000,
                    "seek_count":1,"unique_covered_seconds":20.}
        maps=[{cid:selected(cid) for cid in ids} for _ in range(2)]
        first,second,third=list(ids)[:3]
        maps[1][first]["bpm"]=120.19
        maps[1][third]["source"]["index"]=3
        s.require_legacy_terminal_parity(current,maps,"123","1")
        maps[1][first]["bpm"]=120.21
        maps[1][second].update(held=True,bpm=None,source=None)
        with self.assertRaisesRegex(s.LegacyTerminalParityError,"Legacy music shard terminal architecture mismatch") as exc:
            s.require_legacy_terminal_parity(current,maps,"123","1")
        d=json.loads(str(exc.exception).split(": ",1)[1])
        self.assertEqual((d["shard"],d["run_id"],d["attempt"]),(5,"123","1"))
        self.assertEqual([x["case_id"] for x in d["mismatches"]],[first,second])
        self.assertEqual([x["kind"] for x in d["mismatches"]],["terminal_bpm","hold_state"])
        a,b=d["mismatches"]
        self.assertEqual((a["index"],a["pcm16_sha256"]),(ids[first]["index"],ids[first]["pcm16_sha256"]))
        self.assertEqual((a["x86"]["bpm"],a["x64"]["bpm"]),(120.,120.21))
        self.assertEqual(a["x86"]["source"]["index"],2)
        self.assertIsNone(b["x64"]["source"])
        self.assertNotIn("reference",json.dumps(d))
        self.assertNotIn("file",json.dumps(d))

    def test_only_typed_legacy_parity_rejection_gets_diagnostic_exit(self):
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch
        import score_smart_tempo_v3_music_shard as s
        args=["score","--manifest","input_manifest.json","--sha","b"*64,
              "--v3-win32","v3-w.json","--v3-x64","v3-x.json",
              "--legacy-win32","legacy-w.json","--legacy-x64","legacy-x.json",
              "--run-id","123","--attempt","1","--qualification-sha","a"*40]
        with patch.object(s,"checked_manifest",return_value=manifest()), \
                patch.object(s.Path,"read_text",return_value="{}"):
            output=io.StringIO()
            message="Legacy music shard terminal architecture mismatch: {}"
            with patch.object(s,"score",side_effect=s.LegacyTerminalParityError(message)), \
                    redirect_stdout(output):
                self.assertEqual(s.main(args),3)
            self.assertEqual(output.getvalue().strip(),message)
            self.assertNotIn("manifest_sha256",output.getvalue())
            with patch.object(s,"score",side_effect=ValueError("native receipt invalid")):
                with self.assertRaisesRegex(ValueError,"native receipt invalid"):
                    s.main(args)
            output=io.StringIO()
            with patch.object(s,"score",return_value={"schema":"test"}),redirect_stdout(output):
                self.assertEqual(s.main(args),0)
            self.assertEqual(json.loads(output.getvalue()),{"schema":"test","manifest_sha256":"b"*64})

    def test_rejected_shard_v3_only_diagnostic_keeps_pair_and_scalar_roles_separate(self):
        import score_smart_tempo_v3_music_shard as s
        import project_smart_tempo_v3_music_pulse as p
        from unittest.mock import patch
        current=manifest()
        ids=m.validate_manifest(current)
        cases=m.shard_cases(0)
        fixture=[{"case_id":cid,"result":{"bpm":None,"source":None,"reason":"base_unchanged"}}
                 for cid in ids]
        runs=[{"fixtures":copy.deepcopy(fixture),"engine_sha":"e"*40} for _ in range(2)]
        runs.extend([{"engine_sha":"f"*40} for _ in range(2)])
        def projection(case,proof,pcm):
            ref=m.matrix.reference(case)
            result="held_candidate_present" if ref else "non_scalar_hold"
            return {"strict":result,"section":result,"transition":result,
                    "strict_source":None,"strict_layer_sources":None,
                    "strict_layer_outcome":None,"section_source":None,"transition_conflict":None}
        proofs=[dict.fromkeys(ids,None),dict.fromkeys(ids,None)]
        deltas=dict.fromkeys(ids,0.)
        with patch.object(s,"admit_original",return_value=({"paired_cases":40},[{},{}])) as original, \
                patch.object(s,"require_legacy_terminal_parity",side_effect=s.LegacyTerminalParityError("rejected")) as legacy, \
                patch.object(s,"reject_mutations",return_value=["original_negative"]), \
                patch.object(p,"admit_pair",return_value=(proofs,deltas)), \
                patch.object(p,"actual_mutations",return_value=["pulse_negative"]), \
                patch.object(p,"score",side_effect=projection) as project:
            result=s.diagnose_rejected_v3(current,runs,"123","1","a"*40)
            original.assert_called_once_with(current,runs,"123","1")
            legacy.assert_called_once()
            self.assertEqual(project.call_count,80)
        self.assertEqual(result["schema"],"smart_tempo_v3_music_rejected_legacy_diagnostic_v1")
        self.assertEqual(result["qualification_admission"],"REJECTED_FROZEN_LEGACY_PARITY")
        self.assertEqual(result["legacy_score"],"NOT_COMPUTED")
        self.assertNotIn("legacy_architecture_parity",result)
        self.assertEqual(result["v3_host_observations"],80)
        for report in result["reports"]:
            c=report["by_kind"]
            self.assertEqual(c["scalar"]["cases"],24)
            self.assertEqual(c["scalar"]["terminal_held"],24)
            self.assertEqual(c["pair_reference"]["terminal_scalar_hold"],8)
            self.assertEqual(c["non_scalar"]["terminal_non_scalar_hold"],8)
            self.assertEqual([x["case_id"] for x in report["cases"]],[x[0] for x in cases])
            self.assertTrue(all("legacy_outcome" not in x for x in report["cases"]))

    def test_v3_only_diagnostic_requires_typed_rejection_and_complete_original_proofs(self):
        import score_smart_tempo_v3_music_shard as s
        import project_smart_tempo_v3_music_pulse as p
        from unittest.mock import patch
        current=manifest()
        runs=[{}, {}, {}, {}]
        with patch.object(s,"admit_original",side_effect=ValueError("native proof missing")), \
                patch.object(s,"outcome") as scoring:
            with self.assertRaisesRegex(ValueError,"native proof missing"):
                s.diagnose_rejected_v3(current,runs,"123","1","a"*40)
            scoring.assert_not_called()
        for error,message in ((None,"requires rejected Legacy parity"),
                              (ValueError("other failure"),"other failure")):
            with patch.object(s,"admit_original",return_value=({"paired_cases":40},[{},{}])), \
                    patch.object(s,"require_legacy_terminal_parity",side_effect=error), \
                    patch.object(s,"outcome") as scoring,patch.object(s,"reject_mutations") as mutations:
                with self.assertRaisesRegex(ValueError,message):
                    s.diagnose_rejected_v3(current,runs,"123","1","a"*40)
                scoring.assert_not_called()
                mutations.assert_not_called()
        with patch.object(s,"admit_original",return_value=({"paired_cases":40},[{},{}])), \
                patch.object(s,"require_legacy_terminal_parity",side_effect=s.LegacyTerminalParityError("rejected")), \
                patch.object(s,"reject_mutations",return_value=[]), \
                patch.object(p,"admit_pair",side_effect=ValueError("pulse proof missing")), \
                patch.object(s,"outcome") as scoring:
            with self.assertRaisesRegex(ValueError,"pulse proof missing"):
                s.diagnose_rejected_v3(current,runs,"123","1","a"*40)
            scoring.assert_not_called()

    def test_independent_v3_only_runs_original_auditors_without_legacy(self):
        import score_smart_tempo_v3_music_shard as s
        import project_smart_tempo_v3_music_pulse as p
        from unittest.mock import patch
        current=manifest()
        ids=m.validate_manifest(current)
        fixture=[{"case_id":cid,"result":{"bpm":None,"source":None,"reason":"base_unchanged"}}
                 for cid in ids]
        runs=[{"fixtures":copy.deepcopy(fixture),"engine_sha":"e"*40} for _ in range(2)]
        def projection(case,proof,pcm):
            result="held_candidate_present" if m.matrix.reference(case) else "non_scalar_hold"
            return {"strict":result,"section":result,"transition":result,
                    "strict_source":None,"strict_layer_sources":None,
                    "strict_layer_outcome":None,"section_source":None,"transition_conflict":None}
        proofs=[dict.fromkeys(ids,None),dict.fromkeys(ids,None)]
        deltas=dict.fromkeys(ids,0.)
        with patch.object(s,"audit_architecture_pair",return_value={"paired_cases":40}) as original, \
                patch.object(s,"audit_legacy",side_effect=AssertionError("legacy used")), \
                patch.object(s,"require_legacy_terminal_parity",side_effect=AssertionError("legacy parity used")), \
                patch.object(s,"reject_mutations",return_value=["original_negative"]) as negative, \
                patch.object(p,"admit_v3_pair",return_value=(proofs,deltas)) as admission, \
                patch.object(p,"actual_mutations",return_value=["pulse_negative"]), \
                patch.object(p,"score",side_effect=projection) as project, \
                patch.object(p,"score_grid",side_effect=lambda case,proof,pcm: {
                    "source":None,"outcome":projection(case,proof,pcm)["transition"],"frame_sha256":None}) as grid, \
                patch.object(p,"terminal_trial",return_value={"proposal_source":None,"route":"base","bpm":None,"frame_sha256":None}) as terminal:
            result=s.score_independent_v3(current,runs,"123","1","a"*40)
            original.assert_called_once_with(current,*runs,run_id="123",run_attempt="1",music_shard=True)
            negative.assert_called_once_with(current,runs,"123","1",v3_only=True)
            admission.assert_called_once_with(runs,ids,terminal=True)
            self.assertEqual(project.call_count,80)
            self.assertEqual(grid.call_count,80)
            self.assertEqual(terminal.call_count,80)
        self.assertEqual(result["schema"],"smart_tempo_v3_independent_music_shard_v1")
        self.assertEqual(result["historical_legacy_comparison"],"NOT_EVALUATED")
        self.assertEqual(result["original_release_comparison"],"NOT_RUN")
        self.assertEqual(result["reports"][0]["by_kind"]["scalar"]["terminal_held"],24)
        self.assertEqual(result["reports"][0]["by_kind"]["scalar"]["grid_guarded_held"],24)
        self.assertEqual(result["reports"][0]["by_kind"]["scalar"]["terminal_grid_after_held"],24)
        self.assertEqual(result["reports"][0]["by_kind"]["scalar"]["terminal_grid_route_base"],24)
        self.assertEqual(result["reports"][0]["by_kind"]["pair_reference"]["grid_pair_scalar_release"],0)
        self.assertEqual(result["reports"][0]["by_kind"]["pair_reference"]["terminal_scalar_hold"],8)
        self.assertEqual(result["reports"][0]["by_kind"]["non_scalar"]["terminal_non_scalar_hold"],8)
        with patch.object(s,"audit_architecture_pair",side_effect=ValueError("native proof missing")), \
                patch.object(p,"score") as scoring:
            with self.assertRaisesRegex(ValueError,"native proof missing"):
                s.score_independent_v3(current,runs,"123","1","a"*40)
            scoring.assert_not_called()
        for bad in (runs[:1],runs+[{}],runs+[{},{}]):
            with self.assertRaises(ValueError):
                s.score_independent_v3(current,bad,"123","1","a"*40)
        with self.assertRaises(ValueError):
            p.admit_pair(runs,ids)
        with self.assertRaises(ValueError):
            p.admit_v3_pair(runs+[{},{}],ids)

    def test_independent_batch_requires_all_original_slots_and_current_proofs(self):
        import score_smart_tempo_v3_music_batch as b
        from hashlib import sha256
        from unittest.mock import patch
        records=[]
        for index in range(10):
            schema=m.BATCH_SCHEMA if index<5 else m.EXTENDED_SCHEMA
            current=manifest(index);current["schema"]=schema
            for i,row in enumerate(current["fixtures"],m.index_base(index,schema)):
                row.update(index=i,file=f"fixture_{i:03d}.wav",
                           wav_sha256=f"{i:064x}",pcm_sha256=f"{i+1000:064x}",
                           pcm16_sha256=sha256(row["case_id"].encode()).hexdigest())
            records.append((current,sha256(str(index).encode()).hexdigest(),[{},{}]))
        # Isolated aggregate contract, not original-host observations.
        def report(current,runs,run_id,attempt,qualification_sha):
            index=current["shard"]
            ids=m.validate_manifest(current)
            cases=[]
            counts={}
            for case in m.shard_cases(index):
                ref=m.matrix.reference(case)
                kind="pair_reference" if len(ref)==2 else "scalar" if ref else "non_scalar"
                held="scalar_hold" if kind=="pair_reference" else "held" if ref else "non_scalar_hold"
                cases.append({"case_id":case[0],"family":case[1],"reference_kind":kind,
                              "pcm16_sha256":ids[case[0]]["pcm16_sha256"],
                              "v3_bpm":None,
                              "outcomes":{"terminal":held,"p4p6":held,"grid_guarded":held,"terminal_grid_trial":held},
                              "terminal_grid_trial":{"proposal_source":None,"route":"base","bpm":None,"frame_sha256":None},
                              "grid_research":{"source":None,"outcome":"held_candidate_present" if ref else "non_scalar_hold",
                                               "frame_sha256":None}})
                for k in (kind,kind+"/"+case[1]):
                    c=counts.setdefault(k,Counter());c["cases"]+=1
                    c["grid_guarded_"+held]+=1
                    for name in ("grid_recommendations","grid_new_correct","grid_new_wrong","grid_pair_scalar_release"):
                        c[name]+=0
                    c["terminal_grid_after_"+held]+=1
                    c["terminal_grid_route_base"]+=1
                    for name in ("terminal_grid_new_correct","terminal_grid_new_wrong","terminal_grid_pair_scalar_release"):
                        c[name]+=0
            required=b.MUTATIONS-{"forged_legacy_frames","stale_legacy_run","frozen_legacy_gate_rejects_shard"}
            return {"schema":"smart_tempo_v3_independent_music_shard_v1","shard":index,
                    "engine_sha":b.PINNED_ENGINE_SHA,"frontend_arm":b.PINNED_FRONTEND_ARM,
                    "run_id":run_id,"attempt":attempt,"qualification_sha":qualification_sha,
                    "cases_per_arch":40,"v3_host_observations":80,"v3_architecture_parity":40,
                    "actual_mutations_rejected":sorted(required),"pulse_mutations_rejected":sorted(b.pulse.TERMINAL_MUTATIONS),
                    "terminal_grid_trial_scope":"NATIVE_COUNTERFACTUAL_TERMINAL",
                    "historical_legacy_comparison":"NOT_EVALUATED","original_release_comparison":"NOT_RUN",
                    "reports":[{"architecture":a,"by_kind":copy.deepcopy(counts),"cases":copy.deepcopy(cases)}
                               for a in ("x86","x64")]}
        with patch.object(b,"score_independent_v3",side_effect=report) as score:
            result=b.aggregate_independent_v3(iter(records),"123","1","a"*40)
            self.assertEqual(score.call_count,10)
            self.assertEqual((result["cases_per_arch"],result["v3_host_observations"]),(400,800))
            self.assertEqual(len(result["shard_receipt_sha256"]),10)
            self.assertEqual(result["reports"][0]["by_kind"]["scalar"]["cases"],240)
            for bad in (records[:-1],records+[records[0]],records[:5]+records[:5],records[::-1]):
                with self.assertRaises(ValueError):
                    b.aggregate_independent_v3(iter(bad),"123","1","a"*40)
            for key in ("wav_sha256","pcm_sha256","pcm16_sha256"):
                bad=copy.deepcopy(records)
                bad[5][0]["fixtures"][0][key]=bad[0][0]["fixtures"][0][key]
                with self.assertRaises(ValueError):
                    b.aggregate_independent_v3(iter(bad),"123","1","a"*40)
        for field,value in (("engine_sha","0"*40),("run_id","124"),("qualification_sha","b"*40),
                            ("original_release_comparison","PASS"),("actual_mutations_rejected",[]),
                            ("v3_architecture_parity",39),("cases_per_arch",39)):
            def bad_report(*args):
                r=report(*args);r[field]=value
                return r
            with patch.object(b,"score_independent_v3",side_effect=bad_report):
                with self.assertRaises(ValueError):
                    b.aggregate_independent_v3(iter(records),"123","1","a"*40)

        def missing_grid(*args):
            r=report(*args);del r["reports"][0]["cases"][0]["grid_research"];return r
        def forged_grid_total(*args):
            r=report(*args);r["reports"][0]["by_kind"]["scalar"]["grid_new_correct"]+=1;return r
        for mutation in (missing_grid,forged_grid_total):
            with patch.object(b,"score_independent_v3",side_effect=mutation):
                with self.assertRaisesRegex(ValueError,"independent V3 grid"):
                    b.aggregate_independent_v3(iter(records),"123","1","a"*40)

    def test_native_terminal_trial_projection_and_parity(self):
        import score_smart_tempo_v3_music_shard as s
        import project_smart_tempo_v3_music_pulse as p
        from unittest.mock import patch
        case=next(c for c in m.shard_cases(0) if len(m.matrix.reference(c))==1)
        bpm=m.matrix.reference(case)[0]
        source=[4,32769,2];frame="a"*64
        row={"reference_kind":"scalar","v3_bpm":None,
             "outcomes":{"terminal":"held","terminal_grid_trial":"correct"},
             "grid_research":{"source":source,"frame_sha256":frame},
             "terminal_grid_trial":{"proposal_source":source,"route":"promote","bpm":bpm,"frame_sha256":frame}}
        self.assertEqual(s.terminal_trial_counts(case,row)["terminal_grid_new_correct"],1)
        veto=copy.deepcopy(row)
        veto["terminal_grid_trial"].update(route="veto",bpm=None)
        veto["outcomes"]["terminal_grid_trial"]="held"
        self.assertEqual(s.terminal_trial_counts(case,veto)["terminal_grid_route_veto"],1)
        for key,value in (("proposal_source",[4,32769,3]),("frame_sha256","b"*64),("bpm",None),("route","base")):
            bad=copy.deepcopy(row);bad["terminal_grid_trial"][key]=value
            with self.assertRaises(ValueError):s.terminal_trial_counts(case,bad)
        bad=copy.deepcopy(row);bad["outcomes"]["terminal_grid_trial"]="wrong"
        with self.assertRaises(ValueError):s.terminal_trial_counts(case,bad)
        with self.assertRaises(ValueError):s.compare_terminal_trial_rows(row,veto)
        decision={"source":source,"route":"promote","bpm":bpm}
        proof=(None,)*7+(decision,)
        native={"terminal_grid_trial_evidence":{"rows":"GRID_TERMINAL PROMOTE 4 32769 2 72\nGRID_SECTION 4 32769 2 0 96000 3 3 3 3 3 1 100 2100\n"}}
        with patch.object(p,"compare_grid_proofs",return_value=0.):
            self.assertEqual(p.compare_terminal_grid_proofs(native,native,proof,proof),0.)
            bad=copy.deepcopy(native)
            bad["terminal_grid_trial_evidence"]["rows"]=bad["terminal_grid_trial_evidence"]["rows"].replace("100 2100","101 2100")
            with self.assertRaises(ValueError):p.compare_terminal_grid_proofs(native,bad,proof,proof)
            with self.assertRaises(ValueError):p.compare_terminal_grid_proofs(native,native,proof,proof[:7]+({**decision,"route":"veto","bpm":None},))

    def test_scoring_after_original_admission(self):
        import score_smart_tempo_v3_music_shard as s
        from unittest.mock import patch
        with patch.object(s,"admit",side_effect=ValueError("native proof missing")) as gate:
            with self.assertRaisesRegex(ValueError,"native proof missing"):
                s.score(manifest(),[{}, {}, {}, {}],"123","1","a"*40)
            gate.assert_called_once()
        c=m.shard_cases(0)[0]
        self.assertEqual(s.outcome(c,m.matrix.reference(c)[0]),"correct")
        self.assertEqual(s.outcome(c,None),"held")
        self.assertEqual(s.outcome(c,999),"wrong")

    def test_original_auditors_default_to_frozen_protocol(self):
        from audit_smart_tempo_v3_probe_receipts import audit
        from audit_smart_tempo_v3_legacy_probe_receipts import audit as legacy
        for fn in (lambda:audit(manifest(),{}),lambda:legacy(manifest(),{},"123","1","x86")):
            with self.assertRaises(ValueError):
                fn()

if __name__=="__main__":
    unittest.main()
