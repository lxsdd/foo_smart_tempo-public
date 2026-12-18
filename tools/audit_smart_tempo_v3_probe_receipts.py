#!/usr/bin/env python3
"""Validate isolated native v3 host receipts against frozen synthetic inputs.

This structural audit consumes no reference labels and never selects a tempo.
It is not a Legacy comparison, accuracy score, or native-host execution claim.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

PINNED_ENGINE_SHA = "782e3e3ed9c4722cc15e3c671950400801316eb5"
PINNED_FRONTEND_ARM = "R01_REFINED_CLOCK"
ARCHITECTURES = {"x86", "x64"}
STATUSES = {"stable_research", "variable_research", "ambiguous", "partial", "insufficient"}


class ReceiptError(ValueError):
    pass


def _number(value, label, *, integer=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ReceiptError(f"{label}: finite numeric value required")
    if value < 0 or (integer and not isinstance(value, int)):
        raise ReceiptError(f"{label}: nonnegative {'integer' if integer else 'number'} required")
    return value


def validate_runtime(runtime, label):
    if not isinstance(runtime, dict) or set(runtime) != {"cpu_ms", "wall_ms", "rss_bytes", "decode_frames"}:
        raise ReceiptError(f"{label}: complete runtime record required")
    for key in ("cpu_ms", "wall_ms", "rss_bytes", "decode_frames"):
        _number(runtime[key], f"{label}.{key}", integer=key in {"rss_bytes", "decode_frames"})
    if runtime["rss_bytes"] <= 0 or runtime["wall_ms"] <= 0:
        raise ReceiptError(f"{label}: positive live-host RSS and wall time required")
    return runtime


def _identity(value, label):
    if (not isinstance(value, list) or len(value) != 2 or
            any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in value)):
        raise ReceiptError(f"{label}: stable two-part source identity required")
    return tuple(value)


def _privacy_walk(value, where="receipt"):
    forbidden = {"path", "filename", "title", "artist", "album", "genre", "url"}
    if isinstance(value, dict):
        bad = forbidden.intersection(k.lower() for k in value if isinstance(k, str))
        if bad:
            raise ReceiptError(f"{where}: private/selection metadata field present")
        for key, child in value.items():
            _privacy_walk(child, f"{where}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _privacy_walk(child, f"{where}[{index}]")


def _validate_board(board, label):
    if not isinstance(board, list):
        raise ReceiptError(f"{label}: candidate board required")
    identities = set()
    for index, candidate in enumerate(board):
        if (not isinstance(candidate, dict) or type(candidate.get("index")) is not int or
                candidate["index"] != index):
            raise ReceiptError(f"{label}: candidate indices must be complete and ordered")
        identity = _identity(candidate.get("id"), f"{label}[{index}].id")
        if identity in identities:
            raise ReceiptError(f"{label}: duplicate candidate source identity")
        identities.add(identity)
        if _number(candidate.get("bpm"), f"{label}[{index}].bpm") <= 0:
            raise ReceiptError(f"{label}[{index}]: positive measured BPM required")
        matched = candidate.get("matched")
        if not isinstance(matched, list) or any(
                isinstance(frame, bool) or not isinstance(frame, int) or frame < 0 for frame in matched):
            raise ReceiptError(f"{label}[{index}].matched: observed frame list required")
        if matched != sorted(set(matched)):
            raise ReceiptError(f"{label}[{index}].matched: frames must be unique and ordered")
    return board


def _validate_events(events, label, frame_count, *, span=None):
    if not isinstance(events, list):
        raise ReceiptError(f"{label}: event list required")
    begin, end = span if span is not None else (0, frame_count)
    previous = -1
    frames = set()
    for event in events:
        if (not isinstance(event, list) or len(event) != 2 or
                type(event[0]) is not int or not begin <= event[0] < end or
                event[0] <= previous):
            raise ReceiptError(f"{label}: invalid observed event frame or order")
        _number(event[1], f"{label}.strength")
        previous = event[0]
        frames.add(previous)
    return frames


def _validate_observed_matches(board, events, label):
    # Reconcile the independently serialized onset board with each measured
    # candidate, including nonselected alternatives. Not acoustic replay:
    # these are consistency checks on actual original-host receipt objects.
    for candidate in board:
        if not all(frame in events for frame in candidate["matched"]):
            raise ReceiptError(f"{label}: unobserved candidate match")


def _span(value, label, frames):
    if (not isinstance(value, list) or len(value) != 2 or
            any(type(x) is not int for x in value) or not 0 <= value[0] < value[1] <= frames):
        raise ReceiptError(f"{label}: invalid frame span")
    return value


def _ordered_views(views, label):
    if (not isinstance(views, list) or len(views) != 8 or
            any(not isinstance(view, dict) or type(view.get("view")) is not int or
                view["view"] != i for i, view in enumerate(views))):
        raise ReceiptError(f"{label}: all eight ordered analysis views required")
    return views


def _window_plan(frames, rate):
    # Independent replay of the actual contiguous capture clock and
    # midpoint ownership in rhythm_tracking.hpp; no labels or BPM inputs.
    length, stride = rate * 6, rate * 3
    if frames < stride:
        return []
    supports = []
    start = 0
    while True:
        end = min(start + length, frames)
        supports.append([start, end])
        if end == frames:
            break
        start = min(start + stride, frames - length)
    centers = [lo + (hi - lo) // 2 for lo, hi in supports]
    return [(support, [max(support[0], (centers[i-1]+centers[i])//2 if i else 0),
                       min(support[1], (centers[i]+centers[i+1])//2 if i+1<len(centers) else frames)])
            for i, support in enumerate(supports)]


def _validate_view_windows(windows, plan, frames, label):
    if not isinstance(windows, list) or len(windows) != len(plan):
        raise ReceiptError(f"{label}: original window plan count mismatch")
    covered = 0
    for i, (window, (expected_support, expected_owned)) in enumerate(zip(windows, plan)):
        at = f"{label}[{i}]"
        if not isinstance(window, dict):
            raise ReceiptError(f"{at}: window object required")
        support = _span(window.get("support"), at + ".support", frames)
        owned = _span(window.get("owned"), at + ".owned", frames)
        if support != expected_support or owned != expected_owned:
            raise ReceiptError(f"{at}: original support/ownership plan mismatch")
        board = _validate_board(window.get("board"), at + ".board")
        observed = _validate_events(window.get("events"), at + ".events", frames, span=support)
        _validate_observed_matches(board, observed, at)
        selected = window.get("selected_index")
        if "selected_index" not in window or (selected is not None and
                (type(selected) is not int or not 0 <= selected < len(board))):
            raise ReceiptError(f"{at}: local selected index outside actual board")
        if selected is not None:
            covered += owned[1] - owned[0]
    return covered

def _replay_tracking_measure(candidate, events, span, rate):
    """Independent arithmetic on the original serialized observations.
    
    Mirrors rhythm_tracking.hpp measure(), not audio feature extraction.
    The tolerance used by the caller covers floating-point math libraries,
    not decision thresholds or BPM tolerance.
    """
    begin, end = span
    period = 60.0 * rate / candidate["bpm"]
    supported = [(frame, weight) for frame, weight in events if begin <= frame < end]
    matched = candidate["matched"]
    n, m = len(supported), len(matched)
    total = sum(weight for _, weight in supported)
    zero = dict.fromkeys(("occupancy", "event_fraction", "phase_coherence", "fourier", "score"), 0.0)
    if m < 3 or not n or total <= 0:
        return zero
    def phase(frame):
        return 2 * math.pi * math.fmod(float(frame - begin), period) / period
    weighted = sum(complex(math.cos(phase(frame)), math.sin(phase(frame))) * weight
                   for frame, weight in supported)
    unit = sum(complex(math.cos(phase(frame)), math.sin(phase(frame))) for frame in matched)
    occupancy = min(1.0, m / max(1.0, (end - begin) / period))
    fraction = m / n
    coherence = min(1.0, abs(unit) / m)
    return {"occupancy": occupancy, "event_fraction": fraction, "phase_coherence": coherence,
            "fourier": min(1.0, abs(weighted) / total),
            "score": math.sqrt(occupancy * fraction) * coherence}


def _tracking_close(a, b):
    return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-10)


def _replay_selected_segments(windows, rate):
    """Reconstruct owned beat segments from original local boards.
    Replay rhythm_tracking.hpp continuity and interval rules, not audio
    extraction or optimal-path selection. Never interpolate beat frames.
    """
    segments, current = [], []
    def flush():
        if len(current) >= 2:
            segments.append(current[:])
        current.clear()

    def coherent(previous, window):
        ai, bi = previous["selected_index"], window["selected_index"]
        if ai is None or bi is None or previous["owned"][1] != window["owned"][0]:
            return False
        a, b = previous["board"][ai], window["board"][bi]
        lo = max(previous["support"][0], window["support"][0])
        hi = min(previous["support"][1], window["support"][1])
        if lo >= hi or abs(math.log(a["bpm"] / b["bpm"])) > .04:
            return False
        aa = [f for f in a["matched"] if lo <= f < hi]
        bb = [f for f in b["matched"] if lo <= f < hi]
        tolerance = int(min(.025 * rate, .10 * 60. * rate / max(a["bpm"], b["bpm"])))
        i = j = shared = 0
        while i < len(aa) and j < len(bb):
            if abs(aa[i] - bb[j]) <= tolerance:
                shared += 1
                i += 1
                j += 1
            elif aa[i] < bb[j]:
                i += 1
            else:
                j += 1
        return min(len(aa), len(bb)) >= 2 and shared >= .7 * max(len(aa), len(bb))

    for i, window in enumerate(windows):
        ix = window["selected_index"]
        if ix is None:
            flush()
            continue
        if i and not coherent(windows[i-1], window):
            flush()
        candidate = window["board"][ix]
        expected = 60. * rate / candidate["bpm"]
        for beat in candidate["matched"]:
            if not window["owned"][0] <= beat < window["owned"][1]:
                continue
            if current:
                interval = beat - current[-1]
                if interval <= 0:
                    raise ReceiptError("nonmonotonic selected beat replay")
                if interval < .65 * expected or interval > 1.35 * expected:
                    flush()
            current.append(beat)
    flush()
    return segments



def _replay_region_intervals(windows, segments, rate):
    """Recover interval witnesses only from the admitted raw full-view track."""
    owners = {}
    for w in windows:
        if w["selected_index"] is None:
            continue
        p = w["board"][w["selected_index"]]
        for frame in p["matched"]:
            if w["owned"][0] <= frame < w["owned"][1]:
                if frame in owners:
                    raise ReceiptError("duplicate owned tempo interval endpoint")
                owners[frame] = p
    intervals = []
    for seg in segments:
        for first, last in zip(seg, seg[1:]):
            a, b = owners[first], owners[last]
            if abs(math.log(a["bpm"] / b["bpm"])) > .04:
                continue
            if any(abs((last-first)/(60.*rate/p["bpm"])-1.) > .10 for p in (a, b)):
                continue
            intervals.append({"first_source": a["id"], "last_source": b["id"],
                              "first_candidate_bpm": a["bpm"], "last_candidate_bpm": b["bpm"],
                              "frames": [first, last]})
    return intervals


def _replay_tempo_regions(intervals, rate):
    """Independent post-capture replay, not an engine input or scalar choice."""
    ranges = []
    start = 0
    lo = hi = None
    for i, x in enumerate(intervals):
        a, b = sorted((x["first_candidate_bpm"], x["last_candidate_bpm"]))
        if i and (x["frames"][0] != intervals[i-1]["frames"][1] or
                  math.log(max(hi, b)/min(lo, a)) > .04):
            ranges.append((start, i, lo, hi))
            start, lo, hi = i, None, None
        lo = a if lo is None else min(lo, a)
        hi = b if hi is None else max(hi, b)
    if intervals:
        ranges.append((start, len(intervals), lo, hi))
    out = []
    for start, end, lo, hi in ranges:
        if end-start < 2:
            continue
        first, last = intervals[start]["frames"][0], intervals[end-1]["frames"][1]
        observed = 60.*rate*(end-start)/(last-first)
        candidates = ((abs(math.log(intervals[i][f"{side}_candidate_bpm"]/observed)), i, side)
                      for i in range(start, end) for side in ("first", "last"))
        _, ix, endpoint = min(candidates)
        source = intervals[ix]
        out.append({"observed_span": [first, last], "interval_range": [start, end],
                    "source_interval": ix, "source_endpoint": endpoint,
                    "source": source[f"{endpoint}_source"],
                    "candidate_bpm": source[f"{endpoint}_candidate_bpm"],
                    "observed_rate_bpm": observed, "candidate_range": [lo, hi]})
    return out



def _replay_region_edges(regions, events, rate):
    """Recover only adjacent observed support. Never extend the region board itself."""
    frames = [event[0] for event in events]
    positions = {frame: i for i, frame in enumerate(frames)}
    def distinct(a,b):
        ratio=max(a,b)/min(a,b)
        return math.log(ratio)>.15 and all(abs(math.log(ratio/n))>.015 for n in (2,3,4))
    out=[]
    for i,region in enumerate(regions):
        start,end=region["observed_span"]
        bpm=region["candidate_bpm"]
        period=60.*rate/bpm
        row={"region_index":i,"left_frames":[],"right_frames":[]}
        for step,anchor,key in ((-1,start,"left_frames"),(1,end,"right_frames")):
            neighbor=i+step
            if 0<=neighbor<len(regions):
                adjacent=regions[neighbor]
                if not distinct(bpm,adjacent["candidate_bpm"]):
                    continue
                bound=adjacent["observed_span"][1 if step<0 else 0]
            else:
                bound=None
            ix=positions.get(anchor)
            if ix is None:
                continue
            for _ in range(2):
                j=ix+step
                if not 0<=j<len(frames):
                    break
                frame=frames[j]
                if bound is not None and (frame-bound)*step>0:
                    break
                if abs(abs(frame-frames[ix])/period-1.)>.10:
                    break
                row[key].append(frame)
                ix=j
            if step<0:
                row[key].reverse()
        out.append(row)
    for left,right in zip(out,out[1:]):
        if left["right_frames"] and right["left_frames"] and left["right_frames"][-1]>right["left_frames"][0]:
            left["right_frames"].clear()
            right["left_frames"].clear()
    return out


def _validate_region_edges(section, regions, events, rate, label):
    expected=_replay_region_edges(regions,events,rate)
    actual=section["region_edge_support"]
    if not isinstance(actual,list) or len(actual)!=len(expected):
        raise ReceiptError(f"{label}: region edge count mismatch")
    for a,b in zip(actual,expected):
        if not isinstance(a,dict) or set(a)!=set(b) or type(a["region_index"]) is not int:
            raise ReceiptError(f"{label}: malformed region edge support")
        for key in ("left_frames","right_frames"):
            if not isinstance(a[key],list) or any(type(x) is not int or x<0 for x in a[key]):
                raise ReceiptError(f"{label}: invalid region edge frame")
        if a!=b:
            raise ReceiptError(f"{label}: region edge observed support mismatch")


def _validate_tempo_regions(result, segments, rate, label):
    section = result.get("section_context_evidence")
    view = result["decision_evidence"]["views"][4]
    if not isinstance(section, dict) or set(section) != {
            "schema", "view", "track_status", "intervals", "sections", "tempo_regions", "region_edge_support"} or (
            section["schema"] != "rhythm-section-context-v3" or type(section["view"]) is not int or
            section["view"] != 4 or section["track_status"] != view["status"] or
            not isinstance(section["sections"], list)):
        raise ReceiptError(f"{label}: required v3 tempo region receipt")
    expected = _replay_region_intervals(view["windows"], segments, rate)
    actual = section["intervals"]
    if not isinstance(actual, list) or len(actual) != len(expected):
        raise ReceiptError(f"{label}: tempo region interval count mismatch")
    for a, b in zip(actual, expected):
        if not isinstance(a, dict) or set(a) != set(b):
            raise ReceiptError(f"{label}: malformed tempo region interval")
        for key in ("first_source", "last_source"):
            _identity(a[key], label + ".interval." + key)
        if not isinstance(a["frames"], list) or any(type(x) is not int for x in a["frames"]):
            raise ReceiptError(f"{label}: invalid tempo region frame")
        for key in ("first_candidate_bpm", "last_candidate_bpm"):
            _number(a[key], label + ".interval." + key)
        if a != b:
            raise ReceiptError(f"{label}: tempo region interval source mismatch")
    regions = _replay_tempo_regions(expected, rate)
    actual = section["tempo_regions"]
    if not isinstance(actual, list) or len(actual) != len(regions):
        raise ReceiptError(f"{label}: tempo region count mismatch")
    for a, b in zip(actual, regions):
        if not isinstance(a, dict) or set(a) != set(b):
            raise ReceiptError(f"{label}: malformed tempo region")
        for key in ("observed_span", "interval_range"):
            if not isinstance(a[key], list) or any(type(x) is not int for x in a[key]):
                raise ReceiptError(f"{label}: invalid tempo region span or range")
        _identity(a["source"], label + ".region.source")
        _number(a["source_interval"], label + ".region.source_interval", integer=True)
        for key in ("candidate_bpm", "observed_rate_bpm"):
            _number(a[key], label + ".region." + key)
        if not isinstance(a["candidate_range"], list) or len(a["candidate_range"]) != 2:
            raise ReceiptError(f"{label}: malformed tempo region candidate range")
        for value in a["candidate_range"]:
            _number(value, label + ".region.candidate_range")
        if any(a[k] != b[k] for k in b if k != "observed_rate_bpm") or not math.isclose(
                a["observed_rate_bpm"], b["observed_rate_bpm"], rel_tol=1e-12, abs_tol=1e-12):
            raise ReceiptError(f"{label}: tempo region source, extent or measured rate mismatch")
    _validate_region_edges(section, regions, view["events"], rate, label)
    return regions


def _audit_region_pair(left, right, label):
    a, b = (x["section_context_evidence"] for x in (left, right))
    if a["region_edge_support"] != b["region_edge_support"]:
        raise ReceiptError(f"{label}: cross-architecture region edge support mismatch")
    for key, numeric in (("intervals", {"first_candidate_bpm", "last_candidate_bpm"}),
                         ("tempo_regions", {"candidate_bpm", "observed_rate_bpm", "candidate_range"})):
        if len(a[key]) != len(b[key]):
            raise ReceiptError(f"{label}: cross-architecture {key} count mismatch")
        for x, y in zip(a[key], b[key]):
            for field in x:
                if field in numeric:
                    xx, yy = x[field], y[field]
                    values = zip(xx, yy) if isinstance(xx, list) else [(xx, yy)]
                    same = all(abs(i-j) <= .20 for i, j in values)
                else:
                    same = x[field] == y[field]
                if not same:
                    raise ReceiptError(f"{label}: cross-architecture tempo region {field} mismatch")



def _replay_subdivision(board, events, frames, rate):
    """Independent description of observed binary timing; no label or scalar selection."""
    from bisect import bisect_left, bisect_right
    from statistics import median
    clock = [event[0] for event in events]
    rows = []
    for candidate in board:
        bpm = candidate["bpm"]
        beats = candidate["matched"]
        half = bisect_left(beats, frames//2)
        expected = frames*bpm/(120.*rate)
        if len(beats)<9 or min(half,len(beats)-half)<.65*expected:
            continue
        period = 60.*rate/bpm
        mid = beats[0]+(beats[-1]-beats[0])//2
        eligible, multiple, phases = [0,0], [0,0], [[],[]]
        for a,b in zip(beats,beats[1:]):
            if abs((b-a)/period-1.)>.10:
                continue
            h = int(a>=mid)
            eligible[h]+=1
            first,last = bisect_right(clock,a),bisect_left(clock,b)
            if last-first>1:
                multiple[h]+=1
            elif last-first==1:
                phase=(clock[first]-a)/(b-a)
                if .15<=phase<=.85:
                    phases[h].append(phase)
        med = [median(p) if p else None for p in phases]
        predicted = all(len(phases[h])>=4 and len(phases[h])>=.6*eligible[h] for h in (0,1))
        errors = [sum(abs(p-med[1-h]) for p in phases[h])/len(phases[h])
                  if predicted else None for h in (0,1)]
        shape = "unresolved"
        if predicted and abs(med[0]-med[1])<=.04 and max(errors)<=.035:
            for low,high,name in ((.46,.54,"straight_binary"),(.56,.78,"late_binary"),
                                  (.22,.44,"early_binary")):
                if low<=min(med) and max(med)<=high:
                    shape=name
                    break
        if sum(eligible)<.6*frames*bpm/(60.*rate):
            shape="unresolved"
        rows.append({"index":candidate["index"],"source":candidate["id"],"candidate_bpm":bpm,
                     "shape":shape,"halves":[{"eligible":eligible[h],"observed":len(phases[h]),
                     "multiple":multiple[h],"median_phase":med[h],"prediction_error":errors[h]}
                     for h in (0,1)]})
    return rows


def _validate_subdivision(result, frames, rate, label):
    value = result.get("subdivision_evidence")
    if (not isinstance(value,dict) or set(value)!={"schema","view","profiles"} or
            value["schema"]!="rhythm-subdivision-evidence-v1" or type(value["view"]) is not int or
            value["view"]!=4 or not isinstance(value["profiles"],list)):
        raise ReceiptError(f"{label}: required subdivision evidence")
    expected = _replay_subdivision(result["receipt"]["views"][4]["board"],
                 result["decision_evidence"]["views"][4]["events"],frames,rate)
    if len(value["profiles"])!=len(expected):
        raise ReceiptError(f"{label}: subdivision profile count mismatch")
    for a,b in zip(value["profiles"],expected):
        if not isinstance(a,dict) or set(a)!=set(b):
            raise ReceiptError(f"{label}: malformed subdivision profile")
        _identity(a["source"],label+".subdivision.source")
        _number(a["index"],label+".subdivision.index",integer=True)
        _number(a["candidate_bpm"],label+".subdivision.bpm")
        if any(a[k]!=b[k] for k in ("index","source","candidate_bpm","shape")):
            raise ReceiptError(f"{label}: subdivision source or shape mismatch")
        if not isinstance(a["halves"],list) or len(a["halves"])!=2:
            raise ReceiptError(f"{label}: subdivision half count mismatch")
        for x,y in zip(a["halves"],b["halves"]):
            if not isinstance(x,dict) or set(x)!=set(y):
                raise ReceiptError(f"{label}: malformed subdivision half")
            for key in ("eligible","observed","multiple"):
                _number(x[key],label+".subdivision."+key,integer=True)
                if x[key]!=y[key]:
                    raise ReceiptError(f"{label}: subdivision cell count mismatch")
            for key in ("median_phase","prediction_error"):
                if y[key] is None:
                    if x[key] is not None:
                        raise ReceiptError(f"{label}: subdivision missing timing mismatch")
                elif x[key] is None or not _tracking_close(_number(x[key],label+".subdivision."+key),y[key]):
                    raise ReceiptError(f"{label}: subdivision timing mismatch")


def _audit_subdivision_pair(left,right,label):
    a,b=(x["subdivision_evidence"]["profiles"] for x in (left,right))
    if len(a)!=len(b):
        raise ReceiptError(f"{label}: cross-architecture subdivision count mismatch")
    for x,y in zip(a,b):
        if any(x[k]!=y[k] for k in ("index","source","shape")) or abs(x["candidate_bpm"]-y["candidate_bpm"])>.20:
            raise ReceiptError(f"{label}: cross-architecture subdivision identity or shape mismatch")
        for h,j in zip(x["halves"],y["halves"]):
            if any(h[k]!=j[k] for k in ("eligible","observed","multiple")):
                raise ReceiptError(f"{label}: cross-architecture subdivision cell mismatch")
            for key in ("median_phase","prediction_error"):
                if (h[key] is None)!=(j[key] is None) or (h[key] is not None and not _tracking_close(h[key],j[key])):
                    raise ReceiptError(f"{label}: cross-architecture subdivision timing mismatch")


def _replay_interval_stats(segments, frames, rate):
    if not segments:
        return None
    intervals = sorted(float(b - a) for seg in segments for a, b in zip(seg, seg[1:]))
    duration = sum(seg[-1] - seg[0] for seg in segments)
    def quantile(values, q):
        p = q * (len(values)-1)
        i = int(p)
        return values[i] + (values[min(i+1, len(values)-1)] - values[i]) * (p-i)
    med = quantile(intervals, .5)
    deviations = sorted(abs(d / med - 1.) for d in intervals)
    return {"mean_rate_bpm": 60. * rate * len(intervals) / duration,
            "median_interval_bpm": 60. * rate / med,
            "p90_relative_interval_deviation": quantile(deviations, .9),
            "covered_interval_fraction": duration / frames,
            "supported_frames": duration, "interval_count": len(intervals)}


def _replay_noninteger_relations(board, events, frames, rate, *, full_ledger=False):
    """Reconstruct the original noninteger pulse relation guard.

    Called only after the earlier tracking gates have passed. A pair
    explained by a third eligible pulse does not establish two independent
    rhythms. All matches are observed frames, never interpolated beats.
    """
    eligible = []
    for row in board:
        measure = _replay_tracking_measure(row, events, [0, frames], rate)
        if (measure["occupancy"] >= .75 and measure["phase_coherence"] >= .8
                and measure["event_fraction"] >= .20):
            eligible.append((row, set(row["matched"])))
    relations = []
    for a, ma in eligible:
        for b, mb in eligible:
            if a["bpm"] <= b["bpm"]:
                continue
            ratio = a["bpm"] / b["bpm"]
            best, fraction = .015, None
            for n in range(3, 6):
                for den in range(2, n):
                    if math.gcd(n, den) != 1:
                        continue
                    delta = abs(math.log(ratio / (n / den)))
                    if delta < best:
                        best, fraction = delta, (n, den)
            if fraction is None:
                continue
            union = ma | mb
            covering = next(((row["id"],len(union & mc)/len(union)) for row,mc in eligible
                             if row is not a and row is not b and len(mc)>=max(len(ma),len(mb))
                             and len(union & mc)/len(union)>=.90),None)
            if covering is not None and not full_ledger:
                continue
            common = len(ma & mb)
            ea, eb = 1. - common / len(ma), 1. - common / len(mb)
            if ea >= .35 and eb >= .35:
                if full_ledger:
                    relations.append({"source_a":a["id"],"source_b":b["id"],"numerator":fraction[0],
                                      "denominator":fraction[1],"exclusive_a":ea,"exclusive_b":eb,
                                      "covering_source":covering[0] if covering else None,
                                      "covering_fraction":covering[1] if covering else None})
                else:
                    relations.append({"a": a["id"], "b": b["id"], "numerator": fraction[0],
                                      "denominator": fraction[1], "exclusive_a": ea, "exclusive_b": eb})
    return relations



def _replay_layer_spectrum(a,b,spectral,frames):
    """Class-balanced cross-half spectral test, independent of engine code.
    Inputs are admitted observed flux vectors, not reconstructed FFTs."""
    groups=[[[],[]],[[],[]]]
    ma,mb=set(a["matched"]),set(b["matched"])
    for frame,*flux in spectral:
        if (frame in ma)==(frame in mb):
            continue
        peak=max(flux)
        if peak<=1e-12:
            continue
        scaled=[f/peak for f in flux]
        total=sum(scaled)
        groups[int(frame>=frames//2)][int(frame in mb)].append([x/total for x in scaled])
    counts=[[len(g) for g in half] for half in groups]
    halves=[{"exclusive_counts":c,"centroid_distance":None,"opposite_half_recall":None} for c in counts]
    measured=all(n>=4 for c in counts for n in c)
    distinct=False
    if measured:
        means=[[[sum(col)/len(g) for col in zip(*g)] for g in half] for half in groups]
        def distance(x,y):
            return .5*sum(abs(i-j) for i,j in zip(x,y))
        for h in (0,1):
            halves[h]["centroid_distance"]=distance(*means[h])
            halves[h]["opposite_half_recall"]=[
                sum(distance(x,means[1-h][c])+1e-12<distance(x,means[1-h][1-c]) for x in groups[h][c])/counts[h][c]
                for c in (0,1)]
        distinct=all(h["centroid_distance"]>=.20 and min(h["opposite_half_recall"])>=.80 for h in halves)
    return measured,distinct,halves


def _replay_relation_windows(a,b,frames,rate):
    ma,mb=set(a["matched"]),set(b["matched"])
    out=[]
    start=0
    while start<frames:
        end=frames if frames-start<9*rate else start+6*rate
        aa={t for t in ma if start<=t<end}
        bb={t for t in mb if start<=t<end}
        shared=len(aa&bb)
        def supports(n,bpm):
            return n>=3 and n>=.65*(end-start)*bpm/(60.*rate) and 1.-shared/n>=.35
        out.append({"span":[start,end],"matched_a":len(aa),"matched_b":len(bb),"shared":shared,
                    "supported_a":supports(len(aa),a["bpm"]),"supported_b":supports(len(bb),b["bpm"])})
        start=end
    return out


def _replay_raw_relation_view(board,events,frames,rate,view,spectral=None):
    rows=_replay_noninteger_relations(board,events,frames,rate,full_ledger=True)
    by_id={tuple(p["id"]):p for p in board}
    for row in rows:
        a,b=(by_id[tuple(row[k])] for k in ("source_a","source_b"))
        windows=_replay_relation_windows(a,b,frames,rate)
        row["windows"]=windows
        if view==4:
            measured,distinct,halves=_replay_layer_spectrum(a,b,spectral,frames)
            support=sum(w["span"][1]-w["span"][0] for w in windows if w["supported_a"] and w["supported_b"])
            covered=row["covering_source"] is not None
            sustained=support>=.65*frames
            name=("covered_grid_distinct_spectral_layers" if covered else "sustained_distinct_spectral_layers") if sustained and distinct else (
                "covered_grid" if covered else "joint_pulses_unresolved_spectrum" if sustained else "localized_or_unresolved")
            row["spectral_layer"]={"classification":name,"co_supported_frames":support,"measured":measured,"halves":halves}
    out={"view":view,"pairs":rows}
    if view==4:
        out["spectral_events"]=spectral
    return out


def _relation_equal(actual,expected):
    # Exact types for booleans, counts and frame/source indices; a narrow
    # floating tolerance for original numeric library computations only.
    if isinstance(expected,dict):
        return isinstance(actual,dict) and set(actual)==set(expected) and all(_relation_equal(actual[k],v) for k,v in expected.items())
    if isinstance(expected,list):
        return isinstance(actual,list) and len(actual)==len(expected) and all(_relation_equal(a,b) for a,b in zip(actual,expected))
    if type(expected) is float:
        return type(actual) in (float,int) and math.isfinite(actual) and _tracking_close(actual,expected)
    return type(actual) is type(expected) and actual==expected


def _validate_raw_relations(result,frames,rate,label):
    receipt=result.get("noninteger_relation_evidence")
    if (not isinstance(receipt,dict) or set(receipt)!={"schema","views"} or
        receipt["schema"]!="rhythm-noninteger-relations-v2" or
        not isinstance(receipt["views"],list) or len(receipt["views"])!=4):
        raise ReceiptError(f"{label}: required raw relation v2 receipt")
    for vi,row in enumerate(receipt["views"],4):
        if not isinstance(row,dict) or type(row.get("view")) is not int or row["view"]!=vi:
            raise ReceiptError(f"{label}: raw relation view order mismatch")
        events=result["decision_evidence"]["views"][vi]["events"]
        board=result["receipt"]["views"][vi]["board"]
        spectral=None
        if vi==4:
            spectral=row.get("spectral_events")
            if not isinstance(spectral,list) or len(spectral)!=len(events):
                raise ReceiptError(f"{label}: spectral event count mismatch")
            for s,e in zip(spectral,events):
                if not isinstance(s,list) or len(s)!=7 or type(s[0]) is not int or s[0]!=e[0]:
                    raise ReceiptError(f"{label}: spectral event frame mismatch")
                for f in s[1:]:
                    _number(f,label+".spectral_flux")
        expected=_replay_raw_relation_view(board,events,frames,rate,vi,spectral)
        if not _relation_equal(row,expected):
            raise ReceiptError(f"{label}: raw relation or spectral layer replay mismatch")


def _audit_raw_relation_pair(left,right,label):
    a,b=(x["noninteger_relation_evidence"] for x in (left,right))
    # Includes the original six-band flux observations as well as classifier
    # outputs. Exact frame/identity parity, numeric library tolerance only.
    def normalize(row):
        import copy
        row=copy.deepcopy(row)
        for v in row["views"]:
            if v["view"]==4:
                v["spectral_events"]=[[s[0],*(float(f) for f in s[1:])] for s in v["spectral_events"]]
            for p in v["pairs"]:
                for k in ("exclusive_a","exclusive_b","covering_fraction"):
                    if p[k] is not None:
                        p[k]=float(p[k])
                if v["view"]==4:
                    for h in p["spectral_layer"]["halves"]:
                        if h["centroid_distance"] is not None:
                            h["centroid_distance"]=float(h["centroid_distance"])
                            h["opposite_half_recall"]=list(map(float,h["opposite_half_recall"]))
        return row
    if not _relation_equal(normalize(a),normalize(b)):
        raise ReceiptError(f"{label}: cross-architecture raw relation or spectral layer mismatch")


def _replay_path_objectives(windows, measures, rate):
    """Bound the optimum of the original tracking path from actual local boards.

    Each layer contains a gap and its eligible measured candidates. Keep the
    best cumulative objective at each node, including the original costs of
    tempo changes and gaps. A reported selected node inside the numerical
    admission boundary is included; other boundary-uncertain nodes are not
    required. This conservative lower bound avoids treating floating-point
    roundoff as an engine defect. Exact tie ordering is not independently
    certified; the native architecture-pair check binds the actual indices.
    """
    def transition(a, b):
        if a is None and b is None:
            return 0.
        if a is None or b is None:
            return .04
        distance = abs(math.log(a / b))
        return .10 * min(2., distance) + (0. if distance <= .15 else .08)

    frontier = []
    actual = 0.
    previous = None
    for window, scores in zip(windows, measures):
        ix = window["selected_index"]
        weight = (window["owned"][1] - window["owned"][0]) / (3. * rate)
        nodes = [(None, 0.)]
        chosen = (None, 0.)
        for row, evidence in zip(window["board"], scores):
            score = evidence["score"]
            node = (row["bpm"], weight * (score - .58))
            if score >= .58 + 1e-10 or row["index"] == ix:
                nodes.append(node)
            if row["index"] == ix:
                chosen = node
        bpm, emission = chosen
        actual += emission - (transition(previous, bpm) if frontier else 0.)
        previous = bpm
        frontier = [(b, max(p + e - transition(a, b) for a, p in frontier)
                     if frontier else e) for b, e in nodes]
    return (max((value for _, value in frontier), default=0.), actual)


def _validate_tracking_diagnostics(view, evidence, covered, frames, rate, label):
    d = evidence.get("tracking_diagnostics")
    if not isinstance(d, dict) or set(d) != {
            "schema", "gate", "selected_coverage", "stats", "considered_global",
            "alternative_sources", "relations"} or d["schema"] != "rhythm-tracking-gate-v1":
        raise ReceiptError(f"{label}: tracking diagnostics envelope required")
    coverage = _number(d["selected_coverage"], label + ".selected_coverage")
    if coverage != covered / frames:
        raise ReceiptError(f"{label}: tracking coverage differs from selected windows")
    windows = evidence["windows"]
    selected_bpms = []
    alternatives = set()
    required_alternatives = set()
    measures = [[_replay_tracking_measure(row, window["events"], window["support"], rate)
                 for row in window["board"]] for window in windows]
    for window, measured in zip(windows, measures):
        ix = window["selected_index"]
        scores = window.get("selected_evidence")
        if "selected_evidence" not in window:
            raise ReceiptError(f"{label}: local tracking evidence missing")
        if ix is None:
            if scores is not None:
                raise ReceiptError(f"{label}: unselected window has tracking evidence")
            continue
        if not isinstance(scores, dict) or set(scores) != {
                "occupancy", "event_fraction", "phase_coherence", "fourier", "score"}:
            raise ReceiptError(f"{label}: local tracking evidence malformed")
        for key, value in scores.items():
            if _number(value, label + "." + key) > 1:
                raise ReceiptError(f"{label}: local tracking score outside unit range")
        expected_score = math.sqrt(scores["occupancy"] * scores["event_fraction"]) * scores["phase_coherence"]
        if not math.isclose(scores["score"], expected_score, rel_tol=1e-12, abs_tol=1e-12):
            raise ReceiptError(f"{label}: local tracking score inconsistent")
        candidate = window["board"][ix]
        actual = measured[ix]
        if any(not _tracking_close(scores[key], actual[key]) for key in actual):
            raise ReceiptError(f"{label}: local tracking evidence differs from observed events")
        if actual["score"] < .58 and not _tracking_close(actual["score"], .58):
            raise ReceiptError(f"{label}: selected local source below original admission gate")
        selected_bpms.append(candidate["bpm"])
        # Preserve the actual list membership contract; replay the score
        # qualification of reported alternatives with numerical tolerance.
        for row in window["board"]:
            if row["index"] == ix:
                continue
            other = measured[row["index"]]["score"]
            distance = abs(math.log(row["bpm"] / candidate["bpm"]))
            # Separate definite eligibility from roundoff at the original
            # three predicates. A candidate outside the numerical boundary
            # band must not disappear from the reported ambiguity ledger.
            if (other >= .58 - 1e-10 and other >= actual["score"] - .08 - 1e-10
                    and distance > .08 - 1e-10):
                alternatives.add(tuple(row["id"]))
            if (other >= .58 + 1e-10 and other >= actual["score"] - .08 + 1e-10
                    and distance > .08 + 1e-10):
                required_alternatives.add(tuple(row["id"]))
    stats = d["stats"]
    if stats is not None:
        if not isinstance(stats, dict) or set(stats) != {
                "mean_rate_bpm", "median_interval_bpm", "p90_relative_interval_deviation",
                "covered_interval_fraction", "supported_frames", "interval_count"}:
            raise ReceiptError(f"{label}: tracking stats malformed")
        for key, value in stats.items():
            _number(value, label + "." + key, integer=key in {"supported_frames", "interval_count"})
        if not 0 <= stats["covered_interval_fraction"] <= 1 or stats["supported_frames"] > frames:
            raise ReceiptError(f"{label}: tracking stats outside decoded support")
    reconstructed = _replay_selected_segments(windows, rate)
    expected_stats = _replay_interval_stats(reconstructed, frames, rate)
    if (stats is None) != (expected_stats is None):
        raise ReceiptError(f"{label}: interval stats presence differs from selected beat replay")
    if stats is not None:
        for key, value in expected_stats.items():
            same = stats[key] == value if key in {"supported_frames", "interval_count"} else _tracking_close(stats[key], value)
            if not same:
                raise ReceiptError(f"{label}: interval stats differ from selected beat replay: {key}")
    alt = d["alternative_sources"]
    if not isinstance(alt, list):
        raise ReceiptError(f"{label}: alternative tracking source ledger malformed")
    reported = [_identity(x, label) for x in alt]
    if any(x not in alternatives for x in reported):
        raise ReceiptError(f"{label}: alternative tracking source outside local boards")
    if len(reported) != len(set(reported)):
        raise ReceiptError(f"{label}: duplicate alternative tracking source")
    if not required_alternatives.issubset(reported):
        raise ReceiptError(f"{label}: missing measured alternative tracking source")
    rel = d["relations"]
    global_ids = {tuple(x["id"]) for x in view["board"]}
    if not isinstance(rel, list):
        raise ReceiptError(f"{label}: tracking relations malformed")
    for row in rel:
        if not isinstance(row, dict) or set(row) != {"a", "b", "numerator", "denominator", "exclusive_a", "exclusive_b"}:
            raise ReceiptError(f"{label}: tracking relation malformed")
        if (_identity(row["a"], label) not in global_ids or _identity(row["b"], label) not in global_ids or row["a"] == row["b"] or
                any(_number(row[k], label, integer=True) <= 0 for k in ("numerator", "denominator")) or
                any(_number(row[k], label) > 1 for k in ("exclusive_a", "exclusive_b"))):
            raise ReceiptError(f"{label}: tracking relation outside original board")
    considered = d["considered_global"]
    if considered is not None:
        if not isinstance(considered, dict) or set(considered) != {"index", "id", "bpm", "score"}:
            raise ReceiptError(f"{label}: considered global source malformed")
        ix = considered["index"]
        if (type(ix) is not int or not 0 <= ix < len(view["board"]) or
                considered["id"] != view["board"][ix]["id"] or considered["bpm"] != view["board"][ix]["bpm"] or
                not 0 < _number(considered["score"], label + ".global_score") <= 1):
            raise ReceiptError(f"{label}: considered global source mismatch")
    # Replay the original early-exit order using observed diagnostic fields.
    # This is structural consistency, not independent acoustic reconstruction.
    if not windows:
        gate, status = "no_windows", "insufficient"
    elif stats is None:
        gate, status = "no_observed_intervals", "insufficient"
    elif coverage < .5:
        gate, status = "insufficient_selected_coverage", "insufficient"
    elif alt:
        gate, status = "competitive_local_sources", "ambiguous"
    elif coverage < .95:
        gate, status = "partial_selected_coverage", "partial"
    elif stats["covered_interval_fraction"] < .5:
        gate, status = "partial_interval_coverage", "partial"
    elif not selected_bpms:
        raise ReceiptError(f"{label}: tracking stats without local source")
    elif abs(math.log(min(selected_bpms) / max(selected_bpms))) > .04:
        gate, status = "local_tempo_variation", "variable_research"
    else:
        expected_relations = _replay_noninteger_relations(view["board"], evidence["events"], frames, rate)
        if len(rel) != len(expected_relations):
            raise ReceiptError(f"{label}: measured noninteger relation ledger count mismatch")
        for actual, expected in zip(rel, expected_relations):
            if (any(actual[k] != expected[k] for k in ("a", "b", "numerator", "denominator"))
                    or any(not _tracking_close(actual[k], expected[k])
                           for k in ("exclusive_a", "exclusive_b"))):
                raise ReceiptError(f"{label}: measured noninteger relation witness mismatch")
        if expected_relations:
            gate, status = "noninteger_relations", "ambiguous"
        elif considered is not None and considered["score"] >= .65:
            gate, status = "stable_global_source", "stable_research"
        else:
            gate, status = "global_source_unqualified", "partial"
    if d["gate"] != gate or evidence["status"] != status:
        raise ReceiptError(f"{label}: first decisive tracking gate mismatch")
    if considered is not None and gate not in {"stable_global_source", "global_source_unqualified"}:
        raise ReceiptError(f"{label}: global consideration before decisive gate")
    if gate in {"stable_global_source", "global_source_unqualified"}:
        center = (min(selected_bpms) + max(selected_bpms)) / 2
        eligible = [(row, _replay_tracking_measure(row, evidence["events"], [0, frames], rate)["score"])
                    for row in view["board"] if abs(math.log(row["bpm"] / center)) <= .04]
        best = max((value for _, value in eligible), default=0.0)
        if considered is None:
            if best > 1e-10:
                raise ReceiptError(f"{label}: missing considered global source")
        else:
            actual = next((value for row, value in eligible if row["index"] == considered["index"]), None)
            if actual is None or not _tracking_close(considered["score"], actual):
                raise ReceiptError(f"{label}: global tracking score differs from observed events")
            if not _tracking_close(actual, best):
                raise ReceiptError(f"{label}: considered global source not best measured candidate")
    if rel and gate not in {"noninteger_relations"}:
        raise ReceiptError(f"{label}: relations before decisive gate")
    if status == "stable_research" and view["selected_index"] != considered["index"]:
        raise ReceiptError(f"{label}: stable global source differs from selected index")
    optimum, observed = _replay_path_objectives(windows, measures, rate)
    if optimum - observed > max(1, len(windows)) * 1e-10:
        raise ReceiptError(f"{label}: selected local rhythm path is suboptimal under measured objective")
    return reconstructed


def _match_count(a,b,tol):
    i=j=n=0
    while i<len(a) and j<len(b):
        if abs(a[i]-b[j])<=tol:
            i+=1;j+=1;n+=1
        elif a[i]<b[j]:
            i+=1
        else:
            j+=1
    return n

def _near_ratio(a,b,tol):
    return abs(math.log(a/b))<=tol

def _sustained(p,frames,rate):
    left=sum(t<frames//2 for t in p["matched"])
    expected=frames*p["bpm"]/(120.*rate)
    return min(left,len(p["matched"])-left)>=.65*expected

def _phase_aligned(a,b,rate):
    if not _near_ratio(a["bpm"],b["bpm"],.008) or not a["matched"] or not b["matched"]:
        return False
    tol=int(min(.025*rate,.10*60.*rate/max(a["bpm"],b["bpm"])))
    return _match_count(a["matched"],b["matched"],tol)>=.70*min(len(a["matched"]),len(b["matched"]))

def _spectral_witness(result,frames,rate,label):
    # The raw relation ledger has already been independently replayed.
    # Check the precise rejected object and the first qualifying raw cover.
    if "spectral_cover_conflict_evidence" not in result:
        raise ReceiptError(label+": missing spectral cover evidence")
    w=result["spectral_cover_conflict_evidence"]
    if result["reason"]!="spectral_cover_grid_conflict":
        if w is not None:
            raise ReceiptError(label+": unrelated spectral cover evidence")
        return None
    if (result["source"] is not None or result["status"]!="ambiguous" or
        not isinstance(w,dict) or set(w)!={"schema","proposed_view","proposed_source","raw_view","source_a","source_b","covering_source"} or
        w["schema"]!="rhythm-spectral-cover-conflict-v1" or type(w["raw_view"]) is not int or w["raw_view"]!=4 or
        type(w["proposed_view"]) is not int or not 0<=w["proposed_view"]<4):
        raise ReceiptError(label+": spectral cover gate")
    views=result["receipt"]["views"]
    v=views[w["proposed_view"]]
    if v["selected_index"] is None:
        raise ReceiptError(label+": missing proposed selected object")
    fast=v["board"][v["selected_index"]]
    if _identity(w["proposed_source"],label)!=tuple(fast["id"]):
        raise ReceiptError(label+": rejected source substitution")
    for k in ("source_a","source_b","covering_source"):
        _identity(w[k],label+"."+k)
    board={tuple(p["id"]):p for p in views[4]["board"]}
    tol=int(min(.025*rate,.10*60.*rate/fast["bpm"]))
    expected=None
    for row in result["noninteger_relation_evidence"]["views"][0]["pairs"]:
        if row["covering_source"] is None:
            continue
        a,b,c=(board[tuple(row[k])] for k in ("source_a","source_b","covering_source"))
        if (not _near_ratio(c["bpm"]/a["bpm"],row["denominator"],.015) or
            not _near_ratio(c["bpm"]/b["bpm"],row["numerator"],.015) or
            not _phase_aligned(fast,c,rate) or
            _match_count(fast["matched"],c["matched"],tol)<.85*max(len(fast["matched"]),len(c["matched"])) or
            not all(_sustained(p,frames,rate) for p in (a,b,c))):
            continue
        if row["spectral_layer"]["classification"]=="covered_grid_distinct_spectral_layers":
            expected=[row[k] for k in ("source_a","source_b","covering_source")]
            break
    if expected!=[w[k] for k in ("source_a","source_b","covering_source")]:
        raise ReceiptError(label+": spectral cover witness replay mismatch")
    return fast

def _replay_tactus(result,fast,frames,rate,label):
    if "tactus_phase_evidence" not in result:
        raise ReceiptError(label+": missing metric phase evidence")
    a=result["tactus_phase_evidence"]
    if fast is None:
        if a is not None:
            raise ReceiptError(label+": unrelated metric phase evidence")
        return
    w=result["spectral_cover_conflict_evidence"]
    if (not isinstance(a,dict) or set(a)!={"schema","rejected_view","rejected_source","pairs","preference"} or
        a["schema"]!="rhythm-tactus-phase-v1" or type(a["rejected_view"]) is not int or
        a["rejected_view"]!=w["proposed_view"] or _identity(a["rejected_source"],label)!=tuple(fast["id"])):
        raise ReceiptError(label+": metric phase assessment identity")
    pairs=a["pairs"]
    matched=fast["matched"]
    if not isinstance(pairs,list) or len(pairs)>len(matched)//2 or (pairs and len(matched)<24):
        raise ReceiptError(label+": metric phase pair budget")
    m=set(matched)
    period=60.*rate/fast["bpm"]
    halves=[[],[]]
    previous=-1
    for row in pairs:
        if not isinstance(row,list) or len(row)!=4:
            raise ReceiptError(label+": metric phase pair shape")
        t,u,x,y=row
        if (type(t) is not int or type(u) is not int or not previous<t<u<frames or t<0 or
            t not in m or u not in m or (t<frames//2)!=(u<frames//2)):
            raise ReceiptError(label+": metric phase pair frame identity")
        x,y=(_number(v,label+".rms") for v in (x,y))
        if max(x,y)<=1e-12:
            raise ReceiptError(label+": absent metric energy")
        p,q=(t-matched[0])/period,(u-matched[0])/period
        cp,cq=math.floor(p+.5),math.floor(q+.5)
        if p>3600000 or q>3600000 or cp%2 or cq!=cp+1 or abs(p-cp)>.20 or abs(q-cq)>.20:
            raise ReceiptError(label+": metric phase grid adjacency")
        halves[int(t>=frames//2)].append((t,u,x,y))
        previous=u
    phase=[];metrics=[];events=[]
    for rows in halves:
        if len(rows)<6:
            break
        delta=[(x-y)/max(x,y) for _,_,x,y in rows]
        total=sum(delta)
        if total==0:
            break
        ph=int(total<0)
        contrast=abs(total)/len(rows)
        agree=sum((v>0 if ph==0 else v<0) for v in delta)/len(rows)
        if contrast<.25 or agree<.80:
            break
        phase.append(ph);metrics.append({"pairs":len(rows),"contrast":float(contrast),"agreement":float(agree)})
        events.extend(row[ph] for row in rows)
    expected=None
    if len(phase)==2 and phase[0]==phase[1]:
        views=result["receipt"]["views"]
        obs=result["decision_evidence"]["views"]
        tol=int(min(.025*rate,.10*60.*rate/fast["bpm"]))
        def admitted(p,i):
            e=_replay_tracking_measure(p,obs[i]["events"],[0,frames],rate)
            return e["occupancy"]>=.75 and e["phase_coherence"]>=.8 and e["event_fraction"]>=.20 and _sustained(p,frames,rate)
        eligible=[]
        for p in views[4]["board"]:
            if (not _near_ratio(fast["bpm"]/p["bpm"],2.,.015) or not admitted(p,4) or
                _match_count(p["matched"],fast["matched"],tol)<.85*len(p["matched"]) or
                _match_count(p["matched"],events,tol)<.85*max(len(p["matched"]),len(events))):
                continue
            if any(_phase_aligned(p,q,rate) and admitted(q,i) for i in range(5,8) for q in views[i]["board"]):
                eligible.append(p)
        if len(eligible)==1:
            p=eligible[0]
            expected={"view":4,"index":p["index"],"source":p["id"],"bpm":float(p["bpm"]),
                      "phase":phase[0],"halves":metrics,"events":events}
    if not _relation_equal(a["preference"],expected):
        raise ReceiptError(label+": metric phase preference replay mismatch")

def _validate_tactus_phase(result,frames,rate,label):
    fast=_spectral_witness(result,frames,rate,label)
    _replay_tactus(result,fast,frames,rate,label)

def _audit_tactus_pair(left,right,label):
    # Cross-host identity/frame equality and floating arithmetic tolerance.
    import copy
    def normalize(r):
        r=copy.deepcopy(r)
        if r is not None:
            r["pairs"]=[[a,b,float(x),float(y)] for a,b,x,y in r["pairs"]]
            if r["preference"] is not None:
                p=r["preference"];p["bpm"]=float(p["bpm"])
                for h in p["halves"]:
                    h["contrast"]=float(h["contrast"]);h["agreement"]=float(h["agreement"])
        return r
    if (left["spectral_cover_conflict_evidence"]!=right["spectral_cover_conflict_evidence"] or
        not _relation_equal(normalize(left["tactus_phase_evidence"]),normalize(right["tactus_phase_evidence"]))):
        raise ReceiptError(label+": cross-architecture metric phase evidence mismatch")


def validate_case(case, input_row, manifest, label):
    required = {"index", "case_id", "source_path", "wav_sha256", "pcm_sha256", "runtime", "result"}
    if not isinstance(case, dict) or set(case) != required:
        raise ReceiptError(f"{label}: exact case envelope required")
    expected_source_path = f"fixture-{input_row['index']:03d}.wav"
    if type(case["index"]) is not int or case["source_path"] != expected_source_path:
        raise ReceiptError(f"{label}: sanitized native source path/index mismatch")
    if (case["index"], case["case_id"], case["wav_sha256"], case["pcm_sha256"]) != (
            input_row["index"], input_row["case_id"], input_row["wav_sha256"], input_row["pcm_sha256"]):
        raise ReceiptError(f"{label}: fixture identity or hash mismatch")
    runtime = validate_runtime(case["runtime"], f"{label}.runtime")
    if runtime["decode_frames"] != manifest["frames"]:
        raise ReceiptError(f"{label}: runtime decoded frame count differs from frozen input")

    result = case["result"]
    if not isinstance(result, dict):
        raise ReceiptError(f"{label}: host result object required")
    _privacy_walk(result, label)
    if result.get("frontend_arm") != PINNED_FRONTEND_ARM:
        raise ReceiptError(f"{label}: actual native front-end arm mismatch")
    for key in ("rate", "decoded", "complete", "status", "source", "bpm", "write_enabled",
                "confidence", "pcm_sha256", "data_blocks", "eof_observed", "receipt", "decision_evidence"):
        if key not in result:
            raise ReceiptError(f"{label}: missing host result field {key}")
    if not isinstance(result.get("reason"), str) or not result["reason"] or not isinstance(result.get("warnings"), list):
        raise ReceiptError(f"{label}: terminal reason and diagnostic warnings required")
    confidence = result.get("confidence")
    if confidence is not None and not 0 <= _number(confidence, f"{label}.confidence") <= 1:
        raise ReceiptError(f"{label}: confidence outside reported range")
    if result["complete"] is not True or result["eof_observed"] is not True or result["write_enabled"] is not False:
        raise ReceiptError(f"{label}: host decode, PCM digest, or no-write invariant failed")
    if (result["rate"], result["decoded"], result["complete"], result["eof_observed"],
            result["pcm_sha256"], result["write_enabled"]) != (
            manifest["sample_rate"], manifest["frames"], True, True, input_row["pcm_sha256"], False):
        raise ReceiptError(f"{label}: host decode, PCM digest, or no-write invariant failed")
    if _number(result["data_blocks"], f"{label}.data_blocks", integer=True) < 1:
        raise ReceiptError(f"{label}: decoded data block evidence required")
    if not isinstance(result["status"], str) or result["status"] not in STATUSES:
        raise ReceiptError(f"{label}: unknown terminal status")

    raw = result["receipt"]
    if not isinstance(raw, dict) or raw.get("schema") != "rhythm-capture-receipt-v1":
        raise ReceiptError(f"{label}: native capture receipt schema required")
    if raw.get("eof") is not True or raw.get("complete") is not True:
        raise ReceiptError(f"{label}: nested capture receipt does not match exact decoded PCM")
    if any(type(raw.get(key)) is not int for key in ("frames", "rate", "channels")):
        raise ReceiptError(f"{label}: nested capture receipt clock must use integer values")
    if (raw.get("pcm_sha256"), raw.get("frames"), raw.get("rate"), raw.get("channels"), raw.get("eof"), raw.get("complete")) != (
            input_row["pcm_sha256"], manifest["frames"], manifest["sample_rate"], manifest["channels"], True, True):
        raise ReceiptError(f"{label}: nested capture receipt does not match exact decoded PCM")
    if raw.get("status") != result["status"]:
        raise ReceiptError(f"{label}: outer and nested terminal statuses differ")
    channel_mask = _number(raw.get("channel_mask"), f"{label}.channel_mask", integer=True)
    if channel_mask != 4:
        raise ReceiptError(f"{label}: expected exact SDK mono channel mask 4")
    nested_blocks = _number(raw.get("data_blocks"), f"{label}.receipt.data_blocks", integer=True)
    if nested_blocks != result["data_blocks"] or not 1 <= nested_blocks <= manifest["frames"]:
        raise ReceiptError(f"{label}: nested/outer decoder block count mismatch")

    views = _ordered_views(raw.get("views"), label)
    terminal_view = raw.get("terminal_view")
    if isinstance(terminal_view, bool) or not isinstance(terminal_view, int) or not 0 <= terminal_view < len(views):
        raise ReceiptError(f"{label}: terminal view index invalid")
    terminal = views[terminal_view]
    for view in views:
        board = _validate_board(view.get("board"), f"{label}.view[{view['view']}].board")
        local_index = view.get("selected_index")
        if "selected_index" not in view or (local_index is not None and (
                type(local_index) is not int or not 0 <= local_index < len(board))):
            raise ReceiptError(f"{label}: invalid per-view selection index")
    source_rows = result.get("sources")
    if not isinstance(source_rows, list):
        raise ReceiptError(f"{label}: complete candidate source ledger required")
    expected_sources = {}
    for view in views:
        for candidate in view["board"]:
            expected_sources[(view["view"], tuple(candidate["id"]))] = (candidate["bpm"], candidate["matched"])
    actual_sources = {}
    for source in source_rows:
        if not isinstance(source, dict):
            raise ReceiptError(f"{label}: malformed candidate source ledger row")
        view_index = source.get("view")
        if isinstance(view_index, bool) or not isinstance(view_index, int) or not 0 <= view_index < len(views):
            raise ReceiptError(f"{label}: source ledger view index invalid")
        identity = _identity(source.get("id"), f"{label}.sources.id")
        bpm = _number(source.get("bpm"), f"{label}.sources.bpm")
        matched = source.get("matched")
        if not isinstance(matched, list) or any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in matched):
            raise ReceiptError(f"{label}: malformed candidate matched-frame ledger")
        key = (view_index, identity)
        if key in actual_sources:
            raise ReceiptError(f"{label}: duplicate candidate source ledger row")
        actual_sources[key] = (bpm, matched)
    if actual_sources != expected_sources:
        raise ReceiptError(f"{label}: candidate IDs/BPM/observed frames do not reconcile to indexed boards")

    selected = result["source"]
    terminal_source = raw.get("terminal_source")
    terminal_index = raw.get("terminal_index")
    if not {"terminal_source", "terminal_index", "terminal_bpm"}.issubset(raw):
        raise ReceiptError(f"{label}: explicit terminal fields required")
    if (selected is not None) != (result["status"] == "stable_research"):
        raise ReceiptError(f"{label}: terminal status/selection mismatch")
    if selected is None:
        # A fusion veto may retain measured per-view selections, not terminal output.
        if result["bpm"] is not None or terminal_source is not None or terminal_index is not None or raw["terminal_bpm"] is not None:
            raise ReceiptError(f"{label}: held decision contains a terminal source or BPM")
    else:
        selected_id = _identity(selected, f"{label}.source")
        if terminal_source is None or _identity(terminal_source, f"{label}.terminal_source") != selected_id:
            raise ReceiptError(f"{label}: terminal selected source identity differs from host decision")
        bpm = _number(result["bpm"], f"{label}.bpm")
        if bpm <= 0:
            raise ReceiptError(f"{label}: positive terminal BPM required")
        if _number(raw["terminal_bpm"], f"{label}.receipt.terminal_bpm") != bpm:
            raise ReceiptError(f"{label}: nested terminal BPM differs from host decision")
        index = terminal_index
        if isinstance(index, bool) or not isinstance(index, int) or index < 0:
            raise ReceiptError(f"{label}: terminal source index required")
        if terminal.get("selected_index") != index:
            raise ReceiptError(f"{label}: terminal source index differs from selected board index")
        board = terminal["board"]
        if index >= len(board):
            raise ReceiptError(f"{label}: terminal source index outside board")
        candidate = board[index]
        if _identity(candidate["id"], f"{label}.terminal_candidate.id") != selected_id or candidate["bpm"] != bpm:
            raise ReceiptError(f"{label}: same-BPM source substitution or terminal object mismatch")

    windows = raw.get("windows")
    if not isinstance(windows, list):
        raise ReceiptError(f"{label}: terminal view window provenance required")
    for wi, window in enumerate(windows):
        support, owned = window.get("support"), window.get("owned")
        for span, span_label in ((support, "support"), (owned, "owned")):
            if (not isinstance(span, list) or len(span) != 2 or
                    any(isinstance(x, bool) or not isinstance(x, int) for x in span) or
                    span[0] < 0 or span[1] <= span[0] or span[1] > manifest["frames"]):
                raise ReceiptError(f"{label}.windows[{wi}].{span_label}: invalid frame span")
        board = _validate_board(window.get("board"), f"{label}.windows[{wi}].board")
        index = window.get("selected_index")
        if index is None:
            if window.get("selected_source") is not None:
                raise ReceiptError(f"{label}.windows[{wi}]: missing selected index but source present")
        else:
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(board):
                raise ReceiptError(f"{label}.windows[{wi}]: selected index outside local board")
            if _identity(window.get("selected_source"), f"{label}.windows[{wi}].selected_source") != _identity(board[index]["id"], f"{label}.windows[{wi}].board_source"):
                raise ReceiptError(f"{label}.windows[{wi}]: selected source/index object mismatch")

    segments = raw.get("segments")
    if not isinstance(segments, list):
        raise ReceiptError(f"{label}: observed beat segments required")
    seen = set()
    previous_end = -1
    for si, segment in enumerate(segments):
        if not isinstance(segment, list) or len(segment) < 2:
            raise ReceiptError(f"{label}.segments[{si}]: segment needs observed beats")
        if any(isinstance(x, bool) or not isinstance(x, int) or not 0 <= x < manifest["frames"] for x in segment):
            raise ReceiptError(f"{label}.segments[{si}]: beat frame outside decoded audio")
        if segment != sorted(set(segment)) or seen.intersection(segment) or segment[0] <= previous_end:
            raise ReceiptError(f"{label}.segments[{si}]: duplicate or unordered observed beat")
        previous_end = segment[-1]
        seen.update(segment)
        for beat in segment:
            supported = False
            for wi, window in enumerate(windows):
                index = window["selected_index"]
                if index is None:
                    continue
                candidate = window["board"][index]
                if window["owned"][0] <= beat < window["owned"][1] and beat in candidate["matched"]:
                    supported = True
                    break
            if not supported:
                raise ReceiptError(f"{label}: segment beat lacks selected local-source support")

    evidence = result["decision_evidence"]
    if not isinstance(evidence, dict) or evidence.get("schema") != "rhythm-decision-evidence-v1":
        raise ReceiptError(f"{label}: separate decision-event evidence required")
    evidence_views = _ordered_views(evidence.get("views"), label + ".decision_evidence")
    plan = _window_plan(manifest["frames"], manifest["sample_rate"])
    coverage_by_view = []
    for view, evidence_view in zip(views, evidence_views):
        at = f"{label}.decision_evidence.view[{view['view']}]"
        status = evidence_view.get("status")
        if not isinstance(status, str) or status not in STATUSES:
            raise ReceiptError(f"{at}: invalid original view status")
        if (view["selected_index"] is not None) != (status == "stable_research"):
            raise ReceiptError(f"{at}: view status/selection mismatch")
        observed = _validate_events(evidence_view.get("events"), at + ".events", manifest["frames"])
        _validate_observed_matches(view["board"], observed, at)
        covered = _validate_view_windows(evidence_view.get("windows"), plan,
                                         manifest["frames"], at + ".windows")
        reconstructed = _validate_tracking_diagnostics(view, evidence_view, covered, manifest["frames"],
                                                        manifest["sample_rate"], at)
        if view["view"] == terminal_view and segments != reconstructed:
            raise ReceiptError(f"{label}: terminal segments differ from selected beat replay")
        if view["view"] == 4:
            _validate_tempo_regions(result, reconstructed, manifest["sample_rate"], label)
            _validate_subdivision(result, manifest["frames"], manifest["sample_rate"], label)
        coverage_by_view.append(covered)
    _validate_raw_relations(result,manifest["frames"],manifest["sample_rate"],label)
    _validate_tactus_phase(result,manifest["frames"],manifest["sample_rate"],label)
    coverage = _number(raw.get("coverage"), label + ".coverage")
    if coverage != coverage_by_view[terminal_view] / manifest["frames"]:
        raise ReceiptError(f"{label}: terminal coverage differs from selected owned windows")
    terminal_evidence = evidence_views[terminal_view].get("windows", [])
    if len(terminal_evidence) != len(windows):
        raise ReceiptError(f"{label}: terminal local-evidence window count differs")
    for wi, (window, ev_window) in enumerate(zip(windows, terminal_evidence)):
        for key in ("support", "owned", "selected_index"):
            if key not in window or window[key] != ev_window.get(key):
                raise ReceiptError(f"{label}: terminal local-evidence {key} mismatch at window {wi}")
        left = [(x["id"], x["bpm"], x["matched"]) for x in window["board"]]
        right = [(x["id"], x["bpm"], x["matched"]) for x in ev_window["board"]]
        if left != right:
            raise ReceiptError(f"{label}: terminal local-evidence candidate board mismatch at window {wi}")
    return {"case_id": input_row["case_id"], "source_path": expected_source_path,
            "selected": selected is not None,
            "terminal_view": terminal_view, "terminal_index": terminal_index,
            "terminal_source": selected, "segment_count": len(segments),
            "beat_count": sum(map(len, segments)), "decoded_frames": manifest["frames"]}


def audit(manifest, run, *, music_shard=False):
    if music_shard:
        from music_matrix_native import validate_manifest
        validate_manifest(manifest)
        fixtures = manifest["fixtures"]
    else:
        if not isinstance(manifest, dict) or manifest.get("schema") != "smart_tempo_v3_native_inputs_v1":
            raise ReceiptError("invalid frozen input manifest")
        if (manifest.get("sample_rate"), manifest.get("channels"), manifest.get("bits_per_sample"), manifest.get("frames")) != (16000, 1, 16, 384000):
            raise ReceiptError("input manifest PCM format differs from frozen protocol")
        fixtures = manifest.get("fixtures")
        if not isinstance(fixtures, list) or len(fixtures) != 12 or manifest.get("fixture_count") != 12:
            raise ReceiptError("input fixture inventory incomplete")
        if set(manifest) != {"schema", "seed", "sample_rate", "channels", "bits_per_sample", "frames", "fixture_count", "fixtures"}:
            raise ReceiptError("input manifest contains non-input or oracle fields")
        expected_cases = {f"v3f_{i:04d}" for i in range(1, 13)}
        if {row.get("case_id") for row in fixtures} != expected_cases:
            raise ReceiptError("input case identities differ from frozen fixture cohort")
        for index, row in enumerate(fixtures):
            if (set(row) != {"index", "case_id", "cohort", "file", "wav_sha256", "pcm_sha256"} or
                    row.get("index") != index or
                    row.get("cohort") != ("development" if index < 6 else "prospective") or
                    not isinstance(row.get("wav_sha256"), str) or len(row["wav_sha256"]) != 64 or
                    not isinstance(row.get("pcm_sha256"), str) or len(row["pcm_sha256"]) != 64):
                raise ReceiptError("input fixture metadata/hash malformed")
    if not isinstance(run, dict) or run.get("schema") != "smart_tempo_v3_probe_run_v1" or set(run) != {
            "schema", "run_id", "engine_sha", "architecture", "variant", "fixtures"}:
        raise ReceiptError("invalid native probe run schema")
    if run.get("engine_sha") != PINNED_ENGINE_SHA:
        raise ReceiptError("probe run engine SHA differs from reviewed pin")
    if run.get("architecture") not in ARCHITECTURES or run.get("variant") != "v3":
        raise ReceiptError("probe run must identify native architecture and v3 variant")
    run_id = run.get("run_id")
    if not isinstance(run_id, str) or not run_id or len(run_id) > 96:
        raise ReceiptError("stable native run id required")
    rows = run.get("fixtures")
    if not isinstance(rows, list) or len(rows) != len(fixtures):
        raise ReceiptError("native probe run must contain every frozen fixture")
    by_index = {row.get("index"): row for row in fixtures}
    if len(by_index) != len(fixtures):
        raise ReceiptError("duplicate fixture index")
    out = []
    seen = set()
    for case in rows:
        if not isinstance(case, dict) or case.get("index") not in by_index or case["index"] in seen:
            raise ReceiptError("unknown or duplicate native fixture index")
        seen.add(case["index"])
        inp = by_index[case["index"]]
        out.append(validate_case(case, inp, manifest, f"fixture[{case['index']}]") )
        fields={"pulse_research_evidence","grid_research_evidence","terminal_grid_trial_evidence","preview_evidence"}
        present=fields.intersection(case["result"])
        if not music_shard and present:
            raise ReceiptError("research evidence is not part of the frozen host protocol")
        if music_shard and present!=fields:
            raise ReceiptError("complete native music research evidence required")
    if seen != set(by_index):
        raise ReceiptError("native probe run does not cover every frozen fixture")
    return {"schema": "smart_tempo_v3_probe_audit_v1", "run_id": run_id,
            "engine_sha": PINNED_ENGINE_SHA, "frontend_arm": PINNED_FRONTEND_ARM, "architecture": run["architecture"],
            "variant": "v3", "fixture_count": len(out), "cases": out}


def _audit_tracking_pair(left, right, label):
    """Compare discrete decisions in all admitted views, including Hold.

    Floating-point evidence is replayed separately in each architecture.
    Do not require bitwise equality of scores or unselected candidate boards.
    """
    views = windows = 0
    for a, b in zip(left["decision_evidence"]["views"], right["decision_evidence"]["views"]):
        at = f"{label}.view[{a['view']}]"
        da, db = a["tracking_diagnostics"], b["tracking_diagnostics"]
        if a["status"] != b["status"] or da["gate"] != db["gate"]:
            raise ReceiptError(f"{at}: cross-architecture first tracking gate/status mismatch")
        if da["alternative_sources"] != db["alternative_sources"]:
            raise ReceiptError(f"{at}: cross-architecture alternative source ledger mismatch")
        def relations(d):
            return [(row["a"], row["b"], row["numerator"], row["denominator"])
                    for row in d["relations"]]
        if relations(da) != relations(db):
            raise ReceiptError(f"{at}: cross-architecture relation source mismatch")
        def considered(d):
            row = d["considered_global"]
            return None if row is None else (row["index"], row["id"])
        if considered(da) != considered(db):
            raise ReceiptError(f"{at}: cross-architecture considered global source/index mismatch")
        if len(a["windows"]) != len(b["windows"]):
            raise ReceiptError(f"{at}: cross-architecture tracking window count mismatch")
        for wi, (wa, wb) in enumerate(zip(a["windows"], b["windows"])):
            ia, ib = wa["selected_index"], wb["selected_index"]
            if wa["support"] != wb["support"] or wa["owned"] != wb["owned"] or ia != ib:
                raise ReceiptError(f"{at}.window[{wi}]: cross-architecture tracking window geometry/index mismatch")
            if ia is not None:
                ca, cb = wa["board"][ia], wb["board"][ib]
                if ca["id"] != cb["id"]:
                    raise ReceiptError(f"{at}.window[{wi}]: cross-architecture tracking window source mismatch")
                if ca["matched"] != cb["matched"]:
                    raise ReceiptError(f"{at}.window[{wi}]: cross-architecture tracking window matched frames mismatch")
            windows += 1
        views += 1
    return views, windows


def audit_architecture_pair(manifest, win32, x64, *, run_id, run_attempt, music_shard=False):
    """Compare only independently admitted original-host results, without labels.

    Decoder chunk partition and resource use may differ. The measured terminal
    source object and its observed beat/segment frames must not be substituted.
    The existing frozen 0.20 BPM comparison tolerance applies to terminal BPM;
    report numerical deltas rather than silently rounding measured candidates.
    """
    for name, value in (("run_id", run_id), ("run_attempt", run_attempt)):
        if not isinstance(value, str) or re.fullmatch(r"[1-9][0-9]*", value) is None:
            raise ReceiptError(f"invalid expected CI {name}")
    reports = [audit(manifest, run, music_shard=music_shard) for run in (win32, x64)]
    for report, architecture in zip(reports, ("x86", "x64")):
        if (report["architecture"] != architecture or
                report["run_id"] != f"gha-{run_id}-{run_attempt}-{architecture}"):
            raise ReceiptError("architecture pair must belong to this exact CI run/attempt")
    by_index = [{case["index"]: case for case in run["fixtures"]} for run in (win32, x64)]
    paired = []
    tracking_views = tracking_windows = 0
    for row in manifest["fixtures"]:
        index = row["index"]
        left, right = (mapping[index]["result"] for mapping in by_index)
        a, b = left["receipt"], right["receipt"]
        for field in ("status", "source", "reason", "decoded", "pcm_sha256"):
            if left[field] != right[field]:
                raise ReceiptError(f"fixture[{index}]: cross-architecture {field} mismatch")
        for field in ("terminal_view", "terminal_index", "terminal_source", "segments"):
            if a[field] != b[field]:
                raise ReceiptError(f"fixture[{index}]: cross-architecture {field} mismatch")
        bpm_delta = None
        if left["source"] is not None:
            bpm_delta = abs(left["bpm"] - right["bpm"])
            # Existing frozen qualification tolerance, not an engine threshold.
            if bpm_delta > 0.20:
                raise ReceiptError(f"fixture[{index}]: cross-architecture terminal BPM mismatch")
            ia = a["views"][a["terminal_view"]]["board"][a["terminal_index"]]
            ib = b["views"][b["terminal_view"]]["board"][b["terminal_index"]]
            if ia["matched"] != ib["matched"]:
                raise ReceiptError(f"fixture[{index}]: cross-architecture terminal matched frames mismatch")
        # A fusion hold may still carry view/window evidence. Preserve actual
        # selected candidate identities; never create a terminal source for it.
        for va, vb in zip(a["views"], b["views"]):
            ai, bi = va["selected_index"], vb["selected_index"]
            if ai != bi or (ai is not None and va["board"][ai]["id"] != vb["board"][bi]["id"]):
                raise ReceiptError(f"fixture[{index}]: cross-architecture view source/index mismatch")
        if len(a["windows"]) != len(b["windows"]):
            raise ReceiptError(f"fixture[{index}]: cross-architecture window count mismatch")
        for wa, wb in zip(a["windows"], b["windows"]):
            for field in ("support", "owned", "selected_index", "selected_source"):
                if wa[field] != wb[field]:
                    raise ReceiptError(f"fixture[{index}]: cross-architecture window {field} mismatch")
            wi = wa["selected_index"]
            if wi is not None and wa["board"][wi]["matched"] != wb["board"][wi]["matched"]:
                raise ReceiptError(f"fixture[{index}]: cross-architecture window matched frames mismatch")
        view_count, window_count = _audit_tracking_pair(left, right, f"fixture[{index}]")
        _audit_region_pair(left, right, f"fixture[{index}]")
        _audit_subdivision_pair(left, right, f"fixture[{index}]")
        _audit_raw_relation_pair(left,right,f"fixture[{index}]")
        _audit_tactus_pair(left,right,f"fixture[{index}]")
        tracking_views += view_count
        tracking_windows += window_count
        paired.append({"case_id": row["case_id"], "terminal_view": a["terminal_view"],
                       "terminal_source": left["source"], "terminal_index": a["terminal_index"],
                       "selected": left["source"] is not None, "terminal_bpm_delta": bpm_delta,
                       "beat_count": sum(map(len, a["segments"])), "segment_count": len(a["segments"]),
                       "decoded_frames": left["decoded"]})
    return {"schema": "smart_tempo_v3_architecture_pair_v1", "engine_sha": PINNED_ENGINE_SHA,
            "frontend_arm": PINNED_FRONTEND_ARM,
            "run_id": run_id, "run_attempt": run_attempt, "architectures": ["x86", "x64"],
            "paired_cases": len(paired), "selected_cases": sum(x["selected"] for x in paired),
            "held_cases": sum(not x["selected"] for x in paired), "cases": paired,
            "tracking_parity": {"views": tracking_views, "windows": tracking_windows,
                                "scope": "all admitted views and selected local sources"},
            "legacy_comparison": "NOT_RUN", "product_acceptance": "NOT_ATTESTED"}


def project_scorecard_pair(manifest, win32, x64, *, run_id, run_attempt, qualification_sha):
    """Project audited raw native measurements only; no reference input.

    Candidate identity comes from the actual indexed board, independently of
    the outer decision source. Hold has no terminal candidate. Beat frames are
    observed evidence, not segment boundaries or a measured segment tempo.
    This two-run projection is intentionally not a complete comparison matrix.
    """
    if not isinstance(qualification_sha, str) or re.fullmatch(r"[0-9a-f]{40}", qualification_sha) is None:
        raise ReceiptError("exact qualification SHA required")
    pair = audit_architecture_pair(manifest, win32, x64, run_id=run_id, run_attempt=run_attempt)
    runs = []
    for run in (win32, x64):
        cases = []
        for case in sorted(run["fixtures"], key=lambda item: item["index"]):
            result = case["result"]
            raw = result["receipt"]
            held = result["source"] is None
            decoded = selected = None
            if not held:
                view, index = raw["terminal_view"], raw["terminal_index"]
                candidate = raw["views"][view]["board"][index]
                def source_id(identity, candidate_index):
                    return {"source_id": f"v{view}:{identity[0]}:{identity[1]}", "index": candidate_index}
                decoded = source_id(candidate["id"], candidate["index"])
                selected = source_id(result["source"], index)
            frames = sorted(frame for segment in raw["segments"] for frame in segment)
            cases.append({"case_id": case["case_id"], "input_pcm_sha256": result["pcm_sha256"],
                          "decoded_source": decoded, "selected_source": selected, "held": held,
                          "bpm": result["bpm"], "beat_times": [frame / result["rate"] for frame in frames],
                          "confidence": result["confidence"], "tsi": None, "segments": None,
                          "resources": dict(case["runtime"])})
        runs.append({"run_id": run["run_id"], "architecture": run["architecture"],
                     "variant": run["variant"], "engine_sha": run["engine_sha"], "cases": cases})
    return {"schema": "smart_tempo_v3_scorecard_projection_v1", "qualification_sha": qualification_sha,
            "architecture_audit": pair, "runs": runs, "legacy_comparison": "NOT_RUN",
            "unavailable_measurements": ["segment_intervals_and_tempos", "tsi"],
            "resource_scope": "isolated_original_host_start_through_receipt_observation_before_shutdown"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--paired-x64", type=Path)
    parser.add_argument("--ci-run-id")
    parser.add_argument("--ci-run-attempt")
    parser.add_argument("--qualification-sha")
    parser.add_argument("--scorecard-projection-output", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        run = json.loads(args.run.read_text(encoding="utf-8"))
        if args.paired_x64 is not None:
            other = json.loads(args.paired_x64.read_text(encoding="utf-8"))
            if args.scorecard_projection_output is not None:
                projection = project_scorecard_pair(manifest, run, other, run_id=args.ci_run_id,
                                                    run_attempt=args.ci_run_attempt,
                                                    qualification_sha=args.qualification_sha)
                report = projection["architecture_audit"]
                with args.scorecard_projection_output.open("x", encoding="utf-8") as output:
                    json.dump(projection, output, sort_keys=True, indent=2, allow_nan=False)
                    output.write("\n")
            else:
                if args.qualification_sha is not None:
                    raise ReceiptError("qualification SHA requires scorecard projection")
                report = audit_architecture_pair(manifest, run, other, run_id=args.ci_run_id,
                                                 run_attempt=args.ci_run_attempt)
        else:
            if any(value is not None for value in (args.ci_run_id, args.ci_run_attempt,
                                                   args.qualification_sha, args.scorecard_projection_output)):
                raise ReceiptError("CI run identity/projection requires architecture pair")
            report = audit(manifest, run)
    except (OSError, json.JSONDecodeError, ReceiptError) as exc:
        raise SystemExit(f"v3 native receipt rejected: {exc}") from exc
    encoded = json.dumps(report, sort_keys=True, indent=2) + "\n"
    if args.output:
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")


if __name__ == "__main__":
    main()

