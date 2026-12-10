"""Tests for the output encoding of the script (issue #94).

On Windows, when PYTHONUTF8 is not set, a pipe or a redirect uses the ANSI code page (cp1252) and printing
"≥" raised UnicodeEncodeError. The script must write UTF-8 whatever the environment says.
All data is invented.
"""
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402

# Two small groups. The Mann-Whitney report prints "≥" in the decision text and "α" in the rule, and the
# text has accents. None of "≥" and "α" exists in cp1252.
DATOS = "g,x\n" + "".join(f"A,{v}\n" for v in (0.8, 0.83, 1.89, 1.04, 1.45)) \
    + "".join(f"B,{v}\n" for v in (1.15, 0.88, 0.9, 0.74, 1.21))


class SalidaUtf8(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, codificacion: str, *extra: str) -> subprocess.CompletedProcess:
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(DATOS, encoding="utf-8")
        entorno = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": codificacion}
        return subprocess.run([sys.executable, str(SCRIPT), "mann-whitney", str(ruta), "--col", "x", "--grupo", "g", *extra],
                              capture_output=True, env=entorno)

    def test_writes_utf8_to_a_pipe_even_with_a_legacy_code_page(self):
        # With PYTHONIOENCODING=cp1252 the old code failed on "α" and "≥", which cp1252 cannot encode.
        p = self.correr("cp1252")
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        salida = p.stdout.decode("utf-8")
        self.assertIn("≥", salida)
        self.assertIn("ó", salida)

    def test_json_output_keeps_accents_unescaped(self):
        p = self.correr("cp1252", "--json")
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        self.assertIn("≥", p.stdout.decode("utf-8"))

    def test_a_stream_that_cannot_be_reconfigured_is_left_alone(self):
        # StringIO has no reconfigure: the stream objects must stay the same and nothing is raised.
        salida, error = io.StringIO(), io.StringIO()
        original = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = salida, error
        try:
            ss.usar_utf8_en_la_salida()
            self.assertIs(sys.stdout, salida)
            self.assertIs(sys.stderr, error)
        finally:
            sys.stdout, sys.stderr = original

    def test_a_stream_whose_reconfigure_fails_is_left_alone(self):
        # reconfigure can raise ValueError (unsupported value), OSError (broken stream) or TypeError.
        for excepcion in (ValueError, OSError, TypeError):
            with self.subTest(excepcion=excepcion.__name__):
                class Falso:
                    def reconfigure(self, **kwargs):
                        raise excepcion("no se puede")
                salida, error = Falso(), Falso()
                original = sys.stdout, sys.stderr
                sys.stdout, sys.stderr = salida, error
                try:
                    ss.usar_utf8_en_la_salida()
                    self.assertIs(sys.stdout, salida)
                    self.assertIs(sys.stderr, error)
                finally:
                    sys.stdout, sys.stderr = original

    def test_stderr_is_switched_to_utf8_too(self):
        # Both streams start as cp1252. A fix that touches only stdout leaves stderr unable to write "≥".
        out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", newline="\n")
        err = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", newline="\n")
        original = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = out, err
        try:
            ss.usar_utf8_en_la_salida()
            print("≥ α", file=sys.stderr)
            err.flush()
            escrito = err.buffer.getvalue()
        finally:
            sys.stdout, sys.stderr = original
        self.assertEqual(out.encoding, "utf-8")
        self.assertEqual(err.encoding, "utf-8")
        self.assertEqual(escrito.decode("utf-8").strip(), "≥ α")

    def test_each_stream_keeps_its_error_handler(self):
        # reconfigure(encoding=...) without errors resets the handler to "strict". stderr starts with
        # "backslashreplace": under "strict" an error message with an unencodable character (such as a
        # file name with bytes that are not UTF-8, a lone surrogate) would raise and print nothing.
        out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="surrogateescape", newline="\n")
        err = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="backslashreplace", newline="\n")
        original = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = out, err
        try:
            ss.usar_utf8_en_la_salida()
            print("Error: 'datos\udce9.csv' ≥", file=sys.stderr)
            err.flush()
            escrito = err.buffer.getvalue()
        finally:
            sys.stdout, sys.stderr = original
        self.assertEqual(out.errors, "surrogateescape")
        self.assertEqual(err.errors, "backslashreplace")
        self.assertEqual(escrito.decode("utf-8").strip(), "Error: 'datos\\udce9.csv' ≥")

    def test_a_text_stream_is_switched_to_utf8(self):
        original = sys.stdout
        envoltura = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", newline="\n")
        sys.stdout = envoltura
        try:
            ss.usar_utf8_en_la_salida()
            print("≥ λ")
            envoltura.flush()
            escrito = envoltura.buffer.getvalue()
        finally:
            sys.stdout = original
        self.assertEqual(escrito.decode("utf-8").strip(), "≥ λ")


if __name__ == "__main__":
    unittest.main()
