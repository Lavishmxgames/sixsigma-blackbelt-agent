"""Tests for the non parametric commands mann-whitney, kruskal and wilcoxon and for the suggestion that
prueba-t, anova and pareada make when normality is not confirmed (issue #65).

Expected values come from three places that share no code with herramientas/sixsigma_stats.py:
* published examples (Hollander and Wolfe, Nonparametric Statistical Methods, 1973, as printed in the help of
  R's wilcox.test and kruskal.test),
* hand computation of ranks, with the arithmetic written in each test,
* scipy.stats on the same numbers.
All data is invented or published, none comes from proyectos/.
"""
import json
import math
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


def normal_sf2(z: float) -> float:
    """Two sided normal p value, written with erfc so it does not use scipy."""
    return math.erfc(abs(z) / math.sqrt(2))


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def ejecutar(self, comando: str, filas: list[str], *args: str, sep: str = ","):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text("\n".join(filas) + "\n", encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), comando, str(ruta), *args, "--json"],
                              capture_output=True, encoding="utf-8")

    def correr(self, comando: str, filas: list[str], *args: str) -> dict:
        p = self.ejecutar(comando, filas, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    @staticmethod
    def dos_grupos(a, b) -> list[str]:
        return ["g,x"] + [f"A,{v}" for v in a] + [f"B,{v}" for v in b]


class MannWhitney(Base):
    def test_published_example_hollander_wolfe(self):
        # Hollander and Wolfe p. 69, as in R's wilcox.test: "W = 35" is the U of x, exact one sided p = 0.1272,
        # so two sided 0.2544. The rank sum of x is U + n1 (n1 + 1) / 2 = 35 + 55 = 90.
        x = [0.80, 0.83, 1.89, 1.04, 1.45, 1.38, 1.91, 1.64, 0.73, 1.46]
        y = [1.15, 0.88, 0.90, 0.74, 1.21]
        res = self.correr("mann-whitney", self.dos_grupos(x, y), "--col", "x", "--grupo", "g")
        self.assertEqual(res["estadistico"]["U"], 35)
        self.assertEqual(res["estadistico"]["W (suma de rangos del primer grupo)"], 90)
        self.assertAlmostEqual(res["p"], 0.2544, places=4)
        self.assertEqual(res["metodo"], "exacto")
        self.assertEqual(res["grupos"]["A"]["mediana"], 1.415)  # (1.38 + 1.45) / 2
        self.assertEqual(res["grupos"]["B"]["mediana"], 0.9)
        self.assertAlmostEqual(res["diferencia_medianas"], 0.515, places=4)
        self.assertIn("No hay evidencia", res["lectura"])
        self.assertIn("normalidad_por_grupo", res)

    def test_exact_p_by_hand_and_minimum_p_warning(self):
        # [1,2,3] against [4,5,6,7]: ranks 1,2,3 so W = 6, U = 6 - 3*4/2 = 0. Only 1 of C(7,3) = 35 splits
        # gives U = 0 on each side, so p = 2/35 = 0.057143, which is not below 0.05.
        res = self.correr("mann-whitney", self.dos_grupos([1, 2, 3], [4, 5, 6, 7]), "--col", "x", "--grupo", "g")
        self.assertEqual(res["estadistico"]["U"], 0)
        self.assertEqual(res["estadistico"]["W (suma de rangos del primer grupo)"], 6)
        self.assertAlmostEqual(res["p"], 2 / 35, places=4)
        self.assertTrue(any("no puede rechazar H0" in n for n in res["notas"]), res["notas"])

    def test_ties_use_the_corrected_normal_approximation(self):
        # [1,2,2,3] against [2,4,5,6]. Sorted: 1, 2, 2, 2, 3, 4, 5, 6. The three 2s share ranks 2, 3, 4 so
        # each gets 3. R1 = 1 + 3 + 3 + 5 = 12, U1 = 12 - 4*5/2 = 2, W = 12.
        # mean U = 8; variance = n1 n2 / 12 * ((N + 1) - sum(t^3 - t) / (N (N - 1))) = 16/12 * (9 - 24/56).
        # With continuity correction z = (|2 - 8| - 0.5) / sd.
        a, b = [1, 2, 2, 3], [2, 4, 5, 6]
        var = 16 / 12 * (9 - 24 / 56)
        esperado = normal_sf2(5.5 / math.sqrt(var))
        res = self.correr("mann-whitney", self.dos_grupos(a, b), "--col", "x", "--grupo", "g")
        self.assertEqual(res["estadistico"]["W (suma de rangos del primer grupo)"], 12)
        self.assertEqual(res["estadistico"]["U"], 2)
        self.assertEqual(res["empates"], 2)
        self.assertEqual(res["metodo"], "aproximación normal")
        self.assertAlmostEqual(res["p"], esperado, places=4)
        self.assertTrue(any("empates" in n for n in res["notas"]))
        self.assertTrue(any("débil" in n for n in res["notas"]))

    def test_matches_scipy_with_50_or_more_values(self):
        rng = np.random.default_rng(7)
        a = np.round(rng.exponential(2.0, 30), 3)
        b = np.round(rng.exponential(3.5, 28), 3)
        res = self.correr("mann-whitney", self.dos_grupos(a, b), "--col", "x", "--grupo", "g")
        ref = stats.mannwhitneyu(a, b, alternative="two-sided", method="asymptotic", use_continuity=True)
        self.assertEqual(res["metodo"], "aproximación normal")
        self.assertAlmostEqual(res["estadistico"]["U"], ref.statistic, places=3)
        self.assertAlmostEqual(res["p"], ref.pvalue, delta=ref.pvalue * 1e-3)

    def test_group_names_that_look_like_numbers(self):
        res = self.correr("mann-whitney", ["g,x", "1,5", "1,6", "1,7", "2,1", "2,2", "2,3", "2,4"], "--col", "x",
                          "--grupo", "g")
        self.assertEqual(set(res["grupos"]), {"1", "2"})

    def test_errors_in_spanish(self):
        tres = ["g,x"] + [f"{g},{v}" for g, v in (("A", 1), ("A", 2), ("B", 3), ("B", 4), ("C", 5), ("C", 6))]
        p = self.ejecutar("mann-whitney", tres, "--col", "x", "--grupo", "g")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("exactamente 2 niveles", p.stderr)
        p = self.ejecutar("mann-whitney", self.dos_grupos([3, 3], [3, 3]), "--col", "x", "--grupo", "g")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("todos los valores son iguales", p.stderr)
        p = self.ejecutar("mann-whitney", self.dos_grupos([1, 2], [3, 4]), "--col", "z", "--grupo", "g")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no existe la columna 'z'", p.stderr)

    def test_ignored_cells_are_reported(self):
        filas = self.dos_grupos([1, 2, 3], [4, 5, 6]) + ["A,n/d", "B,"]
        res = self.correr("mann-whitney", filas, "--col", "x", "--grupo", "g")
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 2)
        self.assertEqual(res["grupos"]["A"]["n"], 3)


class Kruskal(Base):
    @staticmethod
    def tres_grupos(a, b, c) -> list[str]:
        return ["g,x"] + [f"{g},{v}" for g, d in (("A", a), ("B", b), ("C", c)) for v in d]

    def test_published_example_hollander_wolfe(self):
        # Hollander and Wolfe p. 116, hardness of rubber: H = 0.7714 (= 27/35), p = 0.68. With 2 degrees of
        # freedom the chi-square survival function is exp(-H / 2) = 0.67996.
        a, b, c = [2.9, 3.0, 2.5, 2.6, 3.2], [3.8, 2.7, 4.0, 2.4], [2.8, 3.4, 3.7, 2.2, 2.0]
        res = self.correr("kruskal", self.tres_grupos(a, b, c), "--col", "x", "--grupo", "g")
        self.assertAlmostEqual(res["estadistico"]["H (corregido por empates)"], 27 / 35, places=4)
        self.assertEqual(res["estadistico"]["gl"], 2)
        self.assertAlmostEqual(res["p"], math.exp(-27 / 70), places=4)
        self.assertEqual(res["grupos"]["A"]["mediana"], 2.9)
        self.assertEqual(res["grupos"]["B"]["mediana"], 3.25)
        self.assertEqual(res["grupos"]["C"]["mediana"], 2.8)
        self.assertEqual(res["empates"], 0)
        self.assertIn("No hay evidencia", res["lectura"])
        self.assertIn("normalidad_por_grupo", res)

    def test_by_hand_without_ties(self):
        # [1,2,3], [4,5,6], [7,8,9]: rank sums 6, 15, 24, N = 9.
        # H = 12 / (9 * 10) * (36/3 + 225/3 + 576/3) - 3 * 10 = 7.2 and p = exp(-3.6) = 0.027324.
        res = self.correr("kruskal", self.tres_grupos([1, 2, 3], [4, 5, 6], [7, 8, 9]), "--col", "x", "--grupo", "g")
        self.assertAlmostEqual(res["estadistico"]["H (corregido por empates)"], 7.2, places=4)
        self.assertAlmostEqual(res["p"], math.exp(-3.6), places=4)
        self.assertIn("difiere", res["lectura"])
        self.assertTrue(any("menos de 5 datos" in n for n in res["notas"]))

    def test_by_hand_with_ties(self):
        # [1,2,2], [2,3,4], [5,6,6]. Sorted: 1, 2, 2, 2, 3, 4, 5, 6, 6. Ranks: 1; the three 2s get 3;
        # 3 gets 5; 4 gets 6; 5 gets 7; the two 6s get 8.5. Rank sums 7, 14, 24, N = 9.
        # H = 12 / 90 * (49/3 + 196/3 + 576/3) - 30 = 6.48889. Ties: 3^3 - 3 + 2^3 - 2 = 30, correction
        # 1 - 30 / (9^3 - 9) = 0.958333, so H = 6.77101 and p = exp(-H / 2).
        res = self.correr("kruskal", self.tres_grupos([1, 2, 2], [2, 3, 4], [5, 6, 6]), "--col", "x", "--grupo", "g")
        h = (12 / 90 * (49 / 3 + 196 / 3 + 576 / 3) - 30) / (1 - 30 / 720)
        self.assertAlmostEqual(res["estadistico"]["H (corregido por empates)"], h, places=4)
        self.assertAlmostEqual(res["p"], math.exp(-h / 2), places=4)
        self.assertEqual(res["empates"], 3)  # 9 values, 6 distinct
        self.assertTrue(any("corrección por empates" in n for n in res["notas"]))

    def test_matches_scipy_with_four_groups(self):
        rng = np.random.default_rng(11)
        datos = [np.round(rng.gamma(2.0, s, 12), 3) for s in (1.0, 1.2, 2.0, 2.5)]
        filas = ["g,x"] + [f"G{i},{v}" for i, d in enumerate(datos) for v in d]
        res = self.correr("kruskal", filas, "--col", "x", "--grupo", "g")
        ref = stats.kruskal(*datos)
        self.assertEqual(res["estadistico"]["gl"], 3)
        self.assertAlmostEqual(res["estadistico"]["H (corregido por empates)"], ref.statistic, places=3)
        self.assertAlmostEqual(res["p"], ref.pvalue, delta=ref.pvalue * 1e-3)

    def test_errors_in_spanish(self):
        p = self.ejecutar("kruskal", self.dos_grupos([1, 2], [3, 4]), "--col", "x", "--grupo", "g")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("3 o más niveles", p.stderr)
        p = self.ejecutar("kruskal", self.tres_grupos([2, 2], [2, 2], [2, 2]), "--col", "x", "--grupo", "g")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("todos los valores son iguales", p.stderr)

    def test_a_level_with_only_blanks_is_not_a_group(self):
        filas = self.tres_grupos([1, 2, 3], [4, 5, 6], [7, 8, 9]) + ["D,", "D,n/d"]
        res = self.correr("kruskal", filas, "--col", "x", "--grupo", "g")
        self.assertEqual(set(res["grupos"]), {"A", "B", "C"})
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 2)


class Wilcoxon(Base):
    @staticmethod
    def pares(antes, despues) -> list[str]:
        return ["antes,despues"] + [f"{a},{d}" for a, d in zip(antes, despues)]

    def test_published_example_hollander_wolfe(self):
        # Hollander and Wolfe p. 29, depression scores: V = 40 for x - y, one sided exact p = 0.01953, so
        # two sided 0.03906 (= 20 / 512: 10 of the 512 sign patterns have W- <= 5, doubled).
        x = [1.83, 0.50, 1.62, 2.48, 1.68, 1.88, 1.55, 3.06, 1.30]
        y = [0.878, 0.647, 0.598, 2.05, 1.06, 1.29, 1.06, 3.14, 1.29]
        res = self.correr("wilcoxon", self.pares(y, x), "--antes", "antes", "--despues", "despues")
        self.assertEqual(res["estadistico"]["W+ (suma de rangos de las diferencias positivas)"], 40)
        self.assertEqual(res["estadistico"]["W- (suma de rangos de las negativas)"], 5)
        self.assertAlmostEqual(res["p"], 20 / 512, places=4)
        self.assertEqual(res["metodo"], "exacto")
        self.assertEqual(res["n_pares"], 9)
        self.assertIn("significativo", res["lectura"])
        self.assertIn("normalidad_diferencias", res)
        # median of x - y: 0.952, -0.147, 1.022, 0.43, 0.62, 0.59, 0.49, -0.08, 0.01 sorted, fifth is 0.49
        self.assertAlmostEqual(res["mediana_diferencias (después-antes)"], 0.49, places=4)

    def test_zero_differences_are_dropped_and_said(self):
        # d = 0, 1, 2, -3, 4: the zero is dropped, ranks of |d| = 1, 2, 3, 4 so W+ = 1 + 2 + 4 = 7 and W- = 3.
        # Subsets of {1,2,3,4} with sum <= 3: {}, {1}, {2}, {3}, {1,2} = 5 of 16, so p = 2 * 5 / 16 = 0.625.
        antes = [10, 10, 10, 10, 10]
        despues = [10, 11, 12, 7, 14]
        res = self.correr("wilcoxon", self.pares(antes, despues), "--antes", "antes", "--despues", "despues")
        self.assertEqual(res["n_efectivo"], 4)
        self.assertEqual(res["estadistico"]["W+ (suma de rangos de las diferencias positivas)"], 7)
        self.assertAlmostEqual(res["p"], 0.625, places=4)
        self.assertTrue(any("1 diferencias iguales a 0" in n for n in res["notas"]), res["notas"])

    def test_smallest_possible_p_warning(self):
        # Five positive differences: W- = 0 and p = 2 / 2^5 = 0.0625, never below 0.05 whatever the data.
        res = self.correr("wilcoxon", self.pares([1, 1, 1, 1, 1], [2, 3, 4, 5, 6]), "--antes", "antes",
                          "--despues", "despues")
        self.assertAlmostEqual(res["p"], 0.0625, places=4)
        self.assertTrue(any("no puede rechazar H0" in n for n in res["notas"]), res["notas"])

    def test_ties_use_the_corrected_normal_approximation(self):
        # d = 1, 1, 2, 3, -4, 5, 6, 7. |d| ranks: the two 1s share 1.5, then 3, 4, 5, 6, 7, 8.
        # W- = 5, W+ = 31. mean = 8 * 9 / 4 = 18, variance = 8 * 9 * 17 / 24 - (2^3 - 2) / 48 = 50.875,
        # z = (|31 - 18| - 0.5) / sd with the continuity correction.
        d = [1, 1, 2, 3, -4, 5, 6, 7]
        esperado = normal_sf2(12.5 / math.sqrt(50.875))
        res = self.correr("wilcoxon", self.pares([0] * 8, d), "--antes", "antes", "--despues", "despues")
        self.assertEqual(res["estadistico"]["W+ (suma de rangos de las diferencias positivas)"], 31)
        self.assertEqual(res["estadistico"]["W- (suma de rangos de las negativas)"], 5)
        self.assertEqual(res["metodo"], "aproximación normal")
        self.assertEqual(res["empates"], 1)
        self.assertAlmostEqual(res["p"], esperado, places=4)

    def test_matches_scipy_with_many_pairs(self):
        rng = np.random.default_rng(3)
        antes = np.round(rng.normal(10, 1, 60), 3)
        despues = np.round(antes + rng.exponential(0.3, 60) - 0.1, 3)
        res = self.correr("wilcoxon", self.pares(antes, despues), "--antes", "antes", "--despues", "despues")
        d = despues - antes
        d = d[d != 0]
        ref = stats.wilcoxon(d, alternative="two-sided", method="approx", correction=True)
        self.assertAlmostEqual(res["p"], ref.pvalue, delta=ref.pvalue * 1e-3 + 1e-9)
        self.assertEqual(min(res["estadistico"].values()), ref.statistic)

    def test_all_zero_differences_stop_with_a_message(self):
        p = self.ejecutar("wilcoxon", self.pares([1, 2, 3], [1, 2, 3]), "--antes", "antes", "--despues", "despues")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("todas las diferencias son 0", p.stderr)
        p = self.ejecutar("wilcoxon", self.pares([1, 2, 3], [1, 2, 3]), "--antes", "z", "--despues", "despues")
        self.assertIn("no existe la columna 'z'", p.stderr)

    def test_ignored_pairs_are_reported(self):
        filas = self.pares([1, 2, 3, 4, 5, 6], [3, 5, 4, 8, 7, 9]) + ["7,n/d"]
        res = self.correr("wilcoxon", filas, "--antes", "antes", "--despues", "despues")
        self.assertEqual(res["n_pares"], 6)
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 1)


class SugerenciaDeNoParametrica(Base):
    def test_t_test_suggests_mann_whitney_when_a_group_is_not_normal(self):
        filas = self.dos_grupos(np.round(NORMAL, 6), np.round(EXPONENCIAL, 6))
        res = self.correr("prueba-t", filas, "--col", "x", "--grupo", "g")
        self.assertIn("mann-whitney", res["sugerencia"])
        self.assertIn("--col x --grupo g", res["sugerencia"])

    def test_t_test_has_no_suggestion_when_both_groups_are_normal(self):
        filas = self.dos_grupos(np.round(NORMAL, 6), np.round(NORMAL + 1, 6))
        res = self.correr("prueba-t", filas, "--col", "x", "--grupo", "g")
        self.assertNotIn("sugerencia", res)

    def test_anova_suggests_kruskal_when_residuals_are_not_normal(self):
        e = np.round(EXPONENCIAL, 6)
        filas = ["g,x"] + [f"{g},{v}" for g, d in (("A", e), ("B", e + 1), ("C", e + 2)) for v in d]
        res = self.correr("anova", filas, "--col", "x", "--grupo", "g")
        self.assertIn("kruskal", res["sugerencia"])

    def test_anova_has_no_suggestion_when_residuals_are_normal(self):
        a = np.round(NORMAL, 6)
        filas = ["g,x"] + [f"{g},{v}" for g, d in (("A", a), ("B", a + 5), ("C", a - 3)) for v in d]
        res = self.correr("anova", filas, "--col", "x", "--grupo", "g")
        self.assertNotIn("sugerencia", res)

    def test_paired_suggests_wilcoxon_when_differences_are_not_normal(self):
        e = np.round(EXPONENCIAL, 6)
        filas = ["antes,despues"] + [f"10,{10 + v}" for v in e]
        res = self.correr("pareada", filas, "--antes", "antes", "--despues", "despues")
        self.assertIn("wilcoxon", res["sugerencia"])
        self.assertIn("--antes antes --despues despues", res["sugerencia"])

    def test_paired_has_no_suggestion_when_differences_are_normal(self):
        filas = ["antes,despues"] + [f"10,{10 + v:.6f}" for v in NORMAL]
        res = self.correr("pareada", filas, "--antes", "antes", "--despues", "despues")
        self.assertNotIn("sugerencia", res)

    def test_the_p_values_inside_the_parametric_commands_match_the_new_commands(self):
        x = [0.80, 0.83, 1.89, 1.04, 1.45, 1.38, 1.91, 1.64, 0.73, 1.46]
        y = [1.15, 0.88, 0.90, 0.74, 1.21]
        res = self.correr("prueba-t", self.dos_grupos(x, y), "--col", "x", "--grupo", "g")
        self.assertAlmostEqual(res["mann_whitney_p (no paramétrica)"], 0.2544, places=4)


class MuestrasChicasConEmpates(Base):
    """With ties the p value is a normal approximation that can fall below alfa even when the smallest
    possible exact p value is not: the output must say it cannot conclude (review of PR 98)."""

    def test_mann_whitney_with_ties_cannot_reject_with_seven_values(self):
        # 7 values: C(7, 3) = 35 arrangements of the ranks, so the smallest two sided p is 2 / 35 = 0.0571.
        res = self.correr("mann-whitney", self.dos_grupos([1, 1, 2], [3, 4, 5, 6]), "--col", "x", "--grupo", "g")
        self.assertAlmostEqual(res["p"], 0.04975, places=4)  # the approximation, below 0.05
        self.assertEqual(res["metodo"], "aproximación normal")
        self.assertTrue(any("0.05714" in n and "no puede rechazar H0" in n for n in res["notas"]), res["notas"])
        self.assertNotIn("se rechaza H0", res["decision"])
        self.assertIn("no se puede concluir", res["decision"])
        self.assertNotIn("difieren", res["lectura"].replace("difieran", ""))
        self.assertIn("No se puede concluir", res["lectura"])

    def test_wilcoxon_with_ties_cannot_reject_with_five_pairs(self):
        # 5 differences: 2^5 = 32 sign patterns, so the smallest two sided p is 2 / 32 = 0.0625.
        res = self.correr("wilcoxon", Wilcoxon.pares([0] * 5, [1, 1, 1, 1, 1.5]), "--antes", "antes",
                          "--despues", "despues")
        self.assertAlmostEqual(res["p"], 0.0477, places=3)
        self.assertEqual(res["empates"], 3)  # five values with two distinct ones: 5 - 2
        self.assertTrue(any("0.0625" in n and "no puede rechazar H0" in n for n in res["notas"]), res["notas"])
        self.assertNotIn("se rechaza H0", res["decision"])
        self.assertIn("no se puede concluir", res["decision"])
        self.assertIn("No se puede concluir", res["lectura"])

    def test_notes_tell_that_minitab_uses_the_normal_approximation(self):
        res = self.correr("mann-whitney", self.dos_grupos([1, 2, 3], [4, 5, 6, 7]), "--col", "x", "--grupo", "g")
        self.assertAlmostEqual(res["p"], 0.0571, places=4)  # exact: 2 / C(7, 3) = 2 / 35
        self.assertTrue(any("Minitab" in n for n in res["notas"]), res["notas"])


if __name__ == "__main__":
    unittest.main()
