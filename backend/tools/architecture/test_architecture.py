"""Architecture test: fails the test run when a module boundary is crossed.

Runs the bundled modular-monolith checker over the backend. The project's quality gate is
100/100 with no errors or warnings, so the threshold is set to 100.
"""
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER = HERE / "check_boundaries.py"
PROJECT_ROOT = HERE.parents[1]  # backend/ (holds manage.py)
BASELINE = PROJECT_ROOT / "arch-baseline.json"  # optional ratchet; not used
MIN_SCORE = "100"


class ModuleBoundariesTest(unittest.TestCase):
    def test_modules_respect_their_boundaries(self):
        command = [sys.executable, str(CHECKER), str(PROJECT_ROOT), "--min-score", MIN_SCORE]
        if BASELINE.is_file():
            command += ["--baseline", str(BASELINE)]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(result.returncode, 0, "\n" + result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
