"""Tests for the Finance letter and the deliverables list templates (issue #170). Invented data only.

* The templates keep the fields of the official format of the certification program
* The report and the closing record link to both
* The filled example quotes numbers the script and the savings template give, and says where it falls short of the program
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLAS = RAIZ / "plantillas"
CARPETA = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas"
ENTREGABLES = CARPETA / "entregables"
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def script(*args: str) -> dict:
    p = subprocess.run([sys.executable, "-I", str(SCRIPT), *args, "--json"], capture_output=True,
                       encoding="utf-8", cwd=RAIZ)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class CartaDeFinanzas(unittest.TestCase):
    def test_it_has_every_field_of_the_official_letter(self):
        t = leer(PLANTILLAS / "carta-finanzas.md")
        for campo in ("Nombre del candidato", "Título del proyecto", "Beneficio anualizado",
                      "Fecha de inicio y de término", "Nivel sigma, Cp, Cpk y DPMO iniciales",
                      "Nivel sigma, Cp, Cpk y DPMO finales", "Meses en que el proceso estuvo bajo control",
                      "Fecha de la firma"):
            with self.subTest(campo=campo):
                self.assertIn(campo, t)
        self.assertIn("También avalamos que toda la información con relación a este proyecto es cierta.", t)
        self.assertIn("papel membretado", t)

    def test_it_ties_the_benefit_to_the_hard_savings_of_the_savings_template(self):
        t = leer(PLANTILLAS / "carta-finanzas.md")
        self.assertIn("Ahorro duro anual de [calculo-ahorros.md](calculo-ahorros.md)", t)
        self.assertIn("$250,000", t)
        self.assertIn("$500,000", t)

    def test_it_asks_for_at_least_four_months_in_control(self):
        self.assertIn("por lo menos cuatro", leer(PLANTILLAS / "carta-finanzas.md"))

    def test_the_letter_is_addressed_to_the_role_and_no_title_or_name_of_a_person_appears(self):
        t = leer(PLANTILLAS / "carta-finanzas.md")
        self.assertIn("Coordinador académico del programa en Lean Six Sigma, Instituto Tecnológico y de Estudios "
                      "Superiores de Monterrey.", t)
        self.assertIsNone(re.search(r"(M\. en C\.|Dr\.|Dra\.|Ing\.|Lic\.|Mtro\.|Mtra\.)", t))

    def test_it_asks_for_how_the_benefit_was_calculated_and_which_figures_to_report(self):
        t = leer(PLANTILLAS / "carta-finanzas.md")
        self.assertIn("| Cómo se calculó el beneficio | Fórmula, periodo evaluado, supuestos y quién firmó el cálculo |", t)
        self.assertIn("La carta pide Cp y Cpk (corto plazo", t)


class ListaDeEntregables(unittest.TestCase):
    def filas(self):
        t = leer(PLANTILLAS / "lista-entregables.md").split("## 2.")[1].split("## 3.")[0]
        return [[c.strip() for c in l.strip("|").split("|")] for l in t.splitlines()
                if l.startswith("|") and not l.startswith("|---") and "Fase" not in l.split("|")[1]]

    def test_it_has_the_deliverables_of_every_phase(self):
        filas = self.filas()
        self.assertEqual(len(filas), 16)
        self.assertEqual({f[0] for f in filas}, {"Define", "Measure", "Analyze", "Improve", "Control"})

    def test_the_program_minimums_are_in_the_table(self):
        t = leer(PLANTILLAS / "lista-entregables.md")
        for minimo in ("$250,000", "Por lo menos 20 causas", "al menos el 50 % de las X del AMEF", "cuatro meses",
                       "sin ninguna protección", "en español"):
            with self.subTest(minimo=minimo):
                self.assertIn(minimo, t)

    def test_it_asks_for_period_and_frequency_and_the_signed_enterado(self):
        t = leer(PLANTILLAS / "lista-entregables.md")
        self.assertIn("el periodo que abarcan los datos y su frecuencia", t)
        self.assertIn("Fecha de enterado", t)


class Enlaces(unittest.TestCase):
    def test_the_report_and_the_closing_record_link_to_both_templates(self):
        for nombre in ("reporte-final.md", "acta-cierre-entrega.md"):
            with self.subTest(plantilla=nombre):
                t = leer(PLANTILLAS / nombre)
                self.assertIn("](carta-finanzas.md)", t)
                self.assertIn("](lista-entregables.md)", t)

    def test_both_templates_carry_the_link_note(self):
        for nombre in ("carta-finanzas.md", "lista-entregables.md"):
            t = leer(PLANTILLAS / nombre)
            self.assertIn("Los enlaces a otras plantillas valen dentro de `plantillas/`", t)
            self.assertIn("proyectos/README.md", t)

    def test_the_naming_table_lists_both(self):
        t = leer(RAIZ / "proyectos" / "README.md")
        self.assertIn("| `carta-finanzas.md` | `c5-carta-finanzas.md` |", t)
        self.assertIn("| `lista-entregables.md` | `c6-lista-entregables.md` |", t)


@unittest.skipUnless((ENTREGABLES / "c5-carta-finanzas.md").is_file(), "the practice export removes the example")
class Ejemplo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = lambda n: str(CARPETA / "datos" / n)
        cls.inicial = script("capacidad", d("linea-base.csv"), "--col", "Peso_g", "--lie", "11.6", "--lse", "12.4")
        cls.final = script("capacidad", d("control.csv"), "--col", "Peso_g", "--lie", "11.6", "--lse", "12.4")
        cls.sigma0 = script("sigma", "--defectos", "5520", "--unidades", "138000")
        cls.sigma1 = script("sigma", "--defectos", "23", "--unidades", "46000")
        cls.carta = leer(ENTREGABLES / "c5-carta-finanzas.md")
        cls.lista = leer(ENTREGABLES / "c6-lista-entregables.md")

    def test_both_say_they_are_invented(self):
        self.assertIn("inventado", self.carta.lower())
        self.assertIn("inventado", self.lista.lower())

    def test_the_figures_are_the_ones_the_script_gives(self):
        c0, c1 = self.inicial["corto_plazo"], self.final["corto_plazo"]
        for cifra in (f"Cp {c0['Cp']:.4f}", f"Cpk {c0['Cpk']:.4f}", f"Cp {c1['Cp']:.4f}", f"Cpk {c1['Cpk']:.4f}",
                      f"DPMO {self.sigma0['DPMO']:,.0f}".replace(",", " "), f"DPMO {self.sigma1['DPMO']:,.0f}",
                      f"nivel sigma {self.sigma0['nivel_sigma_corto_plazo (Z+1.5)']:.2f}",
                      f"nivel sigma {self.sigma1['nivel_sigma_corto_plazo (Z+1.5)']:.2f}"):
            with self.subTest(cifra=cifra):
                self.assertIn(cifra, self.carta)

    def test_the_benefit_is_the_hard_saving_of_the_savings_example_and_is_below_the_minimum(self):
        ahorros = leer(ENTREGABLES / "c2-calculo-ahorros.md")
        self.assertIn("91 245 MXN", ahorros)
        self.assertIn("91 245 MXN", self.carta)
        self.assertAlmostEqual((0.04 - 23 / 46000) * 550000 * 4.20, 91245, delta=1)
        self.assertLess(91245, 250000)
        self.assertIn("[ ] El beneficio llega al mínimo del programa", self.carta)
        self.assertIn("[ ] Los meses bajo control son al menos cuatro", self.carta)

    def test_the_letter_reports_short_term_figures_and_says_the_report_uses_long_term_ones(self):
        self.assertIn("La carta usa Cp y Cpk de corto plazo", self.carta)
        self.assertIn(f"Ppk de largo plazo ({self.inicial['largo_plazo']['Ppk']} antes y "
                      f"{self.final['largo_plazo']['Ppk']} después)", self.carta)
        self.assertIn("Cómo se calculó el beneficio | (4.0 % menos 0.05 %) × 550 000 piezas × 4.20 MXN", self.carta)

    def test_the_dates_match_the_charter(self):
        charter = leer(ENTREGABLES / "d1-charter.md")
        self.assertIn("2026-01-19", charter)
        self.assertIn("2026-01-19 al 2026-08-14", self.carta)
        self.assertIn("| Control / Verify | 2026-07-31 | 2026-08-14 |", charter)

    def test_every_link_of_the_list_points_to_a_file_that_exists(self):
        destinos = [d for d in re.findall(r"\]\(([^)#\s]+)", self.lista) if not re.match(r"[a-z]+:", d)]
        self.assertGreaterEqual(len(destinos), 12)
        for d in destinos:
            with self.subTest(destino=d):
                self.assertTrue((ENTREGABLES / d).resolve().exists())

    def test_the_list_says_what_the_example_does_not_cover(self):
        self.assertIn("el ejemplo usa un piloto y no un DOE", self.lista)
        self.assertIn("hay datos de un solo mes", self.lista)

    def test_the_example_is_listed_in_the_state_and_linked_from_the_report_and_the_record(self):
        estado = leer(CARPETA / "estado.md")
        for nombre in ("c5-carta-finanzas.md", "c6-lista-entregables.md"):
            self.assertIn(f"`entregables/{nombre}`", estado)
            self.assertIn(f"]({nombre})", leer(ENTREGABLES / "c3-reporte-final.md"))
            self.assertIn(f"]({nombre})", leer(ENTREGABLES / "c4-acta-cierre-entrega.md"))


if __name__ == "__main__":
    unittest.main()
