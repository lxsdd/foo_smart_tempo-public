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
    boards = [[{"index": 0, "id": [100 + index, view + 1], "bpm": 120.0,
                "matched": [0, 8000, 16000]}] for view in range(8)]
    board = boards[0]
    window = {"support": [0, 384000], "owned": [0, 384000], "selected_index": 0,
              "selected_source": source, "board": board}
    views = [{"view": i, "selected_index": 0, "board": boards[i]} for i in range(8)]
    evidence = {"schema": "rhythm-decision-evidence-v1",
                "views": [{"view": i, "status": "stable_research", "events": [],
                           "windows": [{"support": [0, 384000], "owned": [0, 384000],
                                        "selected_index": 0, "events": [], "board": boards[i]}]}
                          for i in range(8)]}
    receipt = {"schema": "rhythm-capture-receipt-v1", "pcm_sha256": pcm_hash,
               "frames": 384000, "rate": 16000, "channels": 1, "channel_mask": 4,
               "data_blocks": 1, "eof": True, "complete": True, "terminal_view": 0,
               "terminal_index": 0, "terminal_source": source, "terminal_bpm": 120.0,
               "status": "stable_research", "views": views, "coverage": 1.0,
               "windows": [window], "segments": [[0, 8000, 16000]]}
    result = {"rate": 16000, "decoded": 384000, "complete": True, "status": "stable_research",
              "source": source, "bpm": 120.0, "reason": "measured", "warnings": [], "sources": [],
              "write_enabled": False, "confidence": None, "pcm_sha256": pcm_hash,
              "data_blocks": 1, "eof_observed": True, "receipt": receipt,
              "decision_evidence": evidence,
              "sources": [{"id": boards[v][0]["id"], "bpm": 120.0, "view": v,
                           "matched": [0, 8000, 16000]} for v in range(8)]}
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

    def test_architecture_pair_requires_current_run_and_complete_receipts(self):
        manifest, win32, x64 = self._architecture_pair()
        result = self._audit_pair(manifest, win32, x64)
        self.assertEqual(result["paired_cases"], 12)
        self.assertEqual(result["selected_cases"], 12)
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
        self.assertTrue(audit_module.audit(manifest, x64)["cases"][0]["selected"])
        with self.assertRaisesRegex(audit_module.ReceiptError, "cross-architecture source"):
            self._audit_pair(manifest, win32, x64)

    def test_architecture_pair_rejects_same_count_different_observed_beats(self):
        manifest, win32, x64 = self._architecture_pair()
        # A shorter valid segment is shared first; then a different valid
        # segment of identical length must not pass count-only parity.
        win32["fixtures"][0]["result"]["receipt"]["segments"] = [[0, 8000]]
        x64["fixtures"][0]["result"]["receipt"]["segments"] = [[8000, 16000]]
        audit_module.audit(manifest, win32)
        audit_module.audit(manifest, x64)
        with self.assertRaisesRegex(audit_module.ReceiptError, "cross-architecture segments"):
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
        self.assertEqual(report["cases"][0]["beat_count"], 3)
        r["receipt"]["views"][0]["selected_index"] = None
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
        self.assertEqual(held["beat_times"], [0.0, 0.5, 1.0])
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
        self.assertEqual(report["cases"][0]["beat_count"], 3)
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

