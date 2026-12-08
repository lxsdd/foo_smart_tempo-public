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

    def test_existing_metric_preference_unchanged(self):
        r=pulse.parse(receipt(head="HOLD spectral_cover_grid_conflict",previous="PREFERENCE 4 32769 2 72"))
        x=pulse.evaluate(pulse.matrix.cases()[0],r)
        self.assertEqual(x["research"],x["pulse_research"])
        self.assertEqual(x["research"]["result"],"correct")

if __name__=="__main__":
    unittest.main()
