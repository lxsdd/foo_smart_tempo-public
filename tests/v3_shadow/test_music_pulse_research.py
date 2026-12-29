"""Receipt/evaluation contracts; no claimed native or PCM evidence."""
import unittest
import music_pulse_research as pulse

def receipt(head="HOLD base_unchanged", recommendation="PULSE NONE", layers="LAYERS NONE",
            previous="PREFERENCE NONE"):
    return "\n".join((head,
        "CANDIDATE 4 32769 2 72",
        "CANDIDATE 4 32769 3 48",
        "CANDIDATE 4 32769 4 144",
        previous,recommendation,layers,"COMPLETE 384000"))

class PulseResearchTests(unittest.TestCase):
    def test_run_scoped_pcm_integrity(self):
        import tempfile
        from pathlib import Path
        case = ("fixture", "breaks", 120, 1)
        pcm = bytes(pulse.matrix.FRAMES*2)
        with tempfile.TemporaryDirectory() as work:
            store = pulse.FixtureStore(Path(work)/"a", lambda c: pcm)
            self.assertEqual(store.create(case), pcm)
            self.assertEqual(store.read(case), pcm)
            with self.assertRaises(FileExistsError):
                store.create(case)
            with self.assertRaises(KeyError):
                store.read((*case[:-1], 2))
            store.file(case).write_bytes(b"x"+pcm[1:])
            with self.assertRaisesRegex(ValueError, "digest"):
                store.read(case)
            other = pulse.FixtureStore(Path(work)/"b", lambda c: b"")
            with self.assertRaisesRegex(ValueError, "extent"):
                other.create(case)

    def test_exact_pulse_source_and_board(self):
        r=pulse.parse(receipt(recommendation="PULSE 4 32769 2 72"))
        self.assertEqual(r[2],((4,32769,2),72.))
        for value in ("PULSE 4 32769 3 72","PULSE 4 32769 99 72",
                      "PULSE 0 1 2 72","PULSE 4 32769 2 nan","PULSE 4 32769"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                pulse.parse(receipt(recommendation=value))

    def test_scalar_and_layer_exclusion(self):
        pair="LAYERS 4 32769 2 72 4 32769 3 48"
        for kwargs in (
            dict(recommendation="PULSE 4 32769 2 72",layers=pair),
            dict(recommendation="PULSE 4 32769 2 72",layers="LAYERS UNRESOLVED"),
            dict(layers="LAYERS 4 32769 2 72 4 32769 2 72"),
            dict(layers="LAYERS 4 32769 2 72 4 32769 3 72"),
            dict(head="SELECT 4 32769 2 72 base_unchanged",layers=pair),
            dict(head="HOLD spectral_cover_grid_conflict",layers=pair),
            dict(head="HOLD coexisting_noninteger_pulses",recommendation="PULSE 4 32769 2 72")):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                pulse.parse(receipt(**kwargs))

    def test_pair_is_separate_from_scalar_score(self):
        case=pulse.matrix.cases()[600]
        self.assertEqual(case[1],"poly32")
        r=pulse.parse(receipt(layers="LAYERS 4 32769 2 72 4 32769 3 48"))
        result=pulse.evaluate(case,r)
        self.assertEqual(result["layer_outcome"],"correct_pair")
        self.assertEqual(result["pulse_research"]["result"],"held_candidate_present")
        self.assertIsNone(result["pulse_source"])
        bad=pulse.parse(receipt(layers="LAYERS 4 32769 2 72 4 32769 4 144"))
        self.assertEqual(pulse.evaluate(case,bad)["layer_outcome"],"unexpected_pair")

    def test_wrong_and_no_scalar_accept_are_not_hidden(self):
        r=pulse.parse(receipt(recommendation="PULSE 4 32769 4 144"))
        x=pulse.evaluate(pulse.matrix.cases()[0],r)
        self.assertEqual(x["pulse_research"]["result"],"wrong_candidate_present")
        self.assertTrue(x["pulse_research"]["octave_error"])
        x=pulse.evaluate(pulse.matrix.cases()[900],r)
        self.assertEqual(x["pulse_research"]["result"],"non_scalar_accept")

    def test_strict_arm_only_filters_original_objects(self):
        original=receipt(layers="LAYERS 4 32769 2 72 4 32769 3 48")
        rows=original.splitlines()
        def with_strict(p,l):
            return "\n".join(rows[:-1]+["STRICT_PULSE "+p,"STRICT_LAYERS "+l,rows[-1]])
        x=pulse.parse_strict(with_strict("NONE","UNRESOLVED"))
        self.assertIsNone(x[1][3])
        self.assertEqual(pulse.evaluate_strict(pulse.matrix.cases()[600],x)["layer_outcome"],"correct_pair")
        self.assertIsNone(pulse.evaluate_strict(pulse.matrix.cases()[600],x)["strict_layer_outcome"])
        for p,l in (("4 32769 2 72","NONE"),("NONE","4 32769 2 72 4 32769 4 144"),("NONE","NONE")):
            with self.assertRaises(ValueError):
                pulse.parse_strict(with_strict(p,l))
        kept=pulse.parse_strict(with_strict("NONE","4 32769 2 72 4 32769 3 48"))
        self.assertEqual(kept[0],kept[1])

    def test_section_profile_requires_complete_exact_original_board(self):
        rows=receipt(head="SELECT 4 32769 2 72 base_unchanged").splitlines()
        original=rows[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS NONE"]
        sections=[]
        for serial in (2,3,4):
            for i in range(4):
                start=i*96000
                sections.append(f"SECTION 4 32769 {serial} {start} {start+96000} 4 2 2 2.0 1.0 0.5 {start+1} {start+2}")
        def parse(s):
            return pulse.parse_sections("\n".join(original+s+[rows[-1]]))
        _,profile=parse(sections)
        self.assertEqual(profile["candidate_count"],3)
        self.assertEqual([x["bpm"] for x in profile["candidates"]],[72,144])
        for bad in (sections[:-1],sections+[sections[-1]],
                    [sections[0].replace("32769 2","32769 99")]+sections[1:],
                    [sections[0].replace("2.0 1.0","2.0 nan")]+sections[1:],
                    [sections[0].replace("96000 4","96001 4")]+sections[1:],
                    [sections[0].replace("2.0 1.0","3.0 1.0")]+sections[1:]):
            with self.assertRaises(ValueError):
                parse(bad)

    def test_held_profile_cannot_assert_section_evidence(self):
        rows=receipt().splitlines()
        original=rows[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS NONE"]
        self.assertIsNone(pulse.parse_sections("\n".join(original+[rows[-1]]))[1])
        with self.assertRaises(ValueError):
            pulse.parse_sections("\n".join(original+["SECTION 4 32769 2 0 96000 4 2 2 2.0 1.0 0.5 1 2",rows[-1]]))

    def test_section_recommendation_is_symmetric_and_source_bound(self):
        rows=receipt(head="SELECT 4 32769 4 144 base_unchanged").splitlines()
        original=rows[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS NONE"]
        sections=[]
        for serial in (2,3,4):
            for i in range(4):
                start=i*96000
                # Both grids see the same twelve events. Strong alternate
                # cells dominate the 72-BPM grid; 48 is not an octave rival.
                count,energy=(7,6.8) if serial==2 else (12,7.2)
                sections.append(f"SECTION 4 32769 {serial} {start} {start+96000} 12 {count} {count} 7.2 {energy} 1.0 {start+1} {start+100}")
        def parse(marker,ss=sections):
            return pulse.parse_section_research("\n".join(original+[marker]+ss+[rows[-1]]))
        _,profile,actual=parse("SECTION_PREFERENCE 4 32769 2 72")
        self.assertEqual(actual,((4,32769,2),72.))
        self.assertEqual(pulse.replay_section_preference(profile),actual)
        for marker in ("SECTION_PREFERENCE NONE","SECTION_PREFERENCE 4 32769 3 72",
                       "SECTION_PREFERENCE 4 32769 2 144","SECTION_PREFERENCE 4 32769 99 72"):
            with self.assertRaises(ValueError):
                parse(marker)
        sparse=sections.copy()
        sparse[0]=sparse[0].replace("12 7 7","12 2 2").replace("7.2 6.8","7.2 1.8")
        self.assertIsNone(parse("SECTION_PREFERENCE NONE",sparse)[2])
        with self.assertRaises(ValueError):
            parse("SECTION_PREFERENCE 4 32769 2 72",sparse)
        rows=receipt().splitlines()
        held=rows[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS NONE"]
        self.assertIsNone(pulse.parse_section_research("\n".join(held+["SECTION_PREFERENCE NONE",rows[-1]]))[2])
        with self.assertRaises(ValueError):
            pulse.parse_section_research("\n".join(held+["SECTION_PREFERENCE 4 32769 2 72",rows[-1]]))

    def test_transition_profiles_cover_held_research_and_terminal_sources(self):
        sections=[]
        for serial in (2,3,4):
            for i in range(4):
                start=i*96000
                count,energy=(7,6.8 if i<2 else 3.6) if serial==2 else (12,7.2)
                sections.append(f"RESEARCH_SECTION 4 32769 {serial} {start} {start+96000} 12 {count} {count} 7.2 {energy} 1.0 {start+1} {start+100}")
        held=receipt(recommendation="PULSE 4 32769 4 144").splitlines()
        original=held[:-1]+["STRICT_PULSE 4 32769 4 144","STRICT_LAYERS NONE","SECTION_PREFERENCE NONE"]
        marker="TRANSITION 4 32769 2 32769 4 192000"
        def parse(rows=original,ss=sections,m=marker):
            return pulse.parse_transition_research("\n".join(rows+ss+[m,held[-1]]))
        _,profile,actual,witness,observed=parse()
        self.assertIsNone(profile)
        self.assertIsNone(actual)
        self.assertEqual(observed,((4,32769,2),(4,32769,4),192000))
        self.assertEqual(pulse.replay_transition(witness,(4,32769,4)),observed)
        for bad in ("TRANSITION NONE","TRANSITION 4 32769 4 32769 2 192000",
                    "TRANSITION 4 32769 2 32769 4 96000","TRANSITION 4 32769 99 32769 4 192000"):
            with self.assertRaises(ValueError):
                parse(m=bad)
        with self.assertRaises(ValueError):
            parse(ss=sections[:-1])
        terminal=receipt(head="SELECT 4 32769 4 144 base_unchanged").splitlines()
        terminal=terminal[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS NONE","SECTION_PREFERENCE NONE"]
        self.assertEqual(parse(terminal,[s.replace("RESEARCH_SECTION ","SECTION ",1) for s in sections])[4],observed)
        with self.assertRaises(ValueError):
            parse(terminal)
        absent=receipt().splitlines()[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS NONE","SECTION_PREFERENCE NONE"]
        self.assertIsNone(parse(absent,[],"TRANSITION NONE")[4])
        with self.assertRaises(ValueError):
            parse(absent)
        sparse=sections.copy()
        sparse[0]=sparse[0].replace("12 7 7","12 2 2").replace("7.2 6.8","7.2 1.8")
        self.assertIsNone(parse(ss=sparse,m="TRANSITION NONE")[4])

    def test_native_research_adapter_independent_original_frame_binding(self):
        import copy
        import music_native_research_receipt as native
        views=[{"view":v,"board":[]} for v in range(8)]
        events=[{"view":v,"events":[]} for v in range(8)]
        sections=[]
        for serial,bpm in ((2,72),(3,48),(4,144)):
            matched=[]
            for i in range(4):
                start=i*96000
                times=[start+100+j*1000 for j in range(12)]
                count=7 if serial==2 else 12
                energy=(6.8 if i<2 else 3.6) if serial==2 else 7.2
                actual=times[:count]
                matched.extend(actual)
                sections.append(f"SECTION 4 32769 {serial} {start} {start+96000} 12 {count} {count} 7.2 {energy} 1.0 {actual[0]} {actual[-1]}")
                if serial==2:
                    events[4]["events"].extend([[x,1.] for x in times])
            views[4]["board"].append({"index":len(views[4]["board"]),"id":[32769,serial],"bpm":bpm,"matched":matched})
        result={"rate":16000,"decoded":384000,"source":[32769,4],"bpm":144,"reason":"base_unchanged",
                "receipt":{"rate":16000,"frames":384000,"channels":1,"views":views,"terminal_view":4,
                           "terminal_index":2,"terminal_source":[32769,4],"terminal_bpm":144},
                "decision_evidence":{"views":events},"tactus_phase_evidence":None,
                "pulse_research_evidence":{"schema":"rhythm-pulse-research-rows-v1",
                    "rows":["PULSE NONE","LAYERS NONE","STRICT_PULSE NONE","STRICT_LAYERS NONE","SECTION_PREFERENCE NONE"]+
                    sections+["TRANSITION 4 32769 2 32769 4 192000"]}}
        result["grid_research_evidence"]={"schema":"rhythm-grid-research-rows-v1",
            "rows":"FATE_ROUTE terminal not_applicable NONE\nLAYER_TRIAL NONE\nLAYER_WITNESS NONE\nGRID_ROLES NONE\nGRID_NATIVE NONE\nGRID_RESELECT NONE\n"}
        self.assertEqual(native.audit_native_research(result)[4],((4,32769,2),(4,32769,4),192000))
        result["terminal_grid_trial_evidence"]={"schema":"rhythm-grid-terminal-trial-rows-v1","rows":"GRID_TERMINAL BASE\n"}
        self.assertEqual(native.audit_native_terminal_grid(result)[7],{"source":None,"bpm":144.,"route":"base"})
        bad=copy.deepcopy(result)
        bad["terminal_grid_trial_evidence"]["rows"]="GRID_TERMINAL PROMOTE 4 32769 4 144\n"
        with self.assertRaises(ValueError):
            native.audit_native_terminal_grid(bad)
        for forged in ("GRID_NATIVE 4 32769 2","GRID_NATIVE 4 32769 4","GRID_NATIVE NONE\nGRID_NATIVE NONE"):
            bad=copy.deepcopy(result)
            bad["grid_research_evidence"]["rows"]=bad["grid_research_evidence"]["rows"].replace("GRID_NATIVE NONE",forged)
            with self.assertRaises(ValueError):
                native.audit_native_research(bad)
        bad=copy.deepcopy(result);del bad["grid_research_evidence"]
        with self.assertRaises(KeyError):
            native.audit_native_research(bad)
        for mutate in (
            lambda x:x["receipt"].update(terminal_index=0),
            lambda x:x["receipt"]["views"][4]["board"][0].update(id=[32769,99]),
            lambda x:x["receipt"]["views"][4]["board"][0]["matched"].pop(0),
            lambda x:x["decision_evidence"]["views"][4]["events"].pop(0),
            lambda x:x["pulse_research_evidence"]["rows"].pop(-2),
            lambda x:x["pulse_research_evidence"]["rows"].__setitem__(-1,"TRANSITION NONE"),
            lambda x:x["pulse_research_evidence"]["rows"].__setitem__(5,x["pulse_research_evidence"]["rows"][5].replace(" 12 7 7 "," 12 8 7 ")),
            lambda x:x["pulse_research_evidence"]["rows"].__setitem__(5,x["pulse_research_evidence"]["rows"][5].replace(" 12 7 7 "," 13 7 7 ")),
            lambda x:x["pulse_research_evidence"]["rows"].__setitem__(5,x["pulse_research_evidence"]["rows"][5]+"\n"),
            lambda x:x.update(decoded=383999)):
            bad=copy.deepcopy(result);mutate(bad)
            with self.assertRaises((ValueError,KeyError)):
                native.audit_native_research(bad)
        bad=copy.deepcopy(result);del bad["pulse_research_evidence"]
        with self.assertRaises(KeyError):
            native.audit_native_research(bad)

    def test_native_positive_grid_projection_binds_original_capture(self):
        # Deliberately constructed receipt contract only, not a decoded PCM
        # measurement. A positive nonterminal grid recommendation must be
        # independently admitted against BOTH original host inventories.
        import copy
        import music_native_research_receipt as native
        import music_layer_conflict_trial as conflicts
        views=[{"view":v,"board":[]} for v in range(8)]
        events=[{"view":v,"events":[]} for v in range(8)]
        observed=[i*96000+j*1000+100 for i in range(4) for j in range(3)]
        rival=observed[::3]
        events[4]["events"]=[[f,1.] for f in observed]
        for serial,bpm,matched in ((2,72,observed),(3,48,rival),(4,144,observed)):
            views[4]["board"].append({"index":len(views[4]["board"]),
                "id":[32769,serial],"bpm":bpm,"matched":list(matched)})
        def frames(values):
            return " ".join(map(str,[len(values),*values]))
        rows=[
            "FATE_ROUTE layer_conflict not_applicable NONE",
            "LAYER_TRIAL 32769 2 32769 2 32769 2 1",
            "TRY_FATE_ROUTE recommended qualified 32769 2",
            "TRY_FATE 4 32769 2 72 admitted .8 .9 .5 .8 .8",
            "TRY_FATE 4 32769 3 48 admitted .8 .9 .5 .5 .5",
            "TRY_FATE 4 32769 4 144 occupancy .5 .9 .5 - -",
            "LAYER_EDGE 32769 2 32769 3 3 2 1 0 1 0 4 .8 .5 .8 .5 .8 .5 .8 .5",
            "LAYER_WITNESS 32769 2 "+frames(observed),
            "WITNESS_SOURCE 32769 2 "+frames(observed),
            "WITNESS_SOURCE 32769 3 "+frames(rival),
            "WITNESS_REGIONS 32769 3 1 0",
            "GRID_ROLES 32769 2 3",
            "GRID_ROLE_SCORE 32769 2 .8 .8 .8 .8 0",
            "GRID_ROLE_SCORE 32769 3 .5 .5 .5 .5 0",
            "GRID_ROLE_SCORE 32769 4 .4 .4 .4 .4 0",
            "GRID_NATIVE 4 32769 2","GRID_RESELECT NONE"]
        result={"rate":16000,"decoded":384000,"source":None,"bpm":None,"reason":"base_unchanged",
                "receipt":{"rate":16000,"frames":384000,"channels":1,"views":views,"terminal_view":4,
                           "terminal_index":None,"terminal_source":None,"terminal_bpm":None},
                "decision_evidence":{"views":events},"tactus_phase_evidence":None,
                "pulse_research_evidence":{"schema":"rhythm-pulse-research-rows-v1",
                    "rows":["PULSE NONE","LAYERS UNRESOLVED","STRICT_PULSE NONE",
                            "STRICT_LAYERS UNRESOLVED","SECTION_PREFERENCE NONE","TRANSITION NONE"]},
                "grid_research_evidence":{"schema":"rhythm-grid-research-rows-v1","rows":"\n".join(rows)+"\n"}}
        proof=native.audit_native_grid_research(result)
        self.assertEqual(native.audit_native_research(result),proof[:5])
        self.assertIsNone(proof[0][0][0][0])
        self.assertEqual(conflicts.guarded_single_grid(proof[6]),[4,32769,2])
        terminal_rows=["GRID_TERMINAL PROMOTE 4 32769 2 72"]
        for p in views[4]["board"]:
            for i in range(4):
                start=i*96000;end=start+96000
                times=[t for t in p["matched"] if start<=t<end]
                count=len(times)
                terminal_rows.append(f"GRID_SECTION 4 32769 {p['id'][1]} {start} {end} 3 {count} {count} 3 {count} 1 {times[0]} {times[-1]}")
        result["terminal_grid_trial_evidence"]={"schema":"rhythm-grid-terminal-trial-rows-v1","rows":"\n".join(terminal_rows)+"\n"}
        complete=native.audit_native_terminal_grid(result)
        self.assertEqual(complete[:7],proof)
        self.assertEqual(complete[7],{"source":[4,32769,2],"bpm":72.,"route":"promote"})
        for bad_rows in (
            ["GRID_TERMINAL BASE"],terminal_rows[:-1],
            ["GRID_TERMINAL VETO 4 32769 2 72"]+terminal_rows[1:],
            [terminal_rows[0],terminal_rows[1].replace(" 100 2100"," 101 2100"),*terminal_rows[2:]],
            [terminal_rows[0],terminal_rows[1].replace(" 3 3 3 "," 3 2 2 "),*terminal_rows[2:]],
            [terminal_rows[0],terminal_rows[1].replace("32769 2 ","32769 99 "),*terminal_rows[2:]],
            [*terminal_rows,terminal_rows[0]]):
            bad=copy.deepcopy(result);bad["terminal_grid_trial_evidence"]["rows"]="\n".join(bad_rows)+"\n"
            with self.assertRaises(ValueError):
                native.audit_native_terminal_grid(bad)
        bad=copy.deepcopy(result);del bad["terminal_grid_trial_evidence"]
        with self.assertRaises(KeyError):
            native.audit_native_terminal_grid(bad)
        # Moving the rival to another genuine observed frame preserves the
        # quarter counts and recommendation but breaks original frame identity.
        # Moving all three witness inventories together is likewise invalid.
        foreign=[*observed];foreign[0]+=1
        other=[*rival];other[0]=observed[1]
        internally_consistent=[*rows]
        internally_consistent[7]="LAYER_WITNESS 32769 2 "+frames(foreign)
        internally_consistent[8]="WITNESS_SOURCE 32769 2 "+frames(foreign)
        internally_consistent[9]="WITNESS_SOURCE 32769 3 "+frames([foreign[0],*rival[1:]])
        for mutation in (
            rows[:9]+["WITNESS_SOURCE 32769 3 "+frames(other)]+rows[10:],
            internally_consistent,
            [r.replace("GRID_NATIVE 4 32769 2","GRID_NATIVE 4 32769 3") for r in rows],
            [r.replace("GRID_NATIVE 4 32769 2","GRID_NATIVE NONE") for r in rows],
            [r for r in rows if not r.startswith("GRID_NATIVE ")]):
            bad=copy.deepcopy(result)
            bad["grid_research_evidence"]["rows"]="\n".join(mutation)+"\n"
            with self.assertRaises(ValueError):
                native.audit_native_grid_research(bad)

    def test_actual_fate_admission_and_competition_replay(self):
        import music_pulse_fates as f
        rows=receipt().splitlines()
        original=rows[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS NONE","SECTION_PREFERENCE NONE","TRANSITION NONE",rows[-1]]
        proof=pulse.parse_transition_research("\n".join(original))[0]
        trace=["FATE_ROUTE half_tie not_applicable NONE",
               "FATE 4 32769 2 72 admitted .8 .9 .5 .8 .8",
               "FATE 4 32769 3 48 occupancy .5 .9 .5 - -",
               "FATE 4 32769 4 144 admitted .9 .9 .5 .75 .75"]
        self.assertEqual(f.admit(trace,proof)["route"],"half_tie")
        for bad in (trace[:-1],trace+[trace[-1]],trace[:1]+trace[1:][::-1],
                    [trace[0].replace("half_tie","half_change")]+trace[1:],
                    [trace[0],trace[1].replace("32769 2","32769 99")]+trace[2:],
                    trace[:2]+[trace[2].replace("occupancy","coherence")]+trace[3:],
                    [trace[0],trace[1].replace(".8 .9 .5","nan .9 .5")]+trace[2:],
                    ["FATE_ROUTE half_tie qualified NONE"]+trace[1:]):
            with self.assertRaises(ValueError):
                f.admit(bad,proof)
        text,admitted=f.split_trace("\n".join(original[:-1]+trace+[original[-1]]))
        self.assertEqual(text,"\n".join(original))
        self.assertEqual(admitted,trace)
        with self.assertRaises(ValueError):
            f.split_trace("\n".join(original))
        with self.assertRaises(ValueError):
            f.split_trace("\n".join(original[:-1]+trace+trace+[original[-1]]))
        terminal=receipt(head="SELECT 4 32769 2 72 base_unchanged").splitlines()
        terminal=terminal[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS NONE",terminal[-1]]
        base=pulse.parse_strict("\n".join(terminal))
        self.assertEqual(f.admit(["FATE_ROUTE terminal not_applicable NONE"],base)["route"],"terminal")
        with self.assertRaises(ValueError):
            f.admit(trace,base)

    def test_layer_trial_preserves_conflicts_and_replays_guard(self):
        import music_layer_conflict_trial as c
        raw=receipt(layers="LAYERS 4 32769 2 72 4 32769 3 48").splitlines()
        proof=pulse.parse_strict("\n".join(raw[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS UNRESOLVED",raw[-1]]))
        trace={"route":"layer_conflict"}
        rows=["LAYER_TRIAL 32769 2 32769 2 32769 2 1",
              "TRY_FATE_ROUTE recommended qualified 32769 2",
              "TRY_FATE 4 32769 2 72 admitted .8 .9 .5 .8 .8",
              "TRY_FATE 4 32769 3 48 admitted .8 .9 .5 .5 .5",
              "TRY_FATE 4 32769 4 144 occupancy .5 .9 .5 - -",
              "LAYER_EDGE 32769 2 32769 3 3 2 1 1 1 0 4 .8 .5 .8 .5 .8 .5 .8 .5"]
        self.assertEqual(c.admit(rows,proof,trace)["guarded"],[4,32769,2])
        for bad in (rows[:-1],rows+[rows[-1]],[rows[0][:-1]+"2"]+rows[1:],
                    rows[:-1]+[rows[-1].replace("1 0 4","1 2 4")],
                    rows[:-1]+[rows[-1].replace(".8 .5",".8 .8")],
                    rows[:-1]+[rows[-1].replace("32769 3","32769 99")],
                    rows[:-1]+[rows[-1].replace("3 2 1 1","4 3 1 1")],
                    [rows[0].replace("32769 2 32769 2 32769 2","32769 2 32769 2 32769 3")]+rows[1:]):
            with self.assertRaises(ValueError):
                c.admit(bad,proof,trace)
        retained=pulse.parse_strict("\n".join(raw[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS 4 32769 2 72 4 32769 3 48",raw[-1]]))
        with self.assertRaises(ValueError):
            c.admit(rows,retained,trace)
        held=["LAYER_TRIAL 32769 2 32769 2 0 0 1"]+rows[1:]
        self.assertIsNone(c.admit(held,retained,trace)["guarded"])
        self.assertIsNone(c.guard([4,32769,2],[],False))
        self.assertIsNone(c.guard([4,32769,2],[{"sources":[[4,32769,3],[4,32769,4]],"regions":[0,1],"scores":[[.4,.8]]*4}],False))

    def test_conflict_topology_does_not_infer_equivalence(self):
        import music_layer_conflict_trial as trial
        a,b,c,d,e=([4,32769,i] for i in range(1,6))
        def edge(x,y):
            return {"sources":[x,y],"regions":[1,0],"scores":[[.8,.5]]*4}
        chain=[edge(a,b),edge(b,c)]
        graph=chain+[edge(d,e)]
        t=trial.conflict_topology(a,graph,False)
        self.assertEqual((t["category"],t["components"],t["incident_edges"],t["indirect_edges"],t["detached_edges"]),
                         ("detached_component",2,1,1,1))
        self.assertTrue(t["incident_witness_pass"])
        self.assertIsNone(trial.guard(a,graph,False))
        self.assertEqual(trial.conflict_topology(a,list(reversed(graph)),False),t)
        self.assertEqual(trial.conflict_topology(a,chain,False)["category"],"indirect_only")
        self.assertEqual(trial.conflict_topology(a,[edge(a,b)],False)["category"],"all_incident")
        self.assertEqual(trial.conflict_topology(a,[edge(b,c)],False)["category"],"source_absent")
        self.assertEqual(trial.conflict_topology(None,graph,False)["category"],"no_qualified_source")
        self.assertFalse(trial.conflict_topology(a,graph,True)["incident_witness_pass"])
        bad=edge(a,b);bad["regions"]=[1,2]
        self.assertFalse(trial.conflict_topology(a,[bad],False)["incident_witness_pass"])
        with self.assertRaises(ValueError):
            trial.conflict_topology(a,[],False)

    def test_single_grid_releases_dominant_observed_pulse_not_conflict_aliases(self):
        import copy
        import music_layer_conflict_trial as layer
        a,b,c=([4,32769,i] for i in (2,3,4))
        def pair(rival):
            return {"rival":rival,"regions":[3,0],"separate_regions":False,
                    "bins":[[1,3,2,4] for _ in range(4)],
                    "shared":4,"proposed_only":12,"rival_only":8}
        # Disconnected/directly absent proposal remains eligible only when
        # every endpoint is independently dominated in every quarter.
        trial={"strict":a,"preserved_pair":False,
               "edges":[{"sources":[b,c],"measured":True,"distinct":False}],
               "frame_witness":{"source":a,"observed":40,"pairs":[pair(b),pair(c)]}}
        self.assertEqual(layer.single_grid(trial),a)
        reverse=copy.deepcopy(trial)
        reverse["frame_witness"]["pairs"].reverse()
        self.assertEqual(layer.single_grid(reverse),a)
        for modify in (
            lambda t:t.update(preserved_pair=True),
            lambda t:t.update(strict=None),
            lambda t:t.update(edges=[]),
            lambda t:t["edges"][0].update(distinct=True),
            lambda t:t["edges"][0].update(measured=False),
            lambda t:t.update(frame_witness=None),
            lambda t:t["frame_witness"].update(source=b),
            lambda t:t["frame_witness"]["pairs"].pop(),
            lambda t:t["frame_witness"]["pairs"][1].update(rival=b),
            lambda t:t["frame_witness"]["pairs"][1].update(regions=[3,1]),
            lambda t:t["frame_witness"]["pairs"][1].update(regions=[0,0]),
            lambda t:t["frame_witness"]["pairs"][1].update(separate_regions=True),
            lambda t:t["frame_witness"]["pairs"][0].update(shared=5),
            lambda t:t["frame_witness"]["pairs"][0].update(bins=[[1,3,2,4]]*3),
            lambda t:t["frame_witness"]["pairs"][0]["bins"][0].__setitem__(1,-1)):
            changed=copy.deepcopy(trial)
            modify(changed)
            self.assertIsNone(layer.single_grid(changed))
        # Equal total support is not sufficient: one losing quarter vetoes.
        changed=copy.deepcopy(trial)
        changed["frame_witness"]["pairs"][0]["bins"]=[[1,2,3,4],[1,4,1,4],[1,3,2,4],[1,3,2,4]]
        self.assertIsNone(layer.single_grid(changed))
        self.assertIsNone(layer.single_grid(None))

    def test_single_grid_role_proof_detects_only_repeated_octave_role_change(self):
        import music_conflict_frame_witness as w
        a,b,c=([4,32769,i] for i in (2,3,4))
        trial={"strict":a,"edges":[]}
        board={tuple(a):120.,tuple(b):60.,tuple(c):80.}
        rows=["GRID_ROLES 32769 2 2","GRID_ROLE_SCORE 32769 2 .8 .8 .4 .4 0",
              "GRID_ROLE_SCORE 32769 3 .4 .4 .8 .8 1"]
        self.assertEqual(w.admit_roles(rows,trial,board)["switches"],[b])
        self.assertEqual(w.split_roles(["LAYER_WITNESS placeholder",*rows]),(["LAYER_WITNESS placeholder"],rows))
        steady=rows[:-1]+["GRID_ROLE_SCORE 32769 3 .2 .2 .2 .2 0"]
        self.assertEqual(w.admit_roles(steady,trial,board)["switches"],[])
        self.assertFalse(w.role_changes([.8,.8,.4,.8],[.4,.4,.8,.4]))
        self.assertFalse(w.role_changes([.8,.8,.4,0],[.4,.4,.8,.8]))
        self.assertTrue(w.role_changes([.4,.4,.8,.8],[.8,.8,.4,.4]))
        for bad in (rows[:-1],rows+[rows[-1]],rows[:2]+[rows[-1].replace(" 1"," 0")],
                    rows[:2]+[rows[-1].replace("32769 3","32769 4")],
                    rows[:2]+[rows[-1].replace(".4 .4","nan .4")],
                    [rows[0].replace(" 2 2"," 3 2"),*rows[1:]]):
            with self.assertRaises(ValueError):
                w.admit_roles(bad,trial,board)
        with self.assertRaises(ValueError):
            w.admit_roles(rows,None,board)
        self.assertIsNone(w.admit_roles(["GRID_ROLES NONE"],None,board))
        trial["edges"]=[{"sources":[a,c]}]
        extended=[rows[0].replace("2 2","2 3"),*rows[1:],"GRID_ROLE_SCORE 32769 4 .4 .4 .8 .8 0"]
        self.assertEqual(w.admit_roles(extended,trial,board)["switches"],[b])
        with self.assertRaises(ValueError):
            w.admit_roles(rows,trial,board)
        with self.assertRaises(ValueError):
            w.admit_roles(extended[:-1]+[extended[-1][:-1]+"1"],trial,board)

    def test_single_grid_energy_requires_complete_positive_role_evidence(self):
        import copy
        import music_layer_conflict_trial as layer
        a,b,c,d=([4,32769,i] for i in (2,3,4,5))
        def pair(rival,bins):
            return {"rival":rival,"regions":[3,0],"separate_regions":False,
                    "bins":bins,"shared":sum(x[0] for x in bins),
                    "proposed_only":sum(x[1] for x in bins),"rival_only":sum(x[2] for x in bins)}
        trial={"strict":a,"preserved_pair":False,
               "edges":[{"sources":[b,c],"measured":True,"distinct":False}],
               "frame_witness":{"source":a,"observed":40,"pairs":[
                   pair(b,[[1,2,3,4],[1,4,1,4],[1,3,2,4],[1,3,2,4]]),
                   pair(c,[[1,3,2,4] for _ in range(4)])]},
               "grid_roles":{"source":a,"switches":[],"energy_scope":[a,b,c,d],"profiles":[
                   {"source":key,"scores":[score]*4} for key,score in
                   ((a,.8),(b,.4),(c,.5),(d,.6))]}}
        self.assertIsNone(layer.guarded_single_grid(trial))
        self.assertEqual(layer.energy_single_grid(trial),a)
        for modify in (
            lambda t:t.update(preserved_pair=True),
            lambda t:t["edges"][0].update(distinct=True),
            lambda t:t["edges"][0].update(measured=False),
            lambda t:t["frame_witness"]["pairs"][0].update(regions=[3,1]),
            lambda t:t["frame_witness"]["pairs"][0].update(regions=[0,0]),
            lambda t:t["frame_witness"]["pairs"][0].update(separate_regions=True),
            lambda t:t["frame_witness"]["pairs"].pop(),
            lambda t:t["frame_witness"]["pairs"][0].update(bins=[[1,1,4,4],[1,5,0,4],[1,3,2,4],[1,3,2,4]]),
            lambda t:t["grid_roles"].update(switches=[d]),
            lambda t:t["grid_roles"].update(source=b),
            lambda t:t["grid_roles"]["profiles"].pop(1),
            lambda t:t["grid_roles"]["profiles"][1].update(source=c),
            lambda t:t["grid_roles"]["profiles"][2]["scores"].__setitem__(1,.8),
            lambda t:t["grid_roles"]["profiles"][2]["scores"].__setitem__(1,0),
            lambda t:t["grid_roles"]["profiles"][3]["scores"].__setitem__(1,.9)):
            changed=copy.deepcopy(trial);modify(changed)
            self.assertIsNone(layer.energy_single_grid(changed))
        incumbent=copy.deepcopy(trial)
        incumbent["frame_witness"]["pairs"][0]=pair(b,[[1,3,2,4]]*4)
        incumbent["grid_roles"]["profiles"][3]["scores"]=[.9]*4
        self.assertEqual(layer.energy_single_grid(incumbent),a)

    def test_octave_reselection_owns_new_candidate_and_complete_competition(self):
        import copy
        import music_conflict_frame_witness as w
        import music_layer_conflict_trial as layer
        a,b,c,d=([4,32769,i] for i in (2,3,4,5))
        board={tuple(a):60.,tuple(b):120.,tuple(c):80.,tuple(d):90.}
        trial={"strict":a,"preserved_pair":False,"energy_candidates":[a,b,d],
               "edges":[{"sources":[c,a],"regions":[0,3],"measured":True,"distinct":False}]}
        profiles=["GRID_ROLES 32769 2 4","GRID_ROLE_SCORE 32769 2 .4 .4 .4 .4 0",
                  "GRID_ROLE_SCORE 32769 3 .8 .8 .8 .8 0",
                  "GRID_ROLE_SCORE 32769 4 .2 .2 .2 .2 0",
                  "GRID_ROLE_SCORE 32769 5 .3 .3 .3 .3 0"]
        old=w.admit_roles(profiles,trial,board)
        self.assertEqual(old["energy_scope"],[a,b,c])
        self.assertEqual(w.phase_winner(old),b)
        with self.assertRaises(ValueError):
            w.admit_roles(profiles[:-1],trial,board)
        def row(prefix,key,values):
            return " ".join(map(str,[prefix,*key[1:],len(values),*values]))
        observed=list(range(40))
        strong=[i for i in observed if i%10<8]
        slow=[i for i in observed if i%10<3]
        third=[i for i in observed if 3<=i%10<6]
        initial=[row("LAYER_WITNESS",a,observed),row("WITNESS_SOURCE",a,slow),
                 row("WITNESS_SOURCE",c,third),"WITNESS_REGIONS 32769 4 3 0"]
        initial_witness=w.admit(initial,trial,board,40)
        failed=w.admit_reselect(["GRID_RESELECT 32769 3 0"],trial,board,40,old,initial_witness)
        self.assertFalse(failed["qualified"])
        trial["grid_roles"]=old
        trial["frame_witness"]=initial_witness
        trial["grid_reselect"]=failed
        # Equal exclusive event counts keep the original candidate held.
        self.assertIsNone(layer.reselect_single_grid(trial))
        proof=["GRID_RESELECT 32769 3 1",row("LAYER_WITNESS",b,observed),
               row("WITNESS_SOURCE",a,slow),row("WITNESS_SOURCE",b,strong),
               row("WITNESS_SOURCE",c,third),"WITNESS_REGIONS 32769 2 3 0",
               "WITNESS_REGIONS 32769 4 3 0",profiles[0].replace("2 4","3 4"),*profiles[1:]]
        trial["grid_reselect"]=w.admit_reselect(proof,trial,board,40,old,initial_witness)
        self.assertEqual(layer.reselect_single_grid(trial),b)
        self.assertEqual(w.split_reselect(["GRID_ROLES NONE",*proof]),(["GRID_ROLES NONE"],proof))
        for bad in (proof[:-1],["GRID_RESELECT NONE"],["GRID_RESELECT 32769 2 1",*proof[1:]],
                    ["GRID_RESELECT 32769 3 0",*proof[1:]],
                    proof[:-1]+[proof[-1].replace(".3 .3 .3 .3",".31 .3 .3 .3")],
                    proof[:2]+[row("WITNESS_SOURCE",a,[i for i in observed if 1<=i%10<4])]+proof[3:]):
            with self.assertRaises(ValueError):
                w.admit_reselect(bad,trial,board,40,old,initial_witness)
        for field in ("preserved_pair","distinct"):
            changed=copy.deepcopy(trial)
            if field=="preserved_pair":changed[field]=True
            else:changed["edges"][0][field]=True
            with self.assertRaises(ValueError):
                w.admit_reselect(proof,changed,board,40,old,initial_witness)
            self.assertIsNone(layer.reselect_single_grid(changed))
        tied=copy.deepcopy(old)
        tied["profiles"][-1]["scores"]=[.79]*4
        self.assertIsNone(w.phase_winner(tied))
        self.assertIsNone(w.admit_reselect(["GRID_RESELECT NONE"],trial,board,40,tied,initial_witness))
        foreign=copy.deepcopy(initial_witness)
        foreign["observed_sha256"]="0"*64
        with self.assertRaises(ValueError):
            w.admit_reselect(proof,trial,board,40,old,foreign)
        with self.assertRaises(ValueError):
            w.admit_reselect(proof,trial,board,40,old,None)

    def test_conflict_frame_witness_complete_source_partition(self):
        import music_conflict_frame_witness as w
        a,b,c=([4,32769,i] for i in (2,3,4))
        board={tuple(a):72.,tuple(b):48.,tuple(c):144.}
        # 40 original frames, two disjoint sections of exclusive evidence.
        observed=list(range(1,39,2))
        pa=[1,3,5,7,9,11,13,15,17,19]
        pb=[1,3,5,7]
        pc=[21,23,25,27,29,31,33,35,37]
        trial={"strict":a,"edges":[{"sources":[a,b],"regions":[1,0]},
                                  {"sources":[b,c],"regions":[0,0]}]}
        def row(prefix,key,values):
            return " ".join(map(str,[prefix,*key[1:],len(values),*values]))
        rows=[row("LAYER_WITNESS",a,observed),row("WITNESS_SOURCE",a,pa),
              row("WITNESS_SOURCE",b,pb),row("WITNESS_SOURCE",c,pc),
              "WITNESS_REGIONS 32769 3 1 0","WITNESS_REGIONS 32769 4 1 2"]
        result=w.admit(rows,trial,board,40)
        tail=w.admit([row("LAYER_WITNESS",a,observed+[40]),*rows[1:]],trial,board,41)
        for x in tail["pairs"]:
            self.assertEqual(sum(sum(b) for b in x["bins"]),len(observed)+1)
            self.assertEqual(x["bins"][-1][-1],result["pairs"][tail["pairs"].index(x)]["bins"][-1][-1]+1)
        self.assertEqual(result["pairs"][0]["shared"],4)
        self.assertEqual(result["pairs"][0]["rival_only"],0)
        self.assertEqual(result["pairs"][1]["proposed_only"],10)
        self.assertTrue(result["pairs"][1]["separate_regions"])
        for x in result["pairs"]:
            self.assertEqual(sum(sum(b) for b in x["bins"]),len(observed))
        self.assertEqual(w.split(["LAYER_EDGE placeholder",*rows]),(["LAYER_EDGE placeholder"],rows))
        self.assertEqual(w.admit(["LAYER_WITNESS NONE"],None,board,40),None)
        for bad in (rows[:-1],rows+[rows[-1]],rows[:2]+rows[3:],
                    [row("LAYER_WITNESS",b,observed),*rows[1:]],
                    rows[:3]+[row("WITNESS_SOURCE",c,[2,23])]+rows[4:],
                    rows[:3]+[row("WITNESS_SOURCE",c,[21,21])]+rows[4:],
                    rows[:4]+["WITNESS_REGIONS 32769 3 1 2",rows[5]],
                    rows[:4]+["WITNESS_REGIONS 32769 3 2 0",rows[5]],
                    rows[:-1]+["WITNESS_REGIONS 32769 99 1 2"],
                    rows[:1]+[rows[2],rows[1]]+rows[3:]):
            with self.assertRaises(ValueError):
                w.admit(bad,trial,board,40)
        with self.assertRaises(ValueError):
            w.admit(rows,None,board,40)
        with self.assertRaises(ValueError):
            w.split(rows+rows)

    def test_analysis_keeps_transition_and_conflict_witnesses_separate(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        case=pulse.matrix.cases()[0]
        pcm=bytes(pulse.matrix.FRAMES*2)
        def run(rows):
            output=SimpleNamespace(returncode=0,stderr=b"",stdout=("\n".join(rows)+"\n").encode("ascii"))
            with patch.object(pulse.subprocess,"run",return_value=output):
                return pulse.analyze_pcm("unused-test-process",pcm,case)
        # Terminal case: a section profile exists, a conflict witness does not.
        rows=receipt(head="SELECT 4 32769 2 72 base_unchanged").splitlines()
        sections=[]
        for serial in (2,3,4):
            for i in range(4):
                start=i*96000
                sections.append(f"SECTION 4 32769 {serial} {start} {start+96000} 4 2 2 2.0 1.0 0.5 {start+1} {start+2}")
        terminal=rows[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS NONE","SECTION_PREFERENCE NONE"]+sections+[
            "TRANSITION NONE","FATE_ROUTE terminal not_applicable NONE",
            "LAYER_TRIAL NONE","LAYER_WITNESS NONE","GRID_ROLES NONE","GRID_NATIVE NONE","GRID_RESELECT NONE","GRID_TERMINAL BASE",rows[-1]]
        result=run(terminal)
        self.assertEqual(result[3]["profile"],result[1])
        self.assertIsNotNone(result[3]["profile"])
        self.assertEqual(result[3]["after"]["bpm"],72.)
        self.assertIsNone(result[5]["trial"])
        # Conflict case: a conflict frame witness exists, but no scalar
        # transition profile may be fabricated for the original Hold.
        rows=receipt(layers="LAYERS 4 32769 2 72 4 32769 3 48").splitlines()
        conflict=rows[:-1]+["STRICT_PULSE NONE","STRICT_LAYERS UNRESOLVED","SECTION_PREFERENCE NONE",
            "TRANSITION NONE","FATE_ROUTE layer_conflict layer_rejected NONE",
            "LAYER_TRIAL 32769 2 32769 2 32769 2 1",
            "TRY_FATE_ROUTE recommended qualified 32769 2",
            "TRY_FATE 4 32769 2 72 admitted .8 .9 .5 .8 .8",
            "TRY_FATE 4 32769 3 48 admitted .8 .9 .5 .5 .5",
            "TRY_FATE 4 32769 4 144 occupancy .5 .9 .5 - -",
            "LAYER_EDGE 32769 2 32769 3 3 2 1 1 1 0 4 .8 .5 .8 .5 .8 .5 .8 .5",
            "LAYER_WITNESS 32769 2 12 1 2 3 4 5 6 7 8 9 10 11 12",
            "WITNESS_SOURCE 32769 2 10 1 2 3 4 5 6 7 8 9 10",
            "WITNESS_SOURCE 32769 3 4 1 2 3 4",
            "WITNESS_REGIONS 32769 3 1 0","GRID_ROLES 32769 2 3",
            "GRID_ROLE_SCORE 32769 2 .8 .8 .8 .8 0","GRID_ROLE_SCORE 32769 3 .5 .5 .5 .5 0",
            "GRID_ROLE_SCORE 32769 4 .4 .4 .4 .4 0","GRID_NATIVE NONE","GRID_RESELECT NONE","GRID_TERMINAL BASE",rows[-1]]
        result=run(conflict)
        for forged in ("GRID_NATIVE 4 32769 2","GRID_NATIVE 4 32769 3"):
            with self.assertRaises(ValueError):
                run([forged if line=="GRID_NATIVE NONE" else line for line in conflict])
        with self.assertRaises(ValueError):
            run([line for line in conflict if line!="GRID_NATIVE NONE"])
        self.assertIsNone(result[3]["profile"])
        self.assertIsNone(result[3]["after"]["bpm"])
        self.assertEqual(result[5]["trial"]["frame_witness"]["pairs"][0]["proposed_only"],6)
        self.assertEqual(result[5]["strict"]["bpm"],72.)
        bad=[line.replace("1 0","1 2") if line.startswith("WITNESS_REGIONS ") else line for line in conflict]
        with self.assertRaises(ValueError):
            run(bad)
        with self.assertRaises(ValueError):
            run([x for x in terminal if not x.startswith("SECTION ")])

    def test_terminal_grid_requires_complete_original_source_and_veto_replay(self):
        from unittest.mock import patch
        board={(4,32769,2):120.,(4,32769,3):240.}
        key=[4,32769,2]
        base=(None,"base_unchanged",board)
        proof=((base,None,None,None,False),(base,None,None,None,False))
        def rows(winners=(2,2,2,2)):
            out=[]
            for serial in (2,3):
                for i,winner in enumerate(winners):
                    start=i*(pulse.matrix.FRAMES//4)
                    # Explicit chronological witness; no conditional construction
                    # of the expected winner and no dependence on case labels.
                    energy=48 if winner==serial else 2
                    end=start+pulse.matrix.FRAMES//4
                    out.append(f"GRID_SECTION 4 32769 {serial} {start} {end} 24 12 12 100 {energy} 5 {start+1} {start+12000}")
            return out
        def profile(winners):
            return pulse.parse_profile([line.split() for line in rows(winners)],board,tuple(key))
        # Verify the exact preconditions before testing marker admission.
        stable=profile((2,2,2,2))
        rival=profile((3,3,3,3))
        change=profile((2,2,3,3))
        self.assertIsNone(pulse.replay_section_preference(stable))
        self.assertIsNone(pulse.replay_transition(stable,tuple(key)))
        self.assertEqual(pulse.replay_section_preference(rival),((4,32769,3),240.))
        self.assertIsNone(pulse.replay_section_preference(change))
        self.assertEqual(pulse.replay_transition(change,tuple(key)),
                         (tuple(key),(4,32769,3),pulse.matrix.FRAMES//2))
        trial={"frame_witness":{"source":key,"pairs":[{"rival":[4,32769,3],"bins":[[4,8,8,4]]*4}]}}
        with patch.object(pulse.conflicts,"guarded_single_grid",return_value=key):
            positive=["GRID_TERMINAL PROMOTE 4 32769 2 120"]+rows()
            self.assertEqual(pulse.admit_terminal_grid(positive,proof,trial),{"source":key,"bpm":120.,"route":"promote"})
            for winners in ((3,3,3,3),(2,2,3,3),(3,3,2,2)):
                with self.subTest(winners=winners):
                    negative=["GRID_TERMINAL VETO 4 32769 2 120"]+rows(winners)
                    self.assertEqual(pulse.admit_terminal_grid(negative,proof,trial)["route"],"veto")
                    with self.assertRaises(ValueError):
                        pulse.admit_terminal_grid(["GRID_TERMINAL PROMOTE 4 32769 2 120"]+rows(winners),proof,trial)
            for bad in (positive[:-1],["GRID_TERMINAL PROMOTE 4 32769 3 240"]+rows(),
                        ["GRID_TERMINAL VETO 4 32769 2 120"]+rows(),["GRID_TERMINAL BASE"],
                        [positive[0],positive[1].replace("24 12 12","24 13 12"),*positive[2:]]):
                with self.assertRaises(ValueError):
                    pulse.admit_terminal_grid(bad,proof,trial)
        with patch.object(pulse.conflicts,"guarded_single_grid",return_value=None):
            self.assertEqual(pulse.admit_terminal_grid(["GRID_TERMINAL BASE"],proof,None)["route"],"base")
            with self.assertRaises(ValueError):
                pulse.admit_terminal_grid(positive,proof,None)
        for bad in ("HOLD base_unchanged\nCOMPLETE 384000",
                    "GRID_TERMINAL BASE\nGRID_TERMINAL BASE",
                    "GRID_SECTION x\nGRID_TERMINAL BASE"):
            with self.assertRaises(ValueError):
                pulse.split_terminal_grid(bad)

    def test_existing_metric_preference_unchanged(self):
        r=pulse.parse(receipt(head="HOLD spectral_cover_grid_conflict",previous="PREFERENCE 4 32769 2 72"))
        x=pulse.evaluate(pulse.matrix.cases()[0],r)
        self.assertEqual(x["research"],x["pulse_research"])
        self.assertEqual(x["research"]["result"],"correct")

if __name__=="__main__":
    unittest.main()
