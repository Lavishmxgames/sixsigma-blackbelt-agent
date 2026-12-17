"""Tests for the probability plot of capacidad --percentiles (issue #198, M5). Invented data only."""
import contextlib
import io
import json
import math
import statistics
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from matplotlib.axes import Axes

SCRIPT = Path(__file__).resolve().parent.parent / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402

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

    def test_the_points_are_the_lognormal_quantiles(self):
        # Maximum likelihood lognormal: mu and sigma (n, not n-1) of ln x. Blom position (i - 0.375) / (n + 0.25).
        logs = [math.log(v) for v in TIEMPOS * 2]
        normal = statistics.NormalDist(statistics.fmean(logs), statistics.pstdev(logs))
        n = len(logs)
        esperados = [math.exp(normal.inv_cdf((i - 0.375) / (n + 0.25))) for i in range(1, n + 1)]
        argv = ["x", "capacidad", str(self.datos), "--col", "x", "--lse", "30", "--percentiles", "lognormal",
                "--grafica", str(Path(self.dir.name) / "p.png")]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(Axes, "plot", autospec=True) as dibujo, \
                contextlib.redirect_stdout(io.StringIO()):
            ss.main()
        x, y = dibujo.call_args_list[0].args[1:3]
        for obtenido, esperado in zip(x, esperados, strict=True):
            self.assertAlmostEqual(obtenido / esperado, 1, places=4)
        self.assertEqual(list(y), sorted(TIEMPOS * 2))

    def test_a_path_that_cannot_be_saved_keeps_the_indices(self):
        base = json.loads(self.correr("--percentiles").stdout)
        for ruta in (str(Path(self.dir.name) / "no-existe" / "p.png"), str(Path(self.dir.name) / "p.csv"), ""):
            with self.subTest(ruta=ruta):
                p = self.correr("--percentiles", "--grafica", ruta)
                self.assertEqual(p.returncode, 0, p.stderr)
                res = json.loads(p.stdout)
                self.assertNotIn("grafica", res)
                self.assertIn("No se pudo guardar", res.pop("grafica_error"))
                self.assertEqual(res, base)

    def test_a_path_without_extension_reports_the_file_that_exists(self):
        ruta = Path(self.dir.name) / "sinext"
        res = json.loads(self.correr("--percentiles", "--grafica", str(ruta)).stdout)
        self.assertEqual(res["grafica"], f"{ruta}.png")
        self.assertTrue(Path(res["grafica"]).is_file())

    def test_the_suggestion_does_not_ask_to_compute_both_and_compare(self):
        sugerencia = json.loads(self.correr().stdout)["sugerencia"]
        self.assertIn("antes de ver sus índices", sugerencia)
        self.assertIn("lo que se sabe del proceso", sugerencia)
        self.assertNotIn("compara", sugerencia)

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
