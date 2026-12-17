"""Tests for the probability plot of capacidad --percentiles (issue #198, M5). Invented data only."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "herramientas" / "sixsigma_stats.py"
TIEMPOS = [3, 4, 4, 5, 5, 5, 6, 6, 7, 7, 8, 9, 10, 12, 15, 21]


class GraficaDeProbabilidad(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.datos = Path(self.dir.name) / "datos.csv"
        self.datos.write_text("g,x\n" + "".join(f"{g},{v}\n" for g in "AB" for v in TIEMPOS), encoding="utf-8")

    def correr(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "capacidad", str(self.datos), "--col", "x", "--lse", "30",
                               *args, "--json"], capture_output=True, encoding="utf-8")

    def test_the_plot_is_saved_and_the_indices_do_not_change(self):
        ruta = Path(self.dir.name) / "prob.png"
        con = self.correr("--percentiles", "--grafica", str(ruta))
        self.assertEqual(con.returncode, 0, con.stderr)
        self.assertEqual(ruta.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        res = json.loads(con.stdout)
        self.assertEqual(res.pop("grafica"), str(ruta))
        self.assertEqual(res, json.loads(self.correr("--percentiles").stdout))

    def test_one_plot_per_group(self):
        ruta = Path(self.dir.name) / "prob.png"
        p = self.correr("--percentiles", "--grupo", "g", "--grafica", str(ruta))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue((ruta.parent / "prob_A.png").is_file())
        self.assertTrue((ruta.parent / "prob_B.png").is_file())

    def test_without_percentiles_it_is_an_error(self):
        p = self.correr("--grafica", str(Path(self.dir.name) / "prob.png"))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("úsala con --percentiles", p.stderr)


if __name__ == "__main__":
    unittest.main()
