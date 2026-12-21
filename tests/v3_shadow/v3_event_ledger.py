"""Post-decision shadow audit. A frame identity is (view, sample), not a sound."""
from bisect import bisect_left
from collections import Counter


def ledger_roles(key, bpm, witnesses, matches, events, rate, extent):
    raw = events[key[0]]
    beats = matches[key]
    period = rate * 60 / bpm
    tol = min(.02*rate, .08*period)
    if list(raw) != sorted(set(raw)) or not set(beats).issubset(raw):
        raise ValueError("ambiguous primary ledger")
    anchors = set(beats)
    mids = set()
    ambiguous = set()
    for a, b in zip(beats, beats[1:]):
        if abs(b-a-period) > .05*period:
            continue
        mid = (a+b)/2
        options = [v for v in raw if abs(v-mid) <= tol]
        if len(options) == 1:
            mids.add(options[0])
        else:
            ambiguous.update(options)
    grid = sorted(anchors | mids)
    seen = [set(), set()]
    rows = []
    for source, _, _ in witnesses:
        k = tuple(source)
        frames = matches[k]
        if not set(frames).issubset(events[k[0]]) or len(set(frames)) != len(frames):
            raise ValueError("unbound competing event")
        bins = [Counter(), Counter()]
        for t in frames:
            half = int(2*t >= extent)
            seen[half].add((k[0], t))
            i = bisect_left(grid, t-tol)
            near = i < len(grid) and grid[i] <= t+tol
            if k[0] != key[0]:
                role = "cross_near" if near else "cross_other"
            elif t in anchors:
                role = "same_beat"
            elif t in mids:
                role = "same_mid"
            elif t in ambiguous:
                role = "ambiguous_mid"
            else:
                role = "raw_near" if near else "raw_other"
            bins[half][role] += 1
        rows.append((source, list(map(dict, bins))))
    return dict(rows=rows, unique=list(map(len, seen)), measured_mids=len(mids))


def event_profile(ledger):
    if not ledger:
        return "absent"
    roles = {role for _, halves in ledger["rows"] for half in halves for role in half}
    if not roles:
        return "no_clock"
    return "+".join(sorted(roles))
