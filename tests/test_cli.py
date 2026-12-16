"""Smoke tests for the ``main.py`` command-line entry point."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAIN = PROJECT_ROOT / "main.py"


def run_cli(*arguments: str, input_text: str | None = None):
    return subprocess.run(
        [sys.executable, str(MAIN), *arguments],
        cwd=PROJECT_ROOT,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=60,
    )


class CommandLineTests(unittest.TestCase):
    def test_version_flag(self) -> None:
        result = run_cli("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CityCab 1.0.0", result.stdout)

    def test_help_flag(self) -> None:
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("taxi booking system", result.stdout.lower())
        self.assertIn("--gui", result.stdout)
        self.assertIn("--data-dir", result.stdout)
        self.assertIn("--demo", result.stdout)

    def test_console_starts_and_exits_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = run_cli(
                "--data-dir", directory, input_text="5\n"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("C I T Y C A B", result.stdout)
            self.assertIn("Goodbye", result.stdout)
            for filename in (
                "customers.csv",
                "drivers.csv",
                "admins.csv",
                "bookings.csv",
            ):
                self.assertTrue((Path(directory) / filename).exists())

    def test_demo_flag_creates_demo_data(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = run_cli(
                "--data-dir", directory, "--demo", input_text="5\n"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Demo customer: jane@example.com", result.stdout)
            self.assertIn("Demo bookings created", result.stdout)
            customers = (Path(directory) / "customers.csv").read_text(
                encoding="utf-8"
            )
            self.assertIn("jane@example.com", customers)


if __name__ == "__main__":
    unittest.main()
