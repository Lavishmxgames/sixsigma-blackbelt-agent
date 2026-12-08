"""Tests for herramientas/sixsigma_stats.py, with expected values computed by hand."""
import io
import json
import math
import subprocess
import sys
import tempfile
import time
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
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


class TestConstantesCarta(unittest.TestCase):
    # Rounded values of the exact constants: 3 decimals, 4 for c4. One entry follows the common
    # printed tables instead: D4(3) = 2.574, from the rounded d2 and d3 (1 + 3 * 0.888 / 1.693);
    # the exact value is 2.5746 and NIST prints 2.575. This table guards against regressions and
    # gross errors; it is not an independent source. The independent checks (NIST table, closed
    # forms, qcc) are in test_cartas_xbar_referencias.py. Columns: d2, d3, c4, A2, A3, B3, B4, D3, D4.
    TABLA = {
        2: (1.128, 0.853, 0.7979, 1.880, 2.659, 0.000, 3.267, 0.000, 3.267),
        3: (1.693, 0.888, 0.8862, 1.023, 1.954, 0.000, 2.568, 0.000, 2.574),
        4: (2.059, 0.880, 0.9213, 0.729, 1.628, 0.000, 2.266, 0.000, 2.282),
        5: (2.326, 0.864, 0.9400, 0.577, 1.427, 0.000, 2.089, 0.000, 2.114),
        6: (2.534, 0.848, 0.9515, 0.483, 1.287, 0.030, 1.970, 0.000, 2.004),
        7: (2.704, 0.833, 0.9594, 0.419, 1.182, 0.118, 1.882, 0.076, 1.924),
        8: (2.847, 0.820, 0.9650, 0.373, 1.099, 0.185, 1.815, 0.136, 1.864),
        9: (2.970, 0.808, 0.9693, 0.337, 1.032, 0.239, 1.761, 0.184, 1.816),
        10: (3.078, 0.797, 0.9727, 0.308, 0.975, 0.284, 1.716, 0.223, 1.777),
        15: (3.472, 0.756, 0.9823, 0.223, 0.789, 0.428, 1.572, 0.347, 1.653),
        20: (3.735, 0.729, 0.9869, 0.180, 0.680, 0.510, 1.490, 0.415, 1.585),
        25: (3.931, 0.708, 0.9896, 0.153, 0.606, 0.565, 1.435, 0.459, 1.541),
    }

    def test_constants_match_published_table(self):
        nombres = ("d2", "d3", "c4", "A2", "A3", "B3", "B4", "D3", "D4")
        for n, fila in self.TABLA.items():
            k = ss.constantes_carta(n)
            for nombre, publicado in zip(nombres, fila):
                # The table rounds to 3 or 4 decimals, and D3, D4 come from the rounded d2 and d3:
                # D4(3) is 2.574 in the table and 2.5746 with full precision.
                tol = 1e-4 if nombre == "c4" else 1e-3
                with self.subTest(n=n, constante=nombre):
                    self.assertAlmostEqual(k[nombre], publicado, delta=tol)

    def test_exact_values_for_n_2(self):
        # For n = 2: d2 = 2 / sqrt(pi), d3 = sqrt(2 - 4 / pi) and c4 = sqrt(2 / pi).
        k = ss.constantes_carta(2)
        self.assertAlmostEqual(k["d2"], 2 / math.sqrt(math.pi), places=9)
        self.assertAlmostEqual(k["d3"], math.sqrt(2 - 4 / math.pi), places=6)
        self.assertAlmostEqual(k["c4"], math.sqrt(2 / math.pi), places=12)

    def test_size_one_is_rejected(self):
        with self.assertRaises(ValueError):
            ss.constantes_carta(1)
        with self.assertRaises(ValueError):
            ss.constantes_s(1)


class TestXbarSRapida(ConCsv):
    def test_many_distinct_sizes_are_fast(self):
        # 100 subgroups of sizes 30 to 129: Xbar-S needs only c4, a closed form, so this must not
        # compute d2 and d3 for each size. Sizes start at 30 so no other test has cached them.
        rng = np.random.default_rng(0)
        filas = [(k, y) for k in range(100) for y in rng.normal(10, 1, 30 + k)]
        ss.constantes_carta.cache_clear()
        inicio = time.perf_counter()
        res = ss.cmd_carta_xbar_s(Namespace(archivo=self.csv(pd.DataFrame(filas, columns=["Lote", "Y"])),
                                            col="Y", subgrupo="Lote", grafica=None))
        self.assertLess(time.perf_counter() - inicio, 1.0)
        self.assertEqual(len(res["carta_S"]["limites_por_tamano"]), 100)
        self.assertEqual(ss.constantes_carta.cache_info().currsize, 0)


class TestCartaXbar(ConCsv):
    def correr(self, tipo, filas, grafica=None):
        df = pd.DataFrame(filas, columns=["Lote", "Y"])
        fn = ss.cmd_carta_xbar_r if tipo == "R" else ss.cmd_carta_xbar_s
        return fn(Namespace(archivo=self.csv(df), col="Y", subgrupo="Lote", grafica=grafica))

    @staticmethod
    def filas(grupos):
        return [(g, y) for g, valores in grupos for y in valores]

    def test_xbar_r_hand_calculation(self):
        # Means 10, 11, 9, 10 so the grand mean is 10; every range is 2 so Rbar = 2.
        # n = 3: A2 = 1.023, D3 = 0 and D4 = 2.575 as printed in the NIST e-Handbook 6.3.2.1 table
        # (D4 = 2.5746 before rounding). d2 = 3 / sqrt(pi) = 1.6926, exact closed form for n = 3.
        # Xbar: 10 +- 1.023 * 2 = 12.046 and 7.954. R: 2.575 * 2 = 5.150 (5.149 unrounded) and 0.
        # Sigma = 2 / 1.6926 = 1.1816.
        grupos = [(1, [9, 10, 11]), (2, [10, 11, 12]), (3, [8, 9, 10]), (4, [9, 10, 11])]
        res = self.correr("R", self.filas(grupos))
        self.assertEqual(res["carta_Xbar"]["LC"], 10.0)
        self.assertAlmostEqual(res["carta_Xbar"]["LCS"], 12.046, delta=2e-3)
        self.assertAlmostEqual(res["carta_Xbar"]["LCI"], 7.954, delta=2e-3)
        self.assertEqual(res["carta_R"]["LC"], 2.0)
        self.assertAlmostEqual(res["carta_R"]["LCS"], 5.150, delta=2e-3)
        self.assertEqual(res["carta_R"]["LCI"], 0.0)
        self.assertAlmostEqual(res["sigma_dentro"], 1.1816, delta=1e-4)
        self.assertIn("estable", res["conclusion"])
        self.assertTrue(any("20 a 25" in av for av in res["avisos"]))

    def test_xbar_s_hand_calculation(self):
        # Each subgroup has deviations -1, +1, -1, +1: s = sqrt(4 / 3) = 1.1547. Means 10, 11, 9, 10.
        # n = 4: A3 = 1.628, B4 = 2.266, B3 = 0, c4 = 0.9213.
        # Xbar: 10 +- 1.628 * 1.1547 = 11.880 and 8.120. S: 2.266 * 1.1547 = 2.6166. Sigma = 1.1547 / 0.9213 = 1.2533.
        grupos = [(1, [9, 11, 9, 11]), (2, [10, 12, 10, 12]), (3, [8, 10, 8, 10]), (4, [9, 11, 9, 11])]
        res = self.correr("S", self.filas(grupos))
        self.assertAlmostEqual(res["carta_Xbar"]["LCS"], 11.880, delta=2e-3)
        self.assertAlmostEqual(res["carta_Xbar"]["LCI"], 8.120, delta=2e-3)
        self.assertAlmostEqual(res["carta_S"]["LC"], 1.1547, delta=1e-4)
        self.assertAlmostEqual(res["carta_S"]["LCS"], 2.6166, delta=2e-3)
        self.assertEqual(res["carta_S"]["LCI"], 0.0)
        self.assertAlmostEqual(res["sigma_dentro"], 1.2533, delta=1e-3)

    def test_xbar_s_unequal_sizes(self):
        # Minitab Sbar method. G1 = [9, 11]: n = 2, s = 1.41421. G2 = [9, 10, 11, 10]: n = 4, s = 0.81650.
        # Grand mean of the 6 values = 60 / 6 = 10.
        # h = c4^2 / (1 - c4^2): h1 = 0.63664 / 0.36336 = 1.7521, h2 = 0.84879 / 0.15121 = 5.6135.
        # sigma = (1.7521 * 1.41421 / 0.7979 + 5.6135 * 0.81650 / 0.9213) / 7.3656 = 8.0805 / 7.3656 = 1.0970.
        # Xbar UCL: n = 2, 10 + 3 * 1.0970 / sqrt(2) = 12.327; n = 4, 10 + 3 * 1.0970 / 2 = 11.646.
        # S chart for n = 4: center 0.9213 * 1.0970 = 1.0107, UCL 1.0107 + 3 * 1.0970 * sqrt(1 - 0.9213^2) = 2.2905.
        res = self.correr("S", self.filas([(1, [9, 11]), (2, [9, 10, 11, 10])]))
        self.assertAlmostEqual(res["sigma_dentro"], 1.0970, delta=1e-3)
        self.assertEqual(res["tamano_subgrupo"], "variable (2 a 4)")
        xbar = {d["n"]: d for d in res["carta_Xbar"]["limites_por_tamano"]}
        self.assertAlmostEqual(xbar[2]["LCS"], 12.327, delta=2e-3)
        self.assertAlmostEqual(xbar[4]["LCS"], 11.646, delta=2e-3)
        s4 = next(d for d in res["carta_S"]["limites_por_tamano"] if d["n"] == 4)
        self.assertAlmostEqual(s4["LC"], 1.0107, delta=1e-3)
        self.assertAlmostEqual(s4["LCS"], 2.2905, delta=2e-3)

    def test_rule_1_on_xbar(self):
        # 20 subgroups with mean 10 and one with mean 21. Grand mean 10.524, Rbar 2, A2(2) = 1.880:
        # UCL = 10.524 + 3.760 = 14.284, so only subgroup 21 is out.
        grupos = [(i, [9, 11]) for i in range(1, 21)] + [(21, [20, 22])]
        res = self.correr("R", self.filas(grupos))
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"], [{"subgrupo": 21, "media": 21.0}])
        self.assertIn("INESTABLE", res["conclusion"])

    def test_rule_1_on_range_is_reported_first(self):
        # Rbar = (20 * 2 + 10) / 21 = 2.381, D4(2) = 3.267: UCL = 7.779, so the range 10 is out.
        grupos = [(i, [9, 11]) for i in range(1, 21)] + [(21, [5, 15])]
        res = self.correr("R", self.filas(grupos))
        self.assertEqual(res["regla1_R_fuera_de_limites"], [{"subgrupo": 21, "rango": 10.0}])
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"], "ninguno")
        self.assertIn("carta R tiene señales", res["conclusion"])

    def test_rule_2_uses_file_order(self):
        # Labels run from 20 down to 1, so the file order is not the sorted order.
        # 10 subgroups with mean 10 then 10 with mean 11; the center is 10.5 and the limits
        # 10.5 +- 3.76, so there is no rule 1 signal. Runs of 9 end at file positions 9 and 19.
        grupos = [(21 - i, [9, 11] if i <= 10 else [10, 12]) for i in range(1, 21)]
        res = self.correr("R", self.filas(grupos))
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"], "ninguno")
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_subgrupo"], [12, 2])

    def test_missing_values_are_skipped(self):
        filas = self.filas([(1, [9, 11, 9, 11]), (2, [10, 12, 10, 12]), (3, [8, 10, 8, 10]), (4, [9, 11, 9, 11])])
        filas += [(4, None), (None, 50)]
        res = self.correr("S", filas)
        self.assertEqual(res["n_total"], 16)
        self.assertAlmostEqual(res["carta_S"]["LC"], 1.1547, delta=1e-4)

    def test_unequal_sizes_rejected_by_xbar_r(self):
        with self.assertRaises(SystemExit) as e:
            self.correr("R", self.filas([(1, [9, 11]), (2, [9, 10, 11])]))
        self.assertIn("carta-xbar-s", str(e.exception))

    def test_subgroup_of_one_is_rejected(self):
        with self.assertRaises(SystemExit) as e:
            self.correr("S", self.filas([(1, [9, 11]), (2, [10])]))
        self.assertIn("carta-imr", str(e.exception))

    def test_single_subgroup_is_rejected(self):
        with self.assertRaises(SystemExit) as e:
            self.correr("R", self.filas([(1, [9, 10, 11])]))
        self.assertIn("al menos 2 subgrupos", str(e.exception))

    def test_zero_variation_is_rejected(self):
        for tipo in ("R", "S"):
            with self.subTest(tipo=tipo), self.assertRaises(SystemExit) as e:
                self.correr(tipo, self.filas([(1, [10, 10]), (2, [10, 10])]))
            self.assertIn("resolución del instrumento", str(e.exception))

    def test_large_subgroups_in_xbar_r_get_a_warning(self):
        # The threshold in the warning is the guide's 10, not the size of the data (here 12).
        grupos = [(i, list(range(12))) for i in range(1, 21)]
        res = self.correr("R", self.filas(grupos))
        aviso = next(av for av in res["avisos"] if "carta-xbar-s" in av)
        self.assertIn("de 10 o más", aviso)
        self.assertNotIn("de 12 o más", aviso)

    def test_restarting_labels_are_an_error_not_a_merge(self):
        # QA example: lots L01 to L20 on day 1, the numbering restarts on day 2 and the mean
        # shifts by +3. Merging the two L01 blocks would put the shift into the within sigma
        # and hide it, so the command must stop and name the label and its rows.
        rng = np.random.default_rng(1)
        filas = [(f"L{k:02d}", 10 + 3 * dia + y) for dia in (0, 1) for k in range(1, 21)
                 for y in rng.normal(0, 1, 5)]
        for tipo in ("R", "S"):
            with self.subTest(tipo=tipo), self.assertRaises(SystemExit) as e:
                self.correr(tipo, filas)
            msg = str(e.exception)
            # L01 is in data rows 1 to 5 and 101 to 105, which are file rows 2 to 6 and 102 to 106.
            self.assertIn("'L01' (filas 2 a 6 y 102 a 106)", msg)
            self.assertIn("y 17 más", msg)
            self.assertIn("agregando la fecha", msg)

    def test_many_reappearances_give_a_short_message(self):
        # Machines M1 and M2 alternate 200 times, 2 rows each: M1 is in file rows 2 to 3, 6 to 7,
        # 10 to 11 and so on, 200 ranges. Only the first 3 ranges per label are listed.
        filas = [(m, y) for _ in range(200) for m in ("M1", "M2") for y in (9, 11)]
        with self.assertRaises(SystemExit) as e:
            self.correr("S", filas)
        msg = str(e.exception)
        self.assertIn("'M1' (filas 2 a 3, 6 a 7, 10 a 11 y 197 tramos más)", msg)
        self.assertIn("'M2' (filas 4 a 5, 8 a 9, 12 a 13 y 197 tramos más)", msg)
        self.assertLess(len(msg), 600)

    def test_unique_labels_find_the_restart_shift(self):
        # Same data with the date in the label: 40 subgroups of 5, and the +3 shift shows up.
        rng = np.random.default_rng(1)
        filas = [(f"D{dia + 1} L{k:02d}", 10 + 3 * dia + y) for dia in (0, 1) for k in range(1, 21)
                 for y in rng.normal(0, 1, 5)]
        res = self.correr("R", filas)
        self.assertEqual(res["subgrupos"], 40)
        self.assertIn("INESTABLE", res["conclusion"])

    def test_a_label_may_repeat_inside_its_own_block(self):
        # Rows of one subgroup are consecutive, even with a missing value between them.
        filas = [(1, 9), (1, None), (1, 11), (2, 10), (2, 12)]
        res = self.correr("R", filas)
        self.assertEqual(res["subgrupos"], 2)

    def test_a_label_split_by_rows_without_values_is_an_error(self):
        # A, A, then B with no values, then A, A: the two A blocks were taken at different times,
        # so they must not become one subgroup just because the B rows are dropped as missing.
        filas = [("A", 9), ("A", 11), ("B", None), ("B", None), ("A", 10), ("A", 12)]
        filas += [(f"C{k}", y) for k in range(5) for y in (9, 11)]
        for tipo in ("R", "S"):
            with self.subTest(tipo=tipo), self.assertRaises(SystemExit) as e:
                self.correr(tipo, filas)
            # A is in data rows 1 to 2 and 5 to 6, which are file rows 2 to 3 and 6 to 7.
            self.assertIn("'A' (filas 2 a 3 y 6 a 7)", str(e.exception))

    def test_date_labels_are_plain_text_in_the_output(self):
        # 9 subgroups above the center, then 9 below: rule 2 ends at the 9th date.
        fechas = pd.date_range("2026-01-01", periods=18, freq="D")
        filas = [(f, y + (1 if i < 9 else -1)) for i, f in enumerate(fechas) for y in (9, 11)]
        df = pd.DataFrame(filas, columns=["Fecha", "Y"])
        ruta = Path(self.dir.name) / "fechas.xlsx"
        df.to_excel(ruta, index=False)
        res = ss.cmd_carta_xbar_r(Namespace(archivo=str(ruta), col="Y", subgrupo="Fecha", grafica=None))
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_subgrupo"], ["2026-01-09", "2026-01-18"])
        texto = io.StringIO()
        with redirect_stdout(texto):
            ss.salida(res, como_json=False)
        self.assertIn("['2026-01-09', '2026-01-18']", texto.getvalue())
        self.assertNotIn("Timestamp", texto.getvalue())

    def test_whole_number_labels_stay_numbers_after_missing_labels(self):
        # A blank label turns the column into floats; the output still says 2, not 2.0.
        filas = [(1, 9), (1, 11), (None, 50), (2, 10), (2, 12)]
        filas += [(k, y) for k in range(3, 22) for y in (9, 11)]
        filas += [(22, 20), (22, 22)]
        res = self.correr("R", filas)
        self.assertEqual(res["regla1_Xbar_fuera_de_limites"][0]["subgrupo"], 22)
        self.assertIsInstance(res["regla1_Xbar_fuera_de_limites"][0]["subgrupo"], int)

    def test_chart_is_saved(self):
        ruta = Path(self.dir.name) / "xbar.png"
        grupos = [(1, [9, 11]), (2, [9, 10, 11, 10]), (3, [10, 12, 11])]
        res = self.correr("S", self.filas(grupos), grafica=str(ruta))
        self.assertTrue(ruta.exists() and ruta.stat().st_size > 0)
        self.assertEqual(res["grafica"], str(ruta))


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

    def test_xbar_r_from_the_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "x.csv"
            ruta.write_text("Lote,Y\n1,9\n1,11\n2,10\n2,12\n")
            out = subprocess.run([sys.executable, str(SCRIPT), "carta-xbar-r", str(ruta), "--col", "Y",
                                  "--subgrupo", "Lote", "--json"], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out)["carta_Xbar"]["LC"], 10.5)


if __name__ == "__main__":
    unittest.main()
