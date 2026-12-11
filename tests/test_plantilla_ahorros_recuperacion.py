"""Tests for the payback period of the savings template (issue #130). Repository files and invented numbers only."""
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "plantillas" / "calculo-ahorros.md"
EJEMPLO = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas" / "entregables" / "c2-calculo-ahorros.md"


def resumen(ruta: Path) -> str:
    texto = ruta.read_text(encoding="utf-8")
    return texto.split("## Resumen")[1].split("## Supuestos")[0]


class PeriodoDeRecuperacion(unittest.TestCase):
    def test_the_summary_has_the_payback_field_after_the_first_year_net(self):
        r = resumen(PLANTILLA)
        self.assertIn("* Periodo de recuperación (meses):", r)
        self.assertLess(r.index("Beneficio neto duro del primer año"), r.index("Periodo de recuperación"))

    def test_the_template_says_a_negative_first_year_is_not_necessarily_an_error(self):
        self.assertIn("Un neto negativo en el primer año no es necesariamente un error", resumen(PLANTILLA))

    def test_the_template_gives_the_formula_and_the_case_with_no_payback(self):
        r = resumen(PLANTILLA)
        self.assertIn("costo único ÷ (ahorro duro anual menos costos recurrentes anuales) × 12", r)
        self.assertIn("no se recupera", r)
        self.assertIn("igual o menor que los costos recurrentes", r)

    def test_the_template_has_a_hint_for_the_assumption_about_how_long_the_result_holds(self):
        texto = PLANTILLA.read_text(encoding="utf-8")
        self.assertIn("cuánto tiempo crees que se mantiene el resultado", texto.split("## Supuestos")[1])

    @unittest.skipUnless(EJEMPLO.is_file(), "the practice export removes the example")
    @unittest.skipUnless(EJEMPLO.parent.is_dir(), "the practice export deletes proyectos/ejemplo-plantillas-nuevas")
    def test_the_example_fills_the_field_with_the_same_numbers_as_the_formula(self):
        r = resumen(EJEMPLO)
        self.assertIn("* Periodo de recuperación (meses): 15.8", r)
        self.assertAlmostEqual((3 * 38000 + 6000) / 91245 * 12, 15.8, places=1)
        self.assertIn("No es un error", r)


if __name__ == "__main__":
    unittest.main()
