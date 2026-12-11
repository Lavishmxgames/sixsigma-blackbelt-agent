"""A date column used as a measurement (issue #142). All data is invented.

From Excel a date column arrives as a date type. As a number it is a count since 1970, and an empty cell is
-9.2e18: `resumen` gave a mean of -2.3e18 and reported no ignored rows.
"""
import datetime as dt
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
DIA = dt.datetime(2026, 1, 1)


class ColumnasDeFecha(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        fechas = [DIA + dt.timedelta(days=i) for i in range(12)]
        self.datos = pd.DataFrame({
            "completa": fechas,
            "con_hueco": [None if i == 1 else f for i, f in enumerate(fechas)],
            "peso": [10.0 + 0.1 * (i % 5) for i in range(12)],
            "grupo": ["A", "B"] * 6,
        })
        self.ruta = Path(self.dir.name) / "datos.xlsx"
        self.datos.to_excel(self.ruta, index=False)

    def correr(self, comando, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), comando, str(self.ruta), *args],
                              capture_output=True, encoding="utf-8")

    def test_a_date_column_is_rejected_with_and_without_gaps(self):
        casos = (("resumen", "--col", "{c}"),
                 ("regresion", "--y", "peso", "--x", "{c}"),
                 ("correlacion", "--col", "peso", "{c}"),
                 ("prueba-t", "--col", "{c}", "--grupo", "grupo"),
                 ("carta-imr", "--col", "{c}"))
        for columna in ("completa", "con_hueco"):
            for comando, *args in casos:
                with self.subTest(comando=comando, columna=columna):
                    p = self.correr(comando, *[a.format(c=columna) for a in args])
                    self.assertNotEqual(p.returncode, 0)
                    self.assertIn(f"la columna '{columna}' tiene fechas", p.stderr)
                    self.assertNotIn("Traceback", p.stderr)
                    self.assertNotIn("Warning", p.stderr)
                    self.assertEqual(p.stdout.strip(), "")

    def test_a_date_column_next_to_the_measurement_does_not_matter(self):
        p = self.correr("resumen", "--col", "peso")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("n: 12", p.stdout)

    def test_dates_still_work_as_group_labels(self):
        self.datos["dia"] = [DIA, DIA + dt.timedelta(days=1)] * 6
        self.datos.to_excel(self.ruta, index=False)
        p = self.correr("prueba-t", "--col", "peso", "--grupo", "dia")
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_a_duration_column_is_rejected_too(self):
        sys.path.insert(0, str(RAIZ / "herramientas"))
        self.addCleanup(sys.path.remove, str(RAIZ / "herramientas"))
        import sixsigma_stats
        duraciones = pd.Series([pd.Timedelta(minutes=5), pd.NaT], name="espera")
        with self.assertRaises(SystemExit) as error:
            sixsigma_stats.numerico(duraciones)
        self.assertIn("'espera' tiene fechas o duraciones", str(error.exception))


if __name__ == "__main__":
    unittest.main()
