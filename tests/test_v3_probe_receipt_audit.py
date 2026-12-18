"""Structural positive/negative tests for the native v3 probe receipt audit."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import unittest

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("v3_probe_audit", ROOT / "tools/audit_smart_tempo_v3_probe_receipts.py")
audit_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_module)


def make_fixture(index=0):
    pcm_hash = hashlib.sha256(f"pcm-{index}".encode()).hexdigest()
    wav_hash = hashlib.sha256(f"wav-{index}".encode()).hexdigest()
    case_id = f"v3f_{index + 1:04d}"
    source = [100 + index, 1]
    global_matches = list(range(0, 384000, 8000))
    boards = [[{"index": 0, "id": [100 + index, view + 1], "bpm": 120.0,
                "matched": list(global_matches)}] for view in range(8)]
    # Seven independently constructed original 6s/3s window geometries.
    # Structural test records, not measured audio. Include the event boards
    # that the actual C++ receipt provides for every global/local candidate.
    def local_windows(view):
        rows = []
        for wi in range(7):
            start = wi * 48000
            support = [start, start + 96000]
            owned = [0 if wi == 0 else start + 24000,
                     384000 if wi == 6 else start + 72000]
            matched = list(range(start, start + 96000, 8000))
            board = [{"index": 0, "id": [1000 + index*64 + view*7 + wi, 2],
                      "bpm": 120.0, "matched": matched}]
            rows.append({"support": support, "owned": owned, "selected_index": 0,
                         "events": [[frame, 1.0] for frame in matched], "board": board,
                         "selected_evidence": {"occupancy": 1.0, "event_fraction": 1.0,
                                               "phase_coherence": 1.0, "fourier": 1.0, "score": 1.0}})
        return rows
    views = [{"view": i, "selected_index": 0, "board": boards[i]} for i in range(8)]
    evidence = {"schema": "rhythm-decision-evidence-v1",
                "views": [{"view": i, "status": "stable_research",
                           "events": [[frame, 1.0] for frame in global_matches],
                           "windows": local_windows(i),
                           "tracking_diagnostics": {"schema": "rhythm-tracking-gate-v1",
                               "gate": "stable_global_source", "selected_coverage": 1.0,
                               "stats": {"mean_rate_bpm": 120.0, "median_interval_bpm": 120.0,
                                         "p90_relative_interval_deviation": 0.0, "covered_interval_fraction": 376000 / 384000,
                                         "supported_frames": 376000, "interval_count": 47},
                               "considered_global": {"index": 0, "id": boards[i][0]["id"],
                                                     "bpm": 120.0, "score": 1.0},
                               "alternative_sources": [], "relations": []}} for i in range(8)]}
    windows = []
    for original in evidence["views"][0]["windows"]:
        window = copy.deepcopy(original)
        del window["events"]
        del window["selected_evidence"]
        window["selected_source"] = window["board"][0]["id"]
        windows.append(window)
    receipt = {"schema": "rhythm-capture-receipt-v1", "pcm_sha256": pcm_hash,
               "frames": 384000, "rate": 16000, "channels": 1, "channel_mask": 4,
               "data_blocks": 1, "eof": True, "complete": True, "terminal_view": 0,
               "terminal_index": 0, "terminal_source": source, "terminal_bpm": 120.0,
               "status": "stable_research", "views": views, "coverage": 1.0,
               "windows": windows, "segments": [list(global_matches)]}
    result = {"frontend_arm": audit_module.PINNED_FRONTEND_ARM, "rate": 16000, "decoded": 384000, "complete": True, "status": "stable_research",
              "source": source, "bpm": 120.0, "reason": "measured", "warnings": [], "sources": [],
              "write_enabled": False, "confidence": None, "pcm_sha256": pcm_hash,
              "data_blocks": 1, "eof_observed": True, "receipt": receipt,
              "decision_evidence": evidence,
              "sources": [{"id": boards[v][0]["id"], "bpm": 120.0, "view": v,
                           "matched": list(global_matches)} for v in range(8)]}
    # Explicit structural fixture, independent of the region replay under test.
    raw_windows = evidence["views"][4]["windows"]
    owners = {f: w["board"][0]["id"] for w in raw_windows for f in w["board"][0]["matched"]
              if w["owned"][0] <= f < w["owned"][1]}
    intervals = [{"first_source": owners[a], "last_source": owners[b],
                  "first_candidate_bpm": 120., "last_candidate_bpm": 120., "frames": [a,b]}
                 for a,b in zip(global_matches, global_matches[1:])]
    result["section_context_evidence"] = {
        "schema": "rhythm-section-context-v3", "view": 4, "track_status": "stable_research",
        "intervals": intervals, "sections": [],
        "tempo_regions": [{"observed_span": [0,376000], "interval_range": [0,47],
                           "source_interval": 0, "source_endpoint": "first",
                           "source": owners[0], "candidate_bpm": 120.,
                           "observed_rate_bpm": 120., "candidate_range": [120.,120.]}],
        "region_edge_support": [{"region_index":0,"left_frames":[],"right_frames":[]}]}
    result["subdivision_evidence"] = {"schema": "rhythm-subdivision-evidence-v1", "view": 4,
        "profiles": [{"index": 0, "source": boards[4][0]["id"], "candidate_bpm": 120.,
                      "shape": "unresolved",
                      "halves": [{"eligible": n, "observed": 0, "multiple": 0,
                                  "median_phase": None, "prediction_error": None} for n in (24,23)]}]}
    result["noninteger_relation_evidence"]={
        "schema":"rhythm-noninteger-relations-v2",
        "views":[{"view":4,"pairs":[],"spectral_events":[[f,1.,0.,0.,0.,0.,0.] for f in global_matches]},
                 *[{"view":v,"pairs":[]} for v in (5,6,7)]]}
    result["spectral_cover_conflict_evidence"]=None
    result["tactus_phase_evidence"]=None
    case = {"index": index, "case_id": case_id,
            "source_path": f"fixture-{index:03d}.wav", "wav_sha256": wav_hash,
            "pcm_sha256": pcm_hash,
            "runtime": {"cpu_ms": 4.0, "wall_ms": 7.0, "rss_bytes": 1024, "decode_frames": 384000},
            "result": result}
    return case, {"index": index, "case_id": case_id,
                  "cohort": "development" if index < 6 else "prospective",
                  "file": f"fixture_{index:03d}.wav", "wav_sha256": wav_hash, "pcm_sha256": pcm_hash}


def manifest_and_run():
    cases, rows = zip(*(make_fixture(i) for i in range(12)))
    manifest = {"schema": "smart_tempo_v3_native_inputs_v1", "seed": 1,
                "sample_rate": 16000, "channels": 1, "bits_per_sample": 16,
                "frames": 384000, "fixture_count": 12, "fixtures": list(rows)}
    run = {"schema": "smart_tempo_v3_probe_run_v1", "run_id": "win32-v3-fixtures",
           "engine_sha": audit_module.PINNED_ENGINE_SHA, "architecture": "x86",
           "variant": "v3", "fixtures": list(cases)}
    return manifest, run


class ProbeReceiptAuditTests(unittest.TestCase):
    def _architecture_pair(self):
        manifest, win32 = manifest_and_run()
        win32["run_id"] = "gha-42-1-x86"
        x64 = copy.deepcopy(win32)
        x64.update(architecture="x64", run_id="gha-42-1-x64")
        return manifest, win32, x64

    def _audit_pair(self, manifest, win32, x64):
        return audit_module.audit_architecture_pair(manifest, win32, x64,
                                                    run_id="42", run_attempt="1")

    def test_actual_frontend_arm_is_mandatory(self):
        manifest, run = manifest_and_run()
        self.assertEqual(audit_module.audit(manifest,run)["frontend_arm"],"R01_REFINED_CLOCK")
        for arm in (None,"A0","R01","R02","A1"):
            bad=copy.deepcopy(run)
            if arm is None:
                bad["fixtures"][0]["result"].pop("frontend_arm")
            else:
                bad["fixtures"][0]["result"]["frontend_arm"]=arm
            with self.assertRaisesRegex(audit_module.ReceiptError,"front-end arm mismatch"):
                audit_module.audit(manifest,bad)

    def test_architecture_pair_requires_current_run_and_complete_receipts(self):
        manifest, win32, x64 = self._architecture_pair()
        result = self._audit_pair(manifest, win32, x64)
        self.assertEqual(result["paired_cases"], 12)
        self.assertEqual(result["selected_cases"], 12)
        self.assertEqual(result["tracking_parity"]["views"], 96)
        self.assertEqual(result["tracking_parity"]["windows"], 672)
        self.assertEqual(result["legacy_comparison"], "NOT_RUN")
        for wrong in ("gha-41-1-x64", "gha-42-2-x64", "gha-42-1-x86"):
            bad = copy.deepcopy(x64)
            bad["run_id"] = wrong
            with self.assertRaisesRegex(audit_module.ReceiptError, "exact CI run/attempt"):
                self._audit_pair(manifest, win32, bad)
        with self.assertRaisesRegex(audit_module.ReceiptError, "exact CI run/attempt"):
            self._audit_pair(manifest, x64, win32)
        bad = copy.deepcopy(x64)
        bad["fixtures"].pop()
        with self.assertRaisesRegex(audit_module.ReceiptError, "every frozen fixture"):
            self._audit_pair(manifest, win32, bad)

    def test_architecture_pair_rejects_individually_valid_source_substitution(self):
        manifest, win32, x64 = self._architecture_pair()
        result = x64["fixtures"][0]["result"]
        # Change only the global terminal candidate ID and its ledgers; the
        # local source remains its original object. Each architecture alone
        # is structurally valid but their terminal identity differs.
        result["receipt"]["views"][0]["board"] = copy.deepcopy(result["receipt"]["views"][0]["board"])
        result["receipt"]["views"][0]["board"][0]["id"] = [900, 1]
        result["sources"][0]["id"] = [900, 1]
        result["source"] = [900, 1]
        result["receipt"]["terminal_source"] = [900, 1]
        result["decision_evidence"]["views"][0]["tracking_diagnostics"]["considered_global"]["id"] = [900, 1]
        self.assertTrue(audit_module.audit(manifest, x64)["cases"][0]["selected"])
        with self.assertRaisesRegex(audit_module.ReceiptError, "cross-architecture source"):
            self._audit_pair(manifest, win32, x64)

    def test_nonterminal_local_same_bpm_source_substitution_fails_pair(self):
        manifest, win32, x64 = self._architecture_pair()
        result = x64["fixtures"][0]["result"]
        window = result["decision_evidence"]["views"][7]["windows"][1]
        # All original measured BPM and frames remain identical. Only the
        # nonterminal candidate identity changes, with no affected flat ledger.
        window["board"][window["selected_index"]]["id"] = [999999, 2]
        audit_module.audit(manifest, x64)
        with self.assertRaisesRegex(audit_module.ReceiptError, "tracking window source mismatch"):
            self._audit_pair(manifest, win32, x64)

    def test_same_bpm_reindexed_terminal_source_fails_pair(self):
        manifest, win32, x64 = self._architecture_pair()
        for run in (win32, x64):
            r = run["fixtures"][0]["result"]
            r["receipt"]["views"][0]["board"].append(
                {"index": 1, "id": [999999, 3], "bpm": 120.0, "matched": [0, 8000, 16000]})
            r["sources"].append({"view": 0, "id": [999999, 3], "bpm": 120.0,
                                 "matched": [0, 8000, 16000]})
        self._audit_pair(manifest, win32, x64)
        r = x64["fixtures"][0]["result"]
        board = r["receipt"]["views"][0]["board"]
        board[0], board[1] = board[1], board[0]
        for i, row in enumerate(board):
            row["index"] = i
        r["receipt"]["terminal_index"] = 1
        r["receipt"]["views"][0]["selected_index"] = 1
        r["decision_evidence"]["views"][0]["tracking_diagnostics"]["considered_global"]["index"] = 1
        # The individual receipt is coherent, including the exact BPM,
        # source identity and independent score; the original index changed.
        audit_module.audit(manifest, x64)
        with self.assertRaisesRegex(audit_module.ReceiptError, "cross-architecture terminal_index"):
            self._audit_pair(manifest, win32, x64)

    def test_architecture_pair_rejects_truncated_observed_beats(self):
        manifest, win32, x64 = self._architecture_pair()
        audit_module.audit(manifest, win32)
        x64["fixtures"][0]["result"]["receipt"]["segments"][0].pop()
        with self.assertRaisesRegex(audit_module.ReceiptError, "terminal segments differ from selected beat replay"):
            self._audit_pair(manifest, win32, x64)

    def test_architecture_pair_preserves_hold_and_independent_chunk_partition(self):
        manifest, win32, x64 = self._architecture_pair()
        for run in (win32, x64):
            r = run["fixtures"][0]["result"]
            r.update(status="ambiguous", source=None, bpm=None, reason="coexisting_noninteger_pulses")
            r["receipt"].update(status="ambiguous", terminal_source=None, terminal_index=None, terminal_bpm=None)
        r = x64["fixtures"][0]["result"]
        r["data_blocks"] = r["receipt"]["data_blocks"] = 2
        report = self._audit_pair(manifest, win32, x64)
        self.assertEqual(report["held_cases"], 1)
        self.assertIsNone(report["cases"][0]["terminal_source"])
        self.assertIsNone(report["cases"][0]["terminal_bpm_delta"])
        self.assertEqual(report["cases"][0]["beat_count"], 48)
        r["receipt"]["views"][0]["selected_index"] = None
        r["decision_evidence"]["views"][0]["status"] = "partial"
        # Individually consistent weak global candidate, same local evidence.
        r["receipt"]["views"][0]["board"][0]["matched"] = [0, 8000, 16000]
        r["sources"][0]["matched"] = [0, 8000, 16000]
        d = r["decision_evidence"]["views"][0]["tracking_diagnostics"]
        d["gate"] = "global_source_unqualified"
        d["considered_global"]["score"] = 3 / 48
        audit_module.audit(manifest, x64)
        with self.assertRaisesRegex(audit_module.ReceiptError, "view source/index mismatch"):
            self._audit_pair(manifest, win32, x64)

    def test_scorecard_projection_uses_only_admitted_native_objects(self):
        manifest, win32, x64 = self._architecture_pair()
        for run in (win32, x64):
            r = run["fixtures"][0]["result"]
            r.update(status="ambiguous", source=None, bpm=None, reason="coexisting_noninteger_pulses")
            r["receipt"].update(status="ambiguous", terminal_source=None, terminal_index=None, terminal_bpm=None)
        projection = audit_module.project_scorecard_pair(manifest, win32, x64, run_id="42",
                                                         run_attempt="1", qualification_sha="a"*40)
        self.assertEqual(projection["schema"], "smart_tempo_v3_scorecard_projection_v1")
        self.assertEqual(projection["legacy_comparison"], "NOT_RUN")
        self.assertEqual(len(projection["runs"]), 2)
        held, selected = projection["runs"][0]["cases"][:2]
        self.assertTrue(held["held"])
        self.assertIsNone(held["decoded_source"])
        self.assertIsNone(held["selected_source"])
        self.assertIsNone(held["bpm"])
        self.assertEqual(held["beat_times"], [i * .5 for i in range(48)])
        self.assertIsNone(held["segments"])
        self.assertIsNone(held["tsi"])
        self.assertEqual(selected["decoded_source"], {"source_id": "v0:101:1", "index": 0})
        self.assertEqual(selected["selected_source"], selected["decoded_source"])
        self.assertEqual(selected["bpm"], win32["fixtures"][1]["result"]["bpm"])
        self.assertEqual(selected["resources"], win32["fixtures"][1]["runtime"])
        self.assertEqual(selected["input_pcm_sha256"], manifest["fixtures"][1]["pcm_sha256"])
        bad = copy.deepcopy(x64)
        bad["fixtures"][1]["result"]["bpm"] = 121.0
        with self.assertRaises(audit_module.ReceiptError):
            audit_module.project_scorecard_pair(manifest, win32, bad, run_id="42",
                                                run_attempt="1", qualification_sha="a"*40)
        with self.assertRaisesRegex(audit_module.ReceiptError, "qualification SHA"):
            audit_module.project_scorecard_pair(manifest, win32, x64, run_id="42",
                                                run_attempt="1", qualification_sha="not-a-sha")

    def test_region_receipt_survives_scalar_hold_and_rejects_mutations(self):
        manifest, run = manifest_and_run()
        r = run["fixtures"][0]["result"]
        r.update(status="ambiguous", source=None, bpm=None, reason="coexisting_noninteger_pulses")
        r["receipt"].update(status="ambiguous", terminal_source=None, terminal_index=None, terminal_bpm=None)
        self.assertFalse(audit_module.audit(manifest, run)["cases"][0]["selected"])
        for field, value in (("source", [999, 2]), ("source_interval", 1),
                             ("observed_span", [0,384000]), ("candidate_bpm", 121.),
                             ("observed_rate_bpm", 121.), ("source_endpoint", "last")):
            bad = copy.deepcopy(run)
            bad["fixtures"][0]["result"]["section_context_evidence"]["tempo_regions"][0][field] = value
            with self.assertRaisesRegex(audit_module.ReceiptError, "tempo region"):
                audit_module.audit(manifest, bad)
        bad = copy.deepcopy(run)
        bad["fixtures"][0]["result"]["section_context_evidence"]["intervals"].pop()
        with self.assertRaisesRegex(audit_module.ReceiptError, "interval count"):
            audit_module.audit(manifest, bad)
        bad = copy.deepcopy(run)
        bad["fixtures"][0]["result"]["section_context_evidence"]["tempo_regions"].clear()
        with self.assertRaisesRegex(audit_module.ReceiptError, "region count"):
            audit_module.audit(manifest, bad)

    def test_region_replay_separate_observed_spans_and_no_gap_invention(self):
        def interval(a,b,bpm,source):
            return {"first_source": source, "last_source": source,
                    "first_candidate_bpm": bpm, "last_candidate_bpm": bpm, "frames":[a,b]}
        rows = [interval(0,500,120.,[1,2]), interval(500,1000,120.,[1,2]),
                interval(2000,2333,180.,[2,2]), interval(2333,2666,180.,[2,2]),
                interval(4000,4500,120.,[3,2])]
        regions = audit_module._replay_tempo_regions(rows, 1000)
        self.assertEqual([x["observed_span"] for x in regions], [[0,1000],[2000,2666]])
        self.assertEqual([x["source_interval"] for x in regions], [0,2])
        self.assertEqual([x["candidate_bpm"] for x in regions], [120.,180.])

    def test_region_edge_replay_and_original_receipt_mutations(self):
        regions = [{"observed_span":[1200,2400],"candidate_bpm":100.},
                   {"observed_span":[3800,4600],"candidate_bpm":150.}]
        events = [[x,1.] for x in (0,600,1200,1800,2400,3000,3400,3800,4200,4600,5000,5400,5800)]
        self.assertEqual(audit_module._replay_region_edges(regions,events,1000),[
            {"region_index":0,"left_frames":[0,600],"right_frames":[3000]},
            {"region_index":1,"left_frames":[3000,3400],"right_frames":[5000,5400]}])
        missing = [e for e in events if e[0]!=3000]
        self.assertEqual(audit_module._replay_region_edges(regions,missing,1000)[0]["right_frames"],[])
        related = copy.deepcopy(regions)
        related[1]["candidate_bpm"]=200.
        self.assertEqual(audit_module._replay_region_edges(related,events,1000)[0]["right_frames"],[])
        self.assertEqual(audit_module._replay_region_edges(related,events,1000)[1]["left_frames"],[])
        manifest,run=manifest_and_run()
        audit_module.audit(manifest,run)
        for key,value in (("region_index",1),("left_frames",[0]),("right_frames",[384000]),("right_frames",[True])):
            bad=copy.deepcopy(run)
            bad["fixtures"][0]["result"]["section_context_evidence"]["region_edge_support"][0][key]=value
            with self.assertRaisesRegex(audit_module.ReceiptError,"region edge"):
                audit_module.audit(manifest,bad)
        bad=copy.deepcopy(run)
        bad["fixtures"][0]["result"]["section_context_evidence"]["region_edge_support"].clear()
        with self.assertRaisesRegex(audit_module.ReceiptError,"region edge count"):
            audit_module.audit(manifest,bad)

    def test_subdivision_replay_from_original_frames(self):
        beats = list(range(0, 14401, 600))
        board = [{"index": 0, "id": [1,2], "bpm":100., "matched":beats}]
        def events(a,b,extra=False):
            rows = []
            for i, frame in enumerate(beats[:-1]):
                rows.extend([[frame,1.],[frame+(a if i<12 else b),.5]])
                if extra:
                    rows.append([frame+400,.5])
            return sorted(rows+[[beats[-1],1.]])
        for a,b,extra,shape in ((300,300,False,"straight_binary"),
                                 (400,400,False,"late_binary"),
                                 (200,200,False,"early_binary"),
                                 (300,400,False,"unresolved"),
                                 (200,200,True,"unresolved")):
            row = audit_module._replay_subdivision(board,events(a,b,extra),15000,1000)[0]
            self.assertEqual(row["shape"],shape)
            self.assertEqual(row["source"],[1,2])
        self.assertEqual(audit_module._replay_subdivision(board,[[x,1.] for x in beats],15000,1000)[0]["shape"],"unresolved")

    def test_subdivision_original_receipt_rejects_mutations(self):
        manifest, run = manifest_and_run()
        audit_module.audit(manifest,run)
        for key,value in (("source",[999,2]),("index",1),("candidate_bpm",121.),("shape","late_binary")):
            bad = copy.deepcopy(run)
            bad["fixtures"][0]["result"]["subdivision_evidence"]["profiles"][0][key]=value
            with self.assertRaisesRegex(audit_module.ReceiptError,"subdivision"):
                audit_module.audit(manifest,bad)
        for key,value in (("eligible",99),("observed",12),("multiple",1),("median_phase",0.),("prediction_error",0.)):
            bad=copy.deepcopy(run)
            bad["fixtures"][0]["result"]["subdivision_evidence"]["profiles"][0]["halves"][0][key]=value
            with self.assertRaisesRegex(audit_module.ReceiptError,"subdivision"):
                audit_module.audit(manifest,bad)
        bad=copy.deepcopy(run)
        bad["fixtures"][0]["result"]["subdivision_evidence"]["profiles"].clear()
        with self.assertRaisesRegex(audit_module.ReceiptError,"subdivision profile count"):
            audit_module.audit(manifest,bad)

    def test_runtime_requires_positive_live_host_rss_and_wall(self):
        manifest, run = manifest_and_run()
        self.assertEqual(len(audit_module.audit(manifest, run)["cases"]), 12)
        for key, value in (("rss_bytes", 0), ("wall_ms", 0), ("rss_bytes", True),
                           ("rss_bytes", 1.5), ("cpu_ms", -1), ("wall_ms", float("inf"))):
            bad = copy.deepcopy(run)
            bad["fixtures"][0]["runtime"][key] = value
            with self.assertRaises(audit_module.ReceiptError):
                audit_module.audit(manifest, bad)

    def test_complete_native_receipt_with_object_provenance_passes(self):
        manifest, run = manifest_and_run()
        report = audit_module.audit(manifest, run)
        self.assertEqual(report["fixture_count"], 12)
        self.assertEqual(report["cases"][0]["terminal_source"], [100, 1])
        self.assertEqual(report["cases"][0]["beat_count"], 48)
        self.assertEqual(report["cases"][0]["source_path"], "fixture-000.wav")

    def test_sdk_mono_mask_and_block_identity(self):
        for mask in (0, 1, 2, 3, 5, 8, True):
            with self.subTest(mask=mask):
                manifest, run = manifest_and_run()
                run["fixtures"][0]["result"]["receipt"]["channel_mask"] = mask
                with self.assertRaises(audit_module.ReceiptError):
                    audit_module.audit(manifest, run)
        manifest, run = manifest_and_run()
        run["fixtures"][0]["result"]["receipt"]["data_blocks"] = 2
        with self.assertRaisesRegex(audit_module.ReceiptError, "block count"):
            audit_module.audit(manifest, run)

    def test_fusion_hold_retains_local_witness_without_terminal_source(self):
        manifest, run = manifest_and_run()
        result = run["fixtures"][0]["result"]
        raw = result["receipt"]
        result.update(status="ambiguous", source=None, bpm=None, reason="coexisting_noninteger_pulses")
        raw.update(status="ambiguous", terminal_source=None, terminal_index=None, terminal_bpm=None)
        self.assertEqual(raw["views"][0]["selected_index"], 0)
        self.assertFalse(audit_module.audit(manifest, run)["cases"][0]["selected"])
        for field, value in (("terminal_source", [100, 1]), ("terminal_index", 0), ("terminal_bpm", 120.0)):
            with self.subTest(field=field):
                bad = copy.deepcopy(run)
                bad["fixtures"][0]["result"]["receipt"][field] = value
                with self.assertRaisesRegex(audit_module.ReceiptError, "held decision"):
                    audit_module.audit(manifest, bad)
        bad = copy.deepcopy(run)
        bad["fixtures"][0]["result"]["receipt"]["views"][0]["selected_index"] = 999
        with self.assertRaisesRegex(audit_module.ReceiptError, "per-view selection index"):
            audit_module.audit(manifest, bad)

    def test_nested_terminal_bpm_is_required_and_exact(self):
        manifest, run = manifest_and_run()
        run["fixtures"][0]["result"]["receipt"]["terminal_bpm"] = 120.00000000001
        with self.assertRaisesRegex(audit_module.ReceiptError, "nested terminal BPM"):
            audit_module.audit(manifest, run)
        del run["fixtures"][0]["result"]["receipt"]["terminal_bpm"]
        with self.assertRaisesRegex(audit_module.ReceiptError, "explicit terminal fields"):
            audit_module.audit(manifest, run)

    def test_no_write_and_completion_require_actual_booleans(self):
        for field, value in (("write_enabled", 0), ("complete", 1), ("eof_observed", 1)):
            with self.subTest(field=field):
                manifest, run = manifest_and_run()
                run["fixtures"][0]["result"][field] = value
                with self.assertRaisesRegex(audit_module.ReceiptError, "no-write invariant"):
                    audit_module.audit(manifest, run)

    def test_native_source_path_must_be_only_the_verified_fixture_basename(self):
        manifest, run = manifest_and_run()
        run["fixtures"][0]["source_path"] = "Z:\\external\\fixture.wav"
        with self.assertRaisesRegex(audit_module.ReceiptError, "sanitized native source path/index"):
            audit_module.audit(manifest, run)
        manifest, run = manifest_and_run()
        run["fixtures"][0]["source_path"] = "../fixture-000.wav"
        with self.assertRaisesRegex(audit_module.ReceiptError, "sanitized native source path/index"):
            audit_module.audit(manifest, run)

    def test_same_bpm_with_swapped_terminal_index_fails(self):
        manifest, run = manifest_and_run()
        result = run["fixtures"][0]["result"]
        source_b = [100, 2]
        result["receipt"]["views"][0]["board"].append(
            {"index": 1, "id": source_b, "bpm": 120.0, "matched": [0, 8000, 16000]})
        result["receipt"]["terminal_index"] = 1
        result["receipt"]["views"][0]["selected_index"] = 1
        result["sources"].append({"id": source_b, "bpm": 120.0, "view": 0,
                                  "matched": [0, 8000, 16000]})
        with self.assertRaisesRegex(audit_module.ReceiptError, "terminal object mismatch"):
            audit_module.audit(manifest, run)

    def test_missing_terminal_provenance_fails(self):
        manifest, run = manifest_and_run()
        run["fixtures"][0]["result"]["receipt"]["terminal_source"] = None
        with self.assertRaisesRegex(audit_module.ReceiptError, "terminal selected source identity"):
            audit_module.audit(manifest, run)

    def test_changed_pcm_hash_or_incomplete_views_fails(self):
        manifest, run = manifest_and_run()
        run["fixtures"][0]["result"]["receipt"]["pcm_sha256"] = "0" * 64
        with self.assertRaisesRegex(audit_module.ReceiptError, "nested capture receipt"):
            audit_module.audit(manifest, run)
        manifest, run = manifest_and_run()
        run["fixtures"][0]["result"]["receipt"]["views"].pop()
        with self.assertRaisesRegex(audit_module.ReceiptError, "eight ordered"):
            audit_module.audit(manifest, run)

    def test_nonempty_write_and_metadata_leak_fails(self):
        manifest, run = manifest_and_run()
        run["fixtures"][0]["result"]["write_enabled"] = True
        with self.assertRaisesRegex(audit_module.ReceiptError, "no-write invariant"):
            audit_module.audit(manifest, run)
        manifest, run = manifest_and_run()
        run["fixtures"][0]["result"]["filename"] = "private.wav"
        with self.assertRaisesRegex(audit_module.ReceiptError, "private/selection metadata"):
            audit_module.audit(manifest, run)

    def test_unwitnessed_segment_beat_fails(self):
        manifest, run = manifest_and_run()
        run["fixtures"][0]["result"]["receipt"]["segments"] = [[4000, 8000, 16000]]
        with self.assertRaisesRegex(audit_module.ReceiptError, "lacks selected local-source support"):
            audit_module.audit(manifest, run)

    def test_every_global_and_local_match_requires_observed_event(self):
        manifest, run = manifest_and_run()
        self.assertEqual(len(audit_module.audit(manifest, run)["cases"]), 12)
        for view in (0, 1, 7):
            bad = copy.deepcopy(run)
            result = bad["fixtures"][0]["result"]
            result["decision_evidence"]["views"][view]["events"].pop()
            with self.assertRaisesRegex(audit_module.ReceiptError, "unobserved candidate match"):
                audit_module.audit(manifest, bad)
            bad = copy.deepcopy(run)
            result = bad["fixtures"][0]["result"]
            result["decision_evidence"]["views"][view]["windows"][1]["events"].pop()
            with self.assertRaisesRegex(audit_module.ReceiptError, "unobserved candidate match"):
                audit_module.audit(manifest, bad)
        # Both serialized global ledgers can agree on a forged frame, yet
        # neither can confer an observed onset at that position.
        bad = copy.deepcopy(run)
        result = bad["fixtures"][0]["result"]
        result["receipt"]["views"][7]["board"][0]["matched"] = [0, 8000, 16001]
        result["sources"][7]["matched"] = [0, 8000, 16001]
        with self.assertRaisesRegex(audit_module.ReceiptError, "unobserved candidate match"):
            audit_module.audit(manifest, bad)

    def test_nonterminal_window_geometry_and_indices_are_independently_admitted(self):
        manifest, run = manifest_and_run()
        for field, value, message in (
                ("support", [48001, 144000], "support/ownership"),
                ("owned", [72001, 120000], "support/ownership"),
                ("selected_index", True, "local selected index"),
                ("selected_index", 99, "local selected index"),
                ("events", [[0, 1.0]], "event frame or order"),
                ("events", [[48000, 1.0], [48000, 1.0]], "event frame or order"),
                ("events", [[56000, 1.0], [48000, 1.0]], "event frame or order")):
            bad = copy.deepcopy(run)
            bad["fixtures"][0]["result"]["decision_evidence"]["views"][7]["windows"][1][field] = value
            with self.assertRaisesRegex(audit_module.ReceiptError, message):
                audit_module.audit(manifest, bad)
        bad = copy.deepcopy(run)
        bad["fixtures"][0]["result"]["decision_evidence"]["views"][7]["windows"].pop()
        with self.assertRaisesRegex(audit_module.ReceiptError, "window plan count"):
            audit_module.audit(manifest, bad)
        bad = copy.deepcopy(run)
        bad["fixtures"][0]["result"]["receipt"]["coverage"] = .9
        with self.assertRaisesRegex(audit_module.ReceiptError, "terminal coverage"):
            audit_module.audit(manifest, bad)

    def test_strict_native_object_types_and_terminal_status(self):
        manifest, run = manifest_and_run()
        for mutate in (
                lambda r: r["receipt"]["views"][0].update(view=False),
                lambda r: r["receipt"]["views"][0]["board"][0].update(index=False),
                lambda r: r["receipt"].update(channels=True),
                lambda r: r["receipt"].update(terminal_source=[100, True]),
                lambda r: r["decision_evidence"]["views"][7].update(status="partial"),
                lambda r: (r.update(status="partial"), r["receipt"].update(status="partial"))):
            bad = copy.deepcopy(run)
            mutate(bad["fixtures"][0]["result"])
            with self.assertRaises(audit_module.ReceiptError):
                audit_module.audit(manifest, bad)

    def test_tracking_first_gate_and_considered_source_are_bound(self):
        manifest, run = manifest_and_run()
        self.assertEqual(len(audit_module.audit(manifest, run)["cases"]), 12)
        for field, value, reason in (
                ("gate", "competitive_local_sources", "first decisive tracking gate"),
                ("selected_coverage", .5, "tracking coverage"),
                ("considered_global", {"index": 0, "id": [99, 99], "bpm": 120.0, "score": .8},
                 "considered global source mismatch"),
                ("alternative_sources", [[99, 99]], "alternative tracking source")):
            bad = copy.deepcopy(run)
            bad["fixtures"][0]["result"]["decision_evidence"]["views"][7]["tracking_diagnostics"][field] = value
            with self.assertRaisesRegex(audit_module.ReceiptError, reason):
                audit_module.audit(manifest, bad)
        bad = copy.deepcopy(run)
        bad["fixtures"][0]["result"]["decision_evidence"]["views"][7]["windows"][1]["selected_evidence"]["score"] = .9
        with self.assertRaisesRegex(audit_module.ReceiptError, "tracking score inconsistent"):
            audit_module.audit(manifest, bad)

    def test_independent_measure_rejects_algebraically_consistent_forgery(self):
        manifest, run = manifest_and_run()
        self.assertEqual(len(audit_module.audit(manifest, run)["cases"]), 12)
        bad = copy.deepcopy(run)
        local = bad["fixtures"][0]["result"]["decision_evidence"]["views"][7]["windows"][1]
        local["selected_evidence"].update(occupancy=.81, score=.9)
        with self.assertRaisesRegex(audit_module.ReceiptError, "local tracking evidence differs"):
            audit_module.audit(manifest, bad)
        bad = copy.deepcopy(run)
        d = bad["fixtures"][0]["result"]["decision_evidence"]["views"][7]["tracking_diagnostics"]
        d["considered_global"]["score"] = .9
        with self.assertRaisesRegex(audit_module.ReceiptError, "global tracking score differs"):
            audit_module.audit(manifest, bad)
        bad = copy.deepcopy(run)
        d = bad["fixtures"][0]["result"]["decision_evidence"]["views"][7]["tracking_diagnostics"]
        d["considered_global"] = None
        d["gate"] = "global_source_unqualified"
        bad["fixtures"][0]["result"]["decision_evidence"]["views"][7]["status"] = "partial"
        bad["fixtures"][0]["result"]["receipt"]["views"][7]["selected_index"] = None
        with self.assertRaisesRegex(audit_module.ReceiptError, "missing considered global source"):
            audit_module.audit(manifest, bad)

    def test_competitive_alternative_ledger_must_be_complete_and_unique(self):
        manifest, run = manifest_and_run()
        result = run["fixtures"][0]["result"]
        view = result["decision_evidence"]["views"][7]
        window = view["windows"][1]
        # Distinct observed 120 and 180 BPM grids share some events.
        # The second measured candidate is unambiguously competitive;
        # this structural record does not claim optimal-path selection.
        start, end = window["support"]
        matched = [start + round(i * 16000 / 3) for i in range(18)]
        candidate = {"index": 1, "id": [99999, 2], "bpm": 180.0, "matched": matched}
        window["board"].append(candidate)
        window["events"] = [[f, 1.0] for f in sorted(set(
            window["board"][0]["matched"] + matched))]
        window["selected_evidence"] = audit_module._replay_tracking_measure(
            window["board"][0], window["events"], window["support"], 16000)
        d = view["tracking_diagnostics"]
        d.update(gate="competitive_local_sources", considered_global=None,
                 alternative_sources=[candidate["id"]])
        view["status"] = "ambiguous"
        result["receipt"]["views"][7]["selected_index"] = None
        # A stronger isolated candidate need not be the best continuous
        # path once the native transition costs on both sides are included.
        self.assertGreater(audit_module._replay_tracking_measure(
            candidate, window["events"], window["support"], 16000)["score"],
            window["selected_evidence"]["score"])
        audit_module.audit(manifest, run)
        duplicate = copy.deepcopy(run)
        duplicate["fixtures"][0]["result"]["decision_evidence"]["views"][7][
            "tracking_diagnostics"]["alternative_sources"].append(candidate["id"])
        with self.assertRaisesRegex(audit_module.ReceiptError, "duplicate alternative tracking source"):
            audit_module.audit(manifest, duplicate)
        # A self-consistent forged stable decision used to pass the
        # subset-only check, despite the actual competitive local candidate.
        d.update(gate="stable_global_source", alternative_sources=[],
                 considered_global={"index": 0, "id": result["receipt"]["views"][7]["board"][0]["id"],
                                    "bpm": 120.0, "score": 1.0})
        view["status"] = "stable_research"
        result["receipt"]["views"][7]["selected_index"] = 0
        with self.assertRaisesRegex(audit_module.ReceiptError, "missing measured alternative tracking source"):
            audit_module.audit(manifest, run)

    def test_replay_interval_stats_rejects_plausible_forgery_and_missing_stats(self):
        manifest, run = manifest_and_run()
        audit_module.audit(manifest, run)
        for key, value in (("supported_frames", 368000), ("interval_count", 46),
                           ("mean_rate_bpm", 119.9), ("median_interval_bpm", 119.9),
                           ("p90_relative_interval_deviation", .01),
                           ("covered_interval_fraction", .95)):
            bad = copy.deepcopy(run)
            bad["fixtures"][0]["result"]["decision_evidence"]["views"][7][
                "tracking_diagnostics"]["stats"][key] = value
            with self.assertRaisesRegex(audit_module.ReceiptError, "interval stats differ"):
                audit_module.audit(manifest, bad)
        bad = copy.deepcopy(run)
        bad["fixtures"][0]["result"]["decision_evidence"]["views"][7][
            "tracking_diagnostics"]["stats"] = None
        with self.assertRaisesRegex(audit_module.ReceiptError, "interval stats presence"):
            audit_module.audit(manifest, bad)

    def test_segment_replay_splits_missing_windows_without_interpolation(self):
        _, run = manifest_and_run()
        windows = run["fixtures"][0]["result"]["decision_evidence"]["views"][0]["windows"]
        windows[3]["selected_index"] = None
        segments = audit_module._replay_selected_segments(windows, 16000)
        self.assertEqual(len(segments), 2)
        lo, hi = windows[3]["owned"]
        self.assertTrue(all(not lo <= b < hi for seg in segments for b in seg))
        stats = audit_module._replay_interval_stats(segments, 384000, 16000)
        self.assertEqual(stats["interval_count"], sum(len(seg)-1 for seg in segments))
        self.assertEqual(stats["median_interval_bpm"], 120.0)
        self.assertLess(stats["covered_interval_fraction"], 1.0)

    def test_noninteger_relation_replay_requires_actual_independent_pulses(self):
        manifest, run = manifest_and_run()
        result = run["fixtures"][0]["result"]
        view = result["receipt"]["views"][7]
        ev = result["decision_evidence"]["views"][7]
        candidate = {"index": 1, "id": [99999, 3], "bpm": 180.,
                     "matched": [round(i * 16000 / 3) for i in range(72)]}
        view["board"].append(candidate)
        result["sources"].append({"view": 7, **{k: candidate[k] for k in ("id", "bpm", "matched")}})
        ev["events"] = [[f, 1.] for f in sorted(set(view["board"][0]["matched"] + candidate["matched"]))]
        relation = {"a": candidate["id"], "b": view["board"][0]["id"],
                    "numerator": 3, "denominator": 2, "exclusive_a": 1.-24/72,
                    "exclusive_b": 1.-24/48}
        d = ev["tracking_diagnostics"]
        d.update(gate="noninteger_relations", relations=[relation], considered_global=None)
        ev["status"] = "ambiguous"
        view["selected_index"] = None
        result["noninteger_relation_evidence"]["views"][3]["pairs"]=[{
            "source_a":candidate["id"],"source_b":view["board"][0]["id"],
            "numerator":3,"denominator":2,"exclusive_a":1.-24/72,"exclusive_b":.5,
            "covering_source":None,"covering_fraction":None,
            "windows":[{"span":[i*96000,(i+1)*96000],"matched_a":18,"matched_b":12,
                        "shared":6,"supported_a":True,"supported_b":True} for i in range(4)]}]
        audit_module.audit(manifest, run)
        for key, value in (("numerator", 5), ("exclusive_a", .7)):
            bad = copy.deepcopy(run)
            bad["fixtures"][0]["result"]["decision_evidence"]["views"][7][
                "tracking_diagnostics"]["relations"][0][key] = value
            with self.assertRaisesRegex(audit_module.ReceiptError, "measured noninteger relation witness mismatch"):
                audit_module.audit(manifest, bad)
        # Both pulses remain measured; deleting the relation and coherently
        # rewriting the subsequent decision must not turn it into a PASS.
        d.update(gate="stable_global_source", relations=[],
                 considered_global={"index": 0, "id": view["board"][0]["id"],
                                    "bpm": 120., "score": (48/96)**.5})
        ev["status"] = "stable_research"
        view["selected_index"] = 0
        with self.assertRaisesRegex(audit_module.ReceiptError, "measured noninteger relation ledger count mismatch"):
            audit_module.audit(manifest, run)

    def test_covering_pulse_suppresses_subdivision_relation(self):
        board = [{"index": 0, "id": [1, 1], "bpm": 120.,
                  "matched": list(range(0, 384000, 8000))},
                 {"index": 1, "id": [1, 2], "bpm": 180.,
                  "matched": [round(i * 16000 / 3) for i in range(72)]}]
        covering = {"index": 2, "id": [1, 3], "bpm": 360.,
                    "matched": [round(i * 8000 / 3) for i in range(144)]}
        events = [[f, 1.] for f in covering["matched"]]
        self.assertEqual(len(audit_module._replay_noninteger_relations(board, events, 384000, 16000)), 1)
        self.assertEqual(audit_module._replay_noninteger_relations(board + [covering], events, 384000, 16000), [])

    def test_spectral_layer_replay_and_original_receipt_mutations(self):
        a={"id":[1,2],"index":0,"bpm":180.,"matched":list(range(100,28800,400))}
        b={"id":[1,3],"index":1,"bpm":120.,"matched":list(range(100,28800,600))}
        ma,mb=set(a["matched"]),set(b["matched"])
        spectral=[[f,float(f in ma-mb),0.,0.,float(f in mb-ma),0.,0.] for f in sorted(ma|mb)]
        events=[[f,1.] for f in sorted(ma|mb)]
        row=audit_module._replay_raw_relation_view([a,b],events,28800,1200,4,spectral)
        self.assertEqual(len(row["pairs"]),1)
        p=row["pairs"][0]
        self.assertEqual(p["source_a"],a["id"])
        self.assertEqual(p["source_b"],b["id"])
        self.assertEqual(p["spectral_layer"]["classification"],"sustained_distinct_spectral_layers")
        self.assertEqual(p["spectral_layer"]["co_supported_frames"],28800)
        for h in p["spectral_layer"]["halves"]:
            self.assertEqual(h["exclusive_counts"],[24,12])
            self.assertEqual(h["centroid_distance"],1.)
            self.assertEqual(h["opposite_half_recall"],[1.,1.])
        uniform=[[f,1.,0.,0.,0.,0.,0.] for f in sorted(ma|mb)]
        layer=audit_module._replay_raw_relation_view([a,b],events,28800,1200,4,uniform)["pairs"][0]["spectral_layer"]
        self.assertEqual(layer["classification"],"joint_pulses_unresolved_spectrum")
        c={"id":[1,4],"index":2,"bpm":360.,"matched":list(range(100,28800,200))}
        covered=[[f,float(f in ma-mb),0.,0.,float(f in mb-ma),0.,0.] for f in c["matched"]]
        layer=audit_module._replay_raw_relation_view([a,b,c],[[f,1.] for f in c["matched"]],28800,1200,4,covered)["pairs"][0]
        self.assertEqual(layer["covering_source"],c["id"])
        self.assertEqual(layer["spectral_layer"]["classification"],"covered_grid_distinct_spectral_layers")
        manifest,run=manifest_and_run()
        audit_module.audit(manifest,run)
        for value in (True,8001):
            bad=copy.deepcopy(run)
            bad["fixtures"][0]["result"]["noninteger_relation_evidence"]["views"][0]["spectral_events"][1][0]=value
            with self.assertRaisesRegex(audit_module.ReceiptError,"spectral event frame"):
                audit_module.audit(manifest,bad)
        bad=copy.deepcopy(run)
        bad["fixtures"][0]["result"]["noninteger_relation_evidence"]["views"][0]["spectral_events"][0][1]=-1.
        with self.assertRaisesRegex(audit_module.ReceiptError,"spectral_flux"):
            audit_module.audit(manifest,bad)
        bad=copy.deepcopy(run)
        bad["fixtures"][0]["result"]["noninteger_relation_evidence"]["views"][0]["pairs"].append(p)
        with self.assertRaisesRegex(audit_module.ReceiptError,"raw relation or spectral layer replay"):
            audit_module.audit(manifest,bad)

    def test_selected_path_replay_rejects_consistent_but_suboptimal_all_gap(self):
        manifest, run = manifest_and_run()
        result = run["fixtures"][0]["result"]
        view = result["decision_evidence"]["views"][7]
        # All original measured candidate boards remain intact. Remove
        # the selected local path and make every downstream field agree.
        for window in view["windows"]:
            window.update(selected_index=None, selected_evidence=None)
        view["status"] = "insufficient"
        view["tracking_diagnostics"].update(gate="no_observed_intervals",
            selected_coverage=0., stats=None, considered_global=None,
            alternative_sources=[], relations=[])
        result["receipt"]["views"][7]["selected_index"] = None
        with self.assertRaisesRegex(audit_module.ReceiptError, "selected local rhythm path is suboptimal"):
            audit_module.audit(manifest, run)
        # Genuine absence of eligible local candidates must still hold.
        for window in view["windows"]:
            window["board"] = []
        audit_module.audit(manifest, run)

    def test_selected_path_objective_accounts_for_transition_not_greedy_rank(self):
        def window(ix, bpm):
            return {"owned": [0, 48000], "selected_index": ix,
                    "board": [{"index": 0, "bpm": bpm},
                              {"index": 1, "bpm": bpm * 1.5}]}
        windows = [window(0, 120.) for _ in range(3)]
        measures = [[{"score": .9}, {"score": .59}],
                    [{"score": .75}, {"score": .9}],
                    [{"score": .9}, {"score": .59}]]
        optimum, chosen = audit_module._replay_path_objectives(windows, measures, 16000)
        self.assertAlmostEqual(optimum, chosen)
        windows[1]["selected_index"] = 1
        _, greedy = audit_module._replay_path_objectives(windows, measures, 16000)
        self.assertGreater(optimum, greedy)
        # Equal measured choices are objective ties; no new ranking policy.
        optimum, tied = audit_module._replay_path_objectives(
            [window(1, 120.)], [[{"score": .9}, {"score": .9}]], 16000)
        self.assertAlmostEqual(optimum, tied)

    def test_metric_phase_fields_mandatory_and_nonterminal(self):
        manifest,run=manifest_and_run()
        for key in ("spectral_cover_conflict_evidence","tactus_phase_evidence"):
            for value in ("missing","forged"):
                bad=copy.deepcopy(run)
                result=bad["fixtures"][0]["result"]
                if value=="missing":
                    del result[key]
                else:
                    result[key]={}
                with self.assertRaises(audit_module.ReceiptError):
                    audit_module.audit(manifest,bad)

    def test_metric_phase_replay_on_measured_object_shape(self):
        # Structural control only, not a measured native audio receipt.
        frames,rate=384000,16000
        fast={"index":0,"id":[1,2],"bpm":240.,"matched":list(range(0,frames,4000))}
        slow={"index":0,"id":[32769,2],"bpm":120.,"matched":list(range(0,frames,8000))}
        band=dict(slow,id=[40961,2])
        views=[{"board":[]} for _ in range(8)]
        views[4]["board"]=[slow];views[5]["board"]=[band]
        obs=[{"events":[]} for _ in range(8)]
        for i in (4,5):
            obs[i]["events"]=[[t,1.] for t in slow["matched"]]
        pairs=[[t,t+4000,.8,.1] for t in range(0,frames,8000)]
        p={"view":4,"index":0,"source":slow["id"],"bpm":120.,"phase":0,
           "halves":[{"pairs":24,"contrast":.875,"agreement":1.} for _ in range(2)],
           "events":slow["matched"]}
        r={"receipt":{"views":views},"decision_evidence":{"views":obs},
           "spectral_cover_conflict_evidence":{"proposed_view":0},
           "tactus_phase_evidence":{"schema":"rhythm-tactus-phase-v1","rejected_view":0,
              "rejected_source":fast["id"],"pairs":pairs,"preference":p}}
        audit_module._replay_tactus(r,fast,frames,rate,"test")
        for edit in (lambda a:a["preference"].update(source=[32769,3]),
                     lambda a:a["preference"].update(index=1),
                     lambda a:a.update(preference=None),
                     lambda a:a["pairs"][0].__setitem__(1,4001),
                     lambda a:a["pairs"][0].__setitem__(2,float("nan"))):
            bad=copy.deepcopy(r);edit(bad["tactus_phase_evidence"])
            with self.assertRaises(audit_module.ReceiptError):
                audit_module._replay_tactus(bad,fast,frames,rate,"test")

    def test_run_pin_and_architecture_are_required(self):
        manifest, run = manifest_and_run()
        run["engine_sha"] = "f" * 40
        with self.assertRaisesRegex(audit_module.ReceiptError, "engine SHA"):
            audit_module.audit(manifest, run)
        manifest, run = manifest_and_run()
        run["architecture"] = "arm64"
        with self.assertRaisesRegex(audit_module.ReceiptError, "architecture"):
            audit_module.audit(manifest, run)


if __name__ == "__main__":
    unittest.main()

