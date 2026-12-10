"""Tests for robust reading of the data: a text cell in a ';' CSV with decimal commas, and "inf" (issue #57).

Expected values are computed by hand in the comments. All data is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402

# Seven valid readings: 10.1 10.3 9.8 10.2 10.0 9.9 10.4. The sum is 70.7, so the mean is 10.1.
# Moving ranges: 0.2 0.5 0.4 0.2 0.1 0.5, mean 1.9 / 6 = 0.316667, within sigma = 0.316667 / 1.128 = 0.28073.
# Cp = (11 - 9) / (6 * 0.28073) = 1.1874
# CPL = (10.1 - 9) / (3 * 0.28073) = 1.3061 and CPU = (11 - 10.1) / (3 * 0.28073) = 1.0686, so Cpk = 1.0686.
VALORES = ["10.1", "10.3", "9.8", "10.2", "10.0", "9.9", "10.4"]


class LecturaRobusta(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, texto: str, *extra: str) -> tuple[dict, str]:
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), "capacidad", str(ruta), "--col", "x", "--lie", "9",
                            "--lse", "11", "--json", *extra], capture_output=True, encoding="utf-8", check=True)
        return json.loads(p.stdout), p.stderr

    def comprobar(self, res: dict):
        self.assertEqual(res["n"], 7)
        self.assertAlmostEqual(res["media"], 10.1, places=4)
        self.assertAlmostEqual(res["sigma_dentro"], 0.2807, places=4)
        self.assertAlmostEqual(res["corto_plazo"]["Cp"], 1.1874, places=4)
        self.assertAlmostEqual(res["corto_plazo"]["Cpk"], 1.0686, places=4)

    def test_celda_de_texto_con_coma_decimal(self):
        filas = [v.replace(".", ",") for v in VALORES]
        filas.insert(2, "n/d")
        res, err = self.correr("x;y\n" + "\n".join(f"{v};{i}" for i, v in enumerate(filas)) + "\n")
        self.comprobar(res)
        self.assertIn("1 valores", err)

    def test_celda_de_texto_con_punto_decimal(self):
        filas = list(VALORES)
        filas.insert(2, "n/d")
        res, _ = self.correr("x,y\n" + "\n".join(f"{v},{i}" for i, v in enumerate(filas)) + "\n")
        self.comprobar(res)

    def test_inf_se_ignora_con_aviso(self):
        filas = list(VALORES)
        filas.insert(2, "inf")
        res, err = self.correr("x\n" + "\n".join(filas) + "\n")
        self.comprobar(res)
        self.assertIn("infinitos", err)

    def test_inf_con_subgrupos(self):
        # Two subgroups of four: the "inf" is dropped, so subgroup A has 3 readings.
        # A = 10.0 10.2 10.4 (mean 10.2, SS 0.08, df 2), B = 9.8 9.9 10.0 10.1 (mean 9.95, SS 0.05, df 3)
        # pooled sigma = sqrt(0.13 / 5) = 0.16125.
        texto = "g,x\nA,10.0\nA,10.2\nA,inf\nA,10.4\nB,9.8\nB,9.9\nB,10.0\nB,10.1\n"
        res, _ = self.correr(texto, "--subgrupo", "g")
        self.assertAlmostEqual(res["sigma_dentro"], 0.1612, places=4)

    def test_inf_en_otro_comando(self):
        # ANOVA of A = 1 2 3 (mean 2) and B = 4 5 6 (mean 5): "inf" in B is dropped with a warning.
        # SSB = 3 * (3.5 - 2)^2 + 3 * (3.5 - 5)^2 = 13.5, SSW = 2 + 2 = 4, F = 13.5 / (4 / 4) = 13.5.
        ruta = Path(self.dir.name) / "anova.csv"
        ruta.write_text("g,x\nA,1\nA,2\nA,3\nB,4\nB,5\nB,inf\nB,6\n", encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), "anova", str(ruta), "--col", "x", "--grupo", "g",
                            "--json"], capture_output=True, encoding="utf-8", check=True)
        self.assertAlmostEqual(json.loads(p.stdout)["F"], 13.5, places=4)
        self.assertIn("infinitos", p.stderr)

    def test_notacion_cientifica_e_infinitos_mezclados(self):
        # "1,5e3" is 1500, "-inf" and "Infinity" are dropped. Valid values 10.1 10.3 9.8 10.2 10.0 9.9 10.4 and 1500
        # would give a huge mean, so only check that 1500 is read: n = 8 and the mean is (70.7 + 1500) / 8 = 196.3375.
        filas = [v.replace(".", ",") for v in VALORES] + ["1,5e3", "-inf", "Infinity"]
        res, _ = self.correr("x;y\n" + "\n".join(f"{v};{i}" for i, v in enumerate(filas)) + "\n")
        self.assertEqual(res["n"], 8)
        self.assertAlmostEqual(res["media"], 196.3375, places=3)

    def test_gage_rr_avisa_de_celdas_ignoradas(self):
        # 2 parts x 2 operators x 2 repetitions, one cell is "n/d": the study is no longer balanced.
        ruta = Path(self.dir.name) / "gage.csv"
        ruta.write_text("p,o,m\n1,A,1\n1,A,1.1\n1,B,1\n1,B,n/d\n2,A,2\n2,A,2.1\n2,B,2\n2,B,2.1\n", encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), "gage-rr", str(ruta), "--parte", "p", "--operador", "o",
                            "--medicion", "m", "--json"], capture_output=True, encoding="utf-8")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Se ignoraron 1 mediciones", p.stderr)

    def test_columna_de_texto_no_se_toca(self):
        # A group column with names such as "1,5" must stay text, not become the number 1.5.
        ruta = Path(self.dir.name) / "grupos.csv"
        ruta.write_text("g;x\nA,B;1,5\nA,B;2,5\nC;3,5\n", encoding="utf-8")
        df = ss.leer(str(ruta))
        self.assertEqual(list(df["g"]), ["A,B", "A,B", "C"])
        self.assertEqual(list(df["x"]), [1.5, 2.5, 3.5])


if __name__ == "__main__":
    unittest.main()
