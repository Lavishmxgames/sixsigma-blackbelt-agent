"""gage-rr when there is nothing to compare (issue #143). All data is invented.

With one operator left it gave "NO ACEPTABLE (>30 %)" with every percentage empty; with one part left, or the
same column given twice, it ended in a traceback.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


def estudio(medicion):
    """3 parts, 2 operators, 2 trials; `medicion(part, operator, trial)` gives the cell."""
    return "parte,op,med\n" + "".join(f"P{p},{o},{medicion(p, o, t)}\n"
                                      for p in (1, 2, 3) for o in "AB" for t in (1, 2))


def valor(p, o, t):
    return f"{10 + 0.1 * p + 0.02 * (o == 'B') + 0.01 * t:.2f}"


class SinComparacion(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, texto, parte="parte", operador="op", medicion="med"):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "gage-rr", str(ruta), "--parte", parte,
                               "--operador", operador, "--medicion", medicion], capture_output=True, encoding="utf-8")

    def assert_error(self, proceso, mensaje):
        self.assertNotEqual(proceso.returncode, 0)
        self.assertIn(mensaje, proceso.stderr)
        self.assertNotIn("Traceback", proceso.stderr)
        self.assertNotIn("Warning", proceso.stderr)
        self.assertEqual(proceso.stdout.strip(), "", "no verdict without a comparison")

    def test_one_operator_left(self):
        p = self.correr(estudio(lambda p, o, t: "" if o == "B" else valor(p, o, t)))
        self.assert_error(p, "quedan 3 parte(s) y 1 operador(es)")
        self.assertIn("fila", p.stderr)

    def test_one_part_left(self):
        p = self.correr(estudio(lambda p, o, t: valor(p, o, t) if p == 1 else ""))
        self.assert_error(p, "quedan 1 parte(s) y 2 operador(es)")

    def test_no_measurement_left(self):
        self.assert_error(self.correr(estudio(lambda p, o, t: "n/d")), "quedan 0 parte(s) y 0 operador(es)")

    def test_all_measurements_equal(self):
        self.assert_error(self.correr(estudio(lambda p, o, t: "10.0")), "todas las mediciones son iguales")

    def test_no_difference_between_trials(self):
        casos = {
            "enteros": lambda p, o, t: str(10 + p),
            "decimales": lambda p, o, t: f"{2.3 + 0.07 * p:.2f}",
            "una parte distinta": lambda p, o, t: "11" if p == 3 else "10",
            # Trials that differ by the smallest step a float can hold at this size. Whole numbers, so every
            # pandas version reads them exactly (long decimals are rounded by the oldest CSV reader)
            "solo ruido de coma flotante": lambda p, o, t: str(9_000_000_000_000_000 + 1000 * p + 2 * (t == 2)),
        }
        for nombre, medicion in casos.items():
            with self.subTest(nombre):
                self.assert_error(self.correr(estudio(medicion)), "repetibilidad")

    def test_one_different_trial_is_enough_to_calculate(self):
        p = self.correr(estudio(lambda p, o, t: str(10 + p + (t == 2 and p == 1 and o == "A"))))
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_repeated_column(self):
        for columnas in (("parte", "parte", "med"), ("med", "op", "med"), ("parte", "med", "med")):
            with self.subTest(columnas=columnas):
                self.assert_error(self.correr(estudio(valor), *columnas), "tres columnas distintas")

    def test_a_complete_study_still_works(self):
        p = self.correr(estudio(valor))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("operadores: 2", p.stdout)


if __name__ == "__main__":
    unittest.main()
