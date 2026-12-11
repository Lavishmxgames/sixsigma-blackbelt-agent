"""A small p value is shown with its figures and not as 0.0 (issue #128). All data is invented."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scipy import stats

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"

A = [10.0 + 0.01 * (i % 7) for i in range(30)]
B = [11.0 + 0.01 * (i % 5) for i in range(30)]


class ValorP(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.ruta = Path(self.dir.name) / "datos.csv"
        filas = [f"{g},{i % 5},{v!r}" for g, valores in (("A", A), ("B", B)) for i, v in enumerate(valores)]
        self.ruta.write_text("grupo,x,y\n" + "\n".join(filas) + "\n", encoding="utf-8")

    def json(self, comando, *args):
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), comando, str(self.ruta), *args, "--json"],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def assert_p(self, mostrado, exacto):
        self.assertGreater(mostrado, 0.0)
        self.assertLess(mostrado, 1e-6)
        self.assertAlmostEqual(mostrado / exacto, 1.0, places=2)

    def test_t_test(self):
        res = self.json("prueba-t", "--col", "y", "--grupo", "grupo")
        self.assert_p(res["p"], stats.ttest_ind(A, B, equal_var=False).pvalue)

    def test_anova(self):
        res = self.json("anova", "--col", "y", "--grupo", "grupo")
        self.assert_p(res["p"], stats.f_oneway(A, B).pvalue)
        self.assertGreater(res["kruskal_wallis_p (no paramétrica)"], 0.0)

    def test_regression(self):
        x = [float(v) for v in range(30)]
        y = [2 * v + (v % 3) * 0.1 for v in x]
        self.ruta.write_text("x,y\n" + "\n".join(f"{a},{b!r}" for a, b in zip(x, y)) + "\n", encoding="utf-8")
        res = self.json("regresion", "--y", "y", "--x", "x")
        exacto = stats.linregress(x, y).pvalue
        pendiente = next(c for c in res["coeficientes"] if c["termino"] == "x")
        for mostrado in (pendiente["p"], res["p_modelo"], res["correlacion_pearson"]["p"]):
            self.assert_p(mostrado, exacto)


if __name__ == "__main__":
    unittest.main()
