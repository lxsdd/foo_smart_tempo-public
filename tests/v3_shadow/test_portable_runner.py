"""Development runner regressions; no audio or native-host qualification."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import run_portable_tests as runner


class RunnerTests(unittest.TestCase):
    def test_existing_summary_formats(self):
        for summary in ("TOTAL 7 PASS / 0 FAIL", "7 PASS 0 FAIL", "TOTAL 7/7",
                        "7/7 PASS", "TOTAL 7", "TOTAL 7 PASS", "7 tests passed"):
            with self.subTest(summary=summary):
                self.assertEqual(runner.assertion_count("PASS sample\n" + summary + "\n", ""), 7)

    def test_invalid_summaries(self):
        for summary in ("", "hello", "PASS sample", "TOTAL 0", "TOTAL 0/0",
                        "TOTAL 7/8", "8/7 PASS", "TOTAL 7 PASS / 1 FAIL",
                        "7 PASS 1 FAIL", "TOTAL -1", "TOTAL 7 trailing", "TOTAL 1234567890",
                        "FAIL sample\nTOTAL 7", "ERROR sample\nTOTAL 7", "TOTAL 7\ntrailer"):
            with self.subTest(summary=summary):
                self.assertIsNone(runner.assertion_count(summary, ""))
        self.assertIsNone(runner.assertion_count("TOTAL 7", "sanitizer error"))
        self.assertIsNone(runner.assertion_count("", "TOTAL 7"))

    def test_process_failures(self):
        with patch.object(runner.subprocess, "run", side_effect=subprocess.TimeoutExpired("x", 1)):
            self.assertEqual(runner.run_command(["x"], 1)[0], "TIMEOUT")
        with patch.object(runner.subprocess, "run", side_effect=OSError("missing")):
            self.assertEqual(runner.run_command(["x"], 1)[0], "ERROR")

    def test_real_compilation_and_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            options = SimpleNamespace(cxx=os.environ.get("CXX", "g++"), sanitize=False,
                                      compile_timeout=60, run_timeout=10)
            cases = (
                ("valid", 'std::cout << "TOTAL 2/2\\n";', "PASS", 2, "run"),
                ("empty", "return 0;", "FAIL", None, "run"),
                ("zero", 'std::cout << "TOTAL 0/0\\n";', "FAIL", None, "run"),
                ("failure", 'std::cout << "TOTAL 2/2\\n"; return 1;', "FAIL", None, "run"),
                ("stderr", 'std::cerr << "TOTAL 2/2\\n";', "FAIL", None, "run"),
                ("error", 'std::cout << "TOTAL 2/2\\n"; std::cerr << "error\\n";', "FAIL", None, "run"),
                ("broken", "invalid C++", "FAIL", None, "compile"),
            )
            for name, body, status, count, stage in cases:
                with self.subTest(name=name):
                    (root / (name + ".cpp")).write_text("#include <iostream>\nint main(){" + body + "}\n")
                    result = runner.run_test(name, root, root, options)
                    self.assertEqual((result["status"], result.get("assertions"), result["stage"]),
                                     (status, count, stage))

    def test_manifest_and_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def invoke(args):
                output = io.StringIO()
                with patch.object(runner, "__file__", str(root / "runner.py")), \
                     patch.object(runner, "PORTABLE", ("test_a", "test_b")), \
                     patch.object(runner, "NATIVE_ONLY", ("test_win",)), \
                     patch.object(runner, "run_test", return_value={"status": "PASS", "assertions": 3}), \
                     patch("sys.argv", ["runner.py", *args]), contextlib.redirect_stdout(output):
                    code = runner.main()
                return code, json.loads(output.getvalue().splitlines()[-1])
            (root / "test_a.cpp").touch()
            self.assertEqual(invoke([])[0], 1)
            self.assertEqual(invoke(["--only", "test_a"])[1]["scope"], "PARTIAL_PORTABLE")
            (root / "test_b.cpp").touch()
            code, result = invoke(["--only", "test_a", "test_b"])
            self.assertEqual((code, result["scope"], result["assertions_passed"]), (0, "PARTIAL_PORTABLE", 6))
            (root / "test_win.cpp").touch()
            code, result = invoke([])
            self.assertEqual((code, result["scope"], result["assertions_passed"]), (0, "FULL_PORTABLE", 6))
            (root / "test_unknown.cpp").touch()
            self.assertEqual(invoke([])[0], 1)


if __name__ == "__main__":
    unittest.main()
