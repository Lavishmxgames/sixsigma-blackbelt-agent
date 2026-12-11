"""Tests for section 5 of the final report: verified and not verified causes (issue #131).

Repository files only. The tests of the filled example are in tests/test_ejemplo_plantillas_nuevas.py, which the
practice export deletes, so they do not give hints of the exercise.
"""
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "plantillas" / "reporte-final.md"
COLUMNAS = ["Causa", "Prueba y evidencia del proceso", "Valor p o R²", "Verificada (sí o no)", "Efecto práctico"]


def seccion5(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8").split("## 5.")[1].split("## 6.")[0]


def filas(seccion: str) -> list[list[str]]:
    lineas = [l for l in seccion.splitlines() if l.startswith("|")]
    return [[c.strip() for c in l.strip("|").split("|")] for l in lineas]


class PlantillaSeccion5(unittest.TestCase):
    def test_the_title_names_both_kinds_of_cause(self):
        self.assertTrue(seccion5(PLANTILLA).startswith(" Causas raíz: verificadas y no verificadas"))

    def test_the_table_has_the_five_columns(self):
        self.assertEqual(filas(seccion5(PLANTILLA))[0], COLUMNAS)

    def test_it_says_when_a_cause_counts_as_verified_and_what_to_do_with_the_others(self):
        s = seccion5(PLANTILLA)
        self.assertIn('Verificada es "Sí" solo si hay una prueba con datos que rechaza H0', s)
        self.assertIn("Una correlación o regresión sola no basta: agrega el experimento, el piloto o la evidencia del proceso", s)
        self.assertIn("la causa se aceptó por opinión o no se estudió", s)
        self.assertIn("no se borra", s)
        self.assertIn("reglas 4 y 5 del rol y criterio I1", s)

    def test_the_example_row_of_the_template_has_process_evidence_besides_the_regression(self):
        fila = next(l for l in seccion5(PLANTILLA).splitlines() if l.startswith("* Ejemplo"))
        self.assertIn("regresión", fila)
        self.assertIn("piloto", fila)


if __name__ == "__main__":
    unittest.main()
