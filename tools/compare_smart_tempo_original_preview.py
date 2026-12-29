#!/usr/bin/env python3
"""Offline paired evaluation of the existing sealed 2.1.0 and native V3 captures.

No host invocation, network, extraction, label feed to the component or public
output. Supply trusted receipt hashes from the private controller and the
independently qualified native menu capture. The report stays local/private.
"""
import argparse
from collections import Counter
import hashlib
import io
import json
import math
from pathlib import Path, PureWindowsPath
import re
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
import preview_menu_matrix as menu

ARCHES = {"Win32": "x86", "x64": "x64"}
HEX = re.compile(r"[0-9a-f]{64}")
SHA = re.compile(r"[0-9a-f]{40}")
TERMINAL = re.compile(r"^foo_smart_tempo: \[([^\]\r\n]+)\] Final Output: (.+)$")
HOLD = re.compile(r'no writable BPM \(existing BPM tag left unchanged\), confidence=0\.0, uncertain=1, policy_reason=mir_review_hold, decision_class=mir-review-hold, decision_note="Hodgkinson/MIR review hold: [A-Za-z0-9_]+"')
NUMERIC = re.compile(r"([0-9]+(?:[.,][0-9]+)?) BPM(?:, [^\r\n]+)?")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned(data, expected):
    require(isinstance(expected, str) and HEX.fullmatch(expected) and
            digest(data) == expected, "trusted SHA-256 mismatch")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def json_value(data):
    def invalid(_):
        raise ValueError("nonfinite JSON value")
    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid)


def native_menu(log, expected_engine, expected_menu):
    require(SHA.fullmatch(expected_engine), "invalid engine identity")
    rows = {arch: [] for arch in ARCHES}
    complete = {arch: [] for arch in ARCHES}
    checkouts = []
    for line in log.decode("utf-8-sig").splitlines():
        # GitHub's timestamp prefix is optional; executed markers only.
        if "\x1b" in line:
            continue
        match = re.search(r"(?:^| )SMART_TEMPO_EXACT_CHECKOUT_SHA=([0-9a-f]{40})$", line)
        if match:
            checkouts.append(match[1])
        match = re.search(r"(?:^| )V3_MENU_CAPTURE_(Win32|x64)=(\[.*\])$", line)
        if match:
            rows[match[1]].append(match[2].encode("ascii"))
        match = re.search(r"(?:^| )V3_MENU_COMPLETE_(Win32|x64)=400;SHA256=([0-9a-f]{64})$", line)
        if match:
            complete[match[1]].append(match[2])
    require(checkouts == [expected_engine], "native source checkout identity")
    parsed = {}
    for arch in ARCHES:
        require(len(rows[arch]) == 400 and complete[arch] == [expected_menu],
                "native menu count or completion identity")
        pinned(b"[" + b",".join(rows[arch]) + b"]", expected_menu)
        records = [json_value(row) for row in rows[arch]]
        for index, row in enumerate(records):
            require(type(row) is list and len(row) == 6, "native menu schema")
            shard, slot = divmod(index, menu.COUNT)
            case = menu.plan(shard)[slot]
            require(type(row[0]) is int and type(row[1]) is int and
                    (row[0], row[1], row[2]) == (shard, slot, case[0]) and
                    isinstance(row[3], str) and HEX.fullmatch(row[3]) and
                    isinstance(row[5], str), "native menu case identity")
            bpm = row[4]
            require(bpm is None or (type(bpm) in (float, int) and
                    math.isfinite(bpm) and bpm > 0), "invalid native BPM")
            observed = menu.decision(dict(index=str(slot),
                bpm=f"{bpm or 0:.6f}", write_suppressed="1", method=row[5]), slot)
            require(observed == bpm, "native numeric/source decision mismatch")
        parsed[ARCHES[arch]] = records
    require(parsed["x86"] == parsed["x64"], "native menu architecture mismatch")
    return parsed


def original_terminal(raw, files):
    result = {}
    for line in raw.decode("utf-8-sig").splitlines():
        match = TERMINAL.fullmatch(line)
        if not match:
            continue
        label, value = match.groups()
        require(label in files and label not in result, "original terminal inventory")
        if value == "no writable BPM" or HOLD.fullmatch(value):
            result[label] = None
        else:
            number = NUMERIC.fullmatch(value)
            require(number is not None, "unknown original terminal form")
            bpm = float(number[1].replace(",", "."))
            require(math.isfinite(bpm) and bpm > 0, "invalid original BPM")
            result[label] = bpm
    require(set(result) == set(files), "incomplete original terminal inventory")
    return result


def original_archive(data, archive_sha, report_sha, run_id, source_sha, records):
    pinned(data, archive_sha)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "duplicate archive entry")
        read = archive.read
        def obj(name):
            return json_value(read(name).decode("utf-8-sig"))
        state = obj("state.json")
        require(state["status"] == "COMPLETE" and
                state["verified_original_observations"] == 800 and
                state["sealed"] == {"x86": 400, "x64": 400} and
                state["run_id"] == run_id and state["source_commit"] == source_sha and
                state["report_sha256"] == report_sha and
                state["hold_compatibility"]["status"] == "PASS",
                "original reference incomplete or unbound")
        pinned(read("report-400.json"), report_sha)
        output = {arch: [] for arch in ARCHES.values()}
        for shard in range(10):
            prefix = f"shard-{shard:02d}/"
            manifest = read(prefix + "input_manifest.json")
            pinned(manifest, menu.PINS[shard])
            fixtures = json_value(manifest.decode("utf-8-sig"))["fixtures"]
            require(len(fixtures) == menu.COUNT, "original manifest extent")
            files = {}
            for slot, (fixture, case) in enumerate(zip(fixtures, menu.plan(shard))):
                index = menu.COUNT * shard + slot
                filename = f"fixture_{12+index:03d}.wav"
                require(fixture["case_id"] == case[0] and fixture["file"] == filename
                        and fixture["index"] == 12+index and
                        HEX.fullmatch(fixture["wav_sha256"]) and
                        HEX.fullmatch(fixture["pcm16_sha256"]) and
                        all(records[a][index][2:4] ==
                            [case[0], fixture["pcm16_sha256"]] for a in output),
                        "original/native audio identity mismatch")
                files[filename] = fixture["wav_sha256"]
            for arch in output:
                pilot = state["pilot"][arch]
                require(pilot["label_style"] == "filename" and
                        all(pilot[k] == "PASS" for k in ("positive", "negative", "no_write")),
                        "original pilot identity")
                base = prefix + arch + "/"
                host = obj(base + "host.json")
                require(host["host_version"] == pilot["host_version"] and
                        host["no_auto_write"] is True, "original host identity")
                host_result = obj(base + "host-result.json")
                require(host_result["native_result"] is True and
                        host_result["no_write"] is True and
                        host_result["negative"] is False and
                        host_result["terminal_count"] == 40, "original native result")
                nw = obj(base + "no-write.json")
                before = nw["files_before"]
                require(before == nw["files_after"] and len(before) == 40 and
                        nw["metadata_db_before"] == nw["metadata_db_after"] and
                        bool(nw["metadata_db_before"]) and
                        {PureWindowsPath(r["file"]).name:r["hash"] for r in before} == files,
                        "original no-write or physical input identity")
                raw = read(base + "console.log")
                require(raw == read(base + "sealed/bulk-console.log") and
                        bool(read(base + "sealed/bulk-final.json")), "original seal identity")
                values = original_terminal(raw, files)
                output[arch].extend(values[name] for name in files)
        require(all(len(v) == 400 for v in output.values()), "original matrix extent")
        return output


def classify(bpm, layers, refs):
    tolerance = menu.matrix.TOLERANCE
    close = lambda a, b: abs(a-b) <= tolerance
    if layers:
        return ("correct_layers" if bpm is None and len(refs) == 2 and
                len(layers) == 2 and all(close(x,y) for x,y in
                zip(sorted(layers), sorted(refs))) else "wrong_layers")
    if len(refs) != 1:
        if bpm is not None:
            return "unsafe_scalar"
        return "held_layers" if refs else "non_scalar_hold"
    if bpm is None:
        return "held"
    for label, target in (("correct", refs[0]), ("half", refs[0]/2),
                          ("double", refs[0]*2)):
        if close(bpm, target):
            return label
    return "wrong"


def paired(original, native):
    require(len(original) == len(native) == 400, "incomplete paired comparison")
    by_family, rows = {}, []
    for index, (old, row) in enumerate(zip(original, native)):
        shard, slot = divmod(index, menu.COUNT)
        case = menu.plan(shard)[slot]
        require(row[:3] == [shard, slot, case[0]], "paired case order")
        refs = menu.matrix.reference(case)
        layer = menu.LAYERS.fullmatch(row[5])
        layers = tuple(float(layer[i]) for i in (3,4)) if layer else ()
        left, right = classify(old, (), refs), classify(row[4], layers, refs)
        counts = by_family.setdefault(case[1], {"original":Counter(),
                                               "v3":Counter(), "transitions":Counter()})
        counts["original"][left] += 1
        counts["v3"][right] += 1
        counts["transitions"][left+"->"+right] += 1
        rows.append(dict(case_id=case[0], family=case[1], pcm16_sha256=row[3],
                         reference=refs, original_bpm=old, v3_bpm=row[4],
                         v3_layers=layers, original_result=left, v3_result=right))
    totals = {key: Counter() for key in ("original","v3","transitions")}
    for family in by_family.values():
        for key in totals:
            totals[key].update(family[key])
    return dict(cases=400, totals=totals, by_family=by_family, rows=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive","archive-sha256","report-sha256","original-run",
                 "original-source","menu-log","engine-sha","menu-sha256","output"):
        p.add_argument("--"+name, required=True)
    a = p.parse_args()
    require(SHA.fullmatch(a.original_source), "invalid original source identity")
    raw = Path(a.menu_log).read_bytes()
    native = native_menu(raw, a.engine_sha, a.menu_sha256)
    original = original_archive(Path(a.archive).read_bytes(), a.archive_sha256,
                                a.report_sha256, a.original_run, a.original_source, native)
    report = dict(schema="smart_tempo_original_preview_paired_v1",
                  scope="400 pinned synthetic cases per architecture; no real-music or performance acceptance",
                  original_run=a.original_run, original_source=a.original_source,
                  original_archive_sha256=a.archive_sha256,
                  original_report_sha256=a.report_sha256, engine_sha=a.engine_sha,
                  native_menu_sha256=a.menu_sha256, native_log_sha256=digest(raw),
                  architectures={arch:paired(original[arch],native[arch]) for arch in original})
    # Never print confidential results or overwrite an existing report.
    with open(a.output, "x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
