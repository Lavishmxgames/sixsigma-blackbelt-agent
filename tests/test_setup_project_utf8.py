"""Tests for the UTF-8 decoding of the gh output in scripts/setup-project.py (issue #114).

subprocess.run(text=True) decodes with the system encoding, cp1252 on Windows, while gh prints UTF-8.
A title with accents or symbols came out garbled. A fake program that prints UTF-8 stands in for gh,
so no test needs gh, a network or an account. All text is invented.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "scripts" / "setup-project.py"
TEXTO = "Título con acentos, ñ, ≥ y “comillas” 日本"

spec = importlib.util.spec_from_file_location("setup_project", SCRIPT)
setup_project = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup_project)


class DecodificaUtf8(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.falso = Path(self.dir.name) / "falso_gh.py"
        self.falso.write_text(
            "import sys\n"
            "if sys.argv[1:2] == ['falla']:\n"
            "    sys.stderr.buffer.write('error con acentos: ñ'.encode('utf-8'))\n"
            "    sys.exit(3)\n"
            f"sys.stdout.buffer.write({TEXTO!r}.encode('utf-8'))\n",
            encoding="utf-8")

    def con_falso(self):
        return mock.patch.object(setup_project, "GH", [sys.executable, "-I", str(self.falso)])

    def test_gh_asks_subprocess_for_utf8(self):
        # Same on every system: the call states the encoding instead of trusting the system one.
        with mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as run:
            setup_project.gh("api", "user")
        self.assertEqual(run.call_args.kwargs.get("encoding"), "utf-8")

    def test_output_with_accents_and_symbols_is_read_as_is(self):
        with self.con_falso():
            self.assertEqual(setup_project.gh("issue", "list"), TEXTO)

    def test_output_is_read_as_is_when_python_uses_a_legacy_encoding(self):
        # The real case: Python without UTF-8 mode, as on Windows. Run in a child with the mode off.
        codigo = ("import importlib.util, sys\n"
                  "from unittest import mock\n"
                  f"spec = importlib.util.spec_from_file_location('sp', {str(SCRIPT)!r})\n"
                  "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
                  f"m.GH = [sys.executable, '-I', {str(self.falso)!r}]\n"
                  "sys.stdout.buffer.write(m.gh('issue', 'list').encode('utf-8'))\n")
        env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "utf-8"}
        r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertEqual(r.stdout.decode("utf-8"), TEXTO)

    def test_json_with_accents_is_parsed(self):
        falso_json = Path(self.dir.name) / "falso_json.py"
        falso_json.write_text(
            "import json, sys\n"
            f"sys.stdout.buffer.write(json.dumps({{'title': {TEXTO!r}}}, ensure_ascii=False).encode('utf-8'))\n",
            encoding="utf-8")
        with mock.patch.object(setup_project, "GH", [sys.executable, "-I", str(falso_json)]):
            self.assertEqual(setup_project.gh_json("issue", "view")["title"], TEXTO)

    def test_error_message_keeps_the_accents(self):
        with self.con_falso(), self.assertRaises(SystemExit) as cm:
            setup_project.gh("falla", "x", "y")
        self.assertIn("error con acentos: ñ", str(cm.exception.code))

    def test_tolerated_failure_returns_the_output(self):
        with self.con_falso():
            self.assertEqual(setup_project.gh("falla", "x", tolerar=True), "")


if __name__ == "__main__":
    unittest.main()
