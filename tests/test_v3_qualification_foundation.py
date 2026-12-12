"""Deterministic corpus/scorecard contract and adversarial no-oracle tests."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import struct
import wave
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gen = load("v3_corpus", ROOT / "tools/generate_smart_tempo_v3_corpus.py")
score = load("v3_score", ROOT / "tools/audit_smart_tempo_v3_scorecard.py")


def make_receipts(inputs, refs, *, architecture="x86", variant="v3", bpm_override=None):
    rows = []
    for row in inputs["fixtures"]:
        cid = row["case_id"]
        ref = next(x for x in refs["cases"] if x["case_id"] == cid)
        kind = ref["class"]
        held = kind == "no_tempo"
        bpm = None if held else bpm_override if bpm_override is not None else ref.get("bpm", ref.get("acceptable_bpm", [120])[0])
        if kind == "piecewise":
            bpm = 84.0
        source = {"source_id": f"{architecture}-{variant}-{row['index']}", "index": row["index"]}
        item = {"case_id": cid, "input_pcm_sha256": row["pcm_sha256"],
                "decoded_source": source, "held": held, "bpm": bpm,
                "selected_source": None if held else dict(source),
                "beat_times": copy.deepcopy((ref.get("beat_grids") or [[]])[0]),
                "confidence": 0.8 if not held else None, "tsi": 0.75 if not held else None,
                "resources": {"cpu_ms": 10.0, "wall_ms": 12.0, "rss_bytes": 1024,
                              "decode_frames": inputs["frames"]}}
        if kind == "piecewise":
            item["segments"] = [{"start_seconds": a, "end_seconds": b, "bpm": tempo}
                                for a, b, tempo in ref["segments"]]
        rows.append(item)
    return {"schema": "smart_tempo_v3_native_receipts_v1",
            "runs": [{"run_id": f"{architecture}-{variant}-run", "architecture": architecture,
                      "variant": variant,
                      "engine_sha": score.PINNED_ENGINE_SHA if variant == "v3" else score.FROZEN_LEGACY_SHA,
                      "cases": rows}]}


def complete_matrix(inputs, refs):
    runs = []
    for arch in score.ARCHITECTURES:
        for variant in score.VARIANTS:
            payload = make_receipts(inputs, refs, architecture=arch, variant=variant)
            runs.extend(payload["runs"])
    return {"schema": "smart_tempo_v3_native_receipts_v1", "runs": runs}


class QualificationFoundationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.inputs, self.refs = gen.generate(self.root / "one")

    def tearDown(self):
        self.tmp.cleanup()

    def test_generator_is_byte_deterministic_and_oracle_free_input_manifest(self):
        other_inputs, other_refs = gen.generate(self.root / "two")
        self.assertEqual(self.inputs, other_inputs)
        self.assertEqual(self.refs, other_refs)
        self.assertEqual({x["wav_sha256"] for x in self.inputs["fixtures"]},
                         {x["wav_sha256"] for x in other_inputs["fixtures"]})
        self.assertEqual(len(self.inputs["fixtures"]), 12)
        self.assertEqual(self.inputs["frames"], gen.FRAMES)
        for row in self.inputs["fixtures"]:
            data = (self.root / "one" / "inputs" / row["file"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), row["wav_sha256"])
            with wave.open(str(self.root / "one" / "inputs" / row["file"]), "rb") as wav:
                self.assertEqual((wav.getframerate(), wav.getnchannels(), wav.getsampwidth(), wav.getnframes()),
                                 (16000, 1, 2, 384000))
                pcm = wav.readframes(wav.getnframes())
            self.assertEqual(gen.normalized_float32_pcm_sha256(pcm), row["pcm_sha256"])
            self.assertNotEqual(hashlib.sha256(pcm).hexdigest(), row["pcm_sha256"])
        flat = json.dumps(self.inputs, sort_keys=True).lower()
        for forbidden in ('"bpm"', '"class"', '"beat_grids"', '"reference"', '"labels"'):
            self.assertNotIn(forbidden, flat)
        self.assertNotEqual(json.dumps(self.inputs, sort_keys=True), json.dumps(self.refs, sort_keys=True))

    def test_region_score_is_separate_from_scalar_hold_and_penalizes_uncovered_time(self):
        # Structural score test, not host measurement. Use the actual frozen
        # reference manifest and deliberately incomplete observed spans.
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            from score_smart_tempo_v3_native_matrix import score_observed_regions
            rows = []
            for item in self.inputs["fixtures"]:
                regions = []
                if item["case_id"] == "v3f_0008":
                    regions = [{"observed_span": [16000, 176000], "candidate_bpm": 84.},
                               {"observed_span": [208000, 368000], "candidate_bpm": 112.}]
                rows.append({"case_id": item["case_id"], "result": {"source": None, "rate": 16000,
                             "section_context_evidence": {"tempo_regions": regions}}})
            left, right = ({"architecture": a, "fixtures": rows} for a in ("x86", "x64"))
            report = score_observed_regions(self.inputs, self.refs, left, right)
            self.assertEqual(len(report["cases"]), 2)
            for row in report["cases"]:
                self.assertTrue(row["scalar_held"])
                self.assertEqual(row["expected_segments"], 2)
                self.assertEqual(row["observed_regions"], 2)
                self.assertEqual(row["correct_observed_seconds"], 20.)
                self.assertEqual(row["expected_seconds"], 24.)
                self.assertEqual(row["joint_boundary_bpm_matches"], 0)
            # Additional support is measured separately; old score is immutable.
            rows[7]["result"]["section_context_evidence"]["region_edge_support"] = [
                {"region_index":0,"left_frames":[8000],"right_frames":[184000]},
                {"region_index":1,"left_frames":[200000],"right_frames":[376000]}]
            extended = score_observed_regions(self.inputs,self.refs,left,right,include_edges=True)
            self.assertEqual(extended["schema"],"v3_observed_region_edge_score_v1")
            self.assertEqual(extended["cases"][0]["correct_observed_seconds"],22.)
            self.assertEqual(extended["cases"][0]["joint_boundary_bpm_matches"],0)
            self.assertEqual(score_observed_regions(self.inputs,self.refs,left,right),report)
            rows[7]["result"]["section_context_evidence"]["tempo_regions"] = [
                {"observed_span": [0,192000], "candidate_bpm":84.},
                {"observed_span": [192000,384000], "candidate_bpm":112.}]
            report = score_observed_regions(self.inputs, self.refs, left, right)
            self.assertEqual(report["cases"][0]["joint_boundary_bpm_matches"], 2)
            self.assertEqual(report["cases"][0]["correct_observed_seconds"], 24.)
        finally:
            sys.path.pop(0)

    def test_pcm_fingerprint_matches_the_decoder_float32_contract(self):
        raw_pcm = bytes((0x01, 0x00, 0xff, 0xff, 0x00, 0x80, 0xff, 0x7f))
        self.assertEqual(
            gen.normalized_float32_pcm_sha256(raw_pcm),
            hashlib.sha256(b"".join(
                struct.pack("<f", sample / 32768.0)
                for (sample,) in struct.iter_unpack("<h", raw_pcm)
            )).hexdigest(),
        )
        self.assertNotEqual(gen.normalized_float32_pcm_sha256(raw_pcm), hashlib.sha256(raw_pcm).hexdigest())
        with self.assertRaisesRegex(ValueError, "sample-aligned"):
            gen.normalized_float32_pcm_sha256(raw_pcm + b"\x00")

    def test_cli_withholds_reference_manifest_until_explicit_postrun_phase(self):
        output = self.root / "cli-inputs"
        header = self.root / "cli-header.hpp"
        references = self.root / "post-run-references.json"
        script = str(ROOT / "tools/generate_smart_tempo_v3_corpus.py")
        generated = subprocess.run(
            [sys.executable, script, str(output), "--header", str(header)],
            check=False, capture_output=True, text=True,
        )
        self.assertEqual(generated.returncode, 0, generated.stderr)
        self.assertTrue((output / "input_manifest.json").is_file())
        self.assertTrue(header.is_file())
        self.assertFalse(references.exists())
        manifest_bytes = (output / "input_manifest.json").read_bytes()
        wav_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in (output / "inputs").glob("*.wav")}
        self.assertEqual(len(wav_hashes), len(self.inputs["fixtures"]))
        self.assertNotRegex(header.read_text(encoding="utf-8"), r"(?i)bpm|reference|beat_grid|class|tempo_label")

        emitted = subprocess.run(
            [sys.executable, script, "--post-run-references", str(references)],
            check=False, capture_output=True, text=True,
        )
        self.assertEqual(emitted.returncode, 0, emitted.stderr)
        self.assertEqual(json.loads(references.read_text(encoding="utf-8")), self.refs)
        self.assertEqual((output / "input_manifest.json").read_bytes(), manifest_bytes)
        self.assertEqual(
            {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in (output / "inputs").glob("*.wav")},
            wav_hashes,
        )

    def test_expected_corpora_and_metric_definitions_are_pinned(self):
        cohorts = {x["cohort"] for x in self.inputs["fixtures"]}
        self.assertEqual(cohorts, {"development", "prospective"})
        self.assertEqual(score.METRICS_VERSION, "smart_tempo_v3_frozen_metrics_2026_12_05_v1")
        self.assertEqual(score.EXACT_BPM_TOLERANCE, 0.20)
        self.assertEqual(score.BEAT_TOLERANCE_SECONDS, 0.070)
        self.assertEqual(score.SEGMENT_BOUNDARY_TOLERANCE_SECONDS, 0.250)
        poly = next(x for x in self.refs["cases"] if x["class"] == "polyrhythm_3_2")
        self.assertAlmostEqual(poly["beat_grids"][0][1] - poly["beat_grids"][0][0], 0.5)
        self.assertAlmostEqual(poly["beat_grids"][1][1] - poly["beat_grids"][1][0], 0.75)

    def test_beat_f1_uses_maximum_ordered_one_to_one_matching(self):
        # A nearest-unused greedy choice pairs 0.06 with 0.10 first, leaving
        # 0.11 unable to match 0.00. The maximum ordered matching is 0.06->0.00
        # and 0.11->0.10, both inside the frozen 70 ms tolerance.
        self.assertEqual(score._beat_f1([0.06, 0.11], [[0.0, 0.10]]), 1.0)
        # One observed beat still cannot satisfy two reference beats.
        self.assertAlmostEqual(score._beat_f1([0.02], [[0.0, 0.05]]), 2 / 3)

    def test_scorecard_requires_complete_four_run_matrix_and_reports_safety_metrics(self):
        matrix = complete_matrix(self.inputs, self.refs)
        report = score.audit(self.inputs, self.refs, matrix)
        self.assertEqual(len(report["scores"]), 4)
        self.assertEqual(report["architecture_parity"]["v3"]["cases"], 12)
        self.assertEqual(report["scores"][0]["no_tempo_false_accepts"], 0)
        self.assertEqual(report["scores"][0]["exact_bpm"]["eligible"], 8)
        self.assertEqual(report["scores"][0]["tempo_family"]["eligible"], 9)
        header = gen.input_header(self.inputs)
        self.assertIn("fixture_count = 12", header)
        self.assertEqual(header.count("}, 4ull},"), 12)
        self.assertNotIn("}, 1ull},", header)
        for forbidden in ("bpm", "beat_grids", "ambiguous_octave", "polyrhythm"):
            self.assertNotIn(forbidden, header.lower())
        bad = copy.deepcopy(matrix)
        bad["runs"].pop()
        with self.assertRaisesRegex(score.ScorecardError, "matrix"):
            score.audit(self.inputs, self.refs, bad)

    def test_independent_v3_scorecard_requires_exact_two_architectures_and_terminal_identity(self):
        # Contract-only fixture, no real host execution inferred.
        matrix = {"schema": "smart_tempo_v3_independent_receipts_v1", "runs": [
            make_receipts(self.inputs,self.refs,architecture=a)["runs"][0] for a in score.ARCHITECTURES]}
        for run in matrix["runs"]:
            for case in run["cases"]:
                for key in ("decoded_source","selected_source"):
                    if case[key] is not None:
                        case[key]["source_id"]=f"v3-{case[key]['index']}"
        report=score.audit_v3_only(self.inputs,self.refs,matrix)
        self.assertEqual(report["architecture_parity"]["v3"]["decision_parity"],12)
        self.assertEqual(len(report["scores"]),2)
        self.assertEqual(report["scores"][0]["exact_bpm"]["eligible"],8)
        self.assertEqual(report["original_release_comparison"],"NOT_RUN")
        for edit in (
            lambda x:x["runs"].pop(),
            lambda x:x["runs"].reverse(),
            lambda x:x["runs"].append(copy.deepcopy(x["runs"][0])),
            lambda x:x["runs"][1].update(variant="legacy"),
            lambda x:x["runs"][1].update(run_id=x["runs"][0]["run_id"]),
            lambda x:x["runs"][1].update(engine_sha="0"*40),
            lambda x:x["runs"][1]["cases"].pop(),
            lambda x:x["runs"][1]["cases"][0].update(input_pcm_sha256="0"*64),
            lambda x:x["runs"][1]["cases"][0].update(
                decoded_source={"source_id":"foreign","index":0},
                selected_source={"source_id":"foreign","index":0})):
            bad=copy.deepcopy(matrix);edit(bad)
            with self.assertRaises(score.ScorecardError):
                score.audit_v3_only(self.inputs,self.refs,bad)

    def test_unavailable_measurements_and_real_hold_have_no_fabricated_values(self):
        matrix = complete_matrix(self.inputs, self.refs)
        for run in matrix["runs"]:
            negative = next(x for x in run["cases"] if x["case_id"] == "v3f_0011")
            negative["decoded_source"] = None
            piecewise = next(x for x in run["cases"] if x["case_id"] == "v3f_0008")
            piecewise["segments"] = None
            piecewise["beat_times"] = None
        report = score.audit(self.inputs, self.refs, matrix)
        for run in report["scores"]:
            self.assertIsNone(run["rows"]["v3f_0011"]["decoded_source"])
            self.assertIsNone(run["rows"]["v3f_0008"]["beat_f1"])
            self.assertEqual(run["beat_measurement_coverage"]["unavailable"], 1)
            self.assertEqual(run["piecewise_segment_metrics"]["expected_segments"], 2)
            self.assertEqual(run["piecewise_segment_metrics"]["observed_segments"], 0)
            self.assertEqual(run["piecewise_segment_metrics"]["accepted_cases_without_segment_measurement"], 1)
        self.assertEqual(report["paired_numeric"]["x86"]["beat_f1"]["by_case_class"]["piecewise"]["both_missing"], 1)
        bad = copy.deepcopy(matrix)
        bad["runs"][0]["cases"][0]["decoded_source"] = None
        with self.assertRaisesRegex(score.ScorecardError, "source ID/index"):
            score.audit(self.inputs, self.refs, bad)
        bad = copy.deepcopy(matrix)
        piecewise = next(x for x in bad["runs"][0]["cases"] if x["case_id"] == "v3f_0008")
        del piecewise["segments"]
        with self.assertRaisesRegex(score.ScorecardError, "lacks matching segment count"):
            score.audit(self.inputs, self.refs, bad)
        bad = copy.deepcopy(matrix)
        piecewise = next(x for x in bad["runs"][0]["cases"] if x["case_id"] == "v3f_0008")
        piecewise["segments"] = []
        with self.assertRaisesRegex(score.ScorecardError, "lacks matching segment count"):
            score.audit(self.inputs, self.refs, bad)
        # An actually measured empty beat list is not the same as unavailable.
        observed = copy.deepcopy(matrix)
        piecewise = next(x for x in observed["runs"][0]["cases"] if x["case_id"] == "v3f_0008")
        piecewise["beat_times"] = []
        measured = score.audit(self.inputs, self.refs, observed)
        self.assertEqual(measured["scores"][0]["rows"]["v3f_0008"]["beat_f1"], 0.0)

    def test_same_bpm_with_swapped_source_index_is_rejected(self):
        matrix = complete_matrix(self.inputs, self.refs)
        case = matrix["runs"][0]["cases"][0]
        case["selected_source"] = {"source_id": "different-source", "index": case["decoded_source"]["index"] + 1}
        # BPM still equals the reference; identity remains mandatory.
        with self.assertRaisesRegex(score.ScorecardError, "source identity/index"):
            score.audit(self.inputs, self.refs, matrix)

    def test_missing_provenance_and_wrong_pcm_are_rejected(self):
        matrix = complete_matrix(self.inputs, self.refs)
        del matrix["runs"][0]["cases"][0]["decoded_source"]
        with self.assertRaisesRegex(score.ScorecardError, "source ID/index"):
            score.audit(self.inputs, self.refs, matrix)
        matrix = complete_matrix(self.inputs, self.refs)
        matrix["runs"][0]["cases"][0]["input_pcm_sha256"] = "0" * 64
        with self.assertRaisesRegex(score.ScorecardError, "exact input PCM"):
            score.audit(self.inputs, self.refs, matrix)

    def test_duplicate_run_ids_and_reference_leak_in_input_manifest_fail(self):
        matrix = complete_matrix(self.inputs, self.refs)
        matrix["runs"][1]["run_id"] = matrix["runs"][0]["run_id"]
        with self.assertRaisesRegex(score.ScorecardError, "unique"):
            score.audit(self.inputs, self.refs, matrix)
        leaked = copy.deepcopy(self.inputs)
        leaked["fixtures"][0]["bpm"] = 72.0
        with self.assertRaisesRegex(score.ScorecardError, "oracle|non-input"):
            score.audit(leaked, self.refs, complete_matrix(leaked, self.refs))

    def test_engine_source_sha_drift_fails_even_with_valid_numeric_receipts(self):
        matrix = complete_matrix(self.inputs, self.refs)
        matrix["runs"][0]["engine_sha"] = "b" * 40
        with self.assertRaisesRegex(score.ScorecardError, "frozen source pin"):
            score.audit(self.inputs, self.refs, matrix)

    def test_duplicate_reference_rows_and_noncontiguous_input_indices_fail(self):
        duplicated = copy.deepcopy(self.refs)
        duplicated["cases"].append(copy.deepcopy(duplicated["cases"][0]))
        with self.assertRaisesRegex(score.ScorecardError, "reference/input"):
            score.audit(self.inputs, duplicated, complete_matrix(self.inputs, self.refs))
        reordered = copy.deepcopy(self.inputs)
        reordered["fixtures"][3]["index"] = 2
        with self.assertRaisesRegex(score.ScorecardError, "fixture identity/hash"):
            score.audit(reordered, self.refs, complete_matrix(self.inputs, self.refs))

    def test_reference_contract_rejects_malformed_labels_before_scoring(self):
        matrix = complete_matrix(self.inputs, self.refs)
        # Positive: exact frozen generator output and unchanged four-axis scores.
        report = score.audit(self.inputs, self.refs, matrix)
        self.assertEqual(len(report["scores"]), 4)
        self.assertEqual(report["scores"][0]["exact_bpm"]["correct"], 8)
        bad = copy.deepcopy(self.refs)
        bad["seed"] += 1
        with self.assertRaisesRegex(score.ScorecardError, "seed mismatch"):
            score.audit(self.inputs, bad, matrix)
        mutations = [
            ("v3f_0007", "secondary_bpm", 301.0, "out of range"),
            ("v3f_0007", "secondary_bpm", True, "finite number"),
            ("v3f_0007", "secondary_bpm", 120.0, "duplicate polyrhythm"),
            ("v3f_0010", "acceptable_bpm", [60.0, 60.0], "duplicate ambiguity"),
            ("v3f_0010", "acceptable_bpm", [60.0, 900.0], "out of range"),
            ("v3f_0008", "segments", [[0, 11, 84], [12, 24, 112]], "segment coverage"),
            ("v3f_0008", "segments", [[0, 13, 84], [12, 24, 112]], "segment coverage"),
            ("v3f_0008", "segments", [[0, 12, 84], [12, 23, 112]], "incomplete reference"),
            ("v3f_0006", "beats_per_bar", 4, "reference meter"),
            ("v3f_0009", "change_seconds", 24, "structural reference"),
            ("v3f_0001", "beat_grids", [], "grid count"),
            ("v3f_0001", "beat_grids", [[]], "invalid beat grid"),
            ("v3f_0007", "beat_grids", [[0.0, 1.0], [0.0, 1.0]], "duplicate reference"),
            ("v3f_0011", "beat_grids", [[0.0]], "class fields"),
        ]
        for cid, field, value, reason in mutations:
            with self.subTest(case=cid, field=field, value=value):
                bad = copy.deepcopy(self.refs)
                row = next(r for r in bad["cases"] if r["case_id"] == cid)
                row[field] = value
                with self.assertRaisesRegex(score.ScorecardError, reason):
                    score.audit(self.inputs, bad, matrix)
        bad = copy.deepcopy(self.refs)
        del next(r for r in bad["cases"] if r["case_id"] == "v3f_0007")["secondary_bpm"]
        with self.assertRaisesRegex(score.ScorecardError, "class fields"):
            score.audit(self.inputs, bad, matrix)

    def test_independently_audited_legacy_sampling_extent_is_not_full_carrier_decode(self):
        matrix = complete_matrix(self.inputs, self.refs)
        ledger = {}
        for run in matrix["runs"]:
            if run["variant"] == "legacy":
                for row in run["cases"]:
                    row["resources"]["decode_frames"] = 16012800
                    ledger[(run["architecture"], row["case_id"])] = 16012800
        with self.assertRaisesRegex(score.ScorecardError, "decoded frame count"):
            score.audit(self.inputs, self.refs, matrix)
        report = score.audit(self.inputs, self.refs, matrix, audited_legacy_frames=ledger)
        self.assertEqual(report["scores"][0]["resources_median"]["decode_frames"], 16012800)
        self.assertEqual(report["scores"][1]["resources_median"]["decode_frames"], 384000)
        for key in next(iter(ledger)),:
            bad = dict(ledger)
            del bad[key]
            with self.assertRaisesRegex(score.ScorecardError, "audited Legacy decode ledger"):
                score.audit(self.inputs, self.refs, matrix, audited_legacy_frames=bad)
            for value in (True, 0, 128*384000+1):
                bad = dict(ledger)
                bad[key] = value
                with self.assertRaisesRegex(score.ScorecardError, "audited Legacy decode ledger"):
                    score.audit(self.inputs, self.refs, matrix, audited_legacy_frames=bad)
            bad = dict(ledger)
            bad[key] += 1
            with self.assertRaisesRegex(score.ScorecardError, "decoded frame count"):
                score.audit(self.inputs, self.refs, matrix, audited_legacy_frames=bad)
        matrix["runs"][1]["cases"][0]["resources"]["decode_frames"] = 16012800
        with self.assertRaisesRegex(score.ScorecardError, "decoded frame count"):
            score.audit(self.inputs, self.refs, matrix, audited_legacy_frames=ledger)

    def test_scorecard_rejects_zero_unmeasured_live_host_resources(self):
        matrix = complete_matrix(self.inputs, self.refs)
        for i in range(4):
            for key in ("rss_bytes", "wall_ms"):
                bad = copy.deepcopy(matrix)
                bad["runs"][i]["cases"][0]["resources"][key] = 0
                with self.assertRaisesRegex(score.ScorecardError, "positive live-host RSS and wall"):
                    score.audit(self.inputs, self.refs, bad)

    def test_receipt_rejects_oracle_fields_invalid_frames_and_unordered_beats(self):
        matrix = complete_matrix(self.inputs, self.refs)
        matrix["runs"][0]["cases"][0]["reference_bpm"] = 72.0
        with self.assertRaisesRegex(score.ScorecardError, "unrecognized fields"):
            score.audit(self.inputs, self.refs, matrix)
        matrix = complete_matrix(self.inputs, self.refs)
        matrix["runs"][0]["cases"][0]["resources"]["decode_frames"] -= 1
        with self.assertRaisesRegex(score.ScorecardError, "decoded frame count"):
            score.audit(self.inputs, self.refs, matrix)
        matrix = complete_matrix(self.inputs, self.refs)
        matrix["runs"][0]["cases"][0]["beat_times"] = [1.0, 0.5]
        with self.assertRaisesRegex(score.ScorecardError, "ordered, unique"):
            score.audit(self.inputs, self.refs, matrix)

    def test_piecewise_receipt_rejects_overlapping_or_unrecognized_segment_fields(self):
        matrix = complete_matrix(self.inputs, self.refs)
        piecewise = next(row for row in matrix["runs"][0]["cases"]
                         if row["case_id"] == "v3f_0008")
        piecewise["segments"][1]["start_seconds"] = 11.0
        with self.assertRaisesRegex(score.ScorecardError, "segment bounds"):
            score.audit(self.inputs, self.refs, matrix)
        matrix = complete_matrix(self.inputs, self.refs)
        piecewise = next(row for row in matrix["runs"][0]["cases"]
                         if row["case_id"] == "v3f_0008")
        piecewise["segments"][0]["reference_bpm"] = 84.0
        with self.assertRaisesRegex(score.ScorecardError, "invalid observed segment"):
            score.audit(self.inputs, self.refs, matrix)

    def test_piecewise_metrics_report_frozen_boundary_and_tempo_tolerances(self):
        matrix = complete_matrix(self.inputs, self.refs)
        report = score.audit(self.inputs, self.refs, matrix)
        run = next(x for x in report["scores"]
                   if x["architecture"] == "x86" and x["variant"] == "v3")
        segments = run["piecewise_segment_metrics"]
        self.assertEqual(segments["expected_segments"], 2)
        self.assertEqual(segments["observed_segments"], 2)
        self.assertEqual(segments["within_both_tolerances"], 2)
        self.assertEqual(segments["boundary_tolerance_seconds"],
                         score.SEGMENT_BOUNDARY_TOLERANCE_SECONDS)
        self.assertEqual(segments["bpm_tolerance"], score.EXACT_BPM_TOLERANCE)
        self.assertEqual(run["case_classes"]["piecewise"]["fixtures"], 1)
        self.assertEqual(run["case_classes"]["piecewise"]["confidence_values"], [0.8])
        self.assertEqual(run["case_classes"]["piecewise"]["tsi_values"], [0.75])

    def test_piecewise_hold_is_counted_as_no_segment_coverage_not_bad_receipt(self):
        matrix = complete_matrix(self.inputs, self.refs)
        for run in matrix["runs"]:
            row = next(x for x in run["cases"] if x["case_id"] == "v3f_0008")
            row.update({"held": True, "bpm": None, "selected_source": None})
            row.pop("segments")
        report = score.audit(self.inputs, self.refs, matrix)
        for run in report["scores"]:
            segments = run["piecewise_segment_metrics"]
            self.assertEqual(segments["expected_segments"], 2)
            self.assertEqual(segments["observed_segments"], 0)
            self.assertEqual(segments["within_both_tolerances"], 0)
            self.assertEqual(run["case_classes"]["piecewise"]["held"], 1)
            self.assertEqual(run["case_classes"]["piecewise"]["accepted"], 0)
            self.assertEqual(run["case_classes"]["piecewise"]["confidence_values"], [0.8])

    def test_false_exact_tempo_and_negative_control_accepts_are_counted(self):
        matrix = complete_matrix(self.inputs, self.refs)
        for run in matrix["runs"]:
            fixed = next(x for x in run["cases"] if x["case_id"] == "v3f_0001")
            fixed["bpm"] = 90.0
            negative = next(x for x in run["cases"] if x["case_id"] == "v3f_0011")
            negative.update({"held": False, "bpm": 120.0,
                             "selected_source": dict(negative["decoded_source"])})
        report = score.audit(self.inputs, self.refs, matrix)
        for run in report["scores"]:
            self.assertEqual(run["exact_bpm"]["wrong_automatic_selections"], 1)
            self.assertEqual(run["no_tempo_false_accepts"], 1)
            self.assertEqual(run["case_classes"]["fixed"]["false_accepts"], 1)
            self.assertEqual(run["case_classes"]["no_tempo"]["false_accepts"], 1)

    def test_paired_outcomes_are_stratified_by_cohort_and_case_class(self):
        matrix = complete_matrix(self.inputs, self.refs)
        case_id = "v3f_0001"
        cohort = next(x["cohort"] for x in self.inputs["fixtures"]
                      if x["case_id"] == case_id)
        v3_x86 = next(r for r in matrix["runs"]
                      if r["architecture"] == "x86" and r["variant"] == "v3")
        wrong = next(x for x in v3_x86["cases"] if x["case_id"] == case_id)
        wrong["bpm"] = 80.0  # valid measured-looking receipt, outside frozen ±0.20 BPM
        report = score.audit(self.inputs, self.refs, matrix)
        self.assertEqual(report["report_schema"], "smart_tempo_v3_scorecard_report_v3")
        paired = report["paired_summary"]["x86"]
        self.assertEqual(paired["exact_bpm"]["all"]["eligible"], 8)
        self.assertEqual(paired["exact_bpm"]["all"]["legacy_only_correct"], 1)
        self.assertEqual(paired["exact_bpm"]["by_case_class"]["fixed"]["legacy_only_correct"], 1)
        self.assertEqual(paired["exact_bpm"]["by_cohort"][cohort]["legacy_only_correct"], 1)
        self.assertEqual(paired["coverage"]["all"]["both_accepted"], 10)
        self.assertEqual(paired["coverage"]["all"]["both_held"], 2)
        self.assertEqual(paired["no_tempo_false_accept"]["all"]["neither_false_accept"], 2)

    def test_paired_beat_confidence_resources_and_segments_report_signed_deltas(self):
        matrix = complete_matrix(self.inputs, self.refs)
        v3_x86 = next(r for r in matrix["runs"]
                      if r["architecture"] == "x86" and r["variant"] == "v3")
        for row in v3_x86["cases"]:
            if not row["held"]:
                row["confidence"] = 0.6
                row["tsi"] = 0.55
            row["resources"].update({"cpu_ms": 20.0, "wall_ms": 24.0, "rss_bytes": 2048})
        beat_case = next(row for row in v3_x86["cases"] if row["case_id"] == "v3f_0001")
        beat_case["beat_times"][0] += 0.1  # 100 ms exceeds the frozen 70 ms tolerance.
        piecewise = next(row for row in v3_x86["cases"] if row["case_id"] == "v3f_0008")
        for segment in piecewise["segments"]:
            segment["start_seconds"] += 0.3
            segment["bpm"] += 0.21
        report = score.audit(self.inputs, self.refs, matrix)
        continuous = report["paired_numeric"]["x86"]
        fixed_confidence = continuous["confidence"]["by_case_class"]["fixed"]
        self.assertEqual(fixed_confidence["paired_observed"], 5)
        self.assertAlmostEqual(fixed_confidence["median_v3_minus_legacy"], -0.2)
        self.assertAlmostEqual(continuous["tsi"]["by_case_class"]["fixed"]["median_v3_minus_legacy"], -0.2)
        cpu = continuous["cpu_ms"]["all"]
        self.assertEqual(cpu["legacy_median"], 10.0)
        self.assertEqual(cpu["v3_median"], 20.0)
        self.assertEqual(cpu["median_v3_minus_legacy"], 10.0)
        self.assertEqual(cpu["legacy_lower"], 12)
        beat = continuous["beat_f1"]["by_case_class"]["fixed"]
        self.assertEqual(beat["legacy_higher"], 1)
        self.assertEqual(beat["paired_observed"], 5)
        piecewise_summary = report["paired_segments"]["x86"]["summary"]["by_case_class"]["piecewise"]
        self.assertEqual(piecewise_summary["expected_segments"], 2)
        self.assertEqual(piecewise_summary["paired_observed"], 2)
        self.assertEqual(piecewise_summary["outcomes"]["boundary"]["legacy_only_within"], 2)
        self.assertEqual(piecewise_summary["outcomes"]["tempo"]["legacy_only_within"], 2)
        self.assertEqual(piecewise_summary["outcomes"]["joint"]["legacy_only_within"], 2)


if __name__ == "__main__":
    unittest.main()

