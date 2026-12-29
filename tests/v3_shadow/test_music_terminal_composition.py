"""Isolated composition controls; these do not substitute for audio captures."""
import copy
import contextlib
import io
import unittest
from music_terminal_composition import band_conflict, verify_preview, score_preview, pause_octave_guard, preview_conflicts
from music_terminal_composition import (compose, summarize, density_transition, summarize_density,
                                        spectral_layer_veto, split_spectral_frames, admit_spectral_frames)

A = (4, 32769, 1)
B = (4, 32769, 2)
C = (0, 1, 1)
D = (4, 32769, 3) # same BPM as A, deliberately distinct source
BOARD = {A: 72., B: 144., C: 72., D: 72.}


class EventProfileTest(unittest.TestCase):
    def test_equal_samples_in_different_views_are_not_one_event(self):
        from v3_event_ledger import ledger_roles, event_profile
        beat, same, other = (4,1,1), (4,1,2), (2,1,1)
        events = {4: [0,250,500,745,755,1000], 2: [0,250]}
        matches = {beat: [0,500,1000], same: [0,250,745], other: [0,250]}
        witnesses = [(k, 0, []) for k in (same, other, same)]
        data = ledger_roles(beat, 120, witnesses, matches, events, 1000, 2000)
        self.assertEqual(data["unique"], [5,0])
        self.assertEqual(event_profile(data), "ambiguous_mid+cross_near+same_beat+same_mid")
        self.assertNotEqual(event_profile(None), event_profile({"rows": []}))


class WitnessPhaseTest(unittest.TestCase):
    def test_competing_phase_not_best_scoring_phase(self):
        from music_terminal_composition import witness_phase_audit
        scores = [(3,0,(),.95),(3,1,(),.3),(3,2,(),None)]
        beats = list(range(0, 25000, 500))
        for shift in (0, 500):
            grid = [t+(shift if t>=12000 else 0) for t in range(0,24000,750)]
            row, = witness_phase_audit(beats,500,24000,1000,[(A,2/3,[])],
                                       {A:grid},[],scores)
            self.assertEqual(row[2:5], (None,None,.95) if shift else (1,.3,.95))

    def test_gap_is_not_syncopation(self):
        from music_terminal_composition import witness_phase_audit
        row, = witness_phase_audit([0,500,3000,3500],500,4000,1000,[(A,.8,[])],
                                   {A:[125,1125,3125]},[125,1125],[])
        self.assertEqual(row[-1], [[1,1,1],[1,0,0]])


class ShortRoleTest(unittest.TestCase):
    def test_support_ties_shift_and_missing_half(self):
        from music_terminal_composition import short_role_audit
        for mode in ("repeat", "flat", "shift", "missing"):
            rows = []
            for i in range(20):
                if i >= 10 and mode == "missing":
                    break
                v = [1,1]
                if i%5 == 2 and mode != "flat":
                    v[int(mode == "shift" and i >= 10)] = 9
                rows.append((i, i>=10, v))
            out = short_role_audit(rows)
            self.assertEqual(len(out), 8)
            self.assertEqual(out[5][:2], (5,2))
            self.assertEqual(out[5][3], dict(repeat=1, flat=0, shift=-1, missing=None)[mode])


class AgreementTest(unittest.TestCase):
    def test_gain_invariance_and_one_sided_controls(self):
        from music_terminal_composition import role_agreement
        def data(mode, gain):
            rows = []
            for i in range(30):
                hit = i%3 == 1
                levels = [1,1,1]
                if hit and (i < 15 or mode != "early"):
                    levels[int(i >= 15 and mode == "shift")] = 9
                rows.append((i, i >= 15, [v*gain*(i+1) for v in levels]))
            return role_agreement(rows)
        self.assertEqual(data("both", 1), data("both", 7))
        self.assertGreater(data("both", 1)[1][2], 0)
        self.assertLess(data("shift", 1)[1][2], 0)
        self.assertEqual(data("early", 1)[1][2], 0)
        self.assertEqual(role_agreement([]), [])

class SpectrumTest(unittest.TestCase):
    def test_silence_and_short_input(self):
        from music_terminal_composition import role_spectrum
        self.assertEqual(role_spectrum(b"", [], 16000, 120), (0,0,0,0))
        beats = list(range(0, 320000, 8000))
        self.assertEqual(role_spectrum(bytes(640000), beats, 16000, 120)[:2], (0,0))


class ClockProvenanceTest(unittest.TestCase):
    def test_outside_events_are_not_imputed(self):
        from music_terminal_composition import clock_provenance, clock_class
        beat = [t for t in range(0, 24000, 500) if not 8000 <= t < 11000]
        for grid, role in ((beat, "gap_outside"), (beat[1:], "gap_outside"),
                           (list(range(500, 24000, 500)), "edge_outside")):
            matches = {A: grid, B: list(range(0, 24000, 750))}
            w = clock_provenance({A: 120., B: 80.}, matches, A, 1000, 24000, detailed=True)
            self.assertEqual(clock_class(w), role)
            self.assertEqual(sum(map(sum, w[0][2])), len(matches[B]))

    def test_matched_events_not_extrapolated_across_breaks(self):
        from music_terminal_composition import clock_class, clock_provenance
        beat = list(range(0, 24000, 500))
        for shift, expected in ((0, "shared_subdivision"), (100, "recurring_outside")):
            matches = {A: beat, B: list(range(shift, 24000, 750))}
            w = clock_provenance({A: 120., B: 80.}, matches, A, 1000, 24000)
            self.assertEqual(clock_class(w), expected)
            self.assertEqual(sum(map(sum, w[0][2])), len(matches[B]))
        matches = {A: [t for t in beat if not 8000 <= t < 11000],
                   B: list(range(0, 24000, 750))}
        w = clock_provenance({A: 120., B: 80.}, matches, A, 1000, 24000)
        self.assertEqual(clock_class(w), "partial_outside")
        self.assertEqual(clock_class([]), "none")


class DecayContrastTest(unittest.TestCase):
    def test_strict_joint_contrast_requires_both_halves(self):
        from music_terminal_composition import contrasting_decay
        for mode in ("both", "early", "energy", "uniform", "shift", "singleton"):
            rows = []
            for n in range(40):
                late = n >= 20
                hit = n%5 == int(late and mode == "shift")
                if mode == "singleton":
                    hit = n in (0, 20)
                if mode == "early" and late:
                    hit = False
                if mode == "uniform":
                    hit = True
                rows.append((n, late, .42 if hit and mode != "energy" else .18,
                             160 if hit else 100))
            self.assertEqual(contrasting_decay(rows), mode == "both", mode)


class TailRoleTest(unittest.TestCase):
    def test_masked_release_requires_repetition(self):
        import math
        import random
        from music_terminal_composition import recurring_tonal_tail
        rate, step = 16000, 6400
        beats = list(range(0, 41*step, step))
        for mode in ("repeated", "early", "uniform", "noise"):
            rng = random.Random(78)
            samples = [0]*(42*step)
            for i,t in enumerate(beats):
                tone = mode == "uniform" or (i%3 == 1 and
                        (mode == "repeated" or (mode == "early" and i < 20)))
                for j in range(480):
                    noise = rng.uniform(-9000,9000) if j < 80 else 0
                    samples[t+step//2+j] = int(noise + (
                        2400*math.sin(math.tau*1900*j/rate) if tone else 0))
            self.assertEqual(recurring_tonal_tail(samples, rate, beats, step),
                             mode == "repeated", mode)


class MaskedToneTest(unittest.TestCase):
    def test_role_specific_tone(self):
        import math
        import random
        from music_terminal_composition import masked_subdivision_tone
        rate, step = 8000, 3200
        beats = list(range(0, 41*step, step))
        for mode, expected in (("uniform", False), ("one_half", False),
                               ("repeat", True), ("noise", False)):
            rng = random.Random(42)
            samples = [0]*(42*step)
            for i, t in enumerate(beats):
                tone = mode == "uniform" or (i%5 == 2 and
                       (mode == "repeat" or (mode == "one_half" and i < 20)))
                for j in range(160):
                    samples[t+step//2+j] = int(rng.uniform(-900, 900) +
                        (4500*math.sin(math.tau*1700*j/rate) if tone else 0))
            self.assertEqual(masked_subdivision_tone(samples, rate, beats, step), expected, mode)


class FractionalLagTest(unittest.TestCase):
    def test_repeated_displaced_transient_in_both_halves(self):
        from music_terminal_composition import persistent_high_attacks
        from struct import pack_into
        pcm = bytearray(16000 * 12 * 2)
        beats = list(range(0, 16000 * 12, 8000))
        for t in range(2000, 16000 * 12, 12000):
            pack_into("<h", pcm, 2*t, 12000)
        self.assertTrue(persistent_high_attacks(bytes(pcm), 16000, beats, 8000))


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


class PreviewVerification(unittest.TestCase):
    def test_stationary_floor_independent_pcm_and_receipt(self):
        import hashlib
        from array import array
        import music_matrix as matrix
        from music_stationary_floor import replay_floor, admit_floor, floor_from_rms
        pcm = matrix.render(matrix.cases()[544])
        self.assertEqual(hashlib.sha256(pcm).hexdigest(),
                         "55ab30b2334cff7cb3f71c6d2c3af49a548cf849576449151ec1bb8062131436")
        witness = replay_floor(pcm, matrix.RATE, matrix.FRAMES)
        self.assertIsNotNone(witness)
        lo, hi = (256+80*x for x in witness[:2])
        self.assertEqual(hi-lo, 2*matrix.RATE)
        events = [lo-1, lo, hi-1, hi]
        line = "FLOOR_WITNESS FOUND " + " ".join(map(str,witness)) + " 2"
        result = admit_floor(line,pcm,events,matrix.RATE,matrix.FRAMES,True)
        self.assertEqual((result["begin"],result["end"],result["residual_events"]),(lo,hi,2))
        for bad, eligible in ((line[:-1]+"3",True),("FLOOR_WITNESS NONE",True),
                              (line,False),(line.replace(str(witness[0]),str(witness[0]+1),1),True)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                admit_floor(bad,pcm,events,matrix.RATE,matrix.FRAMES,eligible)
        self.assertIsNone(admit_floor("FLOOR_WITNESS SKIP",pcm,[],matrix.RATE,matrix.FRAMES,False))
        for rate in (8000,16000,44100,48000,96000,192000):
            hop = rate//200
            rms = [.3 if (i<8*rate//hop or i>=12*rate//hop) and i%70<5 else .003
                   for i in range(24*rate//hop)]
            self.assertIsNotNone(floor_from_rms(rms,rate,hop))
            for i in range(8*rate//hop,12*rate//hop):
                if i%70<5:
                    rms[i]=.009
            self.assertIsNone(floor_from_rms(rms,rate,hop))
        # A low-gain uninterrupted actual PCM clock must not be a quiet-floor proof.
        continuous = array("h")
        continuous.frombytes(matrix.render(matrix.cases()[44]))
        import sys
        if sys.byteorder!="little":
            continuous.byteswap()
        for i in range(8*matrix.RATE,12*matrix.RATE):
            continuous[i]=round(.03*continuous[i])
        if sys.byteorder!="little":
            continuous.byteswap()
        self.assertIsNone(replay_floor(continuous.tobytes(),matrix.RATE,matrix.FRAMES))

    def test_preview_ledger_preserves_exact_order_and_digest(self):
        import hashlib
        import json
        from music_terminal_composition import summarize_preview
        def decision(outcome, source=None):
            return {"outcome": outcome, "source": list(source) if source else None,
                    "bpm": 72. if source else None, "route": "base"}
        rows = []
        for i in range(300):
            if i < 147:
                after = decision("correct", A)
                before = decision("held_candidate_present") if i == 146 else after
                family, pair = "scalar", False
            elif i < 180:
                after = decision("held_candidate_present")
                before = decision("wrong_candidate_present", B) if i == 147 else after
                family, pair = "scalar", False
            else:
                after = before = decision("non_scalar_hold")
                family, pair = ("pair", True) if i >= 270 else ("non_scalar", False)
            rows.append({"case_id": f"p5_{i:04d}", "pcm_sha256": hashlib.sha256(
                str(i).encode("ascii")).hexdigest(), "family": family, "pair_reference": pair,
                "terminal_composition": {"baseline": before}, "verified_preview": after})
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            summarize_preview("prospective", rows)
        records = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(records), 16)
        chunks, report = records[:-1], records[-1]
        entries = []
        for chunk in chunks:
            self.assertEqual(chunk["schema"], "v3_preview_ledger_v1")
            self.assertEqual(chunk["corpus"], "prospective")
            self.assertEqual(chunk["offset"], len(entries))
            self.assertEqual(len(chunk["entries"]), 20)
            entries.extend(chunk["entries"])
        expected = [[r["case_id"], r["pcm_sha256"], r["verified_preview"]] for r in rows]
        self.assertEqual(entries, expected)
        self.assertEqual(report["decision_sha256"], hashlib.sha256(json.dumps(
            entries, sort_keys=True, allow_nan=False).encode("ascii")).hexdigest())
        self.assertEqual(report["transitions"]["held->correct"], 1)
        self.assertEqual(report["transitions"]["wrong->held"], 1)
        self.assertEqual(report["by_family_transitions"]["pair"]["pair_hold->pair_hold"], 30)
        for key, value in (("case_id", rows[0]["case_id"]),
                           ("pcm_sha256", rows[0]["pcm_sha256"]),
                           ("pcm_sha256", "z"*64)):
            mutated = copy.deepcopy(rows)
            mutated[1][key] = value
            rejected = io.StringIO()
            with contextlib.redirect_stdout(rejected), self.assertRaises(ValueError):
                summarize_preview("prospective", mutated)
            self.assertEqual(rejected.getvalue(), "")

    def test_displaced_proofs_across_native_sample_clocks(self):
        from music_terminal_composition import recovered_displaced_motif, quarter_grid_alias
        motif_count=alias_count=0
        for rate in (8000,16000,44100,48000,96000,192000):
            hop=rate//200
            for bpm in (48.,72.,102.,120.,156.,180.,240.):
                period=60*rate/bpm;step=period/4;origin=round(rate*.10)
                for repeat in (4,5,7):
                    for target in (48,240):
                        n=target-target%repeat;extent=round(n*period)
                        bass=[round(origin+i*period+(step if i%repeat==2 else 0)) for i in range(n)]
                        selected=[v for i,v in enumerate(bass) if i%repeat!=2]
                        raw=sorted(bass+[round(v+period/2) for v in bass if round(v+period/2)<extent])
                        extras=[round(bass[i]+period/2) for i in (repeat*2,n//2+repeat) if i%repeat!=2]
                        low=sorted(bass+extras)
                        for delay in (-hop//2,0,hop//2):
                            hits=[t+delay for t in raw];matched=[t+delay for t in selected]
                            for tag,b,r,m,expected in (
                                ("valid",low,hits,matched,True),
                                ("missing primary",low[:1]+low[2:],hits,matched,False),
                                ("missing selected",low,hits,matched[1:],False),
                                ("duplicate",low,sorted(hits+[hits[0]+max(1,hop//4)]),matched,False),
                                ("off grid",low,sorted(hits+[hits[0]+round(step/2)]),matched,False),
                                ("missing extra",low,[t for t in hits if t!=extras[0]+delay],matched,False)):
                                self.assertEqual(recovered_displaced_motif(b,r,m,bpm,rate,extent),expected,
                                                 (tag,rate,bpm,n,delay))
                                motif_count+=1
                for n in (42,45,48,238,240):
                    extent=round(n*period)
                    raw=[round(origin+i*step) for i in range(4*n) if round(origin+i*step)<extent]
                    spectra={t:[float(j==i%4) for j in range(6)] for i,t in enumerate(raw)}
                    for stride in (6,10):
                        other=4*bpm/stride
                        if other<30:
                            continue
                        rival=raw[::stride]
                        for tag,r,sp,value,expected in (
                            ("valid",rival,spectra,other,True),
                            ("residue",sorted(rival[1:]+[raw[1]]),spectra,other,False),
                            ("spectral role",rival,{**spectra,**{t:[0,0,0,0,0,1] for t in rival}},other,False),
                            ("one half",[t for t in rival if t<extent//2],spectra,other,False),
                            ("noninteger",rival,spectra,4*bpm/(stride+.3),False)):
                            self.assertEqual(quarter_grid_alias(raw,r,sp,origin,bpm,value,rate,extent),expected,
                                             (tag,rate,bpm,n,stride))
                            alias_count+=1
        self.assertEqual((motif_count,alias_count),(4536,1800))

    def test_recovered_displaced_motif_keeps_every_observed_source_and_veto(self):
        from music_terminal_composition import recovered_displaced_motif, syncopated_clock
        extent,rate=384000,16000
        bass=[800+8000*i+(2000 if i%4==2 else 0) for i in range(48)]
        raw=sorted(bass+[t+4000 for t in bass if t+4000<extent])
        matched=[t for i,t in enumerate(bass) if i%4!=2]
        low=sorted(bass+[bass[8]+4000])
        def proof(b=low,r=raw,m=matched):
            return recovered_displaced_motif(b,r,m,120.,rate,extent)
        self.assertTrue(proof())
        self.assertFalse(proof(b=sorted(low+[bass[9]+2000]),r=sorted(raw+[bass[9]+2000])))
        self.assertFalse(proof(b=[t for t in low if t!=bass[9]]))
        self.assertFalse(proof(r=[t for t in raw if t!=bass[8]+4000]))
        self.assertFalse(proof(m=matched[1:]))
        self.assertFalse(proof(r=sorted(raw+[1700])))
        shifted=[t+80 for t in raw]
        selected=[t+80 for t in matched]
        self.assertTrue(proof(b=bass,r=shifted,m=selected))
        self.assertFalse(proof(r=sorted(raw+[raw[0]+80])))
        rival=(2,16385,2);board={A:120.,rival:90.}
        arm=((None,"base_unchanged",board),None,None,None,True)
        hold=dict(source=None,bpm=None,route="base")
        trial=dict(strict=list(A),edges=[{}],grid_roles=dict(source=list(A),profiles=[{}],switches=[]))
        def decide(other):
            return syncopated_clock(hold,(arm,arm),trial,{"gaps":[]},False,
                                    {A:matched,rival:other},{1:low,4:raw},rate,extent)
        self.assertEqual(decide([800])["route"],"syncopated_clock")
        self.assertEqual(decide([round(800+16000*60/90*i) for i in range(36)]),hold)

    def test_quarter_grid_alias_requires_both_halves_and_each_measured_role(self):
        from music_terminal_composition import quarter_grid_alias
        origin,rate,extent=800,16000,384000
        raw=list(range(origin,extent,2000))
        alias=[t for i,t in enumerate(raw) if i%6==0]
        spectra={t:[float(j==i%4) for j in range(6)] for i,t in enumerate(raw)}
        def proof(rival=alias,values=spectra,other=80.,hits=raw):
            return quarter_grid_alias(hits,rival,values,origin,120.,other,rate,extent)
        self.assertTrue(proof())
        self.assertFalse(proof(other=90.))
        self.assertFalse(proof(rival=alias[:len(alias)//2]))
        self.assertFalse(proof(rival=sorted(alias[1:]+[raw[1]])))
        self.assertFalse(proof(values={**spectra,**{t:[0,0,0,0,0,1] for t in alias}}))
        self.assertFalse(proof(values={t:v for t,v in spectra.items() if t!=alias[0]}))
        self.assertFalse(proof(hits=sorted(raw+[origin+80]),values={**spectra,origin+80:spectra[origin]}))

    def test_displaced_pair_alias_uses_observed_roles_not_retimed_frames(self):
        from music_terminal_composition import displaced_pair_alias,quarter_grid_alias
        extent,rate=384000,16000
        bass=[800+8000*i+(2000 if i%4==2 else 0) for i in range(48)]
        raw=[t+d for t in bass for d in (0,4000)]
        rival=[t+d for i,t in enumerate(bass) for j,d in enumerate((0,4000)) if (4*i+2*j)%10==0]
        spectra={t:[float(j==2*(i%2)) for j in range(6)] for i,t in enumerate(raw)}
        def proof(hits=raw,own=rival,values=spectra,tempo=48.,low=bass):
            return displaced_pair_alias(low,hits,own,values,120.,tempo,rate,extent)
        self.assertTrue(proof())
        self.assertFalse(quarter_grid_alias(raw,rival,spectra,bass[0],120.,48.,rate,extent))
        self.assertFalse(proof(tempo=90.))
        missing=raw[:5]+raw[6:]
        self.assertFalse(proof(hits=missing,values={t:spectra[t] for t in missing}))
        self.assertFalse(proof(own=sorted(rival[:1]+[raw[3]]+rival[2:])))
        self.assertFalse(proof(values={**spectra,**{t:[0,0,0,0,0,1] for t in rival}}))
        moved=[t for t in rival if (t-800)%32000==22000]
        self.assertTrue(moved)
        self.assertFalse(proof(values={**spectra,**{t:[0,0,0,0,0,1] for t in moved}}))
        self.assertFalse(proof(own=rival[:len(rival)//2]))

    def test_displaced_pair_alias_multirate_controls(self):
        from music_terminal_composition import displaced_pair_alias
        for rate in (8000,16000,44100,48000,96000,192000):
            for bpm in (80.,102.,120.,132.,156.,180.):
                period=60*rate/bpm;origin=rate*.05;extent=round(origin+48*period)
                times=[origin+(i+(.25 if i%4==2 else 0))*period for i in range(48)]
                bass=list(map(round,times));raw=[round(t+d*period) for t in times for d in (0,.5)]
                rival=[t for i,t in enumerate(raw) if (2*i)%10==0]
                spectra={t:[float(j==2*(i%2)) for j in range(6)] for i,t in enumerate(raw)}
                missing=raw[:5]+raw[6:]
                distinct={**spectra,**{t:[0,0,0,0,0,1] for t in rival}}
                with self.subTest(rate=rate,bpm=bpm):
                    self.assertTrue(displaced_pair_alias(bass,raw,rival,spectra,bpm,.4*bpm,rate,extent))
                    self.assertFalse(displaced_pair_alias(bass,missing,rival,{t:spectra[t] for t in missing},bpm,.4*bpm,rate,extent))
                    self.assertFalse(displaced_pair_alias(bass,raw,rival,distinct,bpm,.4*bpm,rate,extent))

    def test_pair_residual_quiet_checks_actual_pcm_between_onsets(self):
        from array import array
        import sys
        from music_terminal_composition import pair_residual_quiet
        rate,extent=16000,384000
        bass=list(range(800,extent,8000))
        raw=sorted(bass+[t+4000 for t in bass if t+4000<extent])
        samples=array("h",[32])*extent
        for t in raw:
            for j in range(320):
                if t+j<extent:
                    samples[t+j]=8000 if j%2 else -8000
        def pcm(a):
            b=array("h",a)
            if sys.byteorder!="little":
                b.byteswap()
            return b.tobytes()
        self.assertTrue(pair_residual_quiet(pcm(samples),bass,raw,rate,extent))
        for t in (2400,202400):
            changed=array("h",samples)
            for j in range(320):
                changed[t+j]=2000 if j%2 else -2000
            self.assertFalse(pair_residual_quiet(pcm(changed),bass,raw,rate,extent))
        self.assertFalse(pair_residual_quiet(pcm(samples)[:-2],bass,raw,rate,extent))
        self.assertFalse(pair_residual_quiet(pcm(samples),[],raw,rate,extent))

    def test_displaced_clock_requires_a_complete_recurring_bass_motif(self):
        from music_terminal_composition import displaced_beat_motif, syncopated_clock
        extent, rate = 384000, 16000
        bass = [800+8000*i+(2000 if i%4==2 else 0) for i in range(48)]
        raw = sorted(bass+[t+4000 for t in bass if t+4000<extent])
        matched = [t for i,t in enumerate(bass) if i%4!=2]
        self.assertTrue(displaced_beat_motif(bass,raw,matched,120.,rate,extent))
        for low, hits, own in ((bass[0:8]+bass[9:],raw,matched),
                (bass,sorted(raw+[1700]),matched),(bass,raw,matched[1:]),
                (list(range(800,extent,8000)),raw,matched)):
            self.assertFalse(displaced_beat_motif(low,hits,own,120.,rate,extent))
        rival = (2,16385,2)
        board = {A:120.,rival:90.}
        arm = ((None,"base_unchanged",board),None,None,None,True)
        hold = {"source":None,"bpm":None,"route":"base"}
        trial = {"strict":list(A),"edges":[{}],"grid_roles":
                 {"source":list(A),"profiles":[{}],"switches":[]}}
        def check(other, t=trial, state=hold, gaps=None):
            return syncopated_clock(state,(arm,arm),t,{"gaps":gaps or []},False,
                                    {A:matched,rival:other},{1:bass,4:raw},rate,extent)
        self.assertEqual(check([800])["route"],"syncopated_clock")
        self.assertEqual(check([round(800+16000*60/90*i) for i in range(36)]),hold)
        self.assertEqual(check([800],gaps=[{}]),hold)
        self.assertEqual(check([800],t={**trial,"grid_roles":{**trial["grid_roles"],"switches":[{}]}}),hold)
        veto = dict(hold,route="grid_veto")
        self.assertEqual(check([800],state=veto),veto)

    def test_partial_requires_complete_independent_clocks(self):
        from music_terminal_composition import pause_consensus
        key = (1, 8193, 2)
        board = {key: 120., A: 120., B: 240.}
        arm = ((None, "base_unchanged", board), None, None, None, False)
        hold = {"source": None, "bpm": None, "route": "base"}
        ledger = {"pause_gate": "hold_preserved"}
        witness = dict(pause(), gaps=[{"begin": 112000, "end": 192000}])
        sub = [t for t in range(800, 384000, 4000) if not 112000 <= t < 192000]
        beats = sub[::2]
        frames = {A: beats, B: sub, key: beats}
        events = {1: beats, 4: sub}
        def verify(partial=True, m=frames, e=events, state=hold, evidence=arm):
            return pause_consensus(state, (evidence, evidence), witness, ledger,
                                   partial, m, e, 16000, 384000)
        expected = {"source": list(A), "bpm": 120., "route": "pause_consensus"}
        self.assertEqual(verify(), expected)
        self.assertEqual(verify(False), hold)
        self.assertEqual(verify(evidence=arm[:-1]+(True,)), hold)
        veto = dict(hold, route="transition_veto")
        self.assertEqual(verify(state=veto), veto)
        self.assertEqual(verify(m={**frames, A: beats[:-1]}), hold)
        self.assertEqual(verify(e={**events, 1: beats[1:]}), hold)
        self.assertEqual(verify(e={**events, 4: sorted(sub+[2800])}), expected)
        for t in (900, 3200, 136000):
            self.assertEqual(verify(e={**events, 4: sorted(sub+[t])}), hold)
        miss = sub[:3]+sub[4:]
        self.assertEqual(verify(m={**frames, B: miss}, e={**events, 4: miss}), hold)
        # Same measured rate, fresh phase after the verified pause.
        reset = lambda ts: [t + (1000 if t >= 192000 else 0) for t in ts]
        restarted = {k: reset(v) for k,v in frames.items()}
        restarted_events = {k: reset(v) for k,v in events.items()}
        self.assertEqual(verify(m=restarted, e=restarted_events), expected)
        # One misplaced beat or an unrelated raw attack still cannot pass.
        off = {**restarted, A: restarted[A][:-1] + [restarted[A][-1] + 400]}
        self.assertEqual(verify(m=off, e=restarted_events), hold)
        self.assertEqual(verify(m=restarted, e={**restarted_events,
            4: sorted(restarted_events[4] + [150000])}), hold)
        # A stable octave incumbent can be corrected only by the very
        # same complete independent proof, not by the local proposal alone.
        incumbent = dict(source=list(B), bpm=240., route="base")
        stable = ((240., "base_unchanged", board), None, None, None, False)
        conflict = dict(hold, route="pause_octave_conflict")
        correction = dict(source=list(A), bpm=120., route="pause_correction")
        proof = dict(pause_gate="correct_existing_scalar", p4p6=incumbent,
                     pause_correction=correction)
        def resolve(m=frames, e=events, state=conflict, p=proof):
            return pause_consensus(state,(stable,stable),witness,p,False,m,e,16000,384000)
        self.assertEqual(resolve(), expected)
        self.assertEqual(resolve(m=restarted, e=restarted_events), expected)
        self.assertEqual(resolve(m=off, e=restarted_events), conflict)
        self.assertEqual(resolve(state=veto), veto)
        self.assertEqual(resolve(p={**proof,"p4p6":{**incumbent,"route":"section"}}), conflict)
        with self.assertRaises(ValueError):
            resolve(p={**proof,"pause_correction":{**correction,"source":list(B)}})
        rival = (2,16385,2)
        board[rival] = 90.
        competing = {**frames, rival: [round(800+16000*60/90*i) for i in range(36)]}
        self.assertEqual(resolve(m=competing), conflict)
        self.assertEqual(verify(m=competing), expected)
        self.assertEqual(verify(m={**restarted,rival:competing[rival]},e=restarted_events), hold)
        # A second regular train can restart too. Do not ignore it simply
        # because its phase on either side of the break is different.
        rival_restart = [round(800+16000*60/90*i) for i in range(10)] + [
            round(193000+16000*60/90*i) for i in range(17)]
        self.assertEqual(resolve(m={**frames,rival:rival_restart}), conflict)
        self.assertEqual(verify(m={**frames,rival:rival_restart}), expected)
        self.assertEqual(verify(m={**restarted,rival:rival_restart},e=restarted_events), hold)
        del board[rival]
        board[D] = 240.
        self.assertEqual(verify(m={**frames, D: sub}), hold)

    def test_context_grid_requires_full_observed_slots_and_spectral_alias(self):
        from music_terminal_composition import contextual_grid_recovery
        key=(1,8193,2);rival=(2,16385,2)
        board={A:120.,B:240.,key:120.,rival:80.}
        arm=((None,"base_unchanged",board),None,None,None,False)
        hold=dict(source=None,bpm=None,route="base")
        witness=dict(pause(),gaps=[dict(begin=112000,end=192000,contextual=True)])
        raw=[t for t in range(800,384000,4000) if not 112000<=t<192000]
        beats=raw[::2];alias=raw[::3]
        frames={A:beats,B:raw[:4]+raw[6:],key:beats,rival:alias}
        views={1:sorted(beats+[raw[3]]),2:sorted(set(alias+[raw[1]])),4:raw}
        def spectrum(split=False):
            return ["ACTIVE_EVENT "+str(t)+" "+" ".join(map(str,
                [0,0,1,0,0,0] if split and t in alias else
                [1,0,0,0,0,0] if t in beats else [0,0,0,0,0,1])) for t in raw]
        def check(m=frames,e=views,p=witness,rows=None,state=hold):
            return contextual_grid_recovery(state,(arm,arm),p,dict(pause_gate="hold_preserved"),
                True,m,e,16000,384000,spectrum() if rows is None else rows)
        expected=dict(source=list(A),bpm=120.,route="pause_consensus")
        self.assertEqual(check(),expected)
        self.assertEqual(check(rows=spectrum(True)),hold)
        self.assertEqual(check(rows=spectrum()[:-1]),hold)
        self.assertEqual(check(e={**views,2:alias}),hold)
        self.assertEqual(check(e={**views,1:sorted(views[1]+[1700])}),hold)
        self.assertEqual(check(e={**views,4:raw[:3]+raw[4:]}),hold)
        self.assertEqual(check(e={**views,4:sorted(raw+[150000])}),hold)
        self.assertEqual(check(m={**frames,B:raw[12:]}),hold)
        self.assertEqual(check(p={**witness,"gaps":[dict(begin=112000,end=192000)]}),hold)
        veto=dict(hold,route="grid_veto")
        self.assertEqual(check(state=veto),veto)

    def test_strict_gap_subdivided_halfgrid(self):
        from music_terminal_composition import observed_subdivided_halfgrid
        spans=[(0,112000),(192000,384000)]
        core=[t for t in range(800,384000,4000) if not 112000<=t<192000]
        beat=core[::2]; fast=core[:4]+core[5:]
        x=core[4]+2000; raw=sorted(core+[x])
        def proof(hits,beats=beat,subs=fast):
            return observed_subdivided_halfgrid(hits,beats,subs,spans,8000.,160.)
        self.assertEqual(proof(raw),core)
        self.assertIsNone(proof(core))
        self.assertIsNone(proof([t for t in raw if t!=core[5]]))
        self.assertIsNone(proof(sorted(core+[x+400])))
        self.assertIsNone(proof(sorted(raw+[x+80])))
        self.assertIsNone(proof([400]+raw))
        self.assertIsNone(proof(sorted(raw+[144000])))
        self.assertIsNone(proof(raw,subs=sorted(fast+[x])))
        self.assertIsNone(proof(raw,subs=fast[:1]+fast[10:]))
        def perturb(indices):
            shifts={core[i]:delta for i,delta in indices}
            return [[t+shifts.get(t,0) for t in seq] for seq in (core,beat,core)]
        h,b,f=perturb([(3,-100),(4,100)])
        self.assertEqual(proof(h,b,f),h)
        h,b,f=perturb([(3,-100),(4,100),(7,-100),(8,100)])
        self.assertIsNone(proof(h,b,f))

    def test_strict_gap_quarter_attack_cannot_hide_a_distinct_compound_clock(self):
        from music_terminal_composition import contextual_grid_recovery
        bass=(1,8193,2); rival=(2,16385,2)
        board={A:120.,B:240.,bass:120.,rival:80.}
        arm=((None,"base_unchanged",board),None,None,None,False)
        hold=dict(source=None,bpm=None,route="base")
        witness=dict(pause(),gaps=[dict(begin=112000,end=192000)])
        core=[t for t in range(800,384000,4000) if not 112000<=t<192000]
        beats=core[::2];alias=core[::3];extra=core[4]+2000
        raw=sorted(core+[extra]); fast=core[:4]+core[5:]
        def rows(distinct=False):
            return ["ACTIVE_EVENT "+str(t)+" "+" ".join(map(str,
                [0,0,1,0,0,0] if distinct and t in alias else
                [1,0,0,0,0,0] if t in beats else [0,0,0,0,0,1])) for t in raw]
        from array import array
        import sys
        def physical(extra_gain=False, foreign=False, times=raw):
            q=array("h",[0])*384000
            for t in times:
                gain=10000 if t in beats else 2500
                if extra_gain and t==core[1]:gain=7000
                for i in range(160):q[t+i]=gain if i%2 else -gain
            if foreign:
                t=core[1]+1600
                for i in range(160):q[t+i]=10000 if i%2 else -10000
            if sys.byteorder!="little":q.byteswap()
            return q.tobytes()
        def evaluate(candidate=alias, spectral=False, gaps=None, pcm=None):
            frames={A:beats,B:fast,bass:beats,rival:candidate}
            views={1:sorted(beats+[core[3]]),2:sorted(set(candidate+[core[1]])),4:raw}
            return contextual_grid_recovery(hold,(arm,arm),witness if gaps is None else dict(witness,gaps=gaps),
              dict(pause_gate="hold_preserved"),True,frames,views,16000,384000,rows(spectral),physical() if pcm is None else pcm)
        self.assertEqual(evaluate(),dict(source=list(A),bpm=120.,route="pause_consensus"))
        self.assertEqual(evaluate(spectral=True),hold)
        self.assertEqual(evaluate(pcm=physical(extra_gain=True)),hold)
        self.assertEqual(evaluate(pcm=physical(foreign=True)),hold)
        # A regular rival touching the finer slot is still checked against
        # the full observed board, not dropped from the decimation evidence.
        from music_terminal_composition import regular_intervals, observed_subdivided_halfgrid
        quarter_rival=[t for t in range(800,384000,10000) if not 112000<=t<192000]
        # Avoid unbracketed endpoint extras: these are separately vetoed by the slot proof.
        quarter_rival=[t for t in quarter_rival if (t<112000 and t<=core[27]) or
                        (t>=192800 and t<=core[-1])]
        quarter_raw=sorted(set(core+quarter_rival))
        self.assertTrue(regular_intervals(quarter_rival,96.,16000,384000,allow_phase_reset=True))
        self.assertEqual(observed_subdivided_halfgrid(quarter_raw,beats,fast,[(0,112000),(192000,384000)],8000.,160.),core)
        board[rival]=96.
        m={A:beats,B:fast,bass:beats,rival:quarter_rival}
        e={1:sorted(beats+[core[3]]),2:sorted(set(quarter_rival+[core[1]])),4:quarter_raw}
        spectral_rows=["ACTIVE_EVENT "+str(t)+" 1 0 0 0 0 0" for t in quarter_raw]
        self.assertEqual(contextual_grid_recovery(hold,(arm,arm),witness,dict(pause_gate="hold_preserved"),True,m,e,16000,384000,spectral_rows,physical(times=quarter_raw)),hold)
        board[rival]=80.
        self.assertEqual(evaluate(gaps=[dict(begin=112000,end=192000,contextual=True)]),hold)

    def test_drift_needs_a_consistent_slope_in_each_phrase(self):
        from music_terminal_composition import opposing_drift
        def drift(a, b, delta=0):
            x = [500 + a*i for i in range(20)] + [250000 + b*i for i in range(20)]
            x[4] += delta
            return opposing_drift(x, 8000, 16000)
        self.assertTrue(drift(7960, 8040))
        self.assertFalse(drift(8000, 8000))
        self.assertFalse(drift(7960, 8040, 800))
        self.assertFalse(drift(7960, 7950))

    def test_band_partition_can_restart_but_never_fill_missing_hits(self):
        from music_terminal_composition import guard_phrases
        low, high = (1,8193,2), (3,24577,2)
        full = [i*4000+800 for i in range(96) if not 27 <= i < 40]
        bass = [t for t in full if (t-800) % 8000 == 0]
        top = sorted(set(full)-set(bass))
        decision = {"route":"base","source":list(C),"bpm":240.}
        def check(other):
            return guard_phrases(decision, {C:240.,low:120.,high:120.},
                                  {C:full,low:bass,high:other}, {0:full,1:bass,3:other},
                                  16000,384000)
        self.assertEqual(check(top)["route"], "alternating_bands")
        self.assertEqual(check(top[1:]), decision)
        self.assertEqual(check(bass), decision)

    def test_subdivision_must_be_observed_to_distinguish_swing(self):
        from music_terminal_composition import guard_phrases
        bass, mid = (1,8193,2), (2,16385,2)
        x = list(range(800,384000,8000))
        y = list(range(1800,384000,12000))
        d = {"route":"base","source":list(bass),"bpm":120.}
        def check(delta, second=y):
            raw = sorted(set(x+y+[t+delta for t in x]))
            return guard_phrases(d, {bass:120.,A:80.,mid:80.},
                                 {bass:x,A:y,mid:second}, {0:raw,1:x,2:second,4:raw},
                                 16000,384000)
        self.assertEqual(check(4000)["route"], "cross_band_layers")
        self.assertEqual(check(5333), d)
        self.assertEqual(check(4000,y[:-1]), d)

    def test_restart_requires_two_distinct_measured_clocks(self):
        from music_terminal_composition import restart_guard
        key = (0, 1, 2)
        decision = {"source": list(key), "bpm": 120., "route": "base"}
        def check(first, second, source=decision):
            return restart_guard(source, {key: 120.}, {0: first + second}, 16000)
        first = [200 + 8000*i for i in range(12)]
        changed = [132940 + 7800*i for i in range(20)]
        held = {"bpm": None, "source": None, "route": "restart_tempo_change"}
        self.assertEqual(check(first, changed), held)
        self.assertEqual(check(first, changed, held), held)
        self.assertEqual(check(first, [132940 + 8000*i for i in range(20)]), decision)
        self.assertEqual(check(first[:7], changed), decision)
        self.assertEqual(check(first, changed[:6] + changed[7:]), decision)
        self.assertEqual(check(first, []), decision)
        with self.assertRaises(ValueError):
            restart_guard(decision, {key: 120.}, {}, 16000)

    def test_interlocking_bands_require_exact_coverage_and_source(self):
        low, mid = (1, 8193, 2), (2, 16385, 3)
        board = {C: 120., low: 120., mid: 80.}
        decision = dict(source=list(C), bpm=120., route="base")
        x, y = list(range(0, 384000, 8000)), list(range(0, 384000, 12000))
        matches = {C: x, low: x, mid: [t + 560 for t in y]}
        views = {1: x, 4: sorted(set(x + y))}
        def replay():
            return band_conflict(decision, board, matches, views, 16000, 384000, None)
        self.assertEqual(replay(), dict(source=None, bpm=None, route="cross_band_layers"))
        for t in (160, 3000):
            views[4].insert(1, t)
            self.assertEqual(replay(), decision)
            views[4].pop(1)
        matches[C] = [t + 480 for t in x]
        self.assertEqual(replay(), decision)
        matches[C] = x
        decision["bpm"] = 121.
        with self.assertRaises(ValueError):
            replay()

    def test_alternating_requires_disjoint_spectral_phases(self):
        low = (1, 8193, 2)
        board = {C: 200., low: 100., A: 100.}
        clock = list(range(0, 384000, 4800))
        matches = {C: clock, low: clock[::2], A: clock[1::2]}
        views = {1: clock[::2], 4: clock}
        decision = dict(source=list(C), bpm=200., route="base")
        lines = [f"ACTIVE_EVENT {t} " + ("1 0 0 0 0 0" if i % 2 else "0 1 0 0 0 0")
                 for i, t in enumerate(clock)]
        def replay(rows):
            return band_conflict(decision, board, matches, views, 16000, 384000, rows)
        self.assertEqual(replay(lines), dict(source=None, bpm=None, route="alternating_bands"))
        self.assertEqual(replay(None), decision)
        self.assertEqual(replay([f"ACTIVE_EVENT {t} 1 0 0 0 0 0" for t in clock]), decision)
        matches[A] = matches[low]
        self.assertEqual(replay(lines), decision)


    def test_simultaneous_roles_require_complete_union_and_local_spectral_support(self):
        board = {A: 120., B: 80., C: 120.}
        # Verify the bound decision, including opposite-half spectral replay.
        selected = {"source": list(C), "bpm": 120., "route": "section"}
        roles = [{"source": list(k), "gate": "eligible", "local": True} for k in (A, B)]
        matches = {A: list(range(0, 48000, 2000)), B: list(range(0, 48000, 3000))}
        matches[C] = matches[A]
        clock = sorted(set(matches[A]) | set(matches[B]))
        def test(*, extra=False, flat=False):
            events = sorted(clock + ([1750] if extra else []))
            lines = [f"ACTIVE_EVENT {t} " + ("1 0 0 0 0 0" if flat or t in matches[A] else "0 1 0 0 0 0")
                     for t in events]
            return preview_conflicts(selected, None, {"gaps": [1], "roles": roles},
                                     {"active_regions": 2, "pcm_flux_events": len(events),
                                      "pcm_flux_replay": "PASS_RELATIVE_TO_EMITTED_RAW_EVENTS"},
                                     board, matches, lines, 4000, 48000)
        self.assertEqual(test(), {"source": None, "bpm": None, "route": "simultaneous_roles"})
        self.assertEqual(test(extra=True), selected)
        self.assertEqual(test(flat=True), selected)
        roles[1]["local"] = False
        self.assertEqual(test(), selected)
        roles[1]["local"] = True
        matches[C] = [t+500 for t in matches[A]]
        self.assertEqual(test(), selected)

    def test_pause_only_vetoes_corroborated_octave(self):
        incumbent = {"source": A, "bpm": 120., "route": "base"}
        hold = {"source": None, "bpm": None, "route": "base"}
        ledger = {"pause_gate": "correct_existing_scalar", "pause_correction": {"bpm": 60.}}
        for bpm in (60., 240.):
            ledger["pause_correction"]["bpm"] = bpm
            self.assertEqual(pause_octave_guard(incumbent, ledger),
                             dict(hold, route="pause_octave_conflict"))
            self.assertEqual(pause_octave_guard(hold, ledger), hold)
            self.assertEqual(pause_octave_guard(incumbent, {"pause_gate": "hold_preserved"}), incumbent)
        for bpm in (120., 80., 180.):
            ledger["pause_correction"]["bpm"] = bpm
            self.assertEqual(pause_octave_guard(incumbent, ledger), incumbent)

    def test_paired_preview_rejects_casewise_regressions(self):
        def row(outcome, source, after, new_source, pair=False):
            def decision(result, key):
                return {"outcome": result, "source": key, "bpm": 120. if key else None}
            return {"pair_reference": pair,
                    "terminal_composition": {"baseline": decision(outcome, source)},
                    "verified_preview": decision(after, new_source)}
        wrong = "wrong_candidate_present"
        held = "held_candidate_present"
        self.assertEqual(score_preview(row(wrong, A, wrong, A)), ("wrong", "wrong"))
        self.assertEqual(score_preview(row(held, None, "correct", D)), ("held", "correct"))
        for case in (row(wrong, A, wrong, D), row(held, None, wrong, A),
                     row("correct", A, held, None), row(held, None, "correct", A, True),
                     row("non_scalar_hold", None, "non_scalar_accept", D)):
            with self.assertRaises(ValueError):
                score_preview(case)


    def test_exact_route_and_identity_even_at_equal_tempo(self):
        target = {"source": list(A), "bpm": BOARD[A], "route": "grid_promote"}
        verify_preview("PREVIEW grid_promote 4 32769 1 72", target)
        for bad in (None, "PREVIEW grid_promote HOLD", "PREVIEW base 4 32769 1 72",
                    "PREVIEW grid_promote 4 32769 3 72", "PREVIEW grid_promote 0 1 1 72",
                    "PREVIEW grid_promote 4 32769 1 72.001",
                    "PREVIEW grid_promote 4 32769 1 nan"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                verify_preview(bad, target)

    def test_veto_cannot_become_scalar(self):
        held = {"source": None, "bpm": None, "route": "transition_veto"}
        verify_preview("PREVIEW transition_veto HOLD", held)
        for bad in ("PREVIEW base HOLD", "PREVIEW transition_veto 4 32769 1 72",
                    "PREVIEW transition_veto HOLD 0"):
            with self.assertRaises(ValueError):
                verify_preview(bad, held)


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

class DensityTransitionTests(unittest.TestCase):
    def witness(self, observed, weighted=(7, 7, 7, 7), key=A, rival=B):
        # 72 BPM means 7.2 expected events per six-second bin.
        def bins(counts, matches):
            return [[i*96000,(i+1)*96000,o,m,m,float(o),float(m),1.,i*96000,i*96000+m-1]
                    for i,(o,m) in enumerate(zip(counts,matches))]
        return {"incumbent":list(key),"candidates":[
            {"source":list(key),"bpm":BOARD[key],"bins":bins(observed,weighted)},
            {"source":list(rival),"bpm":BOARD[rival],"bins":bins(observed,weighted)}]}

    def run_trial(self, p, source=A, bpm=72.):
        return density_transition(BOARD,p,{"source":list(source) if source is not None else None,
                                            "bpm":bpm,"route":"base"},rate=16000,frames=384000)

    def test_sustained_switch_both_directions(self):
        for obs,reason in (((7,7,14,14),"density_switch_up"),((14,14,7,7),"density_switch_down")):
            with self.subTest(obs=obs):
                t=self.run_trial(self.witness(obs))
                self.assertEqual(t["reason"],reason)
                self.assertEqual(t["decision"],{"source":None,"bpm":None,"route":"density_transition_veto"})
                self.assertEqual(t["witness"]["source"],list(A))

    def test_stable_and_single_bin_changes_preserved(self):
        for obs in ((7,7,7,7),(14,14,14,14),(7,7,7,14),(7,14,7,14),(7,7,10,10)):
            with self.subTest(obs=obs):
                t=self.run_trial(self.witness(obs))
                self.assertEqual(t["decision"]["source"],list(A))
                self.assertEqual(t["reason"],"no_sustained_density_switch")

    def test_dropout_or_missing_stable_selected_matches_not_a_switch(self):
        for matched in ((3,3,7,7),(7,7,3,3),(7,7,14,14)):
            t=self.run_trial(self.witness((7,7,14,14),matched))
            self.assertEqual(t["reason"],"no_sustained_density_switch")

    def test_uncovered_equal_bpm_alias_is_not_substituted(self):
        t=self.run_trial(self.witness((7,7,14,14)),source=D)
        self.assertEqual(t["reason"],"selected_source_uncovered")
        self.assertEqual(t["decision"]["source"],list(D))

    def test_missing_profile_or_rival_is_not_evidence(self):
        self.assertEqual(self.run_trial(None)["reason"],"no_selected_profile")
        p=self.witness((7,7,14,14));p["candidates"].pop()
        self.assertEqual(self.run_trial(p)["reason"],"no_octave_rival")

    def test_hold_preserved_and_no_input_mutation(self):
        p=self.witness((7,7,14,14));before=copy.deepcopy(p)
        t=self.run_trial(p,source=None,bpm=None)
        self.assertEqual(t["reason"],"already_held")
        self.run_trial(p)
        self.assertEqual(p,before)

    def test_invalid_source_bpm_geometry_or_profile_rejected(self):
        with self.assertRaises(ValueError): self.run_trial(self.witness((7,7,14,14)),bpm=144.)
        for mutation in (lambda p:p["candidates"][0]["bins"][1].__setitem__(0,42),
                         lambda p:p["candidates"][0]["bins"][0].__setitem__(4,8),
                         lambda p:p["candidates"].append(copy.deepcopy(p["candidates"][0])),
                         lambda p:p["candidates"][1].__setitem__("bpm",72.)):
            p=self.witness((7,7,14,14));mutation(p)
            with self.assertRaises(ValueError): self.run_trial(p)
        with self.assertRaises(ValueError):
            density_transition(BOARD,None,{"source":None,"bpm":None,"route":"base"},rate=16000,frames=192000)

    def test_density_summary_keeps_prior_and_counts_veto_losses(self):
        rows=[]
        for i in range(300):
            before={"source":list(A),"bpm":72.,"route":"base","outcome":"correct"}
            t=self.run_trial(self.witness((7,7,14,14) if i==0 else (7,7,7,7)))
            t["decision"]["outcome"]="held_candidate_present" if i==0 else "correct"
            rows.append({"case_id":str(i),"family":"fixture","pcm_sha256":f"{i:064x}",
                         "pair_reference":False,"terminal_composition":{"p4p6_grid":before},
                         "density_transition_trial":t})
        with contextlib.redirect_stdout(io.StringIO()):
            report=summarize_density("A0","prospective",rows)
        self.assertEqual(report["by_family"]["all"]["vetoes"],1)
        self.assertEqual(report["by_family"]["all"]["lost_correct"],1)
        self.assertEqual(report["by_family"]["all"]["after_correct"],299)
        for mutation in (lambda r:r[0]["density_transition_trial"]["witness"].update(source=list(D)),
                         lambda r:r[1]["density_transition_trial"]["decision"].update(bpm=144.),
                         lambda r:r[1].update(pcm_sha256=r[0]["pcm_sha256"])):
            bad=copy.deepcopy(rows);mutation(bad)
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
                summarize_density("A0","prospective",bad)




class SpectralLayerTests(unittest.TestCase):
    def evidence(self):
        region={"joint_frames":96000,"sustained":True,"measured":True,"distinct":True}
        return {"active_regions":2,"pcm_flux_replay":"PASS_RELATIVE_TO_EMITTED_RAW_EVENTS",
                "pcm_flux_events":48,"uncovered":1,
                "edges":[{"a":list(B),"b":list(A),"cover":None,"regions":[dict(region),dict(region)]}]}

    def matches(self):
        slow = [1000, 14333, 27666, 41000, 54333]
        return {A:slow, B:[1000, 7666, 14333, 21000, 27666, 34333, 41000, 47666, 54333],
                C:[t+100 for t in slow], D:[t+3000 for t in slow]}

    def trial(self, evidence, source=C, bpm=72., matches=None):
        return spectral_layer_veto(BOARD,evidence,{"source":None if source is None else list(source),
                                                  "bpm":bpm,"route":"base"},
                                   frames=self.matches() if matches is None else matches,rate=16000)

    def test_sustained_distinct_layers_veto_other_view_without_substitution(self):
        e=self.evidence(); original=copy.deepcopy(e)
        result=self.trial(e)
        self.assertEqual(result["reason"],"independent_sustained_layers")
        self.assertEqual(result["decision"],{"source":None,"bpm":None,"route":"spectral_layer_veto"})
        self.assertEqual(result["witness"]["source"],list(C))
        self.assertEqual(e,original)
        self.assertEqual(result["witness"]["edges"][0]["source_links"][0]["endpoint"],list(A))

    def test_unrelated_or_subset_or_same_view_alias_is_not_source_link(self):
        for changed in ([t+3000 for t in self.matches()[A]], self.matches()[C][:2]):
            m=self.matches();m[C]=changed
            self.assertEqual(self.trial(self.evidence(),matches=m)["reason"],"unlinked_sustained_layers")
        m=self.matches();m[D]=m[A][:]
        self.assertEqual(self.trial(self.evidence(),source=D,matches=m)["decision"]["source"],list(D))
        self.assertIsNone(self.trial(self.evidence(),source=A)["decision"]["source"])

    def test_missing_frame_source_fails_closed(self):
        m=self.matches();del m[A]
        with self.assertRaises(ValueError): self.trial(self.evidence(),matches=m)

    def test_complete_frame_ledger_and_raw_cross_binding(self):
        matches=self.matches()
        rows=[]
        events={}
        for view in range(8):
            events[view]=sorted({t for k,v in matches.items() if k[0]==view for t in v})
            e=events[view]
            rows.append(" ".join(map(str,["SPECTRAL_VIEW",view,len(e),*e])))
            for k,v in matches.items():
                if k[0]==view:
                    rows.append(" ".join(map(str,["SPECTRAL_MATCH",*k,len(v),*v])))
        raw=["ACTIVE_EVENT "+str(t) for t in events[4]]
        raw += [" ".join(map(str,["ACTIVE_SOURCE",*k[1:],BOARD[k],0,0,0,len(v),*v]))
                for k,v in matches.items() if k[0]==4]
        text="\n".join(["CANDIDATE 0 1 1 72",*rows,"PREFERENCE NONE"])
        clean, extracted=split_spectral_frames(text)
        self.assertEqual(clean,"CANDIDATE 0 1 1 72\nPREFERENCE NONE")
        self.assertEqual(extracted,rows)
        admit=lambda r,a=raw: admit_spectral_frames(r,BOARD,self.evidence(),a,frames=384000)
        self.assertEqual(admit(rows),matches)
        views = {}
        def unbroken(clock):
            return admit_spectral_frames(rows, BOARD, {"active_regions": 0}, ["ACTIVE_HEADER"],
                                         frames=384000, preview_clock=clock, views=views)
        with self.assertRaises(ValueError): unbroken(events[4][1:])
        self.assertEqual(views, {})
        self.assertEqual(unbroken(events[4]), matches)
        self.assertEqual(views[4], events[4])
        for bad in (rows[:-1],[],rows+[rows[-1]]):
            with self.assertRaises(ValueError): admit(bad)
        with self.assertRaises(ValueError): admit(rows,raw[1:])
        foreign=rows[:];i=next(i for i,s in enumerate(foreign) if s.startswith("SPECTRAL_MATCH 0 "))
        foreign[i]=foreign[i].rsplit(" ",1)[0]+" 383999"
        with self.assertRaises(ValueError): admit(foreign)
        with self.assertRaises(ValueError): split_spectral_frames(text+"\n"+rows[-1])

    def test_covered_or_unmeasured_or_transient_layers_preserve_scalar(self):
        for kind in ("covered","unmeasured","transient","not_distinct"):
            with self.subTest(kind=kind):
                e=self.evidence()
                if kind=="covered":
                    e["edges"][0]["cover"]=list(D); e["uncovered"]=0
                elif kind=="unmeasured":
                    e["edges"][0]["regions"][1].update(measured=False,distinct=False)
                elif kind=="transient":
                    e["edges"][0]["regions"][1]["sustained"]=False
                else:
                    e["edges"][0]["regions"][1]["distinct"]=False
                self.assertEqual(self.trial(e)["decision"]["source"],list(C))

    def test_held_or_no_evidence_remains_unchanged(self):
        self.assertEqual(self.trial(self.evidence(),None,None)["reason"],"already_held")
        self.assertEqual(self.trial(None)["decision"]["source"],list(C))

    def test_invalid_source_pcm_region_and_inventory_rejected(self):
        for mut in (lambda e:e.update(pcm_flux_events=0),
                    lambda e:e.update(uncovered=0),
                    lambda e:e["edges"][0].update(a=[4,32769,99]),
                    lambda e:e["edges"][0]["regions"].pop(),
                    lambda e:e["edges"][0]["regions"][0].update(measured=False),
                    lambda e:e["edges"][0]["regions"][0].update(joint_frames=0)):
            e=self.evidence();mut(e)
            with self.assertRaises(ValueError): self.trial(e)
        with self.assertRaises(ValueError): self.trial(self.evidence(),bpm=144.)


if __name__=="__main__":
    unittest.main()
