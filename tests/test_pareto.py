"""Tests for the pareto command, with expected values computed by hand."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402


class TestPareto(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def csv(self, datos: dict) -> str:
        ruta = Path(self.dir.name) / "datos.csv"
        pd.DataFrame(datos).to_csv(ruta, index=False)
        return str(ruta)

    def correr(self, datos: dict, cantidad=None, grafica=None) -> dict:
        return ss.cmd_pareto(Namespace(archivo=self.csv(datos), categoria="Defecto",
                                       cantidad=cantidad, grafica=grafica))

    def test_counts_rows_sorts_and_stops_at_exactly_80(self):
        # 20 rows: A=10 (50 %), B=6 (30 %), C=3 (15 %), D=1 (5 %)
        res = self.correr({"Defecto": ["C"] * 3 + ["A"] * 10 + ["D"] + ["B"] * 6})
        self.assertEqual(res["total"], 20)
        self.assertEqual([f["categoria"] for f in res["tabla"]], ["A", "B", "C", "D"])
        self.assertEqual([f["conteo"] for f in res["tabla"]], [10, 6, 3, 1])
        self.assertEqual([f["pct"] for f in res["tabla"]], [50.0, 30.0, 15.0, 5.0])
        self.assertEqual([f["pct_acumulado"] for f in res["tabla"]], [50.0, 80.0, 95.0, 100.0])
        self.assertEqual(res["categorias_hasta_80pct"], ["A", "B"])

    def test_quantity_column_adds_repeated_categories(self):
        # X = 2 + 5 = 7, Y = 3: total 10, so X is 70 % and Y closes at 100 %
        res = self.correr({"Defecto": ["X", "Y", "X"], "Piezas": [2, 3, 5]}, cantidad="Piezas")
        self.assertEqual([(f["categoria"], f["conteo"]) for f in res["tabla"]], [("X", 7), ("Y", 3)])
        self.assertEqual(res["categorias_hasta_80pct"], ["X", "Y"])

    def test_missing_values_are_ignored_with_a_warning(self):
        aviso = io.StringIO()
        ss._IGNORADAS.clear()
        with contextlib.redirect_stderr(aviso):
            res = self.correr({"Defecto": ["A", None, "B", "A"], "Piezas": [4, 9, None, 1]},
                              cantidad="Piezas")
        self.assertEqual(res["total"], 5)
        # The ignored rows are reported by informe_lectura, like in every command: file rows 3 and 4
        self.assertEqual(ss.informe_lectura(res)["filas_ignoradas"]["cantidad"], 2)
        self.assertIn("2 filas", aviso.getvalue())

    def test_numeric_codes_keep_their_form_when_a_value_is_empty(self):
        with contextlib.redirect_stderr(io.StringIO()):
            res = self.correr({"Defecto": [101, 101, None, 202], "Piezas": [1, 1, 1, 1]})
        self.assertEqual([f["categoria"] for f in res["tabla"]], ["101", "202"])

    def test_negative_or_zero_quantities_are_errors(self):
        for piezas in ([5, -1], [0, 0]):
            with self.subTest(piezas=piezas), self.assertRaises(SystemExit):
                self.correr({"Defecto": ["A", "B"], "Piezas": piezas}, cantidad="Piezas")

    def test_chart_is_a_png(self):
        ruta = Path(self.dir.name) / "pareto.png"
        self.correr({"Defecto": ["A", "A", "B"]}, grafica=str(ruta))
        self.assertEqual(ruta.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_command_line(self):
        ruta = self.csv({"Defecto": ["A", "A", "B"]})
        out = subprocess.run([sys.executable, str(SCRIPT), "pareto", ruta, "--categoria", "Defecto", "--json"],
                             capture_output=True, encoding="utf-8", check=True).stdout
        self.assertEqual(json.loads(out)["total"], 3)


if __name__ == "__main__":
    unittest.main()
