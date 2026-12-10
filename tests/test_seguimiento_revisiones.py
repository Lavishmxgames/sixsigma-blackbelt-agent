"""Tests for the follow ups of the ignored rows and normality reviews (issue #84).

* A command that fails because of ignored cells names their file rows (gage-rr, doe, Xbar charts).
* filas_ignoradas.cantidad says it counts cells, not rows.
* A quoted "1,200" in a comma CSV gets the thousands warning.
* The residual check says the data of each group are equal in an ANOVA with constant groups, does not
  call real residuals noise when y is large and barely varies, and still catches a perfect fit at a
  small scale.
* Row numbers of an Excel file are the rows of the sheet.
All data is invented.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def correr(self, comando: str, texto: str, *args: str):
        ruta = Path(self.dir.name) / "datos.csv"
        ruta.write_text(texto, encoding="utf-8")
        return subprocess.run([sys.executable, "-I", str(SCRIPT), comando, str(ruta), *args, "--json"],
                              capture_output=True, encoding="utf-8")

    def json(self, comando, texto, *args):
        p = self.correr(comando, texto, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)


class ErroresConFilas(Base):
    def test_gage_rr_unbalanced_names_the_ignored_row(self):
        # Row 4 has the text "x": that measurement is ignored and the study is no longer balanced.
        p = self.correr("gage-rr", "p,o,m\n1,a,1\n1,a,2\n1,b,x\n1,b,2\n2,a,3\n2,a,4\n2,b,3\n2,b,4\n",
                        "--parte", "p", "--operador", "o", "--medicion", "m")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("balanceado", p.stderr)
        self.assertIn("fila 4 de 'm' = 'x'", p.stderr)

    def test_doe_unbalanced_names_the_ignored_row(self):
        # A 2^2 design with 2 replicates where the response of row 6 is text: that corner has 1 run.
        filas = ["A,B,y"]
        y = iter([10, 11, 20, 21, 12, "n/d", 30, 31])
        for a_, b_ in ((-1, -1), (-1, -1), (-1, 1), (-1, 1), (1, -1), (1, -1), (1, 1), (1, 1)):
            filas.append(f"{a_},{b_},{next(y)}")
        p = self.correr("doe", "\n".join(filas) + "\n", "--y", "y", "--factores", "A", "B")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("fila 7 de 'y' = 'n/d'", p.stderr)

    def test_xbar_with_a_subgroup_of_one_value_names_the_ignored_row(self):
        p = self.correr("carta-xbar-r", "s,x\nA,1\nA,2\nB,5\nB,\nC,3\nC,4\n", "--col", "x", "--subgrupo", "s")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Subgrupos con 1 dato", p.stderr)
        self.assertIn("fila 5 de 'x'", p.stderr)

    def test_xbar_with_one_subgroup_names_the_ignored_row(self):
        p = self.correr("carta-xbar-r", "s,x\nA,1\nA,2\nB,\nB,\n", "--col", "x", "--subgrupo", "s")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("al menos 2 subgrupos", p.stderr)
        self.assertIn("fila 4 de 'x'", p.stderr)

    def test_a_long_list_is_cut_with_a_count(self):
        ss._IGNORADAS.clear()
        for fila in range(2, 10):
            ss._IGNORADAS[("x", fila)] = {"columna": "x", "fila": fila, "valor": None}
        detalle = ss.detalle_ignoradas(3)
        ss._IGNORADAS.clear()
        self.assertIn("fila 2 de 'x'", detalle)
        self.assertNotIn("fila 5", detalle)
        self.assertIn("y 5 más", detalle)

    def test_no_ignored_cells_adds_nothing(self):
        ss._IGNORADAS.clear()
        self.assertEqual(ss.detalle_ignoradas(), "")


class NotaDeCantidad(Base):
    def test_note_says_cells_not_rows(self):
        res = self.json("resumen", "x,y\n10,1\n50 pzas,2\n", "--col", "x")
        self.assertIn("cuenta celdas ignoradas, no filas", res["filas_ignoradas"]["nota"])

    def test_two_ignored_cells_in_one_row_count_two(self):
        res = self.json("regresion", "x,y\n1,2\n2,4\n3,6\nn/d,n/d\n4,8\n5,10.5\n", "--y", "y", "--x", "x")
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 2)
        self.assertEqual({d["fila"] for d in res["filas_ignoradas"]["detalle"]}, {5})


class MilesEntrecomillados(Base):
    def test_quoted_thousands_in_a_comma_file_are_warned(self):
        res = self.json("resumen", 'x\n1\n"1,200"\n3\n4\n', "--col", "x")
        self.assertEqual(res["n"], 3)
        self.assertEqual(len(res["avisos_lectura"]), 1)
        aviso = res["avisos_lectura"][0]
        self.assertIn("(filas 3)", aviso)
        self.assertIn("es ambiguo", aviso)
        self.assertIn("1,200 es 1200", aviso)
        self.assertIn("1,200 es 1.2", aviso)

    def test_decimal_with_a_dot_in_a_comma_file_has_no_warning(self):
        res = self.json("resumen", "x\n1.5\n1200.5\n3\n", "--col", "x")
        self.assertNotIn("avisos_lectura", res)

    def test_a_text_cell_that_is_not_a_number_has_no_thousands_warning(self):
        res = self.json("resumen", "x\n1\nn/d\n3\n", "--col", "x")
        self.assertNotIn("avisos_lectura", res)

    def test_a_clean_text_column_has_no_warning(self):
        res = self.json("anova", "g,x\nA,1\nA,2\nA,4\nB,5\nB,7\nB,6\n", "--col", "x", "--grupo", "g")
        self.assertNotIn("avisos_lectura", res)


class Residuos(Base):
    def test_anova_with_constant_groups_says_the_data_are_identical(self):
        res = self.json("anova", "g,x\nA,5\nA,5\nB,7\nB,7\n", "--col", "x", "--grupo", "g")
        c = res["normalidad_residuos"]["conclusion"]
        self.assertIn("los datos de cada grupo son idénticos", c)
        self.assertNotIn("ajuste perfecto", c)

    def test_regression_perfect_fit_keeps_its_message(self):
        res = self.json("regresion", "x,y\n" + "\n".join(f"{i},{2 * i}" for i in range(1, 9)), "--y", "y", "--x", "x")
        self.assertIn("ajuste perfecto", res["normalidad_residuos"])

    def test_perfect_fit_at_a_small_scale_is_no_aplica(self):
        # y = 3e-6 x: the residuals are rounding noise of the order of 1e-21.
        res = self.json("regresion", "x,y\n" + "\n".join(f"{i},{3e-6 * i!r}" for i in range(1, 9)), "--y", "y", "--x", "x")
        self.assertTrue(res["normalidad_residuos"].startswith("No aplica"), res["normalidad_residuos"])

    def test_large_y_with_small_spread_is_tested(self):
        # y = 1e9 + noise of 0.5: the residuals are real, 9 orders of magnitude over the float resolution.
        e = np.random.default_rng(7).normal(0, 0.5, 30)
        n = ss.normalidad_residuos(e, 1e9 + e)
        self.assertNotIn("No aplica", n["conclusion"])
        self.assertIn(n["veredicto"], ("normal", "no normal", "no concluyente"))

    def test_large_y_with_small_spread_through_the_command(self):
        e = np.round(np.random.default_rng(7).normal(0, 0.5, 30), 3)
        filas = "x,y\n" + "\n".join(f"{i},{1e9 + 0.01 * i + v:.3f}" for i, v in enumerate(e))
        res = self.json("regresion", filas, "--y", "y", "--x", "x")
        self.assertFalse(res["normalidad_residuos"].startswith("No aplica"), res["normalidad_residuos"])

    def test_constant_large_y_with_rounding_noise_is_still_no_aplica(self):
        n = ss.normalidad_residuos(np.array([1e-7, -1e-7, 0.0, 1e-7]), np.full(4, 1e9))
        self.assertTrue(n["conclusion"].startswith("No aplica"))

    def test_groups_flag_only_changes_the_message(self):
        a = ss.normalidad_residuos(np.zeros(4), np.array([5.0, 5, 7, 7]), grupos=True)
        b = ss.normalidad_residuos(np.zeros(4), np.array([5.0, 5, 7, 7]))
        self.assertIsNone(a["veredicto"])
        self.assertIsNone(b["veredicto"])
        self.assertNotEqual(a["conclusion"], b["conclusion"])


class FilasDeExcel(Base):
    def correr_xlsx(self, filas):
        import openpyxl
        ruta = Path(self.dir.name) / "datos.xlsx"
        wb = openpyxl.Workbook()
        for f in filas:
            wb.active.append(f)
        wb.save(ruta)
        p = subprocess.run([sys.executable, "-I", str(SCRIPT), "resumen", str(ruta), "--col", "x", "--json"],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_excel_row_numbers_are_the_rows_of_the_sheet(self):
        # The text is in Excel row 4: header in row 1, then 1, 2, "n/d".
        res = self.correr_xlsx([["x"], [1], [2], ["n/d"], [4], [5]])
        self.assertEqual(res["filas_ignoradas"]["detalle"], [{"columna": "x", "fila": 4, "valor": "n/d"}])

    def test_excel_blank_rows_in_the_middle_keep_the_numbers(self):
        res = self.correr_xlsx([["x"], [1], [None], [None], ["n/d"], [5]])
        self.assertEqual([d["fila"] for d in res["filas_ignoradas"]["detalle"]], [3, 4, 5])


class SeguimientoDeLasPruebasNoParametricas(Base):
    """Second list of the issue, from the review of main after #98 and #101."""

    def test_t_test_notes_a_rank_p_that_cannot_conclude(self):
        # [1,1,2] against [3,4,5,6]: the smallest possible p is 0.0571, yet the tie corrected p is 0.04975.
        res = self.json("prueba-t", "g,x\nA,1\nA,1\nA,2\nB,3\nB,4\nB,5\nB,6\n", "--col", "x", "--grupo", "g")
        self.assertAlmostEqual(res["mann_whitney_p (no paramétrica)"], 0.04975, places=4)
        nota = res["nota_mann_whitney"]
        self.assertIn("0.05714", nota)
        self.assertIn("no permite concluir", nota)
        self.assertIn("mann-whitney", nota)

    def test_mann_whitney_command_agrees_with_the_note(self):
        res = self.json("mann-whitney", "g,x\nA,1\nA,1\nA,2\nB,3\nB,4\nB,5\nB,6\n", "--col", "x", "--grupo", "g")
        self.assertIn("No se puede concluir", res["lectura"])

    def test_t_test_has_no_note_when_the_rank_test_can_conclude(self):
        res = self.json("prueba-t", "g,x\nA,1\nA,2\nA,3\nA,4\nB,8\nB,9\nB,10\nB,11\n", "--col", "x", "--grupo", "g")
        self.assertNotIn("nota_mann_whitney", res)

    def test_the_note_helper_names_the_command_and_the_p(self):
        n = ss.nota_p_no_concluyente("Wilcoxon", "wilcoxon a.csv --antes x --despues y", 0.0625)
        self.assertIn("0.0625", n)
        self.assertIn("`wilcoxon a.csv --antes x --despues y`", n)

    def test_paired_with_enough_pairs_has_no_note(self):
        # 8 pairs with no zero difference: the smallest possible p is 2 / 2^8, well below 0.05.
        filas = "a,b\n" + "\n".join(f"{i},{i + 1 + (i % 3) * 0.1}" for i in range(1, 9))
        res = self.json("pareada", filas, "--antes", "a", "--despues", "b")
        self.assertNotIn("nota_wilcoxon", res)

    def test_anova_with_2_non_normal_groups_suggests_mann_whitney(self):
        e = np.round(np.random.default_rng(3).exponential(1.0, 25), 6)
        filas = "g,x\n" + "\n".join(f"{g},{v}" for g, d in (("A", e), ("B", e + 4)) for v in d)
        res = self.json("anova", filas, "--col", "x", "--grupo", "g")
        self.assertIn("sugerencia", res)
        self.assertIn(" mann-whitney ", res["sugerencia"])
        self.assertNotIn("kruskal", res["sugerencia"])

    def test_anova_with_3_non_normal_groups_still_suggests_kruskal(self):
        e = np.round(np.random.default_rng(3).exponential(1.0, 25), 6)
        filas = "g,x\n" + "\n".join(f"{g},{v}" for g, d in (("A", e), ("B", e + 4), ("C", e + 8)) for v in d)
        res = self.json("anova", filas, "--col", "x", "--grupo", "g")
        self.assertIn(" kruskal ", res["sugerencia"])

    def assert_error_limpio(self, p, texto):
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("Traceback", p.stderr)
        self.assertIn(texto, p.stderr)

    def test_anova_with_all_values_equal(self):
        p = self.correr("anova", "g,x\nA,5\nA,5\nB,5\nB,5\n", "--col", "x", "--grupo", "g")
        self.assert_error_limpio(p, "todos los valores de 'x' son iguales")

    def test_anova_with_one_group(self):
        p = self.correr("anova", "g,x\nA,1\nA,2\nA,3\n", "--col", "x", "--grupo", "g")
        self.assert_error_limpio(p, "necesita al menos 2 grupos y 'g' tiene 1")

    def test_anova_with_an_empty_group(self):
        p = self.correr("anova", "g,x\nA,1\nA,2\nB,n/d\nB,\n", "--col", "x", "--grupo", "g")
        self.assert_error_limpio(p, "el grupo 'B' no tiene datos numéricos en 'x'")
        self.assertIn("fila 4 de 'x' = 'n/d'", p.stderr)

    def test_t_test_with_an_empty_group(self):
        p = self.correr("prueba-t", "g,x\nA,1\nA,2\nB,n/d\nB,\n", "--col", "x", "--grupo", "g")
        self.assert_error_limpio(p, "el grupo 'B' no tiene datos numéricos en 'x'")
        self.assertIn("fila 4 de 'x' = 'n/d'", p.stderr)

    def test_variances_with_3_groups_says_welch_t_compares_only_2(self):
        res = self.json("varianzas", "g,x\n" + "\n".join(
            f"{g},{v}" for g, d in (("A", [10.0, 10.1, 9.9, 10.05]), ("B", [10.0, 10.2, 9.8, 10.1]),
                                   ("C", [5.0, 15.0, 2.0, 18.0])) for v in d), "--col", "x", "--grupo", "g")
        self.assertIn("NO son iguales", res["lectura"])
        self.assertIn("solo compara 2 grupos", res["lectura"])
        self.assertIn("kruskal", res["lectura"])
        self.assertIn("no tiene ANOVA de Welch", res["alternativa"])

    def test_variances_with_2_groups_keeps_the_welch_advice(self):
        t = ss.lectura_varianzas(0.01, None, grupos=2)
        self.assertIn("usa la t de Welch", t)
        self.assertNotIn("solo compara 2 grupos", t)


class SegundaRonda(Base):
    """Cases from the review of PR #123."""

    def test_perfect_fit_with_x_far_from_zero_is_no_aplica(self):
        # Excel dates 45001 to 45012 and y = 0.1 x: the raw fit leaves noise, the centered one does not.
        filas = "x,y\n" + "\n".join(f"{x},{round(0.1 * x, 1)}" for x in range(45001, 45013))
        res = self.json("regresion", filas, "--y", "y", "--x", "x")
        self.assertTrue(res["normalidad_residuos"].startswith("No aplica"), res["normalidad_residuos"])

    def test_noisy_fit_with_x_far_from_zero_is_still_tested(self):
        e = np.round(np.random.default_rng(5).normal(0, 0.3, 30), 3)
        filas = "x,y\n" + "\n".join(f"{45001 + i},{0.1 * (45001 + i) + v:.3f}" for i, v in enumerate(e))
        res = self.json("regresion", filas, "--y", "y", "--x", "x")
        self.assertFalse(res["normalidad_residuos"].startswith("No aplica"), res["normalidad_residuos"])

    def assert_error_limpio(self, p, texto):
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("Traceback", p.stderr)
        self.assertIn(texto, p.stderr)

    def test_t_test_with_all_values_equal(self):
        p = self.correr("prueba-t", "g,x\nA,5\nA,5\nB,5\nB,5\n", "--col", "x", "--grupo", "g")
        self.assert_error_limpio(p, "todos los valores de 'x' son iguales")

    def test_t_test_with_one_value_per_group(self):
        p = self.correr("prueba-t", "g,x\nA,5\nB,7\n", "--col", "x", "--grupo", "g")
        self.assert_error_limpio(p, "cada grupo necesita al menos 2 datos")

    def test_t_test_with_one_group_of_one_value(self):
        p = self.correr("prueba-t", "g,x\nA,5\nB,7\nB,8\nB,9\n", "--col", "x", "--grupo", "g")
        self.assert_error_limpio(p, "A (n=1)")

    def test_anova_with_one_value_per_group(self):
        p = self.correr("anova", "g,x\nA,5\nB,7\nC,9\n", "--col", "x", "--grupo", "g")
        self.assert_error_limpio(p, "con 1 dato por grupo")

    def test_anova_with_some_groups_of_one_value_still_runs(self):
        res = self.json("anova", "g,x\nA,5\nB,7\nB,8\nC,9\nC,10\n", "--col", "x", "--grupo", "g")
        self.assertIn("F", res)

    def test_thousands_warning_is_not_given_with_a_tab_separator(self):
        # With tabs, 10,125 is a decimal comma that pandas leaves as text: there is no thousands to ask about.
        res = self.json("resumen", "x\ty\n10,125\t1\n2\t2\n3\t3\n", "--col", "x")
        self.assertNotIn("avisos_lectura", res)

    def test_thousands_warning_is_not_given_for_group_labels(self):
        texto = "g,x\n" + "\n".join(f"{g},{v}" for g, v in (("A", 1), ("A", 2), ("A", 4), ("1,200", 5), ("1,200", 7)
                                                              , ("1,200", 6))).replace("1,200", '"1,200"') + "\n"
        res = self.json("anova", texto, "--col", "x", "--grupo", "g")
        self.assertNotIn("avisos_lectura", res)
        self.assertEqual(res["grupos"]["1,200"]["n"], 3)

    def test_thousands_warning_keeps_working_in_a_numeric_column(self):
        res = self.json("resumen", 'x\n1\n2\n"1,200"\n4\n', "--col", "x")
        self.assertIn("es ambiguo", res["avisos_lectura"][0])

    def test_wilcoxon_note_triggers_when_a_zero_difference_leaves_5_pairs(self):
        # 6 pairs, one of them 5 and 5: the zero is dropped, 5 pairs are left and the smallest p is 0.0625.
        res = self.json("pareada", "a,b\n5,6\n5,6\n5,6\n5,6\n5,6\n5,5\n", "--antes", "a", "--despues", "b")
        self.assertIsNotNone(res["wilcoxon_p (no paramétrica)"])
        self.assertIn("0.0625", res["nota_wilcoxon"])
        self.assertIn("wilcoxon", res["nota_wilcoxon"])

    def test_anova_with_2_groups_notes_that_the_rank_p_cannot_conclude(self):
        res = self.json("anova", "g,x\nA,1\nA,1\nA,2\nB,3\nB,4\nB,5\nB,6\n", "--col", "x", "--grupo", "g")
        self.assertIn("0.05714", res["nota_mann_whitney"])
        self.assertAlmostEqual(res["kruskal_wallis_p (no paramétrica)"], 0.0323, places=3)

    def test_anova_with_2_groups_and_enough_data_has_no_note(self):
        res = self.json("anova", "g,x\nA,1\nA,2\nA,3\nA,4\nB,8\nB,9\nB,10\nB,11\n", "--col", "x", "--grupo", "g")
        self.assertNotIn("nota_mann_whitney", res)

    def test_anova_with_3_groups_has_no_rank_note(self):
        res = self.json("anova", "g,x\nA,1\nA,2\nB,5\nB,6\nC,9\nC,10\n", "--col", "x", "--grupo", "g")
        self.assertNotIn("nota_mann_whitney", res)

    def test_xbar_r_with_unequal_sizes_names_the_ignored_rows(self):
        p = self.correr("carta-xbar-r", "s,x\nA,1\nA,2\nB,5\nB,\nB,4\nC,3\nC,4\nC,5\n", "--col", "x", "--subgrupo", "s")
        self.assert_error_limpio(p, "mismo tamaño")
        self.assertIn("fila 5 de 'x'", p.stderr)


if __name__ == "__main__":
    unittest.main()
