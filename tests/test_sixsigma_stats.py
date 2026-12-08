"""Tests for herramientas/sixsigma_stats.py, with expected values computed by hand."""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(SCRIPT.parent))
import sixsigma_stats as ss  # noqa: E402


class ConCsv(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def csv(self, df: pd.DataFrame, nombre="datos.csv") -> str:
        ruta = Path(self.dir.name) / nombre
        df.to_csv(ruta, index=False)
        return str(ruta)


class TestSigma(unittest.TestCase):
    def test_3_4_dpmo_is_six_sigma(self):
        res = ss.cmd_sigma(Namespace(defectos=34, unidades=10_000_000, oportunidades=1))
        self.assertAlmostEqual(res["DPMO"], 3.4, places=3)
        self.assertEqual(res["nivel_sigma_corto_plazo (Z+1.5)"], 6.0)

    def test_opportunities_divide_dpmo(self):
        res = ss.cmd_sigma(Namespace(defectos=50, unidades=1000, oportunidades=5))
        self.assertAlmostEqual(res["DPMO"], 10_000.0)
        self.assertAlmostEqual(res["DPU"], 0.05)


class TestCapacidad(ConCsv):
    def test_indices_match_hand_calculation(self):
        x = [9.0, 11.0] * 10  # mean 10, every moving range is 2
        ruta = self.csv(pd.DataFrame({"Y": x}))
        res = ss.cmd_capacidad(Namespace(archivo=ruta, col="Y", lie=4.0, lse=16.0, subgrupo=None))
        s_dentro = 2 / 1.128
        s_total = math.sqrt(20 / 19)
        self.assertAlmostEqual(res["corto_plazo"]["Cp"], 12 / (6 * s_dentro), places=3)
        self.assertAlmostEqual(res["corto_plazo"]["Cpk"], 6 / (3 * s_dentro), places=3)
        self.assertAlmostEqual(res["largo_plazo"]["Pp"], 12 / (6 * s_total), places=3)
        self.assertEqual(res["fuera_de_especificacion_observados"], 0)

    def test_one_sided_and_out_of_spec_count(self):
        ruta = self.csv(pd.DataFrame({"Y": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]}))
        res = ss.cmd_capacidad(Namespace(archivo=ruta, col="Y", lie=None, lse=8.5, subgrupo=None))
        self.assertIsNone(res["corto_plazo"]["Cp"])
        self.assertEqual(res["corto_plazo"]["Cpk"], res["corto_plazo"]["CPU"])
        self.assertEqual(res["fuera_de_especificacion_observados"], 2)

    def test_pooled_subgroup_sigma(self):
        df = pd.DataFrame({"Lote": [1, 1, 2, 2], "Y": [1.0, 3.0, 10.0, 12.0]})
        sigma, _ = ss.sigma_dentro(df, "Y", "Lote")
        self.assertAlmostEqual(sigma, math.sqrt(2.0))  # each subgroup has variance 2


class TestCartaIMR(ConCsv):
    def test_stable_process(self):
        # Deterministic: crosses the center line every few points and stays well inside the limits.
        ruta = self.csv(pd.DataFrame({"Y": 10 + 0.5 * np.sin(np.arange(60))}))
        res = ss.cmd_carta_imr(Namespace(archivo=ruta, col="Y", grafica=None))
        self.assertIn("estable", res["conclusion"])

    def test_detects_outlier_and_run(self):
        x = [10, 11] * 10 + [30] + [10.6] * 9
        ruta = self.csv(pd.DataFrame({"Y": x}))
        res = ss.cmd_carta_imr(Namespace(archivo=ruta, col="Y", grafica=None))
        self.assertEqual(res["regla1_puntos_fuera_de_limites"][0]["punto"], 21)
        self.assertIn("INESTABLE", res["conclusion"])


class TestGageRR(ConCsv):
    def estudio(self, sesgo_operador=0.0, ruido=0.01, semilla=0):
        rng = np.random.default_rng(semilla)
        partes = np.linspace(5, 15, 10)
        filas = []
        for p, valor in enumerate(partes, 1):
            for o, op in enumerate("ABC"):
                for _ in range(3):
                    filas.append({"Parte": p, "Operador": op,
                                  "Medicion": valor + o * sesgo_operador + rng.normal(0, ruido)})
        return self.csv(pd.DataFrame(filas))

    def correr(self, ruta, tolerancia=None):
        return ss.cmd_gage_rr(Namespace(archivo=ruta, parte="Parte", operador="Operador",
                                        medicion="Medicion", tolerancia=tolerancia))

    def test_good_gauge_is_acceptable(self):
        res = self.correr(self.estudio())
        self.assertLess(res["pct_variacion_estudio"]["Gage_RR_total"], 10)
        self.assertGreaterEqual(res["ndc"], 5)
        self.assertTrue(res["conclusion"].startswith("ACEPTABLE"))

    def test_operator_bias_shows_as_reproducibility(self):
        res = self.correr(self.estudio(sesgo_operador=2.0))
        pct = res["pct_variacion_estudio"]
        self.assertGreater(pct["Reproducibilidad"], pct["Repetibilidad"])
        self.assertTrue(res["conclusion"].startswith("NO ACEPTABLE"))

    def test_contributions_add_up_to_100(self):
        res = self.correr(self.estudio(ruido=0.5), tolerancia=20)
        c = res["pct_contribucion_varianza"]
        self.assertAlmostEqual(c["Gage_RR_total"] + c["Parte_a_parte"], 100, places=1)
        self.assertIn("pct_tolerancia_Gage_RR (6σ/tol)", res)


class TestKappa(ConCsv):
    # Hand example: 6 parts, appraisers A and B, 2 trials, standard OK for parts 1 to 3 and NOK for 4 to 6.
    # A misses part 6 in trial 2; B calls part 3 NOK in both trials.
    ESTANDAR = ["OK", "OK", "OK", "NOK", "NOK", "NOK"]
    CALIFICACIONES = {
        "A": [["OK", "OK", "OK", "NOK", "NOK", "NOK"], ["OK", "OK", "OK", "NOK", "NOK", "OK"]],
        "B": [["OK", "OK", "NOK", "NOK", "NOK", "NOK"], ["OK", "OK", "NOK", "NOK", "NOK", "NOK"]],
    }

    def tabla(self, calificaciones=None, estandar=None):
        calificaciones = calificaciones or self.CALIFICACIONES
        estandar = estandar or self.ESTANDAR
        filas = [{"Parte": p + 1, "Evaluador": ev, "Resultado": v, "Estandar": estandar[p]}
                 for ev, ensayos in calificaciones.items() for ensayo in ensayos for p, v in enumerate(ensayo)]
        return pd.DataFrame(filas)

    def correr(self, df, estandar="Estandar"):
        return ss.cmd_kappa(Namespace(archivo=self.csv(df), parte="Parte", evaluador="Evaluador",
                                      resultado="Resultado", estandar=estandar))

    def test_conclusion_uses_unrounded_kappa(self):
        # Round to 0 decimals so 26/35 = 0.7429 shows as 1.0: the level must still be ACEPTABLE.
        from unittest import mock
        with mock.patch.object(ss, "r", lambda x, n=4: None if x is None else round(float(x), 0)):
            res = self.correr(self.tabla())
        self.assertTrue(res["conclusion"].startswith("Sistema de medición ACEPTABLE según"))

    def test_hand_example(self):
        res = self.correr(self.tabla())
        dentro = {d["evaluador"]: d for d in res["dentro_de_cada_evaluador"]}
        # Fleiss within A: P_o = 5/6, p_OK = 7/12, P_e = 74/144, kappa = 23/35
        self.assertAlmostEqual(dentro["A"]["kappa_fleiss"], 23 / 35, places=4)
        self.assertAlmostEqual(dentro["A"]["pct_acuerdo"], 100 * 5 / 6, places=2)
        self.assertEqual(dentro["B"]["kappa_fleiss"], 1.0)
        vs = {d["evaluador"]: d for d in res["cada_evaluador_vs_estandar"]}
        # Minitab's Fleiss with a known standard: each trial plus the standard as 2 ratings per part,
        # then the mean over trials. A trial 1 matches the standard: kappa 1. A trial 2 misses part 6:
        # P_o = 5/6, shares OK 7/12 and NOK 5/12, P_e = 74/144, kappa = (120 - 74) / (144 - 74) = 23/35.
        # A = (1 + 23/35) / 2 = 29/35.
        self.assertAlmostEqual(vs["A"]["kappa_fleiss"], 29 / 35, places=4)
        # B calls part 3 NOK in both trials: each trial P_o = 5/6, shares OK 5/12 and NOK 7/12,
        # P_e = 74/144, kappa = 23/35, and the mean is 23/35.
        self.assertAlmostEqual(vs["B"]["kappa_fleiss"], 23 / 35, places=4)
        self.assertTrue(vs["B"]["evaluacion"].startswith("NO"))
        # Fleiss between: P_o = 29/36, p_OK = 11/24, P_e = 290/576, kappa = 87/143
        entre = res["entre_evaluadores"]
        self.assertAlmostEqual(entre["kappa_fleiss"], 87 / 143, places=4)
        self.assertAlmostEqual(entre["pct_acuerdo"], 100 * 4 / 6, places=2)
        # With 2 trials the pairwise Cohen does not apply (trials of different appraisers are not linked)
        self.assertIn("no aplica", res["pares_de_evaluadores_cohen"])
        # All vs standard: mean of the 4 trial kappas (1, 23/35, 23/35, 23/35) = 104/140 = 26/35
        todos = res["todos_vs_estandar"]
        self.assertAlmostEqual(todos["kappa_fleiss"], 26 / 35, places=4)
        self.assertEqual(todos["partes_coinciden"], 4)
        self.assertEqual(res["conclusion"], "Sistema de medición ACEPTABLE según kappa todos los evaluadores "
                                            "contra el estándar = 0.7429; revisa las alertas")
        # A within 23/35, B vs standard 23/35 and between 87/143 are below 0.7; no pairwise alert.
        self.assertEqual(res["alertas"], ["Repetibilidad de A: kappa 0.6571 < 0.7",
                                          "B contra el estándar: kappa 0.6571 < 0.7",
                                          "Entre evaluadores: kappa de Fleiss 0.6084 < 0.7"])

    def test_exact_confidence_interval(self):
        res = self.correr(self.tabla())
        b = next(d for d in res["dentro_de_cada_evaluador"] if d["evaluador"] == "B")
        # 6 of 6: Minitab uses alpha, not alpha/2, at 100 %: lower = 0.05^(1/6) = 60.70 %, upper = 100 %.
        self.assertAlmostEqual(b["IC95_pct"][0], 100 * 0.05 ** (1 / 6), places=2)
        self.assertEqual(b["IC95_pct"][1], 100.0)
        # 5 of 6: two-sided, upper = F(0.975; 6, 1) = 0.975^(1/6)
        a = next(d for d in res["dentro_de_cada_evaluador"] if d["evaluador"] == "A")
        self.assertAlmostEqual(a["IC95_pct"][1], 100 * 0.975 ** (1 / 6), places=2)

    def test_interval_at_zero_and_full_agreement(self):
        # Minitab, "Methods and formulas for assessment agreement": one-sided alpha at 0 % and 100 %.
        # 30 of 30: lower = 0.05^(1/30) = 90.50 %. 0 of 30: upper = 1 - 0.05^(1/30) = 9.50 %.
        # 50 of 50: 94.18 %, as in Minitab's published Attribute Agreement Analysis example.
        self.assertEqual(ss.acuerdo(30, 30)["IC95_pct"], [90.5, 100.0])
        self.assertEqual(ss.acuerdo(0, 30)["IC95_pct"], [0.0, 9.5])
        self.assertEqual(ss.acuerdo(50, 50)["IC95_pct"], [94.18, 100.0])

    def test_matches_statsmodels(self):
        from statsmodels.stats.inter_rater import aggregate_raters, fleiss_kappa
        rng = np.random.default_rng(12)
        verdad = rng.choice(["A", "B", "C"], size=30)
        calificaciones = {ev: [[v if rng.random() < 0.8 else rng.choice(["A", "B", "C"]) for v in verdad]
                               for _ in range(3)] for ev in ("X", "Y", "Z")}
        res = self.correr(self.tabla(calificaciones, list(verdad)))
        todas = np.array([ensayo for ensayos in calificaciones.values() for ensayo in ensayos]).T
        esperado = fleiss_kappa(aggregate_raters(todas)[0], method="fleiss")
        self.assertAlmostEqual(res["entre_evaluadores"]["kappa_fleiss"], esperado, places=4)
        # Minitab's appraiser vs standard: statsmodels' Fleiss on (trial, standard) pairs, mean over trials
        por_ensayo = [fleiss_kappa(aggregate_raters(np.column_stack([t, verdad]))[0], method="fleiss")
                      for t in calificaciones["X"]]
        vs = next(d for d in res["cada_evaluador_vs_estandar"] if d["evaluador"] == "X")
        self.assertAlmostEqual(vs["kappa_fleiss"], float(np.mean(por_ensayo)), places=4)

    def test_perfect_agreement(self):
        perfecto = {"A": [self.ESTANDAR] * 3, "B": [self.ESTANDAR] * 3}
        res = self.correr(self.tabla(perfecto))
        self.assertEqual(res["todos_vs_estandar"]["kappa_fleiss"], 1.0)
        self.assertEqual(res["entre_evaluadores"]["kappa_fleiss"], 1.0)
        self.assertIn("EXCELENTE", res["conclusion"])
        self.assertEqual(res["alertas"], "ninguna")

    def test_single_category_is_not_computable(self):
        todo_ok = ["OK"] * 6
        res = self.correr(self.tabla({"A": [todo_ok] * 2, "B": [todo_ok] * 2}, todo_ok))
        self.assertIsNone(res["entre_evaluadores"]["kappa_fleiss"])
        self.assertIsNone(res["todos_vs_estandar"]["kappa_fleiss"])
        self.assertIn("una sola categoría", res["conclusion"])

    def test_empty_rows_are_ignored(self):
        df = pd.concat([self.tabla(), pd.DataFrame([{"Parte": 7, "Evaluador": "A"}])], ignore_index=True)
        res = self.correr(df)
        self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 26 / 35, places=4)
        self.assertEqual(res["diseno"]["partes"], 6)

    def test_missing_rating_is_a_clear_error(self):
        df = self.tabla()
        df.loc[0, "Resultado"] = None
        with self.assertRaises(SystemExit) as e:
            self.correr(df)
        self.assertIn("balanceado", str(e.exception))
        self.assertIn("Se esperaban 2 calificaciones y hay otro número en: parte 1, evaluador A: 1.",
                      str(e.exception))

    def test_inconsistent_standard_is_a_clear_error(self):
        df = self.tabla()
        df.loc[0, "Estandar"] = "NOK"
        with self.assertRaises(SystemExit) as e:
            self.correr(df)
        self.assertIn("estándar", str(e.exception))

    def test_numeric_labels_with_missing_standard_cells(self):
        df = self.tabla().replace({"OK": 1, "NOK": 0})
        df.loc[df["Evaluador"] == "B", "Estandar"] = None  # pandas reads the column as float: 1.0, 0.0
        res = self.correr(df)
        self.assertAlmostEqual(res["todos_vs_estandar"]["kappa_fleiss"], 26 / 35, places=4)
        self.assertEqual(res["diseno"]["categorias"], ["0", "1"])

    def test_one_appraiser_one_trial_without_standard(self):
        res = self.correr(self.tabla({"A": [self.ESTANDAR]}).drop(columns="Estandar"), estandar=None)
        self.assertIn("no aplica", res["dentro_de_cada_evaluador"])
        self.assertIn("no aplica", res["entre_evaluadores"])
        self.assertIn("No se puede evaluar", res["conclusion"])

    def test_thresholds(self):
        self.assertTrue(ss.nivel_kappa(0.9).startswith("excelente"))
        self.assertTrue(ss.nivel_kappa(0.7).startswith("aceptable"))
        self.assertTrue(ss.nivel_kappa(0.6999).startswith("NO"))
        self.assertTrue(ss.nivel_kappa(None).startswith("no calculable"))


class TestPruebas(ConCsv):
    def test_two_sample_t_detects_difference(self):
        rng = np.random.default_rng(2)
        df = pd.DataFrame({"Turno": ["A"] * 30 + ["B"] * 30,
                           "Y": np.r_[rng.normal(10, 1, 30), rng.normal(12, 1, 30)]})
        res = ss.cmd_prueba_t(Namespace(archivo=self.csv(df), col="Y", grupo="Turno", objetivo=None))
        self.assertLess(res["p"], 0.05)

    def test_one_sample_t_on_target(self):
        df = pd.DataFrame({"Y": [9.0, 11.0] * 10})
        res = ss.cmd_prueba_t(Namespace(archivo=self.csv(df), col="Y", grupo=None, objetivo=10.0))
        self.assertAlmostEqual(res["p"], 1.0)

    def test_paired_difference(self):
        df = pd.DataFrame({"Antes": [10, 12, 11, 13, 12, 11, 10, 12],
                           "Despues": [9, 10.5, 10, 11.6, 10.4, 10, 8.8, 10.9]})
        res = ss.cmd_pareada(Namespace(archivo=self.csv(df), antes="Antes", despues="Despues"))
        self.assertLess(res["diferencia_media (después-antes)"], 0)
        self.assertLess(res["p"], 0.05)

    def test_anova_three_groups(self):
        rng = np.random.default_rng(3)
        df = pd.DataFrame({"Maquina": np.repeat(["M1", "M2", "M3"], 20),
                           "Y": np.r_[rng.normal(10, 1, 20), rng.normal(10, 1, 20), rng.normal(14, 1, 20)]})
        res = ss.cmd_anova(Namespace(archivo=self.csv(df), col="Y", grupo="Maquina"))
        self.assertLess(res["p"], 0.05)
        self.assertEqual(len(res["grupos"]), 3)

    def test_chi_square_independence(self):
        df = pd.DataFrame({"Turno": ["A"] * 100 + ["B"] * 100,
                           "Resultado": ["OK"] * 95 + ["NOK"] * 5 + ["OK"] * 70 + ["NOK"] * 30})
        res = ss.cmd_chi2(Namespace(archivo=self.csv(df), fila="Turno", columna="Resultado"))
        self.assertLess(res["p"], 0.05)
        self.assertEqual(res["gl"], 1)

    def test_regression_recovers_slope(self):
        rng = np.random.default_rng(4)
        x = np.linspace(0, 10, 50)
        df = pd.DataFrame({"X": x, "Y": 2 * x + 1 + rng.normal(0, 0.1, 50)})
        res = ss.cmd_regresion(Namespace(archivo=self.csv(df), y="Y", x=["X"]))
        pendiente = next(c for c in res["coeficientes"] if c["termino"] == "X")
        self.assertAlmostEqual(pendiente["coef"], 2.0, places=1)
        self.assertGreater(res["R2"], 0.99)


class TestLeer(ConCsv):
    def test_single_column_csv(self):
        df = ss.leer(self.csv(pd.DataFrame({"Y": [1.5, 2.5, 3.5]})))
        self.assertEqual(list(df.columns), ["Y"])

    def test_semicolon_csv_from_spanish_excel(self):
        ruta = Path(self.dir.name) / "excel.csv"
        ruta.write_text("﻿Turno;Y\nA;1,5\nB;2\n", encoding="utf-8")
        df = ss.leer(str(ruta))
        self.assertEqual(list(df.columns), ["Turno", "Y"])
        self.assertEqual(df["Y"].tolist(), [1.5, 2.0])


class TestCli(unittest.TestCase):
    def test_json_output(self):
        out = subprocess.run([sys.executable, str(SCRIPT), "sigma", "--defectos", "10", "--unidades", "1000", "--json"],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out)["DPMO"], 10_000.0)

    def test_missing_column_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "x.csv"
            ruta.write_text("A\n1\n2\n")
            res = subprocess.run([sys.executable, str(SCRIPT), "resumen", str(ruta), "--col", "B"],
                                 capture_output=True, text=True)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("no existe la columna", res.stderr)


if __name__ == "__main__":
    unittest.main()
