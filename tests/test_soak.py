"""Negative controls for the replay verifier and append protection."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from soak import verify


class ReplayControls(unittest.TestCase):
    def test_bad_output(self):
        rows = [("add 1 1", "2"), ("shr -7 2", "-2")]
        for code, output, error in (
            (0, b"2\n", ValueError),
            (0, b"2\n-2\n0\n", ValueError),
            (0, b"2\n-1\n", ValueError),
            (1, b"2\n-2\n", RuntimeError),
        ):
            proc = subprocess.CompletedProcess(["driver"], code, output, b"")
            with self.subTest(code=code, output=output), patch("soak.subprocess.run", return_value=proc):
                with self.assertRaises(error):
                    verify(Path("driver"), rows, 165, 5)

    def test_existing_log_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "existing log.jsonl"
            path.write_bytes(b"keep this evidence\n")
            result = subprocess.run(
                [sys.executable, "-B", Path(__file__).with_name("soak.py"),
                 "--log", path, sys.executable],
                capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"log already exists", result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
            self.assertEqual(path.read_bytes(), b"keep this evidence\n")


if __name__ == "__main__":
    unittest.main()
