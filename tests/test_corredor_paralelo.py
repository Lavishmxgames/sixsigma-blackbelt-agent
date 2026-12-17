"""Tests for scripts/run_tests_parallel.py, the runner that CI uses as its gate (issue #198). Each case builds a
small invented tests/ folder and runs the runner on it."""
import contextlib
import io
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "run_tests_parallel.py"
sys.path.insert(0, str(SCRIPT.parent))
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
        inicio = time.monotonic()
        codigo, salida = self.correr({"test_cuelga.py": caso(cuelga)}, "--timeout", "3")
        self.assertEqual(codigo, 1)
        self.assertIn("passed the timeout of 3 s", salida)
        self.assertLess(time.monotonic() - inicio, 30)
        if sys.platform != "win32":  # without the group kill the child keeps the pipes open and they are given up
            self.assertNotIn("could not be read", salida)

    @unittest.skipIf(sys.platform == "win32", "uses POSIX sessions")
    def test_a_process_outside_the_group_does_not_hang_the_runner(self):
        suelto = ("subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(40)'], start_new_session=True)\n"
                  "time.sleep(40)")
        inicio = time.monotonic()
        with mock.patch.object(corredor, "ESPERA_FINAL", 2):
            codigo, salida = self.correr({"test_suelto.py": caso(suelto)}, "--timeout", "3")
        self.assertEqual(codigo, 1)
        self.assertIn("could not be read", salida)
        self.assertLess(time.monotonic() - inicio, 30)

    def interrumpir(self, senal: int, ignorada: bool = False) -> tuple[int, int, int, float]:
        """Runs the runner on 4 slow files, 2 at a time, and sends `senal` to its group once 2 have started.
        Returns the exit code, the files started and finished, and the seconds it took to exit."""
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            (raiz / "scripts").mkdir()
            (raiz / "tests").mkdir()
            shutil.copy(SCRIPT, raiz / "scripts")
            for i in range(4):  # each file leaves a mark when it starts and another when it ends
                cuerpo = f"open('empezo{i}', 'w').close()\ntime.sleep({3 if ignorada else 20})\n" \
                         f"open('termino{i}', 'w').close()"
                (raiz / "tests" / f"test_{i}.py").write_text(caso(cuerpo), encoding="utf-8")
            # The signal starts as the test says, whatever the parent ignores (a background shell ignores SIGINT)
            inicial = signal.SIG_IGN if ignorada else signal.SIG_DFL
            p = subprocess.Popen([sys.executable, str(raiz / "scripts" / SCRIPT.name), "-j", "2"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
                                 preexec_fn=lambda: signal.signal(senal, inicial))
            limite = time.monotonic() + 30
            while len(list(raiz.glob("empezo*"))) < 2 and time.monotonic() < limite:
                time.sleep(0.1)
            inicio = time.monotonic()
            os.killpg(p.pid, senal)
            codigo = p.wait(timeout=60)
            return (codigo, len(list(raiz.glob("empezo*"))), len(list(raiz.glob("termino*"))),
                    time.monotonic() - inicio)

    @unittest.skipIf(sys.platform == "win32", "sends POSIX signals")
    def test_interrupting_stops_the_running_files_and_the_queued_ones(self):
        for senal in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            with self.subTest(senal=senal):
                codigo, empezados, terminados, segundos = self.interrumpir(senal)
                self.assertEqual(codigo, -signal.SIGINT)  # the KeyboardInterrupt path, not killed by the signal
                self.assertEqual((empezados, terminados), (2, 0))
                self.assertLess(segundos, 10)

    def test_a_second_signal_cannot_cut_the_cleanup_short(self):
        anteriores = {s: signal.getsignal(s) for s in corredor.SENALES}
        try:
            with self.assertRaises(KeyboardInterrupt):
                corredor.interrumpir(signal.SIGTERM, None)
            self.assertEqual([signal.getsignal(s) for s in corredor.SENALES], [signal.SIG_IGN] * len(anteriores))
        finally:
            for s, anterior in anteriores.items():
                signal.signal(s, anterior)

    @unittest.skipIf(sys.platform == "win32", "sends POSIX signals")
    def test_an_ignored_hangup_stays_ignored(self):
        codigo, empezados, terminados, _ = self.interrumpir(signal.SIGHUP, ignorada=True)  # as under nohup
        self.assertEqual((codigo, empezados, terminados), (0, 4, 4))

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
