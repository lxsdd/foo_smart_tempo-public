import copy
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import music_matrix_native as m

def manifest(shard=0):
    return {"schema":m.SCHEMA,"shard":shard,"sample_rate":16000,"channels":1,
            "bits_per_sample":16,"frames":384000,"fixture_count":40,
            "fixtures":[{"index":i,"case_id":c[0],"file":f"fixture_{i:03d}.wav",
                         "wav_sha256":f"{i:064x}","pcm_sha256":f"{i+1000:064x}",
                         "pcm16_sha256":f"{i+2000:064x}"}
                        for i,c in enumerate(m.shard_cases(shard),12)]}

class MusicNativeTests(unittest.TestCase):
    def test_partition(self):
        rows=[c for shard in range(m.SHARDS) for c in m.shard_cases(shard)]
        self.assertEqual(len(rows),1000)
        self.assertEqual(set(rows),set(m.matrix.cases()))
        for shard in range(m.SHARDS):
            self.assertEqual(len(m.shard_cases(shard)),40)
            self.assertEqual(len({c[1] for c in m.shard_cases(shard)}),10)
        for bad in (-1,25,True):
            with self.assertRaises(ValueError):
                m.shard_cases(bad)

    def test_strict_manifest(self):
        valid=manifest()
        self.assertEqual(len(m.validate_manifest(valid)),40)
        mutations=[lambda x:x.update(shard=1),lambda x:x.update(fixture_count=39),
                   lambda x:x["fixtures"].pop(),lambda x:x["fixtures"][0].update(index=0),
                   lambda x:x["fixtures"][0].update(file="../fixture_012.wav"),
                   lambda x:x["fixtures"][0].update(bpm=120),
                   lambda x:x["fixtures"][0].update(pcm_sha256="g"*64),
                   lambda x:x["fixtures"][1].update(pcm16_sha256=x["fixtures"][0]["pcm16_sha256"])]
        for mutate in mutations:
            bad=copy.deepcopy(valid);mutate(bad)
            with self.assertRaises(ValueError):
                m.validate_manifest(bad)

    def test_exact_native_pcm_bridge(self):
        import hashlib
        from generate_smart_tempo_v3_corpus import wav_for, normalized_float32_pcm_sha256
        c=m.shard_cases(0)[0]
        pcm=m.matrix.render(c)
        self.assertEqual(len(pcm),768000)
        wav=wav_for(pcm)
        self.assertEqual(wav[44:],pcm)
        self.assertEqual(len(wav),768044)
        self.assertNotEqual(hashlib.sha256(pcm).hexdigest(),normalized_float32_pcm_sha256(pcm))

    def test_scoring_after_original_admission(self):
        import score_smart_tempo_v3_music_shard as s
        from unittest.mock import patch
        with patch.object(s,"admit",side_effect=ValueError("native proof missing")) as gate:
            with self.assertRaisesRegex(ValueError,"native proof missing"):
                s.score(manifest(),[{}, {}, {}, {}],"123","1","a"*40)
            gate.assert_called_once()
        c=m.shard_cases(0)[0]
        self.assertEqual(s.outcome(c,m.matrix.reference(c)[0]),"correct")
        self.assertEqual(s.outcome(c,None),"held")
        self.assertEqual(s.outcome(c,999),"wrong")

    def test_original_auditors_default_to_frozen_protocol(self):
        from audit_smart_tempo_v3_probe_receipts import audit
        from audit_smart_tempo_v3_legacy_probe_receipts import audit as legacy
        for fn in (lambda:audit(manifest(),{}),lambda:legacy(manifest(),{},"123","1","x86")):
            with self.assertRaises(ValueError):
                fn()

if __name__=="__main__":
    unittest.main()
