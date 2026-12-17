"""Tests for --grupo in resumen, capacidad, sigma and the control charts (issue #177).

Expected values are computed by hand, with the arithmetic written in each test. All data is invented,
none comes from proyectos/.
"""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scipy import stats

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"

# Two strata with different specifications, like a time limit by case complexity.
SIMPLE = [8, 9, 10, 11, 12, 10, 9, 11, 10, 10]      # n = 10, sum 100, mean 10, sum of squares 12
COMPLEJA = [28, 30, 32, 34, 36, 30, 32, 34, 32, 32]  # n = 10, sum 320, mean 32, sum of squares 48


def filas(**grupos) -> list[str]:
    return ["Tipo,T"] + [f"{g},{v}" for g, vs in grupos.items() for v in vs]


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def escribir(self, nombre: str, lineas: list[str]) -> str:
        ruta = Path(self.dir.name) / nombre
        ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        return str(ruta)

    def ejecutar(self, comando: str, lineas: list[str], *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), comando, self.escribir("datos.csv", lineas), *args,
                               "--json"], capture_output=True, encoding="utf-8")

    def correr(self, comando: str, lineas: list[str], *args: str) -> dict:
        p = self.ejecutar(comando, lineas, *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)


class Resumen(Base):
    def test_one_summary_per_group(self):
        # Simple: mean 100 / 10 = 10, s = sqrt(12 / 9) = 1.1547, median 10. Compleja: mean 32, s = sqrt(48 / 9) = 2.3094.
        res = self.correr("resumen", filas(S=SIMPLE, C=COMPLEJA), "--col", "T", "--grupo", "Tipo")
        self.assertEqual(res["estratificado_por"], "Tipo")
        self.assertEqual(res["grupos"]["S"]["n"], 10)
        self.assertAlmostEqual(res["grupos"]["S"]["media"], 10.0)
        self.assertAlmostEqual(res["grupos"]["S"]["desv_est"], math.sqrt(12 / 9), places=4)
        self.assertAlmostEqual(res["grupos"]["C"]["media"], 32.0)
        self.assertAlmostEqual(res["grupos"]["C"]["desv_est"], math.sqrt(48 / 9), places=4)
        self.assertEqual([f["grupo"] for f in res["comparativo"]], ["C", "S"])
        self.assertNotIn("media", res)  # no pooled result

    def test_a_group_with_one_value_is_described_not_hidden(self):
        res = self.correr("resumen", filas(S=SIMPLE, Z=[5]), "--col", "T", "--grupo", "Tipo")
        self.assertEqual(res["grupos"]["Z"]["n"], 1)

    def test_blank_group_cells_are_reported_as_ignored(self):
        res = self.correr("resumen", filas(S=SIMPLE) + [",50"], "--col", "T", "--grupo", "Tipo")
        self.assertEqual(res["filas_ignoradas"]["cantidad"], 1)
        self.assertEqual(res["grupos"]["S"]["n"], 10)

    def test_missing_group_column(self):
        p = self.ejecutar("resumen", filas(S=SIMPLE), "--col", "T", "--grupo", "Turno")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no existe la columna 'Turno'", p.stderr)

    def test_without_grupo_nothing_changes(self):
        res = self.correr("resumen", filas(S=SIMPLE), "--col", "T")
        self.assertNotIn("grupos", res)
        self.assertEqual(res["n"], 10)


class Capacidad(Base):
    def limites(self, *lineas: str) -> str:
        return self.escribir("limites.csv", ["Tipo,LIE,LSE", *lineas])

    def test_each_stratum_has_its_own_specification(self):
        # Simple, spec 4 to 16: s = 1.1547, Pp = 12 / (6 * 1.1547) = 1.7321, Ppk = min(16 - 10, 10 - 4) / (3 * 1.1547) = 1.7321.
        #   Short term sigma = mean moving range / 1.128 = (10 / 9) / 1.128 = 0.98503, so Cpk = 6 / (3 * 0.98503) = 2.0304.
        # Compleja, spec 20 to 40: s = 2.3094, Pp = 20 / (6 * 2.3094) = 1.4434, Ppk = (40 - 32) / (3 * 2.3094) = 1.1547.
        res = self.correr("capacidad", filas(S=SIMPLE, C=COMPLEJA), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("S,4,16", "C,20,40"))
        s, c = res["grupos"]["S"], res["grupos"]["C"]
        self.assertAlmostEqual(s["largo_plazo"]["Pp"], 12 / (6 * math.sqrt(12 / 9)), places=4)
        self.assertAlmostEqual(s["largo_plazo"]["Ppk"], 6 / (3 * math.sqrt(12 / 9)), places=4)
        self.assertAlmostEqual(s["corto_plazo"]["Cpk"], 6 / (3 * ((10 / 9) / 1.128)), places=3)
        self.assertAlmostEqual(c["largo_plazo"]["Pp"], 20 / (6 * math.sqrt(48 / 9)), places=4)
        self.assertAlmostEqual(c["largo_plazo"]["Ppk"], 8 / (3 * math.sqrt(48 / 9)), places=4)
        self.assertEqual((s["LIE"], s["LSE"], c["LIE"], c["LSE"]), (4.0, 16.0, 20.0, 40.0))
        self.assertNotIn("largo_plazo", res)  # no pooled index
        self.assertNotIn("corto_plazo", res)

    def test_comparative_summary(self):
        res = self.correr("capacidad", filas(S=SIMPLE, C=COMPLEJA), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("S,4,16", "C,20,40"))
        comp = {f["grupo"]: f for f in res["comparativo"]}
        self.assertEqual(set(comp), {"S", "C"})
        self.assertAlmostEqual(comp["C"]["Ppk"], 8 / (3 * math.sqrt(48 / 9)), places=4)
        self.assertEqual(comp["C"]["evaluacion_Ppk"], "marginal (1.00 a 1.33)")
        self.assertEqual(comp["S"]["evaluacion_Ppk"], "capaz (≥1.33)")
        self.assertEqual(comp["S"]["n"], 10)

    def test_pooling_the_strata_would_give_a_different_and_wrong_index(self):
        # Why the strata are not mixed: all 20 values with one spec 4 to 40 give mean 21 and s = 11.6 in the
        # pooled file, a Ppk of (40 - 21) / (3 * 11.6) = 0.55 that describes neither stratum.
        res = self.correr("capacidad", filas(S=SIMPLE + COMPLEJA), "--col", "T", "--lie", "4", "--lse", "40")
        self.assertLess(res["largo_plazo"]["Ppk"], 0.6)
        por_grupo = self.correr("capacidad", filas(S=SIMPLE, C=COMPLEJA), "--col", "T", "--grupo", "Tipo",
                                "--limites", self.limites("S,4,16", "C,20,40"))
        for g in por_grupo["grupos"].values():
            self.assertGreater(g["largo_plazo"]["Ppk"], 1.1)

    def test_global_limits_apply_to_groups_missing_from_the_file(self):
        res = self.correr("capacidad", filas(S=SIMPLE, C=COMPLEJA), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("C,20,40"), "--lie", "4", "--lse", "16")
        self.assertEqual(res["grupos"]["S"]["LSE"], 16.0)
        self.assertEqual(res["grupos"]["C"]["LSE"], 40.0)

    def test_one_sided_limit_in_the_file(self):
        res = self.correr("capacidad", filas(S=SIMPLE), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("S,,16"))
        self.assertIsNone(res["grupos"]["S"]["LIE"])
        self.assertAlmostEqual(res["grupos"]["S"]["largo_plazo"]["Ppk"], 6 / (3 * math.sqrt(12 / 9)), places=4)

    def test_group_with_few_data_gets_no_index(self):
        res = self.correr("capacidad", filas(S=SIMPLE, Z=[5, 6, 7]), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("S,4,16", "Z,0,20"))
        self.assertIn("Z", res["no_calculados"])
        self.assertIn("3 dato(s)", res["no_calculados"]["Z"])
        self.assertNotIn("Z", res["grupos"])
        self.assertEqual([f["grupo"] for f in res["comparativo"]], ["S"])

    def test_group_below_30_is_computed_with_a_warning(self):
        res = self.correr("capacidad", filas(S=SIMPLE), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("S,4,16"))
        self.assertIn("poco preciso", res["grupos"]["S"]["aviso_tamano_estrato"])

    def test_group_without_limits_gets_no_index(self):
        res = self.correr("capacidad", filas(S=SIMPLE, C=COMPLEJA), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("S,4,16"))
        self.assertIn("sin límites", res["no_calculados"]["C"])
        self.assertIn("S", res["grupos"])

    def test_limits_that_cross(self):
        res = self.correr("capacidad", filas(S=SIMPLE), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("S,16,4"))
        self.assertIn("LIE (16) debe ser menor que LSE (4)", res["no_calculados"]["S"])

    def test_limits_for_a_group_that_is_not_in_the_data_are_reported(self):
        res = self.correr("capacidad", filas(S=SIMPLE), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("S,4,16", "X,0,1"))
        self.assertTrue(any("['X']" in n for n in res["notas"]))

    def test_errors_without_limits_or_with_a_bad_limits_file(self):
        p = self.ejecutar("capacidad", filas(S=SIMPLE), "--col", "T", "--grupo", "Tipo")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("--lie o --lse", p.stderr)
        malo = self.escribir("malo.csv", ["Tipo,LIE", "S,4"])
        p = self.ejecutar("capacidad", filas(S=SIMPLE), "--col", "T", "--grupo", "Tipo", "--limites", malo)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("'LSE'", p.stderr)
        repetido = self.limites("S,4,16", "S,5,17")
        p = self.ejecutar("capacidad", filas(S=SIMPLE), "--col", "T", "--grupo", "Tipo", "--limites", repetido)
        self.assertIn("más de una vez", p.stderr)

    def test_limites_without_grupo_is_refused(self):
        p = self.ejecutar("capacidad", filas(S=SIMPLE), "--col", "T", "--lie", "4", "--limites", self.limites("S,4,16"))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("junto con --grupo", p.stderr)

    def test_works_with_the_non_normal_methods(self):
        res = self.correr("capacidad", filas(S=SIMPLE * 3, C=COMPLEJA * 3), "--col", "T", "--grupo", "Tipo",
                          "--limites", self.limites("S,4,16", "C,20,40"), "--percentiles", "normal")
        self.assertEqual(set(res["grupos"]), {"S", "C"})
        self.assertIn("Ppk", res["comparativo"][0])


class Sigma(Base):
    def test_one_level_per_group(self):
        # Line A: 12 defects in 400 units, 1 opportunity: DPMO = 12 / 400 * 1e6 = 30000, yield 0.97, Z = ppf(0.97) = 1.8808.
        # Line B: 3 defects in 600 units: DPMO = 5000, yield 0.995, Z = ppf(0.995) = 2.5758.
        lineas = ["Linea,Def,Uni", "A,5,150", "A,7,250", "B,1,300", "B,2,300"]
        res = self.correr("sigma", lineas, "--grupo", "Linea", "--defectos", "Def", "--unidades", "Uni")
        a, b = res["grupos"]["A"], res["grupos"]["B"]
        self.assertEqual((a["defectos"], a["unidades"]), (12, 400))
        self.assertAlmostEqual(a["DPMO"], 30000.0, places=1)
        self.assertAlmostEqual(a["Z_largo_plazo"], round(stats.norm.ppf(0.97), 2), places=2)
        self.assertAlmostEqual(a["nivel_sigma_corto_plazo (Z+1.5)"], round(stats.norm.ppf(0.97) + 1.5, 2), places=2)
        self.assertAlmostEqual(b["DPMO"], 5000.0, places=1)
        self.assertAlmostEqual(b["nivel_sigma_corto_plazo (Z+1.5)"], round(stats.norm.ppf(0.995) + 1.5, 2), places=2)
        self.assertEqual([f["grupo"] for f in res["comparativo"]], ["A", "B"])
        self.assertNotIn("DPMO", res)

    def test_group_with_few_units_gets_no_level(self):
        res = self.correr("sigma", ["Linea,Def,Uni", "A,5,400", "Z,1,4"], "--grupo", "Linea",
                          "--defectos", "Def", "--unidades", "Uni")
        self.assertIn("4 unidad(es)", res["no_calculados"]["Z"])
        self.assertEqual(list(res["grupos"]), ["A"])

    def test_numbers_still_work_without_a_file(self):
        p = subprocess.run([sys.executable, str(SCRIPT), "sigma", "--defectos", "10", "--unidades", "1000", "--json"],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["DPMO"], 10000.0)

    def test_column_names_without_a_file_or_grupo_are_refused(self):
        for args in (("--defectos", "Def", "--unidades", "Uni"),):
            p = subprocess.run([sys.executable, str(SCRIPT), "sigma", *args], capture_output=True, encoding="utf-8")
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("indica el archivo y --grupo", p.stderr)
        p = self.ejecutar("sigma", ["Linea,Def,Uni", "A,1,100"], "--defectos", "Def", "--unidades", "Uni")
        self.assertIn("indica el archivo y --grupo", p.stderr)

    def test_decimals_are_still_an_argument_error(self):
        p = subprocess.run([sys.executable, str(SCRIPT), "sigma", "--defectos", "2.5", "--unidades", "100"],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2)
        self.assertIn("invalid int value", p.stderr)


class Cartas(Base):
    ESTABLE = [10, 12, 11, 13, 12, 10, 11, 12, 13, 11]

    def test_imr_has_its_own_limits_per_group(self):
        # Group X: mean 11.5, moving ranges 2 1 2 1 2 1 1 1 2 (sum 13), MRbar = 1.4444, UCL = 11.5 + 2.66 * 1.4444 = 15.3422.
        # Group Y runs around 30 with a jump to 60 that is out of its own limits.
        y = [30, 31, 29, 30, 32, 30, 31, 29, 30, 60]
        res = self.correr("carta-imr", filas(X=self.ESTABLE, Y=y), "--col", "T", "--grupo", "Tipo")
        x = res["grupos"]["X"]["carta_I"]
        self.assertAlmostEqual(x["LC"], 11.5, places=4)
        self.assertAlmostEqual(x["LCS"], 11.5 + 2.66 * 13 / 9, places=3)
        self.assertTrue(res["grupos"]["X"]["conclusion"].startswith("Proceso estable"))
        self.assertTrue(res["grupos"]["Y"]["conclusion"].startswith("Proceso INESTABLE"))
        comp = {f["grupo"]: f for f in res["comparativo"]}
        self.assertTrue(comp["X"]["estable"])
        self.assertFalse(comp["Y"]["estable"])
        self.assertNotIn("carta_I", res)

    def test_one_chart_file_per_group(self):
        grafica = str(Path(self.dir.name) / "carta.png")
        res = self.correr("carta-imr", filas(X=self.ESTABLE, Y=self.ESTABLE), "--col", "T", "--grupo", "Tipo",
                          "--grafica", grafica)
        for g in ("X", "Y"):
            self.assertEqual(res["grupos"][g]["grafica"], str(Path(self.dir.name) / f"carta_{g}.png"))
            self.assertTrue(Path(res["grupos"][g]["grafica"]).exists())

    def test_groups_with_the_same_clean_name_get_different_files(self):
        # "a b", "a_b" and "a/b" all clean to a_b; "a" and "A" are the same file on Windows (review of PR 185).
        grafica = str(Path(self.dir.name) / "carta.png")
        grupos = {"a b": self.ESTABLE, "a_b": self.ESTABLE, "a/b": self.ESTABLE, "a": self.ESTABLE, "A": self.ESTABLE,
                  "x": self.ESTABLE, "X_2": self.ESTABLE, "X": self.ESTABLE}
        res = self.correr("carta-imr", ["Tipo,T"] + [f"{g},{v}" for g, vs in grupos.items() for v in vs],
                          "--col", "T", "--grupo", "Tipo", "--grafica", grafica)
        rutas = [g["grafica"] for g in res["grupos"].values()]
        self.assertEqual(len(rutas), 8)
        self.assertEqual(len({r.lower() for r in rutas}), 8)  # no two groups share a file, even ignoring case
        for ruta in rutas:
            self.assertTrue(Path(ruta).exists(), ruta)
            self.assertEqual(Path(ruta).parent, Path(self.dir.name))  # nothing written outside the folder

    def test_group_with_few_points_gets_no_chart(self):
        res = self.correr("carta-imr", filas(X=self.ESTABLE, Z=[1, 2, 3]), "--col", "T", "--grupo", "Tipo")
        self.assertIn("Z", res["no_calculados"])
        self.assertNotIn("Z", res["grupos"])

    def test_xbar_by_group(self):
        # Two groups of 5 subgroups of 2 readings each (needs 10 readings per group).
        lineas = ["Tipo,Sub,T"]
        for g, base in (("X", 10), ("Y", 50)):
            for sub in range(1, 6):
                lineas += [f"{g},{g}{sub},{base + sub}", f"{g},{g}{sub},{base + sub + 1}"]
        res = self.correr("carta-xbar-r", lineas, "--col", "T", "--subgrupo", "Sub", "--grupo", "Tipo")
        self.assertEqual(set(res["grupos"]), {"X", "Y"})
        # Group X: subgroups (11, 12) (12, 13) ... (15, 16) have means 11.5 12.5 13.5 14.5 15.5, grand mean 13.5.
        self.assertAlmostEqual(res["grupos"]["X"]["carta_Xbar"]["LC"], 13.5, places=3)
        self.assertAlmostEqual(res["grupos"]["Y"]["carta_Xbar"]["LC"], 53.5, places=3)

    def test_p_chart_by_group(self):
        # Group X: 10 samples of 100 pieces with 2 defectives each: p = 20 / 1000 = 0.02, UCL = 0.02 + 3 sqrt(0.02 * 0.98 / 100).
        lineas = ["Tipo,Def,Tam"] + [f"X,2,100" for _ in range(10)] + [f"Y,{d},50" for d in (1, 2, 1, 3, 2, 1, 2, 2, 1, 3)]
        res = self.correr("carta-p", lineas, "--defectuosos", "Def", "--tamano", "Tam", "--grupo", "Tipo")
        x = res["grupos"]["X"]["carta_p"]
        self.assertAlmostEqual(x["LC"], 0.02, places=5)
        self.assertAlmostEqual(x["LCS"], 0.02 + 3 * math.sqrt(0.02 * 0.98 / 100), places=5)
        # Group Y: 18 defectives in 500 pieces: p = 0.036.
        self.assertAlmostEqual(res["grupos"]["Y"]["carta_p"]["LC"], 0.036, places=5)

    def test_u_chart_by_group(self):
        lineas = ["Tipo,Def,Uni"] + [f"X,4,20" for _ in range(10)] + [f"Y,{d},10" for d in (1, 2, 3, 2, 2, 1, 3, 2, 2, 2)]
        res = self.correr("carta-u", lineas, "--defectos", "Def", "--unidades", "Uni", "--grupo", "Tipo")
        self.assertAlmostEqual(res["grupos"]["X"]["carta_u"]["LC"], 0.2, places=5)  # 40 defects / 200 units
        self.assertAlmostEqual(res["grupos"]["Y"]["carta_u"]["LC"], 0.2, places=5)  # 20 defects / 100 units


if __name__ == "__main__":
    unittest.main()
