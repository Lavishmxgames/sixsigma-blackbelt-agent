"""Tests for .github/scripts/check_pr_labels.py, the label and milestone rule of the Policy workflow. Issue #100."""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / ".github" / "scripts" / "check_pr_labels.py"
spec = importlib.util.spec_from_file_location("check_pr_labels", SCRIPT)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

FULL = ["type: bug", "area: infra", "phase: 1", "priority: medium"]


class MissingTest(unittest.TestCase):
    def test_all_present(self):
        self.assertEqual(check.missing(FULL, "Phase 1: Green Belt onboarding"), [])

    def test_missing_type(self):
        errors = check.missing([n for n in FULL if not n.startswith("type")], "M")
        self.assertEqual(errors, ["Missing a label that starts with: type: "])

    def test_missing_area(self):
        errors = check.missing([n for n in FULL if not n.startswith("area")], "M")
        self.assertEqual(errors, ["Missing a label that starts with: area: "])

    def test_missing_phase(self):
        errors = check.missing([n for n in FULL if not n.startswith("phase")], "M")
        self.assertEqual(errors, ["Missing a label that starts with: phase: "])

    def test_missing_milestone(self):
        for milestone in (None, "", "  "):
            self.assertEqual(check.missing(FULL, milestone), ["Missing milestone"])

    def test_empty_labels_and_no_milestone(self):
        self.assertEqual(len(check.missing([], None)), 4)

    def test_label_must_start_with_prefix(self):
        # "subtype: x" or "type:x" must not count
        self.assertEqual(len(check.missing(["subtype: x", "type:x", "area: a", "phase: 1"], "M")), 1)

    def test_prefix_is_case_sensitive(self):
        # The original step used grep ",type: ", which is case sensitive, so "Type: bug" does not count
        errors = check.missing(["Type: bug", "TYPE: bug", "area: a", "phase: 1"], "M")
        self.assertEqual(errors, ["Missing a label that starts with: type: "])

    def test_comma_inside_a_label_does_not_count(self):
        # One label named "x,type: y" is not a type: label. The old grep on a comma joined list counted it
        errors = check.missing(["x,type: y", "area: a", "phase: 1"], "M")
        self.assertEqual(errors, ["Missing a label that starts with: type: "])


class CommandLineTest(unittest.TestCase):
    def run_script(self, text):
        return subprocess.run([sys.executable, str(SCRIPT)], input=text, capture_output=True, text=True)

    def test_exit_codes(self):
        ok = self.run_script(json.dumps({"labels": FULL, "milestone": "M"}))
        self.assertEqual(ok.returncode, 0)
        bad = self.run_script(json.dumps({"labels": [], "milestone": None}))
        self.assertEqual(bad.returncode, 1)
        self.assertIn("Missing milestone", bad.stdout)
        invalid = self.run_script("not json")
        self.assertEqual(invalid.returncode, 2)
        self.assertIn("Could not read the GitHub API response", invalid.stdout)
        self.assertEqual(self.run_script("{}").returncode, 2)


if __name__ == "__main__":
    unittest.main()
