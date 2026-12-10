"""Tests that every control chart marks the points that break rule 1 or rule 2.

The tests read the marks from the drawn chart (the marked points and the legend). They never
compare images. Expected points are worked out by hand in the comments.
"""
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest import mock

import matplotlib
import pandas as pd

matplotlib.use("Agg")
from matplotlib.figure import Figure  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import sixsigma_stats as ss  # noqa: E402

R1, R2 = ss.ETIQUETA_REGLA1, ss.ETIQUETA_REGLA2


def marcas(ax) -> dict[str, list[float]]:
    """Label -> x positions of the marked points drawn on `ax`."""
    return {l.get_label(): [float(v) for v in l.get_xdata()] for l in ax.lines if l.get_label().startswith("Regla")}


def leyenda(ax) -> list[str]:
    return [t.get_text() for t in ax.get_legend().get_texts()]


class TestDibujarCarta(unittest.TestCase):
    def dibujar(self, fuera=(), corridas=()):
        ax = Figure().subplots()
        x = list(range(1, 16))
        dibujar = ss.dibujar_carta
        dibujar(ax, x, [0.0] * 15, 0.0, 3.0, -3.0, "Carta de prueba", fuera=fuera, corridas=corridas)
        return ax

    def test_marks_rule_1_and_rule_2_points_at_their_positions(self):
        ax = self.dibujar(fuera=[3], corridas=[12])
        self.assertEqual(marcas(ax), {R1: [4.0], R2: [13.0]})  # positions are 0 based, x starts at 1

    def test_legend_explains_each_mark_that_is_drawn(self):
        ax = self.dibujar(fuera=[3], corridas=[12])
        self.assertIn(R1, leyenda(ax))
        self.assertIn(R2, leyenda(ax))

    def test_no_marks_and_no_rule_entries_when_the_chart_is_stable(self):
        ax = self.dibujar()
        self.assertEqual(marcas(ax), {})
        self.assertEqual(sorted(leyenda(ax)), ["Dato", "Límites de control", "Línea central"])

    def test_a_point_that_breaks_both_rules_gets_both_marks(self):
        ax = self.dibujar(fuera=[5], corridas=[5])
        self.assertEqual(marcas(ax), {R1: [6.0], R2: [6.0]})

    def test_marks_use_different_symbols_and_colors(self):
        ax = self.dibujar(fuera=[3], corridas=[12])
        r1 = next(l for l in ax.lines if l.get_label() == R1)
        r2 = next(l for l in ax.lines if l.get_label() == R2)
        self.assertNotEqual(r1.get_marker(), r2.get_marker())
        self.assertNotEqual(r1.get_color(), r2.get_markeredgecolor())

    def test_limits_that_change_per_point_are_accepted(self):
        ax = Figure().subplots()
        ss.dibujar_carta(ax, [1, 2, 3], [1.0, 9.0, 1.0], [2.0] * 3, [3.0, 4.0, 3.0], [0.0] * 3, "Variable", fuera=[1])
        self.assertEqual(marcas(ax), {R1: [2.0]})


class TestMarcasEnLosComandos(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.dibujos = []
        original = ss.dibujar_carta

        def espia(ax, *args, **kwargs):
            original(ax, *args, **kwargs)
            self.dibujos.append({"titulo": ax.get_title(), "marcas": marcas(ax)})

        parche = mock.patch.object(ss, "dibujar_carta", side_effect=espia)
        parche.start()
        self.addCleanup(parche.stop)

    def csv(self, df: pd.DataFrame) -> str:
        ruta = Path(self.dir.name) / "datos.csv"
        df.to_csv(ruta, index=False)
        return str(ruta)

    def png(self) -> str:
        return str(Path(self.dir.name) / "carta.png")

    def por_titulo(self, empieza: str) -> dict:
        return next(d for d in self.dibujos if d["titulo"].startswith(empieza))["marcas"]

    def test_imr_marks_the_outlier_the_run_and_the_moving_ranges(self):
        # 20 points alternating 10 and 11, then 30, then nine points of 10.6.
        # Center line 335.4 / 30 = 11.18. Moving range mean 57.4 / 29 = 1.979.
        # Rule 1: point 21 (30 is above 11.18 + 2.66 * 1.979 = 16.44).
        # Rule 2: the first 20 points (10 and 11) are all below 11.18, so a run of 9 completes at point 9.
        # Point 21 is above, then points 22 to 30 are 9 below again, so a second run completes at point 30.
        # Moving ranges 19 (point 21) and 19.4 (point 22) pass 3.267 * 1.979 = 6.47.
        x = [10, 11] * 10 + [30] + [10.6] * 9
        res = ss.cmd_carta_imr(Namespace(archivo=self.csv(pd.DataFrame({"Y": x})), col="Y", grafica=self.png()))
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_punto"], [9, 30])
        self.assertEqual(self.por_titulo("Carta I"), {R1: [21.0], R2: [9.0, 30.0]})
        self.assertEqual(self.por_titulo("Carta MR"), {R1: [21.0, 22.0]})

    def test_imr_stable_process_has_no_marks(self):
        x = [10 + 0.5 * (i % 2) for i in range(30)]
        ss.cmd_carta_imr(Namespace(archivo=self.csv(pd.DataFrame({"Y": x})), col="Y", grafica=self.png()))
        self.assertEqual(self.por_titulo("Carta I"), {})
        self.assertEqual(self.por_titulo("Carta MR"), {})

    def subgrupos(self) -> pd.DataFrame:
        # 20 subgroups of 3. Every subgroup is 10, 11, 12 (mean 11, range 2, standard deviation 1)
        # except subgroup 8, which is 20, 21, 22 (mean 21, same range and standard deviation).
        filas = []
        for k in range(1, 21):
            base = 20 if k == 8 else 10
            filas += [{"Lote": f"L{k:02d}", "Y": base + d} for d in (0, 1, 2)]
        return pd.DataFrame(filas)

    def comprobar_xbar(self, comando, dispersion: str):
        res = comando(Namespace(archivo=self.csv(self.subgrupos()), col="Y", subgrupo="Lote", grafica=self.png()))
        # Grand mean (19 * 11 + 21) / 20 = 11.5, so the Xbar limits are 11.5 plus or minus about 2.
        # Rule 1: subgroup 8 (mean 21). Rule 2: subgroups 9 to 17 are the 9 below 11.5, so it
        # completes at subgroup 17. The range and the standard deviation never leave their limits.
        self.assertEqual(res["regla2_9_seguidos_mismo_lado_termina_en_subgrupo"], ["L17"])
        self.assertEqual(self.por_titulo("Carta Xbar"), {R1: [8.0], R2: [17.0]})
        self.assertEqual(self.por_titulo(f"Carta {dispersion}"), {})

    def test_xbar_r_marks_the_subgroups(self):
        self.comprobar_xbar(ss.cmd_carta_xbar_r, "R")

    def test_xbar_s_marks_the_subgroups(self):
        self.comprobar_xbar(ss.cmd_carta_xbar_s, "S")

    def test_p_chart_marks_the_samples(self):
        # 20 samples of 100 pieces. 5 defective each, except sample 7 with 20.
        # p center line (19 * 5 + 20) / 2000 = 0.0575. Upper limit 0.0575 + 3 * sqrt(0.0575 * 0.9425 / 100) = 0.1273.
        # Rule 1: sample 7 (p = 0.20). Rule 2: samples 8 to 16 are the 9 below 0.0575.
        df = pd.DataFrame({"Def": [20 if k == 7 else 5 for k in range(1, 21)], "N": [100] * 20})
        ss.cmd_carta_p(Namespace(archivo=self.csv(df), defectuosos="Def", tamano="N", grafica=self.png()))
        self.assertEqual(self.por_titulo("Carta p"), {R1: [7.0], R2: [16.0]})

    def test_u_chart_marks_the_samples(self):
        # 20 samples of 10 units. 20 defects each, except sample 7 with 60.
        # u center line (19 * 20 + 60) / 200 = 2.2. Upper limit 2.2 + 3 * sqrt(2.2 / 10) = 3.607.
        # Rule 1: sample 7 (u = 6). Rule 2: samples 8 to 16 are the 9 below 2.2.
        df = pd.DataFrame({"Def": [60 if k == 7 else 20 for k in range(1, 21)], "N": [10] * 20})
        ss.cmd_carta_u(Namespace(archivo=self.csv(df), defectos="Def", unidades="N", grafica=self.png()))
        self.assertEqual(self.por_titulo("Carta u"), {R1: [7.0], R2: [16.0]})

    def test_the_chart_file_is_still_written(self):
        ruta = self.png()
        df = pd.DataFrame({"Def": [20 if k == 7 else 5 for k in range(1, 21)], "N": [100] * 20})
        ss.cmd_carta_p(Namespace(archivo=self.csv(df), defectuosos="Def", tamano="N", grafica=ruta))
        self.assertEqual(Path(ruta).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
