"""Tests for the `varianzas` command and `anova --tukey`. All data is invented, except the published example.

Hand example for equal variances, A = 1 2 3 and B = 2 4 6:
  * Levene with the median: medians 2 and 4, |x - median| is 1 0 1 and 2 0 2, means 2/3 and 4/3, grand mean 1
    SSB = 3 (1/3)^2 + 3 (1/3)^2 = 2/3, SSW = 2/3 + 8/3 = 10/3, F = (2/3) / ((10/3) / 4) = 0.8 with 1 and 4 df
  * Bartlett: s2 = 1 and 4, Sp2 = 2.5, N - k = 4
    numerator = 4 ln 2.5 - 2 (ln 1 + ln 4) = 0.89257, C = 1 + (1/2 + 1/2 - 1/4) / 3 = 1.25, chi2 = 0.71406, 1 df

Published example for Tukey: plasma etching, Montgomery, Design and Analysis of Experiments, 8th ed.,
Table 3.1 and Example 3.5. Four RF powers with 5 runs each, means 551.2, 587.4, 625.4 and 707.0,
MSE = 333.70 with 16 df, so the half width of every interval is q(0.05; 4, 16) sqrt(MSE / 5) = 4.046 * 8.169 = 33.05
(the book rounds q to 4.05 and gets 33.09). The same data gives Bartlett chi2 = 0.43 in section 3.4.3.
Scipy and statsmodels are the reference tools for the other numbers, never the code under test.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multicomp import pairwise_tukeyhsd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402

GRABADO = {160: [575, 542, 530, 539, 570], 180: [565, 593, 590, 579, 610],
           200: [600, 651, 610, 637, 629], 220: [725, 700, 715, 685, 710]}


def serie(valores) -> pd.Series:
    return pd.Series(valores, dtype=float)


def grupos_de_dict(d) -> dict:
    return {str(k): serie(v) for k, v in d.items()}


class VarianzasAMano(unittest.TestCase):
    def test_levene_y_bartlett_a_mano(self):
        res = ss.pruebas_varianzas(grupos_de_dict({"A": [1, 2, 3], "B": [2, 4, 6]}))
        self.assertAlmostEqual(res["levene"]["estadistico_F"], 0.8, places=4)
        self.assertAlmostEqual(res["_p_levene"], stats.f.sf(0.8, 1, 4), places=10)
        self.assertAlmostEqual(res["bartlett"]["estadistico_chi2"], 0.7141, places=4)
        self.assertAlmostEqual(res["_p_bartlett"], stats.chi2.sf(0.71406, 1), places=4)

    def test_levene_mediana_distinta_de_media_a_mano(self):
        # A = 1 2 6 and B = 1 3 5. With the median: |x - median| is 1 0 4 and 2 0 2, means 5/3 and 4/3,
        # grand mean 3/2, SSB = 1/6, SSW = 78/9 + 24/9 = 34/3, F = (1/6) / ((34/3) / 4) = 1/17.
        # With the mean (3 for both): 2 1 3 and 2 0 2, means 2 and 4/3, grand mean 5/3, SSB = 2/3,
        # SSW = 2 + 8/3 = 14/3, F = (2/3) / ((14/3) / 4) = 4/7. The command must give the median one.
        res = ss.pruebas_varianzas(grupos_de_dict({"A": [1, 2, 6], "B": [1, 3, 5]}))
        self.assertAlmostEqual(res["levene"]["estadistico_F"], 1 / 17, places=4)
        self.assertAlmostEqual(res["_p_levene"], stats.f.sf(1 / 17, 1, 4), places=10)
        self.assertNotAlmostEqual(res["levene"]["estadistico_F"], 4 / 7, places=2)

    def test_lectura_con_grupo_de_varianza_cero(self):
        texto = ss.lectura_varianzas(0.40, None, constantes=["A"])
        self.assertIn("varianza 0 (A)", texto)
        self.assertIn("potencia", texto)

    def test_ejemplo_publicado_bartlett(self):
        res = ss.pruebas_varianzas(grupos_de_dict(GRABADO))
        self.assertAlmostEqual(res["bartlett"]["estadistico_chi2"], 0.43, places=2)

    def test_contra_scipy_con_grupos_desiguales(self):
        datos = {"a": [4.1, 5.2, 6.3, 5.5, 4.8], "b": [4.0, 9.5, 1.2, 7.7], "c": [5.0, 5.1, 4.9, 5.2, 5.0, 4.8]}
        res = ss.pruebas_varianzas(grupos_de_dict(datos))
        v = [np.array(x) for x in datos.values()]
        self.assertAlmostEqual(res["_p_levene"], stats.levene(*v, center="median").pvalue, places=10)
        self.assertAlmostEqual(res["_p_bartlett"], stats.bartlett(*v).pvalue, places=10)

    def test_lectura(self):
        self.assertIn("NO son iguales", ss.lectura_varianzas(0.01, 0.02))
        self.assertIn("Sin evidencia", ss.lectura_varianzas(0.40, 0.30))
        self.assertIn("no coinciden", ss.lectura_varianzas(0.40, 0.01))
        self.assertIn("Welch", ss.lectura_varianzas(0.01, None))

    def test_grupo_constante_no_calcula_bartlett(self):
        res = ss.pruebas_varianzas(grupos_de_dict({"A": [1, 1, 1], "B": [2, 4, 6]}))
        self.assertIsNone(res["bartlett"]["p"])
        self.assertIsNone(res["_p_bartlett"])
        self.assertIn("A", res["bartlett"]["nota"])
        self.assertIsNotNone(res["levene"]["p"])


class TukeyContraReferencias(unittest.TestCase):
    def test_ejemplo_publicado_ancho_del_intervalo(self):
        t = ss.tukey_pares(grupos_de_dict(GRABADO))
        self.assertEqual(len(t["pares"]), 6)
        par = t["pares"][0]
        self.assertEqual((par["grupo_1"], par["grupo_2"]), ("160", "180"))
        self.assertAlmostEqual(par["diferencia"], 551.2 - 587.4, places=4)
        self.assertAlmostEqual(par["ic95_superior"] - par["diferencia"], 33.05, places=2)
        self.assertAlmostEqual(par["diferencia"] - par["ic95_inferior"], 33.05, places=2)
        # The book finds every pair different, 160 vs 180 the closest one.
        self.assertTrue(all(p["difieren"] == "sí" for p in t["pares"]))

    def test_contra_statsmodels_balanceado_y_desbalanceado(self):
        desbalanceado = {"a": [4.1, 5.2, 6.3, 5.5, 4.8], "b": [4.0, 9.5, 1.2, 7.7], "c": [5.0, 5.1, 4.9, 5.2, 6.0, 4.8]}
        for datos in (GRABADO, desbalanceado):
            g = grupos_de_dict(datos)
            t = ss.tukey_pares(g)
            y = np.concatenate([v.to_numpy() for v in g.values()])
            etiquetas = np.concatenate([[k] * len(v) for k, v in g.items()])
            sm = pairwise_tukeyhsd(y, etiquetas, alpha=0.05)
            for fila, par in zip(sm.summary().data[1:], t["pares"]):
                self.assertEqual((fila[0], fila[1]), (par["grupo_1"], par["grupo_2"]))
                # statsmodels reports mean(group2) - mean(group1): the sign is the opposite
                self.assertAlmostEqual(-float(fila[2]), par["diferencia"], places=3)
                self.assertAlmostEqual(-float(fila[5]), par["ic95_inferior"], places=3)
                self.assertAlmostEqual(-float(fila[4]), par["ic95_superior"], places=3)
                # statsmodels p values come from an approximation of the range distribution: compare the decision
                self.assertEqual(bool(fila[6]), par["difieren"] == "sí")

    def test_intervalo_con_cero_y_p_coinciden(self):
        t = ss.tukey_pares(grupos_de_dict({"a": [5.0, 5.2, 4.8, 5.1], "b": [5.1, 5.3, 4.9, 5.0],
                                           "c": [6.5, 6.7, 6.4, 6.6]}))
        for p in t["pares"]:
            contiene_cero = p["ic95_inferior"] <= 0 <= p["ic95_superior"]
            self.assertEqual(contiene_cero, p["difieren"] == "no")
        self.assertEqual([p["difieren"] for p in t["pares"]], ["no", "sí", "sí"])


class Errores(unittest.TestCase):
    def test_pocos_datos_o_un_grupo(self):
        with self.assertRaises(SystemExit) as cm:
            ss.pruebas_varianzas(grupos_de_dict({"A": [1, 2, 3]}))
        self.assertIn("al menos 2 grupos", str(cm.exception))
        with self.assertRaises(SystemExit) as cm:
            ss.pruebas_varianzas(grupos_de_dict({"A": [1, 2, 3], "B": [4]}))
        self.assertIn("B (n=1)", str(cm.exception))
        with self.assertRaises(SystemExit) as cm:
            ss.tukey_pares(grupos_de_dict({"A": [1], "B": [4]}))
        self.assertIn("estimar el error", str(cm.exception))

    def test_tukey_con_un_grupo_de_un_dato_y_otro_de_varios(self):
        # scipy.stats.tukey_hsd raises ValueError here, the user must get a clear message instead
        with self.assertRaises(SystemExit) as cm:
            ss.tukey_pares(grupos_de_dict({"A": [1, 2, 3], "B": [4]}))
        self.assertIn("B (n=1)", str(cm.exception))

    def test_varianza_cero_en_todos(self):
        with self.assertRaises(SystemExit):
            ss.pruebas_varianzas(grupos_de_dict({"A": [1, 1], "B": [4, 4]}))
        with self.assertRaises(SystemExit):
            ss.tukey_pares(grupos_de_dict({"A": [1, 1], "B": [4, 4]}))


class Comando(unittest.TestCase):
    def correr(self, df: pd.DataFrame, *args):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "datos.csv"
            df.to_csv(ruta, index=False)
            return subprocess.run([sys.executable, str(SCRIPT), *args[:1], str(ruta), *args[1:], "--json"],
                                  capture_output=True, encoding="utf-8")

    def test_varianzas_json_con_filas_ignoradas(self):
        df = pd.DataFrame({"Y": [1, 2, 3, 2, 4, 6, "n/d"], "G": ["A", "A", "A", "B", "B", "B", "B"]})
        p = self.correr(df, "varianzas", "--col", "Y", "--grupo", "G")
        self.assertEqual(p.returncode, 0, p.stderr)
        import json
        res = json.loads(p.stdout)
        self.assertAlmostEqual(res["levene"]["estadistico_F"], 0.8, places=4)
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 1)
        self.assertIn("Welch", res["alternativa"])

    def test_grupo_sin_datos_numericos_apunta_a_filas_ignoradas(self):
        df = pd.DataFrame({"Y": [1, 2, 3, "x", "y"], "G": ["A", "A", "A", "B", "B"]})
        p = self.correr(df, "varianzas", "--col", "Y", "--grupo", "G")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("filas_ignoradas", p.stderr)
        self.assertIn("B (n=0)", p.stderr)

    def test_tukey_avisa_si_levene_rechaza(self):
        import json
        df = pd.DataFrame({"G": ["A"] * 6 + ["B"] * 6,
                           "Y": [10, 10.1, 9.9, 10, 10.05, 9.95, 5, 15, 2, 18, 8, 12]})
        res = json.loads(self.correr(df, "anova", "--col", "Y", "--grupo", "G", "--tukey").stdout)
        self.assertLess(res["levene_p (varianzas iguales)"], 0.05)
        self.assertIn("varianzas iguales", res["tukey"]["nota_varianzas"])
        ok = pd.DataFrame({"G": ["A"] * 4 + ["B"] * 4, "Y": [5.0, 5.2, 4.8, 5.1, 6.5, 6.7, 6.4, 6.6]})
        res = json.loads(self.correr(ok, "anova", "--col", "Y", "--grupo", "G", "--tukey").stdout)
        self.assertNotIn("nota_varianzas", res["tukey"])

    def test_anova_sin_tukey_no_cambia_y_con_tukey_lista_pares(self):
        filas = [(k, v) for k, vs in GRABADO.items() for v in vs]
        df = pd.DataFrame(filas, columns=["G", "Y"])
        import json
        sin = json.loads(self.correr(df, "anova", "--col", "Y", "--grupo", "G").stdout)
        con = json.loads(self.correr(df, "anova", "--col", "Y", "--grupo", "G", "--tukey").stdout)
        self.assertNotIn("tukey", sin)
        self.assertEqual(len(con["tukey"]["pares"]), 6)
        # Keys of the output before --tukey existed, plus the reading report
        antiguas = {"tipo", "H0", "grupos", "F", "p", "decision", "levene_p (varianzas iguales)",
                    "kruskal_wallis_p (no paramétrica)", "normalidad_residuos", "filas_ignoradas"}
        self.assertEqual(set(sin), antiguas)
        self.assertEqual(set(con) - {"tukey"}, antiguas)
        self.assertEqual({k: v for k, v in con.items() if k != "tukey"}, sin)

    def test_prueba_t_dice_que_usa_welch(self):
        df = pd.DataFrame({"Y": [1, 2, 3, 2, 4, 7], "G": ["A", "A", "A", "B", "B", "B"]})
        import json
        res = json.loads(self.correr(df, "prueba-t", "--col", "Y", "--grupo", "G").stdout)
        self.assertIn("Welch", res["tipo"])
        self.assertIn("varianzas", res["nota_varianzas"])


if __name__ == "__main__":
    unittest.main()
