"""Tests for clear answers to impossible or unsupported input (issues #149, #150 and #159). Invented data only."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

SCRIPT = Path(__file__).resolve().parent.parent / "herramientas" / "sixsigma_stats.py"


def script(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8")


class ConteosDeSigma(unittest.TestCase):
    def assert_clear_error(self, r, text: str):
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(text, r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_impossible_counts_stop(self):
        for defectos in ("-3", "101"):
            with self.subTest(defectos=defectos):
                self.assert_clear_error(script("sigma", "--defectos", defectos, "--unidades", "100"),
                                        "--defectos debe estar entre 0 y 100")

    def test_units_and_opportunities_must_be_positive(self):
        for extra in (("--unidades", "0"), ("--unidades", "-5"), ("--unidades", "10", "--oportunidades", "0")):
            with self.subTest(extra=extra):
                self.assert_clear_error(script("sigma", "--defectos", "1", *extra), "deben ser 1 o más")

    def test_several_opportunities_allow_more_defects_than_units(self):
        r = script("sigma", "--defectos", "200", "--unidades", "100", "--oportunidades", "5", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["rendimiento_pct"], 60.0)

    def test_the_limits_are_accepted(self):
        for defectos, dpmo in (("0", 0.0), ("100", 1000000.0)):
            with self.subTest(defectos=defectos):
                r = script("sigma", "--defectos", defectos, "--unidades", "100", "--json")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(json.loads(r.stdout)["DPMO"], dpmo)


class ArchivosYFechas(unittest.TestCase):
    def test_chi2_with_dates_as_categories_writes_them_as_text(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "f.xlsx"
            pd.DataFrame({"dia": pd.to_datetime(["2026-01-05"] * 6 + ["2026-01-06"] * 6),
                          "turno": ["a", "b"] * 6}).to_excel(ruta, index=False)
            for fila, columna in (("dia", "turno"), ("turno", "dia")):
                with self.subTest(fila=fila):
                    r = script("chi2", str(ruta), "--fila", fila, "--columna", columna, "--json")
                    self.assertEqual(r.returncode, 0, r.stderr)
                    tabla = json.loads(r.stdout)["tabla_observada"]
                    claves = set(tabla) if columna == "dia" else set(tabla["a"])
                    self.assertEqual(claves, {"2026-01-05", "2026-01-06"})
            self.assertNotIn("Timestamp", script("chi2", str(ruta), "--fila", "dia", "--columna", "turno").stdout)

    @unittest.skipIf(importlib.util.find_spec("xlrd"), "with xlrd installed the old format is read")
    def test_an_old_xls_file_gets_a_clear_message(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "viejo.xls"
            ruta.write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + bytes(504))  # header of the old Excel format
            r = script("resumen", str(ruta), "--col", "y")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(".xlsx", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
