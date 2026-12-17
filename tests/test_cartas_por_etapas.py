"""Tests for the control charts by stage, --etapa and --fecha (issue #176). All data is invented.

Every expected value is worked out by hand in the comments, never taken from the code under test.
Before this change the option did not exist and the charts gave one set of limits for the whole file.
"""
import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest import mock

import pandas as pd
from matplotlib.figure import Figure

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"
sys.path.insert(0, str(RAIZ / "herramientas"))
import sixsigma_stats as ss  # noqa: E402


def mes(m: int, dia: int = 1, anio: int = 2026) -> dt.date:
    return dt.date(anio, m, dia)


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def csv(self, df: pd.DataFrame) -> str:
        ruta = Path(self.dir.name) / "datos.csv"
        df.to_csv(ruta, index=False)
        return str(ruta)

    def png(self) -> str:
        return str(Path(self.dir.name) / "carta.png")

    def imr(self, df, etapa="Etapa", fecha=None, grafica=None):
        return ss.cmd_carta_imr(Namespace(archivo=self.csv(df), col="Y", etapa=etapa, fecha=fecha, grafica=grafica))

    def error(self, comando, **kwargs) -> str:
        with self.assertRaises(SystemExit) as e:
            comando(**kwargs)
        return str(e.exception.code)


# Stage A: 10 points alternating 10 and 12. Stage B: ten points alternating 20 and 22, then a 40.
SERIE_A = [10, 12] * 5
SERIE_B = [20, 22] * 5 + [40]


class TestImrPorEtapas(Base):
    def datos(self):
        return pd.DataFrame({"Etapa": ["Antes"] * 10 + ["Despues"] * 11, "Y": SERIE_A + SERIE_B})

    def test_each_stage_has_its_own_limits(self):
        # Stage A: mean 11, every moving range is 2, so LCS = 11 + 2.66 * 2 = 16.32 and LCI = 5.68.
        # Stage B: mean (5 * 42 + 40) / 11 = 22.7273. The 9 moving ranges inside the 20 and 22 are 2 and
        # the last one is |40 - 22| = 18, so MRbar = 36 / 10 = 3.6, LCS = 22.7273 + 2.66 * 3.6 = 32.3033
        # and LCI = 13.1513. The moving range limit is 3.267 * 3.6 = 11.7612.
        res = self.imr(self.datos())
        a, b = res["etapas"]
        self.assertEqual((a["etapa"], a["puntos"], b["etapa"], b["puntos"]), ("Antes", 10, "Despues", 11))
        self.assertEqual(a["carta_I"], {"LC": 11.0, "LCS": 16.32, "LCI": 5.68})
        self.assertEqual(a["carta_MR"], {"MR_promedio": 2.0, "LCS": 6.534})
        self.assertEqual(b["carta_I"], {"LC": 22.7273, "LCS": 32.3033, "LCI": 13.1513})
        self.assertEqual(b["carta_MR"], {"MR_promedio": 3.6, "LCS": 11.7612})

    def test_signals_of_each_stage_use_the_rules_of_the_script(self):
        # Stage B has 40 above 32.3033 (rule 1) as its 11th point, which is point 21 of the series.
        # Its moving range 18 passes 11.7612 at that same point. The 10 points of 20 and 22 are all below
        # the stage mean 22.7273, so a run of 9 completes at the 9th: point 10 + 9 = 19.
        # Stage A has no signal: 10 and 12 alternate around 11.
        a, b = self.imr(self.datos())["etapas"]
        self.assertEqual(a["regla1_puntos_fuera_de_limites"], "ninguno")
        self.assertEqual(a["regla2_9_seguidos_mismo_lado_termina_en_punto"], "ninguno")
        self.assertEqual(b["regla1_puntos_fuera_de_limites"], [{"punto": 21, "valor": 40.0}])
        self.assertEqual(b["regla2_9_seguidos_mismo_lado_termina_en_punto"], [19])
        self.assertEqual(b["MR_fuera_de_limite_en_punto"], [21])
        self.assertTrue(a["estable"])
        self.assertFalse(b["estable"])

    def test_the_period_is_the_first_and_last_point_without_dates(self):
        a, b = self.imr(self.datos())["etapas"]
        self.assertEqual((a["periodo"], b["periodo"]), ({"desde": 1, "hasta": 10}, {"desde": 11, "hasta": 21}))

    def test_a_moving_range_does_not_cross_the_change(self):
        # Stage A alternates 10 and 12 and stage B alternates 30 and 32. Every moving range inside a stage is 2.
        # Joined, the jump 12 to 30 is a moving range of 18 and passes the limit of the joined chart
        # (MRbar = (18 * 2 + 18) / 19 = 2.84, limit 3.267 * 2.84 = 9.28). By stage it is not a moving range.
        df = pd.DataFrame({"Etapa": ["A"] * 10 + ["B"] * 10, "Y": [10, 12] * 5 + [30, 32] * 5})
        a, b = self.imr(df)["etapas"]
        self.assertEqual(a["MR_fuera_de_limite_en_punto"], "ninguno")
        self.assertEqual(b["MR_fuera_de_limite_en_punto"], "ninguno")
        self.assertEqual(a["carta_MR"]["MR_promedio"], 2.0)
        self.assertEqual(b["carta_MR"]["MR_promedio"], 2.0)
        junto = ss.cmd_carta_imr(Namespace(archivo=self.csv(df), col="Y", grafica=None))
        self.assertEqual(junto["MR_fuera_de_limite_en_punto"], [11])

    def test_without_the_option_the_result_is_the_old_one(self):
        res = ss.cmd_carta_imr(Namespace(archivo=self.csv(self.datos()), col="Y", grafica=None))
        self.assertEqual(res["n"], 21)
        self.assertNotIn("etapas", res)

    def test_a_stage_with_few_points_gets_no_verdict_and_says_so(self):
        # 5 points: 10 11 10 11 10 would be called in control by the limits of their own, but with fewer
        # than 9 points rule 2 cannot even fire, so the script gives no verdict.
        df = pd.DataFrame({"Etapa": ["Antes"] * 10 + ["Despues"] * 5, "Y": SERIE_A + [10, 11, 10, 11, 10]})
        res = self.imr(df)
        a, b = res["etapas"]
        self.assertTrue(a["estable"])
        self.assertIsNone(b["estable"])
        self.assertIn("Sin veredicto", b["veredicto"])
        self.assertIn("5 puntos", b["veredicto"])
        self.assertNotIn("En control", b["veredicto"])
        self.assertIn("Sin veredicto", res["conclusion"])

    def test_between_9_and_19_points_the_verdict_is_provisional(self):
        a, _ = self.imr(self.datos())["etapas"]
        self.assertIn("En control", a["veredicto"])
        self.assertIn("Provisional", a["veredicto"])

    def test_with_20_points_the_verdict_is_not_provisional(self):
        df = pd.DataFrame({"Etapa": ["A"] * 20, "Y": [10, 12] * 10})
        a, = self.imr(df)["etapas"]
        self.assertTrue(a["estable"])
        self.assertNotIn("Provisional", a["veredicto"])

    def test_9_points_give_a_verdict_and_8_do_not(self):
        for puntos, estable in ((8, None), (9, True)):
            with self.subTest(puntos=puntos):
                df = pd.DataFrame({"Etapa": ["A"] * puntos, "Y": ([10, 12] * 5)[:puntos]})
                self.assertIs(self.imr(df)["etapas"][0]["estable"], estable)

    def test_rule_2_does_not_cross_the_change(self):
        # Each stage ends or starts with 5 points above its center line: 10 in a row if they were joined
        a = [8, 8, 8, 8, 8, 12, 12, 12, 12, 12]
        df = pd.DataFrame({"Etapa": ["A"] * 10 + ["B"] * 10, "Y": a + a[::-1]})
        for etapa in self.imr(df)["etapas"]:
            self.assertEqual(etapa["regla2_9_seguidos_mismo_lado_termina_en_punto"], "ninguno")

    def test_the_conclusion_is_about_the_last_stage(self):
        res = self.imr(self.datos())
        self.assertTrue(res["conclusion"].startswith("Última etapa 'Despues': FUERA DE CONTROL"))


class TestFilasEImprevistos(Base):
    def test_a_stage_label_that_comes_back_is_an_error_with_its_rows(self):
        df = pd.DataFrame({"Etapa": ["A"] * 10 + ["B"] * 10 + ["A"] * 10, "Y": [10, 12] * 15})
        mensaje = self.error(self.imr, df=df)
        self.assertIn("'A' (filas 2 a 11 y 22 a 31)", mensaje)
        self.assertIn("reaparecen", mensaje)

    def test_rows_without_stage_are_reported_not_dropped_in_silence(self):
        # File row 7 has a value but no stage: it is left out of both stages and listed as ignored.
        etapa = ["A"] * 10 + ["B"] * 10
        etapa[5] = None
        df = pd.DataFrame({"Etapa": etapa, "Y": [10, 12] * 10})
        ruta = Path(self.dir.name) / "datos.csv"
        df.to_csv(ruta, index=False)
        p = subprocess.run([sys.executable, str(SCRIPT), "carta-imr", str(ruta), "--col", "Y", "--etapa", "Etapa",
                            "--json"], capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual([e["puntos"] for e in res["etapas"]], [9, 10])
        self.assertEqual([(d["columna"], d["fila"]) for d in res["filas_ignoradas"]["detalle"]], [("Etapa", 7)])
        self.assertIn("1 filas sin etapa", p.stderr)

    def test_ignored_measurements_keep_their_file_rows_inside_a_stage(self):
        # The text "n/d" is in file row 14, the 4th row of stage B (rows 12 to 21): it is reported with that row.
        y = [10, 12] * 5 + [20, 22, 20, "n/d", 20, 22, 20, 22, 20, 22]
        df = pd.DataFrame({"Etapa": ["A"] * 10 + ["B"] * 10, "Y": y})
        ruta = Path(self.dir.name) / "datos.csv"
        df.to_csv(ruta, index=False)
        p = subprocess.run([sys.executable, str(SCRIPT), "carta-imr", str(ruta), "--col", "Y", "--etapa", "Etapa",
                            "--json"], capture_output=True, encoding="utf-8")
        res = json.loads(p.stdout)
        self.assertEqual([e["puntos"] for e in res["etapas"]], [10, 9])
        self.assertEqual([(d["fila"], d["valor"]) for d in res["filas_ignoradas"]["detalle"]], [(15, "n/d")])

    def test_a_stage_that_cannot_have_limits_says_which_stage(self):
        df = pd.DataFrame({"Etapa": ["A"] * 10 + ["B"], "Y": [10, 12] * 5 + [11]})
        mensaje = self.error(self.imr, df=df)
        self.assertIn("en la etapa 'B'", mensaje)
        self.assertIn("necesita al menos 2", mensaje)

    def test_a_stage_with_no_variation_says_which_stage(self):
        df = pd.DataFrame({"Etapa": ["A"] * 10 + ["B"] * 10, "Y": [10, 12] * 5 + [7] * 10})
        self.assertIn("en la etapa 'B': no hay variación", self.error(self.imr, df=df))

    def test_a_missing_stage_column_lists_the_columns(self):
        df = pd.DataFrame({"Etapa": ["A"] * 10, "Y": [10, 12] * 5})
        self.assertIn("no existe la columna 'Fase'", self.error(self.imr, df=df, etapa="Fase"))

    def test_one_stage_only_is_said(self):
        df = pd.DataFrame({"Etapa": ["A"] * 10, "Y": [10, 12] * 5})
        self.assertIn("una sola etapa", self.imr(df)["avisos"][0])


class TestProvisionalEnLaConclusion(Base):
    def conclusion(self, por_mes: int) -> str:
        fechas = [mes(m, d) for m in (3, 4, 5, 6) for d in range(1, por_mes + 1)]
        df = pd.DataFrame({"Etapa": ["A"] * len(fechas), "Y": ([10, 12] * len(fechas))[:len(fechas)],
                           "Fecha": [f.isoformat() for f in fechas]})
        return self.imr(df, fecha="Fecha")["conclusion"]

    def test_four_months_with_few_points_repeat_that_it_is_provisional(self):
        texto = self.conclusion(3)  # 12 points
        self.assertIn("(llega). Provisional: la última etapa tiene menos de 20 puntos.", texto)
        self.assertTrue(self.conclusion(5).endswith("(llega)."))  # 20 points


class TestMesesEnControl(unittest.TestCase):
    """The function alone, with lists made by hand. Signals are marked with True."""

    def fechas(self, meses):
        return [mes(m, d) for m in meses for d in (5, 20)]  # 2 points per month

    def test_all_months_without_signals(self):
        res = ss.meses_en_control(self.fechas([3, 4, 5, 6]), [False] * 8)
        self.assertEqual(res["meses_consecutivos_en_control"], 4)
        self.assertTrue(res["alcanza_los_meses_requeridos"])

    def test_it_counts_back_from_the_last_month_and_stops_at_a_signal(self):
        # Months 1 to 6. The only signal is in month 3 (the 5th point), so months 4, 5 and 6 count: 3.
        senal = [False] * 12
        senal[4] = True
        res = ss.meses_en_control(self.fechas([1, 2, 3, 4, 5, 6]), senal)
        self.assertEqual(res["meses_consecutivos_en_control"], 3)
        self.assertFalse(res["alcanza_los_meses_requeridos"])
        self.assertIn("2026-03", res["se_detuvo_porque"])
        self.assertEqual([m["en_control"] for m in res["meses"]], [True, True, False, True, True, True])

    def test_a_signal_in_the_last_month_gives_zero(self):
        res = ss.meses_en_control(self.fechas([1, 2, 3, 4]), [False] * 7 + [True])
        self.assertEqual(res["meses_consecutivos_en_control"], 0)

    def test_a_month_without_data_breaks_the_count(self):
        # Months 1, 2, then 4, 5, 6, 7: four months after the gap of month 3.
        res = ss.meses_en_control(self.fechas([1, 2, 4, 5, 6, 7]), [False] * 12)
        self.assertEqual(res["meses_consecutivos_en_control"], 4)
        self.assertIn("no hay datos en 2026-03", res["se_detuvo_porque"])
        res = ss.meses_en_control(self.fechas([1, 2, 4, 5, 6]), [False] * 10)
        self.assertEqual(res["meses_consecutivos_en_control"], 3)
        self.assertFalse(res["alcanza_los_meses_requeridos"])

    def test_the_year_change_is_consecutive(self):
        fechas = [dt.date(2025, 11, 10), dt.date(2025, 12, 10), dt.date(2026, 1, 10), dt.date(2026, 2, 10)]
        self.assertEqual(ss.meses_en_control(fechas, [False] * 4)["meses_consecutivos_en_control"], 4)

    def test_a_month_with_one_point_and_no_signal_counts(self):
        res = ss.meses_en_control([mes(1), mes(2), mes(3), mes(4)], [False] * 4)
        self.assertEqual([m["puntos"] for m in res["meses"]], [1, 1, 1, 1])
        self.assertEqual(res["meses_consecutivos_en_control"], 4)


class TestImrConFechas(Base):
    def datos(self, valores, fechas, etapas=None):
        return pd.DataFrame({"Etapa": etapas or ["Despues"] * len(valores), "Fecha": [d.isoformat() for d in fechas],
                             "Y": valores})

    def test_signals_are_assigned_to_the_month_of_their_point(self):
        # Last stage: 2 points per month, January to August 2026 (points 1 to 16).
        # Values 10 and 12 each month, except February: 10 and 30. Mean (22 + 40 + 6 * 22 + ... ) = 194 / 16 = 12.125.
        # Moving ranges: 2, 2, 20 (10 to 30), 20 (30 to 10), then eleven of 2: sum 66, MRbar 4.4.
        # Rule 1: 30 > 12.125 + 2.66 * 4.4 = 23.829 (point 4, February). Moving range 20 > 3.267 * 4.4 = 14.375
        # at points 4 and 5 (February and March). All other points are 10 or 12, below the mean, so after the 30
        # a run of 9 completes at point 4 + 9 = 13 (July). Signals: February, March, July.
        # Counting back from August: August is clean, July has a signal, so 1 month.
        valores = [10, 12, 10, 30] + [10, 12] * 6
        fechas = [mes(m, d) for m in range(1, 9) for d in (5, 20)]
        res = self.imr(self.datos(valores, fechas), fecha="Fecha")
        etapa = res["etapas"][0]
        self.assertEqual(etapa["regla1_puntos_fuera_de_limites"], [{"punto": 4, "valor": 30.0}])
        self.assertEqual(etapa["regla2_9_seguidos_mismo_lado_termina_en_punto"], [13])
        self.assertEqual(etapa["MR_fuera_de_limite_en_punto"], [4, 5])
        self.assertEqual(etapa["periodo"], {"desde": "2026-01-05", "hasta": "2026-08-20"})
        meses = res["meses_en_control_ultima_etapa"]
        self.assertEqual([(m["mes"], m["puntos_con_senal"]) for m in meses["meses"]],
                         [("2026-01", 0), ("2026-02", 1), ("2026-03", 1), ("2026-04", 0), ("2026-05", 0),
                          ("2026-06", 0), ("2026-07", 1), ("2026-08", 0)])
        self.assertEqual(meses["meses_consecutivos_en_control"], 1)
        self.assertFalse(meses["alcanza_los_meses_requeridos"])
        self.assertIn("1 de 4", res["conclusion"])
        self.assertIn("no llega", res["conclusion"])

    def test_four_clean_months_reach_the_goal(self):
        # 12 points, 2 per month from March to August: 10 and 12, mean 11, moving ranges all 2, no signal.
        # With 12 points the stage has a verdict (9 or more), and 6 months are in control.
        fechas = [mes(m, d) for m in range(3, 9) for d in (5, 20)]
        res = self.imr(self.datos([10, 12] * 6, fechas), fecha="Fecha")
        meses = res["meses_en_control_ultima_etapa"]
        self.assertEqual(meses["meses_consecutivos_en_control"], 6)
        self.assertTrue(meses["alcanza_los_meses_requeridos"])
        self.assertIn("6 de 4 (llega)", res["conclusion"])

    def test_a_stage_with_few_points_gives_no_months_in_control(self):
        # 4 points, one per month: it would be 4 months in control, but 4 points are too few for a verdict.
        fechas = [mes(m) for m in (1, 2, 3, 4)]
        res = self.imr(self.datos([10, 11, 10, 11], fechas), fecha="Fecha")
        meses = res["meses_en_control_ultima_etapa"]
        self.assertIsNone(meses["meses_consecutivos_en_control"])
        self.assertFalse(meses["alcanza_los_meses_requeridos"])
        self.assertIn("pocos puntos", meses["motivo"])
        self.assertTrue(all("en_control" not in m for m in meses["meses"]))
        self.assertIn("No se pueden contar meses", res["conclusion"])

    def test_months_are_only_counted_in_the_last_stage(self):
        # Stage A is a bad one (a signal in every month). Stage B is clean. Only B counts.
        fa = [mes(m, 10) for m in range(1, 4) for _ in range(4)]
        fb = [mes(m, 10) for m in range(4, 8) for _ in range(3)]
        va = [10, 12, 10, 40] * 3
        vb = [10, 12, 10] * 4
        df = self.datos(va + vb, fa + fb, ["Antes"] * 12 + ["Despues"] * 12)
        res = self.imr(df, fecha="Fecha")
        self.assertEqual(res["etapas"][0]["periodo"], {"desde": "2026-01-10", "hasta": "2026-03-10"})
        # Stage B: 10 12 10 repeated: mean 10.6667. 10 is below, 12 above, so there is no run of 9.
        # Moving ranges 2, 2, 0, 2, 2, 0 ...: no point passes the limits.
        self.assertEqual(res["etapas"][1]["regla1_puntos_fuera_de_limites"], "ninguno")
        self.assertEqual(res["meses_en_control_ultima_etapa"]["meses_consecutivos_en_control"], 4)
        self.assertTrue(res["meses_en_control_ultima_etapa"]["alcanza_los_meses_requeridos"])

    def test_the_date_option_works_without_stages(self):
        fechas = [mes(m, d) for m in range(3, 9) for d in (5, 20)]
        res = self.imr(self.datos([10, 12] * 6, fechas), etapa=None, fecha="Fecha")
        self.assertEqual(res["etapas"][0]["etapa"], "todo el archivo")
        self.assertEqual(res["meses_en_control_ultima_etapa"]["meses_consecutivos_en_control"], 6)

    def test_dates_out_of_order_are_an_error(self):
        fechas = [mes(1, 5), mes(1, 20), mes(3, 5), mes(2, 5)] + [mes(4, 5)] * 8
        mensaje = self.error(self.imr, df=self.datos([10, 12] * 6, fechas), fecha="Fecha")
        self.assertIn("la fila 5 (2026-02-05) es anterior a la fila 4 (2026-03-05)", mensaje)

    def test_text_that_is_not_a_date_is_an_error_with_its_row(self):
        df = self.datos([10, 12] * 6, [mes(3, 5)] * 12)
        df.loc[3, "Fecha"] = "15/03/2026"
        mensaje = self.error(self.imr, df=df, fecha="Fecha")
        self.assertIn("fila 5 = '15/03/2026'", mensaje)
        self.assertIn("AAAA-MM-DD", mensaje)

    def test_a_point_without_date_is_an_error_with_its_row(self):
        df = self.datos([10, 12] * 6, [mes(3, 5)] * 12)
        df.loc[7, "Fecha"] = None
        self.assertIn("faltan fechas en 'Fecha' en las filas [9]", self.error(self.imr, df=df, fecha="Fecha"))

    def test_a_row_without_date_and_without_measure_is_not_needed(self):
        df = self.datos([10, 12] * 6, [mes(3, 5)] * 12)
        df.loc[7, "Fecha"] = None
        df.loc[7, "Y"] = None
        res = self.imr(df, fecha="Fecha")
        self.assertEqual(res["etapas"][0]["puntos"], 11)

    def test_excel_dates_work(self):
        fechas = [dt.datetime(2026, m, d) for m in range(3, 9) for d in (5, 20)]
        df = pd.DataFrame({"Etapa": ["B"] * 12, "Fecha": fechas, "Y": [10, 12] * 6})
        ruta = Path(self.dir.name) / "datos.xlsx"
        df.to_excel(ruta, index=False)
        res = ss.cmd_carta_imr(Namespace(archivo=str(ruta), col="Y", etapa="Etapa", fecha="Fecha", grafica=None))
        self.assertEqual(res["meses_en_control_ultima_etapa"]["meses_consecutivos_en_control"], 6)

    def test_a_number_column_is_not_a_date(self):
        df = self.datos([10, 12] * 6, [mes(3, 5)] * 12)
        df["Fecha"] = range(12)
        self.assertIn("tiene números, no fechas", self.error(self.imr, df=df, fecha="Fecha"))


class TestXbarPorEtapas(Base):
    def datos(self):
        # 10 subgroups of 3 per stage. Stage A: 9, 10, 11 every time. Stage B: 19, 20, 21 except
        # subgroup B05 with 24, 25, 26.
        filas = []
        for k in range(1, 11):
            filas += [{"Etapa": "Antes", "Lote": f"A{k:02d}", "Y": 10 + d} for d in (-1, 0, 1)]
        for k in range(1, 11):
            base = 25 if k == 5 else 20
            filas += [{"Etapa": "Despues", "Lote": f"B{k:02d}", "Y": base + d} for d in (-1, 0, 1)]
        return pd.DataFrame(filas)

    def correr(self, comando, df, **extra):
        return comando(Namespace(archivo=self.csv(df), col="Y", subgrupo="Lote", etapa="Etapa", fecha=None,
                                 grafica=None, **extra))

    def test_xbar_r_limits_per_stage(self):
        # Stage A: every mean is 10 and every range 2, so Rbar = 2 and the limits are 10 +- A2 * 2 with
        # A2 = 1.023 (n = 3, Montgomery's table): 7.954 and 12.046.
        # Stage B: grand mean (9 * 20 + 25) / 10 = 20.5, Rbar = 2, limits 20.5 +- 2.046 = 18.454 and 22.546.
        # Mean 25 of B05 is out (rule 1). The R chart limit is D4 * 2 = 2.574 * 2 = 5.148 and no range passes.
        res = self.correr(ss.cmd_carta_xbar_r, self.datos())
        a, b = res["etapas"]
        self.assertAlmostEqual(a["carta_Xbar"]["LCS"], 12.046, delta=0.005)
        self.assertAlmostEqual(a["carta_Xbar"]["LCI"], 7.954, delta=0.005)
        self.assertEqual(a["regla1_Xbar_fuera_de_limites"], "ninguno")
        self.assertAlmostEqual(b["carta_Xbar"]["LC"], 20.5, places=6)
        self.assertAlmostEqual(b["carta_Xbar"]["LCS"], 22.546, delta=0.005)
        self.assertAlmostEqual(b["carta_R"]["LCS"], 5.148, delta=0.005)
        self.assertEqual(b["regla1_Xbar_fuera_de_limites"], [{"subgrupo": "B05", "media": 25.0}])
        self.assertEqual((a["puntos"], b["puntos"]), (10, 10))
        self.assertEqual(b["periodo"], {"desde": "B01", "hasta": "B10"})
        self.assertTrue(a["estable"])
        self.assertFalse(b["estable"])

    def test_xbar_s_gives_the_same_signal_with_its_own_limits(self):
        # Stage B standard deviation of each subgroup is 1 (values 19, 20, 21), so Sbar = 1 and c4(3) = 0.8862:
        # sigma = 1 / 0.8862 = 1.1284, Xbar limits 20.5 +- 3 * 1.1284 / sqrt(3) = 20.5 +- 1.9545.
        res = self.correr(ss.cmd_carta_xbar_s, self.datos())
        b = res["etapas"][1]
        self.assertAlmostEqual(b["carta_Xbar"]["LCS"], 22.4545, delta=0.001)
        self.assertEqual(b["regla1_Xbar_fuera_de_limites"], [{"subgrupo": "B05", "media": 25.0}])

    def test_a_subgroup_cannot_straddle_two_stages(self):
        df = self.datos()
        df.loc[59, "Lote"] = "A10"  # last row of stage B now belongs to subgroup A10, which is in stage A
        with self.assertRaises(SystemExit) as e:
            self.correr(ss.cmd_carta_xbar_r, df)
        mensaje = str(e.exception.code)
        self.assertIn("'A10' tiene filas de más de una etapa", mensaje)

    def test_the_date_of_a_subgroup_is_the_one_of_its_last_row(self):
        # Stage B subgroups B01 to B10 are measured one per month from 2026-01 with the last row on day 20.
        df = self.datos()
        fechas = []
        for k in range(10):
            fechas += [mes(1, 5, 2025)] * 3
        for k in range(10):
            m = k + 1
            fechas += [dt.date(2026 + (m - 1) // 12, (m - 1) % 12 + 1, d) for d in (5, 10, 20)]
        df["Fecha"] = [f.isoformat() for f in fechas]
        res = ss.cmd_carta_xbar_r(Namespace(archivo=self.csv(df), col="Y", subgrupo="Lote", etapa="Etapa",
                                            fecha="Fecha", grafica=None))
        self.assertEqual(res["etapas"][1]["periodo"], {"desde": "2026-01-20", "hasta": "2026-10-20"})
        meses = res["meses_en_control_ultima_etapa"]
        # B05 (May) has the signal, so June to October count: 5 months, and the goal of 4 is reached.
        self.assertEqual(meses["meses_consecutivos_en_control"], 5)
        self.assertTrue(meses["alcanza_los_meses_requeridos"])


class TestAtributosPorEtapas(Base):
    def p(self, df, **extra):
        return ss.cmd_carta_p(Namespace(archivo=self.csv(df), defectuosos="Def", tamano="N", etapa="Etapa",
                                        fecha=None, grafica=None, **extra))

    def test_p_chart_limits_and_signals_per_stage(self):
        # Samples of 100. Stage A: 10 samples with 5 defective, p = 0.05, sigma = sqrt(0.05 * 0.95 / 100) = 0.021794,
        # LCS = 0.05 + 3 * 0.021794 = 0.115383 and LCI = 0 (negative, cut at 0).
        # Stage B: 9 samples with 10 and then one with 25 (data row 20): p = 115 / 1000 = 0.115,
        # sigma = sqrt(0.115 * 0.885 / 100) = 0.031902, LCS = 0.115 + 0.095707 = 0.210707, LCI = 0.019293.
        # Rule 1: 0.25 > 0.2107 at sample 20. Rule 2: the nine 0.10 values are below 0.115, so a run of 9
        # completes at sample 19. The stage A limits would flag nothing and stage B's mean is not 0.05.
        df = pd.DataFrame({"Etapa": ["A"] * 10 + ["B"] * 10, "Def": [5] * 10 + [10] * 9 + [25], "N": [100] * 20})
        res = self.p(df)
        a, b = res["etapas"]
        self.assertEqual(a["carta_p"], {"LC": 0.05, "LCS": 0.115383, "LCI": 0.0})
        self.assertEqual(b["carta_p"], {"LC": 0.115, "LCS": 0.210707, "LCI": 0.019293})
        self.assertEqual(b["regla1_puntos_fuera_de_limites"][0]["muestra"], 20)
        self.assertEqual(b["regla2_9_seguidos_mismo_lado_termina_en_muestra"], [19])
        self.assertEqual(a["periodo"], {"desde": 1, "hasta": 10})
        self.assertEqual(b["periodo"], {"desde": 11, "hasta": 20})

    def test_u_chart_limits_per_stage(self):
        # Samples of 10 units. Stage A: 20 defects each, u = 2, LCS = 2 + 3 * sqrt(2 / 10) = 3.341641, LCI = 0.658359.
        # Stage B: 30 defects each, u = 3, LCS = 3 + 3 * sqrt(0.3) = 4.643168, LCI = 1.356832. Alternating 29 and 31
        # keeps the mean and avoids a run: 29 is below 3 and 31 above.
        defectos = [20] * 10 + [29, 31] * 5
        df = pd.DataFrame({"Etapa": ["A"] * 10 + ["B"] * 10, "Def": defectos, "N": [10] * 20})
        res = ss.cmd_carta_u(Namespace(archivo=self.csv(df), defectos="Def", unidades="N", etapa="Etapa",
                                       fecha=None, grafica=None))
        a, b = res["etapas"]
        self.assertEqual(a["carta_u"], {"LC": 2.0, "LCS": 3.341641, "LCI": 0.658359})
        self.assertEqual(b["carta_u"], {"LC": 3.0, "LCS": 4.643168, "LCI": 1.356832})
        self.assertTrue(a["estable"] and b["estable"])

    def test_months_in_control_with_dates_by_sample(self):
        # Stage B, 10 samples from March to December (one per month).
        # Sample 20 (December) is out of limits and sample 19 (November) completes the run of 9, so December
        # and November have signals and the count is 0.
        df = pd.DataFrame({"Etapa": ["A"] * 10 + ["B"] * 10, "Def": [5] * 10 + [10] * 9 + [25], "N": [100] * 20})
        df["Fecha"] = [dt.date(2025, m + 1, 10).isoformat() for m in range(10)] + \
                      [dt.date(2026, m, 10).isoformat() for m in range(3, 13)]
        res = ss.cmd_carta_p(Namespace(archivo=self.csv(df), defectuosos="Def", tamano="N", etapa="Etapa",
                                       fecha="Fecha", grafica=None))
        meses = res["meses_en_control_ultima_etapa"]
        self.assertEqual(meses["meses_consecutivos_en_control"], 0)
        self.assertEqual([m["puntos_con_senal"] for m in meses["meses"]][-3:], [0, 1, 1])
        self.assertEqual(meses["meses"][-1]["mes"], "2026-12")


class TestGrafica(Base):
    def test_the_chart_has_the_change_line_and_the_stage_names(self):
        df = pd.DataFrame({"Etapa": ["Antes"] * 10 + ["Despues"] * 11, "Y": SERIE_A + SERIE_B})
        dibujos = []
        original = ss.dibujar_carta

        def espia(ax, *args, **kwargs):
            original(ax, *args, **kwargs)
            dibujos.append((ax.get_title(), kwargs.get("cortes"), kwargs.get("etapas"),
                            [t.get_text() for t in ax.get_legend().get_texts()],
                            [float(l.get_xdata()[0]) for l in ax.lines if l.get_linestyle() == ":"]))

        with mock.patch.object(ss, "dibujar_carta", side_effect=espia):
            res = self.imr(df, grafica=self.png())
        self.assertEqual(Path(res["grafica"]).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        titulo, cortes, etapas, leyenda, lineas = dibujos[0]
        # The change falls half way between point 10 (last of "Antes") and point 11 (first of "Despues").
        self.assertEqual((titulo, cortes, etapas), ("Carta I: Y", [10.5], ["Antes", "Despues"]))
        self.assertIn(ss.ETIQUETA_CAMBIO, leyenda)
        self.assertEqual(lineas, [10.5])
        self.assertEqual(dibujos[1][1], [10.5])  # the MR chart has the same line

    def test_limits_change_exactly_at_the_line(self):
        ax = Figure().subplots()
        ss.dibujar_carta(ax, [1, 2, 3, 4], [1.0, 1.0, 5.0, 5.0], [1, 1, 5, 5], [2, 2, 6, 6], [0, 0, 4, 4], "T",
                         cortes=[2.5], etapas=["A", "B"])
        flat = [(list(map(float, l.get_xdata())), list(map(float, l.get_ydata()))) for l in ax.lines
                if l.get_linestyle() == "--"]
        self.assertEqual(flat, [([1.0, 2.0], [2.0, 2.0]), ([3.0, 4.0], [6.0, 6.0]),
                                ([1.0, 2.0], [0.0, 0.0]), ([3.0, 4.0], [4.0, 4.0])])

    def test_the_chart_without_stages_has_no_change_line(self):
        ax = Figure().subplots()
        ss.dibujar_carta(ax, [1, 2, 3], [1.0, 2.0, 1.0], 1.5, 3.0, 0.0, "T")
        self.assertNotIn(ss.ETIQUETA_CAMBIO, [t.get_text() for t in ax.get_legend().get_texts()])


class TestComandoEnLinea(Base):
    def test_the_options_exist_on_the_five_charts_and_print_in_spanish(self):
        ruta = Path(self.dir.name) / "datos.csv"
        pd.DataFrame({"Etapa": ["A"] * 10 + ["B"] * 10, "Fecha": [mes(3, 10).isoformat()] * 20,
                      "Y": [10, 12] * 10, "Def": [5] * 20, "N": [100] * 20,
                      "Lote": [f"L{i // 2}" for i in range(20)]}).to_csv(ruta, index=False)
        casos = (("carta-imr", "--col", "Y"), ("carta-xbar-r", "--col", "Y", "--subgrupo", "Lote"),
                 ("carta-xbar-s", "--col", "Y", "--subgrupo", "Lote"),
                 ("carta-p", "--defectuosos", "Def", "--tamano", "N"),
                 ("carta-u", "--defectos", "Def", "--unidades", "N"))
        for comando, *args in casos:
            with self.subTest(comando=comando):
                p = subprocess.run([sys.executable, str(SCRIPT), comando, str(ruta), *args, "--etapa", "Etapa",
                                    "--fecha", "Fecha"], capture_output=True, encoding="utf-8")
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn("meses_consecutivos_en_control", p.stdout)
                self.assertIn("Última etapa 'B'", p.stdout)


class TestGrupoConEtapa(unittest.TestCase):
    """--grupo (one result per group, issue #177) and --etapa/--fecha are not combined: clear error, exit 1."""

    def test_group_with_stage_or_date_is_rejected_in_every_chart(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "datos.csv"
            pd.DataFrame({"G": ["a", "b"] * 10, "Etapa": ["A"] * 10 + ["B"] * 10, "Fecha": ["2026-01-01"] * 20,
                          "Y": [10, 12] * 10, "Lote": [1, 1, 2, 2, 3, 3, 4, 4, 5, 5] * 2, "Def": [1, 2] * 10,
                          "N": [50] * 20}).to_csv(ruta, index=False)
            casos = (("carta-imr", "--col", "Y"), ("carta-xbar-r", "--col", "Y", "--subgrupo", "Lote"),
                     ("carta-xbar-s", "--col", "Y", "--subgrupo", "Lote"),
                     ("carta-p", "--defectuosos", "Def", "--tamano", "N"),
                     ("carta-u", "--defectos", "Def", "--unidades", "N"))
            for comando, *args in casos:
                for extra in (("--etapa", "Etapa"), ("--fecha", "Fecha")):
                    with self.subTest(comando=comando, extra=extra[0]):
                        p = subprocess.run([sys.executable, str(SCRIPT), comando, str(ruta), *args, "--grupo", "G",
                                            *extra], capture_output=True, encoding="utf-8")
                        self.assertEqual(p.returncode, 1)
                        self.assertIn("--grupo no se puede combinar con --etapa ni con --fecha", p.stderr)


if __name__ == "__main__":
    unittest.main()
