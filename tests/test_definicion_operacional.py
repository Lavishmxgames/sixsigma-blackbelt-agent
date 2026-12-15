"""Tests for the operational definition template and the baseline criterion (issue #169). Invented data only.

* The template has the fields of the Y and the sections to recalculate the baseline and compare it with the charter
* The Define checklist has a critical criterion D11 and the tollgate skill asks for the recalculation
* The filled example quotes the numbers the script gives on its data, and they match the charter of the example
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "plantillas" / "definicion-operacional.md"
CHECKLIST = RAIZ / "conocimiento" / "dmaic-checklist.md"
SKILL = RAIZ / ".claude" / "skills" / "revision-tollgate" / "SKILL.md"
CARPETA = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas"
EJEMPLO = CARPETA / "entregables" / "d3-definicion-operacional.md"
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def script(*args: str) -> dict:
    p = subprocess.run([sys.executable, "-I", str(SCRIPT), *args, "--json"], capture_output=True,
                       encoding="utf-8", cwd=RAIZ)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class Plantilla(unittest.TestCase):
    def test_it_has_the_four_sections_in_order(self):
        t = leer(PLANTILLA)
        posiciones = [t.index(s) for s in ("## 1. La Y", "## 2. Línea base recalculada",
                                            "## 3. Comparación con el charter", "## 4. Reproducción")]
        self.assertEqual(posiciones, sorted(posiciones))

    def test_the_y_table_has_the_fields_that_make_a_figure_reproducible(self):
        y = leer(PLANTILLA).split("## 1. La Y")[1].split("## 2.")[0]
        for campo in ("Unidad", "Inicio del reloj", "Fin del reloj", "Pausas del reloj", "Umbral o especificación",
                      "Exclusiones", "Estratos", "Fuente de los datos", "Periodo y frecuencia"):
            with self.subTest(campo=campo):
                self.assertIn(f"| {campo}", y)

    def test_the_baseline_comes_from_the_script_and_not_from_a_report(self):
        s2 = leer(PLANTILLA).split("## 2.")[1].split("## 3.")[0]
        self.assertIn("herramientas/sixsigma_stats.py", s2)
        self.assertIn("| Comando usado", s2)
        self.assertIn("| n y registros ignorados", s2)

    def test_the_comparison_says_what_to_do_when_the_figure_does_not_reproduce(self):
        s3 = leer(PLANTILLA).split("## 3.")[1].split("## 4.")[0]
        self.assertIn("| Cifra del charter | De dónde sale | Cifra recalculada | ¿Coincide? | Acción |", s3)
        self.assertIn("no se avanza con esa cifra", s3)
        self.assertIn("por medir", s3)

    def test_it_links_to_no_other_template_so_it_needs_no_link_note(self):
        self.assertIsNone(re.search(r"\]\([^)]*\.md\)", leer(PLANTILLA)))


class Criterio(unittest.TestCase):
    def test_d11_is_a_critical_criterion_of_define(self):
        define = leer(CHECKLIST).split("## D: Define")[1].split("## M: Measure")[0]
        fila = next(l for l in define.splitlines() if l.startswith("| D11"))
        self.assertIn("(crítico)", fila)
        self.assertIn("datos crudos", fila)
        self.assertIn("definicion-operacional.md", fila)

    def test_d2_asks_for_the_clock_of_a_time_metric(self):
        fila = next(l for l in leer(CHECKLIST).splitlines() if l.startswith("| D2 "))
        self.assertIn("inicio, fin y pausas del reloj", fila)

    def test_the_tollgate_skill_recalculates_the_baseline_before_approving_define(self):
        t = leer(SKILL)
        self.assertIn("plantillas/definicion-operacional.md", t)
        self.assertIn("D11", t)
        self.assertIn("recalcúlala con los datos crudos", t)


@unittest.skipUnless(EJEMPLO.is_file(), "the practice export removes the example")
class Ejemplo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        datos = str(CARPETA / "datos" / "linea-base.csv")
        cls.cap = script("capacidad", datos, "--col", "Peso_g", "--lie", "11.6", "--lse", "12.4")
        cls.sigma = script("sigma", "--defectos", "5520", "--unidades", "138000")
        cls.texto = leer(EJEMPLO)
        cls.charter = leer(CARPETA / "entregables" / "d1-charter.md")

    def test_it_says_it_is_invented(self):
        self.assertIn("inventado", self.texto.lower())

    def test_the_sigma_level_is_not_compared_with_a_charter_that_does_not_have_it(self):
        self.assertNotIn("sigma", self.charter.lower())
        s3 = self.texto.split("## 3.")[1].split("## 4.")[0]
        self.assertNotIn("| Nivel sigma", s3)

    def test_the_charter_template_and_the_example_charter_link_to_the_definition(self):
        self.assertIn("](definicion-operacional.md)", leer(RAIZ / "plantillas" / "project-charter.md"))
        self.assertIn("](d3-definicion-operacional.md)", self.charter)

    def test_the_exclusion_is_not_the_cause_that_the_example_prioritizes(self):
        self.assertNotIn("purga", self.texto.split("## 2.")[0].lower())

    def test_the_quoted_numbers_are_the_ones_the_script_gives(self):
        self.assertEqual(self.cap["n"], 50)
        self.assertIn(f"Media {self.cap['media']:.4f} g", self.texto)
        self.assertIn(f"Ppk {self.cap['largo_plazo']['Ppk']:.4f}", self.texto)
        self.assertIn(f"DPMO {self.sigma['DPMO']:,.0f}".replace(",", " "), self.texto)
        self.assertIn(f"nivel sigma {self.sigma['nivel_sigma_corto_plazo (Z+1.5)']:.2f}", self.texto)

    def test_every_figure_it_compares_is_also_in_the_charter(self):
        for cifra in ("12.1086 g", "0.5882", "4.0 %", "40 000"):
            with self.subTest(cifra=cifra):
                self.assertIn(cifra, self.charter)
                self.assertIn(cifra, self.texto)

    def test_every_row_of_the_comparison_matches_and_the_scrap_is_repeated_by_hand(self):
        s3 = self.texto.split("## 3.")[1].split("## 4.")[0]
        filas = [l for l in s3.splitlines() if l.startswith("| ") and "d1-charter.md" in l]
        self.assertEqual(len(filas), 4)
        for fila in filas:
            self.assertIn("| Sí |", fila)
        self.assertAlmostEqual(5520 / 138000, 0.04, places=10)

    def test_the_example_is_listed_in_the_state_and_in_the_naming_table(self):
        self.assertIn("`entregables/d3-definicion-operacional.md`", leer(CARPETA / "estado.md"))
        self.assertIn("| `definicion-operacional.md` | `d3-definicion-operacional.md` |",
                      leer(RAIZ / "proyectos" / "README.md"))


if __name__ == "__main__":
    unittest.main()
