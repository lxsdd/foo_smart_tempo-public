"""Mutation and sequencing controls for the audited final read-only preview."""
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_smart_tempo_v3_preview as preview


class PreviewReceipt(unittest.TestCase):
    def test_ledger_identity_and_unique_frames(self):
        from v3_event_ledger import ledger_roles
        key, same, other = (4,1,1), (4,1,2), (2,1,3)
        matches = {key: [0,500,1000,4000], same: [0,250,750,2500], other: [0,250]}
        events = {4: [0,250,500,750,760,1000,2500,4000], 2: [0,250]}
        witnesses = [(k, 0, []) for k in (same, other, same)]
        result = ledger_roles(key, 120, witnesses, matches, events, 1000, 4000)
        self.assertEqual(result["unique"], [5,1])
        self.assertEqual(result["rows"][0][1], [
            dict(same_beat=1, same_mid=1, ambiguous_mid=1), dict(raw_other=1)])
        self.assertEqual(result["rows"][1][1][0], dict(cross_near=2))
        events[2] = []
        with self.assertRaises(ValueError):
            ledger_roles(key, 120, witnesses, matches, events, 1000, 4000)

    def test_role_evidence_must_recur_on_same_source(self):
        from v3_shadow_bass_probe import clock_class
        a = ([2, 1, 0], 1.5, [[4, 0, 3], [4, 0, 0]])
        b = ([3, 1, 0], 1.5, [[4, 0, 0], [4, 0, 3]])
        self.assertEqual(clock_class([a, b]), "partial_outside")
        self.assertEqual(clock_class([([4, 2, 0], .75, [[4, 0, 0]]*2)]), "shared_beat")

    def test_shadow_partition(self):
        from itertools import product
        from v3_shadow_bass_probe import bass_guards
        for flags in product((False, True), repeat=4):
            row = dict(scalar=None, layers=None, route="base",
                       bass_trial=dict(proposed=True, guards=flags))
            self.assertEqual(preview.shadow_delta(row) == "unopposed",
                             flags == (False, False, True, False))
            row["route"] = "protected"
            self.assertEqual(preview.shadow_delta(row), "protected_route")
            row["layers"] = [[1], [2]]
            self.assertEqual(preview.shadow_delta(row), "existing")
        with self.assertRaises(ValueError):
            preview.shadow_signature(dict(bass_trial=dict(proposed=True, guards=[0]*4)))

    def test_post_score_direct_alias_and_empty_board(self):
        rows = [([4, 1, 0], 60., 99), ([1, 2, 0], 120.125, 9),
                ([1, 3, 0], 120., 8), ([2, 4, 0], 120.25, 10)]
        before = copy.deepcopy(rows)
        result = preview.held_evidence(rows, 120.)
        self.assertEqual((result["direct"], result["views"], result["max_matches"]), (2, [1], 9))
        self.assertEqual(result["ratios"], ["half"])
        self.assertEqual(result["nearest"], rows[2])
        self.assertEqual(preview.held_evidence(rows[:1], 120.)["direct"], 0)
        self.assertIsNone(preview.held_evidence([], 120.)["nearest"])
        self.assertEqual(rows, before)

    def test_shadow_bass_requires_unique_two_half_support(self):
        k, other = (4, 1, 0), (4, 2, 0)
        beats = list(range(0, 8000, 500))
        board = {k: 120., other: 60.}
        def trial(bass, rival):
            return preview.bass_trial(board, {k: beats, other: rival}, bass, 1000, 8000)
        self.assertTrue(trial(beats, beats[::2])["proposed"])
        self.assertFalse(trial(beats, beats)["proposed"])
        self.assertFalse(trial(beats[:8], beats[::2])["proposed"])
        self.assertFalse(trial([], [])["proposed"])

    def setUp(self):
        self.key = (4, 32769, 3)
        self.other = (4, 32769, 7)
        self.matches = {self.key: [128, 8128, 16128], self.other: [128, 12128, 24128]}
        self.scalar = [*self.key, 120.0000001]
        self.layer = [*self.other, 80.]
        self.pair = [(self.key, self.scalar[3]), (self.other, self.layer[3])]
        self.evidence = dict(route="base", scalar=None, layers=None)
        self.hold = dict(route="base", source=None, bpm=None)

    def test_exact_scalar_even_when_the_display_rounds_both_values_to_120(self):
        d = dict(route="pause_consensus", source=list(self.key), bpm=self.scalar[3])
        e = dict(self.evidence, route=d["route"], scalar=self.scalar)
        row = preview.verify_decision(e, d, None, self.matches)
        self.assertEqual(preview.menu_fields(row), [120., "V3 preview | pause_consensus | view 4 | source 32769:3"])
        for bad in (dict(e, route="base"), dict(e, scalar=None), dict(e, layers=[self.scalar, self.layer]),
                    dict(e, scalar=[*self.key, 120.]), dict(e, scalar=[*self.other, self.scalar[3]]),
                    dict(e, scalar=[True, *self.scalar[1:]]), dict(e, scalar=[*self.key, float("nan")])):
            with self.assertRaises(ValueError):
                preview.verify_decision(bad, d, None, self.matches)
        with self.assertRaises(ValueError):
            preview.verify_decision(e, d, None, {})

    def test_syncopated_route_requires_exact_measured_source(self):
        d = dict(route="syncopated_clock", source=list(self.key), bpm=self.scalar[3])
        e = dict(self.evidence, route=d["route"], scalar=self.scalar)
        row = preview.verify_decision(e, d, None, self.matches)
        self.assertEqual(preview.menu_fields(row), [120., "V3 preview | syncopated_clock | view 4 | source 32769:3"])
        for bad in (dict(e, route="grid_promote"), dict(e, scalar=[*self.other, self.scalar[3]]),
                    dict(e, scalar=None), dict(e, layers=[self.scalar, self.layer])):
            with self.assertRaises(ValueError):
                preview.verify_decision(bad, d, None, self.matches)
        with self.assertRaises(ValueError):
            preview.verify_decision(e, self.hold, None, self.matches)

    def test_no_scalar_or_layer_on_hold(self):
        h = preview.verify_decision(self.evidence, self.hold, None, self.matches)
        self.assertIsNone(h["matched_sha256"])
        h.update(status="variable_research", reason="base_unchanged")
        self.assertEqual(preview.menu_fields(h), [None, "V3 baseline preview | hold variable | reason base_unchanged"])
        for e in (dict(self.evidence, scalar=self.scalar), dict(self.evidence, layers=[]),
                  dict(self.evidence, route="grid_veto")):
            with self.assertRaises(ValueError):
                preview.verify_decision(e, self.hold, None, self.matches)

    def test_layer_provenance_order_and_paired_frame_witness(self):
        e = dict(self.evidence, layers=[self.scalar, self.layer])
        row = preview.verify_decision(e, self.hold, self.pair, self.matches)
        self.assertEqual(preview.menu_fields(row), [None, "V3 preview | layers 32769:3 32769:7 | bpm 120.00 80.00"])
        for layers in (None, [], [self.scalar], [self.layer, self.scalar],
                       [self.scalar, self.scalar], [self.scalar, [*self.other, 80.001]]):
            with self.assertRaises(ValueError):
                preview.verify_decision(dict(e, layers=layers), self.hold, self.pair, self.matches)
        row.update(status="ambiguous", reason="recovery_conflict", active_regions=0, flux_events=0)
        preview.compare(row, row)
        altered = copy.deepcopy(row)
        altered["layers"][0][2] += 1
        for bad in (altered, dict(row, layers=None), dict(row, matched_sha256="0"*64),
                    dict(row, flux_events=1), dict(row, reason="base_unchanged")):
            with self.assertRaises(ValueError):
                preview.compare(row, bad)

    def test_score_distinguishes_layers_abstentions_and_unsafe_scalars(self):
        cases = preview.bridge.matrix.cases()
        e = self.evidence
        self.assertEqual(preview.classify(cases[0], e), "held")
        self.assertEqual(preview.classify(cases[600], e), "lost_layers")
        self.assertEqual(preview.classify(cases[800], e), "non_scalar_hold")
        for i in (600, 800):
            self.assertEqual(preview.classify(cases[i], dict(e, scalar=[*self.key, 72.])), "unsafe_scalar")
        for z, kind in ((72., "correct_layers"), (72.201, "wrong_layers")):
            self.assertEqual(preview.classify(cases[600], dict(e, layers=[[*self.key, 48], [*self.other, z]])), kind)

    def test_contextual_pause_scope_is_evidence_derived_and_fail_closed(self):
        base = (None, "base_unchanged", {})
        original = (base, None, None, None, False)
        strict = (base, None, None, None, False)
        self.assertTrue(preview.contextual_pause_scope((original, strict), "partial"))
        for status in ("ambiguous", "stable_research", "variable_research", "insufficient"):
            self.assertFalse(preview.contextual_pause_scope((original, strict), status))
        for bad in (((120., "base_unchanged", {}), *strict[1:]),
                    ((None, "recovery_conflict", {}), *strict[1:]),
                    (base, object(), None, None, False),
                    (base, None, object(), None, False),
                    (base, None, None, None, True)):
            self.assertFalse(preview.contextual_pause_scope((original, bad), "partial"))
        self.assertFalse(preview.contextual_pause_scope(((*original[:4], True), strict), "partial"))

    def test_exact_observer_on_existing_gate_before_separate_score(self):
        yaml = (ROOT / ".github/workflows/smart-tempo-v3-qualification.yml").read_text()
        patch = (ROOT / "tests/v3_qualification/preview_capture.patch").read_text()
        self.assertLess(yaml.index("v3 source subtree differs"), yaml.index("git apply --index"))
        self.assertIn("git hash-object", yaml)
        self.assertLess(yaml.index("git apply --index"), yaml.index("Build isolated v3 probe"))
        steps = yaml.split("Run first ten balanced public musical shards through original v3 hosts", 1)[1]
        self.assertLess(steps.index("-MusicManifestSha $sha"), steps.index("audit_smart_tempo_v3_preview.py"))
        self.assertLess(steps.index("audit_smart_tempo_v3_preview.py"), steps.index("score_smart_tempo_v3_music_batch.py"))
        self.assertIn("if ($LASTEXITCODE -ne 0) { throw 'Final native preview", steps)
        self.assertNotIn("continue-on-error", steps)
        self.assertLess(patch.index("rhythm_pause_trial::collect"), patch.index("rhythm_grid_research::collect"))
        self.assertIn("rhythm_pause_trial::collect(r,raw,measured,*evidence,cp,true)", patch)
        self.assertLess(patch.index("rhythm_grid_terminal_trial::collect"), patch.index("rhythm_preview::compose"))
        self.assertIn("rhythm_preview::compose(r,*evidence,*terminal_grid,pause,cp,&*grid,&raw)", patch)
        import inspect
        replay = inspect.getsource(preview.replay)
        self.assertLess(replay.index("contextual_pause_scope"), replay.index("composition.pause_consensus"))
        self.assertLess(replay.index("composition.pause_consensus"), replay.index("composition.contextual_grid_recovery"))
        self.assertLess(replay.index("activity.admit_capture"), replay.index("composition.contextual_grid_recovery"))
        self.assertLess(replay.index("composition.contextual_grid_recovery"), replay.index("composition.syncopated_clock"))
        self.assertLess(replay.index("composition.syncopated_clock"), replay.index("composition.preview_conflicts"))
        strict_pause = replay.split("composition.contextual_grid_recovery(", 1)[1].split("composition.syncopated_clock", 1)[0]
        self.assertIn("matches, events, rate, extent, active_rows, pcm=pcm)", strict_pause)
        conflict = replay.split("d = composition.band_conflict(", 1)[1].split("d = composition.guard_phrases(", 1)[0]
        self.assertEqual(conflict.count("d = composition.promoted_layer_conflict(d, board, matches, events, rate, extent, pcm)"), 1)
        syncopation = replay.split("composition.syncopated_clock(", 1)[1].split("composition.preview_conflicts", 1)[0]
        self.assertIn("matches, events, rate, extent, pcm=pcm)", syncopation)
        self.assertIn("preview_receipt::write", patch)
        self.assertNotIn("reference", patch)
