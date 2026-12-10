"""Tests for the normality of the assumptions of the tests (issue #40).

The data are quantiles of a distribution, so the verdict is known in advance: the quantiles of a normal
distribution are normal and the quantiles of an exponential one are clearly not. The reference p values come
from scipy.stats.shapiro on the same numbers, which shares no code with herramientas/sixsigma_stats.py.
All data is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy import stats

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
N = 30
Q = (np.arange(1, N + 1) - 0.5) / N
NORMAL = stats.norm.ppf(Q)
EXPONENCIAL = -np.log(1 - Q)


class NormalidadDeSupuestos(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, comando: str, filas: list[str], *args: str) -> dict:
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text("\n".join(filas) + "\n", encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), comando, str(ruta), *args, "--json"],
                           capture_output=True, encoding="utf-8", check=True)
        return json.loads(p.stdout)

    def test_prueba_t_de_dos_muestras_reporta_cada_grupo(self):
        filas = ["g,x"] + [f"A,{v:.6f}" for v in NORMAL] + [f"B,{v:.6f}" for v in EXPONENCIAL]
        res = self.correr("prueba-t", filas, "--col", "x", "--grupo", "g")
        grupos = res["normalidad_por_grupo"]
        self.assertEqual(grupos["A"]["veredicto"], "normal")
        self.assertEqual(grupos["B"]["veredicto"], "no normal")
        esperado = stats.shapiro(np.round(EXPONENCIAL, 6)).pvalue
        self.assertAlmostEqual(grupos["B"]["shapiro_p"], esperado, delta=esperado * 1e-3 + 1e-6)

    def test_anova_reporta_la_normalidad_de_los_residuos(self):
        # Residuals are each value minus the mean of its group. The groups have different means, so the
        # pooled data are not normal but the residuals are.
        a, b, c = np.round(NORMAL + 10, 6), np.round(NORMAL + 5, 6), np.round(NORMAL - 3, 6)
        filas = ["g,x"] + [f"{g},{v}" for g, d in (("A", a), ("B", b), ("C", c)) for v in d]
        res = self.correr("anova", filas, "--col", "x", "--grupo", "g")
        residuos = np.concatenate([d - d.mean() for d in (a, b, c)])
        n = res["normalidad_residuos"]
        self.assertEqual(n["veredicto"], "normal")
        esperado = stats.shapiro(residuos).pvalue
        self.assertAlmostEqual(n["shapiro_p"], esperado, delta=esperado * 1e-3 + 1e-6)

    def test_anova_con_residuos_no_normales(self):
        e = np.round(EXPONENCIAL, 6)
        filas = ["g,x"] + [f"{g},{v}" for g, d in (("A", e), ("B", e + 5)) for v in d]
        res = self.correr("anova", filas, "--col", "x", "--grupo", "g")
        self.assertEqual(res["normalidad_residuos"]["veredicto"], "no normal")

    def test_pareada_reporta_la_normalidad_de_las_diferencias(self):
        antes = np.arange(N, dtype=float)
        for diferencias, veredicto in ((np.round(NORMAL, 6), "normal"), (np.round(EXPONENCIAL, 6), "no normal")):
            filas = ["a,b"] + [f"{x:.6f},{x + d:.6f}" for x, d in zip(antes, diferencias)]
            res = self.correr("pareada", filas, "--antes", "a", "--despues", "b")
            self.assertEqual(res["normalidad_diferencias"]["veredicto"], veredicto)

    def test_regresion_con_ajuste_perfecto_dice_que_no_aplica(self):
        # y = 2x exactly: the residuals are rounding noise, not something to test.
        res = self.correr("regresion", ["x,y"] + [f"{i},{2 * i}" for i in range(1, 9)], "--y", "y", "--x", "x")
        self.assertTrue(res["normalidad_residuos"].startswith("No aplica"))

    def test_regresion_con_ruido_si_prueba_la_normalidad(self):
        x = np.arange(1, N + 1)
        y = np.round(2 * x + 0.5 * NORMAL, 6)
        res = self.correr("regresion", ["x,y"] + [f"{a},{b}" for a, b in zip(x, y)], "--y", "y", "--x", "x")
        self.assertFalse(res["normalidad_residuos"].startswith("No aplica"))
        self.assertIn("normal", res["normalidad_residuos"])

    def test_grupo_con_pocos_datos_no_inventa_un_veredicto(self):
        filas = ["g,x", "A,1", "A,2", "B,3", "B,4", "B,5", "B,7"]
        res = self.correr("prueba-t", filas, "--col", "x", "--grupo", "g")
        self.assertIsNone(res["normalidad_por_grupo"]["A"]["veredicto"])


if __name__ == "__main__":
    unittest.main()
