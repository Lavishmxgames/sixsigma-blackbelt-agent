"""Tests for DOE with blocks, replicates and a randomized run order (issue #178).

Expected values are computed by hand, with the arithmetic written in each test, and the p values come from
scipy's F distribution on those hand-made sums of squares. All data is invented, none comes from proyectos/.
"""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from scipy import stats

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"

# 2^2 with 2 replicates, each replicate is a block. Cells in standard order: (1), a, b, ab.
#   block 1: 28 36 18 31      block 2: 32 41 22 35
# Totals over the 2 blocks: (1) = 60, a = 77, b = 40, ab = 66, n = 2 per cell, N = 8, grand total 243.
BLOQUE_1 = [28, 36, 18, 31]
BLOQUE_2 = [32, 41, 22, 35]
CELDAS = [(-1, -1), (1, -1), (-1, 1), (1, 1)]


def dos_a_la_dos() -> pd.DataFrame:
    filas = [(bl, a, b, y) for bl, ys in ((1, BLOQUE_1), (2, BLOQUE_2)) for (a, b), y in zip(CELDAS, ys)]
    return pd.DataFrame(filas, columns=["Bloque", "A", "B", "Y"])


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def ruta(self, nombre="d.csv") -> str:
        return str(Path(self.dir.name) / nombre)

    def correr(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, encoding="utf-8")

    def analizar(self, df: pd.DataFrame, *args: str) -> dict:
        ruta = self.ruta()
        df.to_csv(ruta, index=False)
        p = self.correr("doe", ruta, "--y", "Y", "--factores", "A", "B", *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def falla(self, df: pd.DataFrame, factores, *args: str) -> subprocess.CompletedProcess:
        ruta = self.ruta()
        df.to_csv(ruta, index=False)
        p = self.correr("doe", ruta, "--y", "Y", "--factores", *factores, *args)
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("terminos_significativos", p.stdout)  # no verdict
        return p


class Analisis(Base):
    def test_block_is_a_term_and_matches_hand_values(self):
        # Effect = contrast / (2 n): A = (77 + 66 - 40 - 60) / 4 = 10.75, B = (40 + 66 - 77 - 60) / 4 = -7.75,
        #   AB = (66 + 60 - 77 - 40) / 4 = 2.25.
        # SS = contrast^2 / (4 n): A = 43^2 / 8 = 231.125, B = 31^2 / 8 = 120.125, AB = 9^2 / 8 = 10.125.
        # Block totals 113 and 130: SS block = (113^2 + 130^2) / 4 - 243^2 / 8 = 36.125.
        # Total SS = sum y^2 - 243^2 / 8 = 7779 - 7381.125 = 397.875, so SS error = 397.875 - 397.5 = 0.375
        # with 8 - 1 - 3 - 1 = 3 degrees of freedom, MS error = 0.125.
        res = self.analizar(dos_a_la_dos(), "--bloque", "Bloque")
        efectos = {f["termino"]: f for f in res["efectos"]}
        self.assertAlmostEqual(efectos["A"]["efecto"], 10.75, places=4)
        self.assertAlmostEqual(efectos["B"]["efecto"], -7.75, places=4)
        self.assertAlmostEqual(efectos["A*B"]["efecto"], 2.25, places=4)
        self.assertAlmostEqual(efectos["A"]["SS"], 231.125, places=3)
        self.assertAlmostEqual(efectos["B"]["SS"], 120.125, places=3)
        self.assertAlmostEqual(efectos["A*B"]["SS"], 10.125, places=3)
        anova = res["anova"]
        self.assertEqual(anova["error"]["gl"], 3)
        self.assertAlmostEqual(anova["error"]["SS"], 0.375, places=4)
        self.assertAlmostEqual(anova["error"]["MS"], 0.125, places=4)
        self.assertEqual(anova["bloques"]["gl"], 1)
        self.assertAlmostEqual(anova["bloques"]["SS"], 36.125, places=3)
        self.assertAlmostEqual(anova["bloques"]["F"], 36.125 / 0.125, places=2)
        self.assertAlmostEqual(anova["bloques"]["p"], stats.f.sf(289, 1, 3), places=5)
        self.assertEqual(anova["bloques"]["medias"], {"1": 28.25, "2": 32.5})
        self.assertAlmostEqual(efectos["A*B"]["F"], 81.0, places=2)
        self.assertAlmostEqual(efectos["A*B"]["p"], stats.f.sf(81, 1, 3), places=4)
        self.assertEqual(res["terminos_significativos"], ["A", "B", "A*B"])
        self.assertEqual(res["diseno"]["bloque"]["corridas_por_bloque"], {"1": 4, "2": 4})

    def test_without_the_block_the_error_is_larger(self):
        # Ignoring the block leaves its 36.125 in the error: SS error = 0.375 + 36.125 = 36.5 with 4 df.
        res = self.analizar(dos_a_la_dos())
        self.assertAlmostEqual(res["anova"]["error"]["SS"], 36.5, places=3)
        self.assertEqual(res["anova"]["error"]["gl"], 4)
        self.assertNotIn("bloques", res["anova"])

    def test_effects_do_not_change_with_the_block(self):
        con = {f["termino"]: f["efecto"] for f in self.analizar(dos_a_la_dos(), "--bloque", "Bloque")["efectos"]}
        sin = {f["termino"]: f["efecto"] for f in self.analizar(dos_a_la_dos())["efectos"]}
        self.assertEqual(con, sin)

    def test_pareto_of_effects_is_in_the_result(self):
        # t of a coefficient = coef / sqrt(MS error / N); N = 8 here: A has coef 5.375, so t = 5.375 / sqrt(0.125 / 8).
        res = self.analizar(dos_a_la_dos(), "--bloque", "Bloque")
        terminos = res["pareto_efectos"]["terminos"]
        self.assertEqual([t["termino"] for t in terminos], ["A", "B", "A*B"])  # largest first
        self.assertAlmostEqual(terminos[0]["efecto_estandarizado"], 5.375 / math.sqrt(0.125 / 8), places=1)
        self.assertAlmostEqual(res["pareto_efectos"]["umbral"], stats.t.ppf(0.975, 3), places=3)

    def test_text_block_labels_work(self):
        df = dos_a_la_dos().assign(Bloque=lambda d: d["Bloque"].map({1: "simple", 2: "compleja"}))
        res = self.analizar(df, "--bloque", "Bloque")
        self.assertAlmostEqual(res["anova"]["bloques"]["SS"], 36.125, places=3)

    def test_charts_are_saved_with_a_block(self):
        res = self.analizar(dos_a_la_dos(), "--bloque", "Bloque", "--graficas", self.dir.name)
        self.assertTrue(Path(res["graficas"]["pareto"]).exists())


class Curvatura(Base):
    """Curvature with center points that are not spread in proportion between the blocks (review of PR 184).
    The reference is independent: the curvature SS is the extra residual SS when the center indicator is
    dropped from the model with the block, fitted by statsmodels."""

    def datos(self, centros_bloque_1: list, centros_bloque_2: list) -> pd.DataFrame:
        df = dos_a_la_dos()
        extra = [(1, 0, 0, y) for y in centros_bloque_1] + [(2, 0, 0, y) for y in centros_bloque_2]
        return pd.concat([df, pd.DataFrame(extra, columns=df.columns)], ignore_index=True)

    def referencia(self, df: pd.DataFrame) -> float:
        import statsmodels.formula.api as smf
        d = df.assign(PC=((df["A"] == 0) & (df["B"] == 0)).astype(float))
        completo = smf.ols("Y ~ C(Bloque) + A * B + PC", d).fit().ssr
        reducido = smf.ols("Y ~ C(Bloque) + A * B", d).fit().ssr
        return reducido - completo

    def test_unbalanced_centers_are_adjusted_for_the_block(self):
        # 3 centers in block 1 and 1 in block 2. The unadjusted formula gives a different SS.
        df = self.datos([27, 28, 29], [40])
        res = self.analizar(df, "--bloque", "Bloque")
        esperado = self.referencia(df)
        self.assertAlmostEqual(res["anova"]["curvatura"]["SS"], esperado, places=3)
        ingenuo = 8 * 4 * (df.iloc[:8]["Y"].mean() - df.iloc[8:]["Y"].mean()) ** 2 / 12  # n_f n_c (yf - yc)^2 / (n_f + n_c)
        self.assertGreater(abs(esperado - ingenuo), 0.5)  # the case is one where the two disagree

    def test_all_centers_in_one_block(self):
        df = self.datos([27, 28, 29, 30], [])
        res = self.analizar(df, "--bloque", "Bloque")
        self.assertAlmostEqual(res["anova"]["curvatura"]["SS"], self.referencia(df), places=3)

    def test_balanced_centers_keep_the_same_value(self):
        # 2 centers per block: both formulas agree, as the design of doe-diseno produces.
        df = self.datos([27, 29], [38, 40])
        res = self.analizar(df, "--bloque", "Bloque")
        self.assertAlmostEqual(res["anova"]["curvatura"]["SS"], self.referencia(df), places=3)
        sin = self.analizar(df)  # the plain formula gives the same SS when the centers are balanced
        self.assertAlmostEqual(res["anova"]["curvatura"]["SS"], sin["anova"]["curvatura"]["SS"], places=3)


class NoAnalizable(Base):
    def cubo_en_dos_bloques(self) -> pd.DataFrame:
        # 2^3, one replicate, block = sign of A*B*C (runs with ABC = +1 in block 2). Invented responses.
        filas = []
        ys = [12, 18, 15, 24, 11, 20, 14, 27]
        for i in range(8):
            a, b, c = [1 if (i >> j) & 1 else -1 for j in range(3)]
            filas.append((1 if a * b * c < 0 else 2, a, b, c, ys[i]))
        return pd.DataFrame(filas, columns=["Bloque", "A", "B", "C", "Y"])

    def test_a_block_of_only_center_points_cannot_be_separated_from_the_curvature(self):
        df = dos_a_la_dos().assign(Bloque=1)
        centros = pd.DataFrame([(2, 0, 0, y) for y in (27, 29, 31)], columns=df.columns)
        p = self.falla(pd.concat([df, centros], ignore_index=True), ["A", "B"], "--bloque", "Bloque")
        self.assertIn("no se puede separar de la curvatura", p.stderr)

    def test_without_center_points_the_message_does_not_name_them(self):
        filas = [(2 if (a, b) == (1, 1) else 1, a, b, y) for a, b, y in
                 [(-1, -1, 10), (1, -1, 14), (-1, 1, 12), (1, 1, 19), (-1, -1, 11), (1, -1, 15), (-1, 1, 13), (1, 1, 21)]]
        p = self.falla(pd.DataFrame(filas, columns=["Bloque", "A", "B", "Y"]), ["A", "B"], "--bloque", "Bloque")
        self.assertNotIn("puntos centrales", p.stderr)

    def test_block_confounded_with_the_highest_interaction(self):
        p = self.falla(self.cubo_en_dos_bloques(), ["A", "B", "C"], "--bloque", "Bloque")
        self.assertIn("confundido con A*B*C", p.stderr)

    def test_confounded_term_left_out_but_no_replicates_for_error(self):
        # With --orden 2 the block is no longer confounded, but 8 runs, 1 + 6 + 1 parameters leave 0 df of error.
        p = self.falla(self.cubo_en_dos_bloques(), ["A", "B", "C"], "--bloque", "Bloque", "--orden", "2")
        self.assertIn("0 grados de libertad de error", p.stderr)

    def test_replicates_make_it_analyzable(self):
        # 2 replicates of the 2^3 as 2 blocks: 16 runs, 1 + 7 + 1 parameters leave 7 df of error.
        base = self.cubo_en_dos_bloques()
        r1 = base.assign(Bloque=1)
        r2 = base.assign(Bloque=2, Y=base["Y"] + [0, 1, -1, 2, 0, 1, -2, 1])
        ruta = self.ruta()
        pd.concat([r1, r2]).to_csv(ruta, index=False)
        p = self.correr("doe", ruta, "--y", "Y", "--factores", "A", "B", "C", "--bloque", "Bloque")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["anova"]["error"]["gl"], 7)

    def test_one_block_level(self):
        p = self.falla(dos_a_la_dos().assign(Bloque=1), ["A", "B"], "--bloque", "Bloque")
        self.assertIn("un solo nivel", p.stderr)

    def test_blank_block(self):
        df = dos_a_la_dos().astype({"Bloque": "object"})
        df.loc[2, "Bloque"] = None
        p = self.falla(df, ["A", "B"], "--bloque", "Bloque")
        self.assertIn("celdas vacías (filas [4]", p.stderr)

    def test_missing_block_column(self):
        p = self.falla(dos_a_la_dos(), ["A", "B"], "--bloque", "Complejidad")
        self.assertIn("no existe la columna 'Complejidad'", p.stderr)

    def test_block_cannot_be_a_factor(self):
        p = self.falla(dos_a_la_dos(), ["A", "B"], "--bloque", "A")
        self.assertIn("no puede ser también un factor", p.stderr)

    def test_unused_block_column_is_flagged(self):
        ruta = self.ruta()
        dos_a_la_dos().to_csv(ruta, index=False)
        p = self.correr("doe", ruta, "--y", "Y", "--factores", "A", "B")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("no se usó --bloque", p.stderr)


class Diseno(Base):
    def generar(self, *args: str) -> tuple[subprocess.CompletedProcess, pd.DataFrame | None]:
        ruta = self.ruta("plan.csv")
        p = self.correr("doe-diseno", "--factores", "A", "B", "--salida", ruta, *args)
        return p, (pd.read_csv(ruta) if p.returncode == 0 else None)

    def test_replicates_as_blocks_with_a_seed(self):
        p, df = self.generar("--replicas", "2", "--bloques", "2", "--semilla", "7")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(list(df.columns), ["OrdenEstandar", "OrdenCorrida", "Bloque", "A", "B", "Y"])
        self.assertEqual(len(df), 8)
        self.assertEqual(sorted(df["OrdenCorrida"]), list(range(1, 9)))
        self.assertEqual(list(df["OrdenCorrida"]), sorted(df["OrdenCorrida"]))  # sheet sorted by run order
        # Blocks run one after the other: block 1 takes runs 1 to 4 and block 2 runs 5 to 8.
        self.assertEqual(list(df["Bloque"]), [1] * 4 + [2] * 4)
        for _, b in df.groupby("Bloque"):  # every block holds the 4 cells once
            self.assertEqual(sorted(zip(b["A"], b["B"])), sorted(CELDAS))
        self.assertTrue(df["Y"].isna().all())
        self.assertEqual(json.loads(p.stdout)["bloques"], 2)

    def test_the_seed_repeats_the_order(self):
        _, a = self.generar("--replicas", "2", "--bloques", "2", "--semilla", "7")
        Path(self.ruta("plan.csv")).unlink()
        _, b = self.generar("--replicas", "2", "--bloques", "2", "--semilla", "7")
        pd.testing.assert_frame_equal(a, b)

    def test_center_points_are_shared_between_blocks(self):
        _, df = self.generar("--replicas", "2", "--bloques", "2", "--centros", "4", "--semilla", "3")
        self.assertEqual(len(df), 12)
        self.assertEqual(df[(df["A"] == 0) & (df["B"] == 0)].groupby("Bloque").size().to_dict(), {1: 2, 2: 2})

    def test_four_replicates_in_two_blocks(self):
        _, df = self.generar("--replicas", "4", "--bloques", "2", "--semilla", "1")
        self.assertEqual(df.groupby("Bloque").size().to_dict(), {1: 8, 2: 8})

    def test_blocks_need_whole_replicates(self):
        for args in (("--replicas", "1", "--bloques", "2"), ("--replicas", "3", "--bloques", "2"),
                     ("--replicas", "2", "--bloques", "2", "--centros", "3")):
            p, _ = self.generar(*args)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("múltiplos de --bloques", p.stderr)

    def test_design_without_blocks_has_no_block_column(self):
        _, df = self.generar("--replicas", "2", "--semilla", "7")
        self.assertNotIn("Bloque", df.columns)

    def test_generated_blocked_sheet_can_be_analyzed(self):
        _, df = self.generar("--replicas", "2", "--bloques", "2", "--semilla", "5")
        # Fill Y with the hand-made data of the first test, matching each run to its cell and block.
        datos = {(b, a, c): y for b, ys in ((1, BLOQUE_1), (2, BLOQUE_2)) for (a, c), y in zip(CELDAS, ys)}
        df["Y"] = [datos[(b, a, c)] for b, a, c in zip(df["Bloque"], df["A"], df["B"])]
        ruta = self.ruta("lleno.csv")
        df.to_csv(ruta, index=False)
        p = self.correr("doe", ruta, "--y", "Y", "--factores", "A", "B", "--bloque", "Bloque")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertAlmostEqual(json.loads(p.stdout)["anova"]["bloques"]["SS"], 36.125, places=3)

    def test_bloque_is_a_reserved_name(self):
        p = self.correr("doe-diseno", "--factores", "Bloque", "B", "--salida", self.ruta("x.csv"))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Bloque", p.stderr)


if __name__ == "__main__":
    unittest.main()
