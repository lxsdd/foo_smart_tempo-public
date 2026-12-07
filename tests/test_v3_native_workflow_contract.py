"""Static contract for the exact-branch push v3 native workflow."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github/workflows/smart-tempo-v3-qualification.yml").read_text(encoding="utf-8")
SOURCE_WORKFLOW = (ROOT / ".github/workflows/source.yml").read_text(encoding="utf-8")
RUNNER = (ROOT / "tests/run_smart_tempo_v3_native_probe.ps1").read_text(encoding="utf-8")
SCORECARD = (ROOT / "tools/audit_smart_tempo_v3_scorecard.py").read_text(encoding="utf-8")
RECEIPT_AUDIT = (ROOT / "tools/audit_smart_tempo_v3_probe_receipts.py").read_text(encoding="utf-8")


class V3NativeWorkflowContract(unittest.TestCase):
    def test_exact_branch_push_only_and_registered_job_identity(self):
        self.assertIn(
            "on:\n  push:\n    branches:\n      - work/smart-tempo-v3-qualification\n",
            WORKFLOW,
        )
        self.assertNotIn("\n  pull_request:", WORKFLOW)
        self.assertNotIn("\n  workflow_dispatch:", WORKFLOW)
        self.assertIn("  smart-tempo-v3-qualification:", WORKFLOW)
        self.assertIn("Smart Tempo v3 Win32 x64 native No-Write host evidence", WORKFLOW)
        self.assertIn("ref: ${{ github.sha }}", WORKFLOW)
        self.assertIn("$expected = $env:GITHUB_SHA.ToLowerInvariant()", WORKFLOW)
        self.assertNotIn("expected_sha", WORKFLOW)
        self.assertNotIn("${{ inputs.", WORKFLOW)

    def test_alternative_source_job_preserves_all_original_native_gates(self):
        self.assertIn(
            "on:\n  push:\n    branches:\n      - main\n      - 'migration/**'\n"
            "      - work/smart-tempo-v3-qualification\n",
            SOURCE_WORKFLOW,
        )
        self.assertIn("  pull_request:\n    branches: [main]", SOURCE_WORKFLOW)
        self.assertIn("  workflow_dispatch:", SOURCE_WORKFLOW)
        marker = "\n  smart-tempo-v3-qualification:\n"
        self.assertEqual(SOURCE_WORKFLOW.count(marker), 1)
        alt = "  smart-tempo-v3-qualification:\n" + SOURCE_WORKFLOW.split(marker, 1)[1]
        fence = (
            "    if: github.event_name == 'push' && "
            "github.repository == 'lxsdd/foo_smart_tempo-public' && "
            "github.ref == 'refs/heads/work/smart-tempo-v3-qualification'\n"
        )
        self.assertEqual(alt.count(fence), 1)
        self.assertEqual(
            alt.replace(fence, "", 1).rstrip(),
            WORKFLOW.split("\njobs:\n", 1)[1].rstrip(),
        )
        self.assertNotIn("upload-artifact", alt.lower())

    def test_both_real_host_architectures_and_exact_receipt_audits_are_mandatory(self):
        for token in ("Run real Win32 foobar2000 decoder", "Run real x64 foobar2000 decoder",
                      "Audit exact Win32 native receipts", "Audit exact x64 native receipts",
                      "audit_smart_tempo_v3_probe_receipts.py"):
            self.assertIn(token, WORKFLOW)

    def test_exact_reviewed_engine_commit_and_imported_subtree_are_pinned(self):
        commit = "82704a934af71a005c0655726c6259caf1e61ada"
        self.assertIn(f"V3_ENGINE_SHA: {commit}", WORKFLOW)
        self.assertIn(f'PINNED_ENGINE_SHA = "{commit}"', SCORECARD)
        self.assertIn(f'PINNED_ENGINE_SHA = "{commit}"', RECEIPT_AUDIT)
        self.assertIn("if ($tree -cne 'aa514ff6820abae4b932bf5729bbe3c84b07e1d7')", WORKFLOW)

    def test_probe_is_temp_only_and_does_not_receive_oracle_labels(self):
        for token in ("SMART_TEMPO_V3_PROBE", "SMART_TEMPO_V3_TOKEN", "SMART_TEMPO_V3_INDEX",
                      "SMART_TEMPO_CI_FIXTURE", "Stamp $target", "No-write fixture identity changed",
                      "Unexpected file/metadata/CUE output", "source_path=$name"):
            self.assertIn(token, RUNNER)
        self.assertNotIn("references.json", RUNNER)
        self.assertNotIn("reference_bpm", RUNNER.lower())
        self.assertIn("audit_smart_tempo_v3_probe_receipts.py", WORKFLOW)
        self.assertNotIn("upload-artifact", WORKFLOW.lower())


if __name__ == "__main__":
    unittest.main()

