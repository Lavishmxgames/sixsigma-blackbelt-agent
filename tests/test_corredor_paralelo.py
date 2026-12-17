"""Tests for scripts/run_tests_parallel.py, the runner that CI uses as its gate (issue #198). Each case builds a
small invented tests/ folder and runs the runner on it."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import run_tests_parallel as corredor  # noqa: E402


def caso(cuerpo: str) -> str:
    return "import os, signal, subprocess, sys, time, unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n" \
        + "".join(f"        {linea}\n" for linea in cuerpo.split("\n"))


class Corredor(unittest.TestCase):
    def correr(self, archivos: dict, *args: str) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            for nombre, texto in archivos.items():
                ruta = raiz / "tests" / nombre
                ruta.parent.mkdir(parents=True, exist_ok=True)
                ruta.write_text(texto, encoding="utf-8")
            salida = io.StringIO()
            with mock.patch.object(corredor, "RAIZ", raiz), mock.patch.object(corredor, "TESTS", raiz / "tests"), \
                    contextlib.redirect_stdout(salida):
                codigo = corredor.main(list(args))
            return codigo, salida.getvalue()

    def test_pass_fail_and_skips(self):
        codigo, salida = self.correr({"test_bien.py": caso("pass"), "test_salta.py": caso("self.skipTest('x')")})
        self.assertEqual(codigo, 0, salida)
        self.assertIn("test_salta.py (1 tests, 1 skipped", salida)
        self.assertIn("Ran 2 tests, 1 skipped", salida)
        codigo, salida = self.correr({"test_mal.py": caso("self.fail('no')")})
        self.assertEqual(codigo, 1)
        self.assertIn("FAILED: test_mal.py", salida)

    def test_a_file_that_hangs_is_stopped_with_the_processes_it_started(self):
        cuelga = "subprocess.run([sys.executable, '-c', 'import time; time.sleep(60)'])"
        codigo, salida = self.correr({"test_cuelga.py": caso(cuelga)}, "--timeout", "3")
        self.assertEqual(codigo, 1)
        self.assertIn("passed the timeout of 3 s", salida)

    @unittest.skipIf(sys.platform == "win32", "Windows has no signals")
    def test_a_file_killed_by_a_signal_says_which(self):
        codigo, salida = self.correr({"test_muere.py": caso("os.kill(os.getpid(), signal.SIGKILL)")})
        self.assertEqual(codigo, 1)
        self.assertIn("died with signal 9", salida)

    def test_a_test_file_in_a_subfolder_fails_the_run(self):
        codigo, salida = self.correr({"test_bien.py": caso("pass"), "sub/test_oculto.py": caso("pass")})
        self.assertEqual(codigo, 1)
        self.assertIn("test_oculto.py", salida)


if __name__ == "__main__":
    unittest.main()
