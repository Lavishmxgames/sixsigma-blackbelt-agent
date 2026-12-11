"""Tests for the closing and handover template (issue #132, C6 of the Control checklist).

Only repository files and invented text: no project data.
"""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "plantillas" / "acta-cierre-entrega.md"
REPORTE = RAIZ / "plantillas" / "reporte-final.md"
README = RAIZ / "proyectos" / "README.md"
EJEMPLO = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas" / "entregables"


class ActaDeCierre(unittest.TestCase):
    def test_the_template_has_the_five_parts_of_the_issue(self):
        texto = PLANTILLA.read_text(encoding="utf-8")
        for parte in ("Quién entrega y quién recibe", "Qué se entrega", "Control a partir de hoy",
                      "Pendientes que se entregan abiertos", "Firmas"):
            self.assertIn(parte, texto)
        self.assertIn("plan de control", texto.lower())
        self.assertIn("Fecha desde la que el dueño del proceso lleva el plan de control", texto)

    def test_the_template_has_the_note_about_links(self):
        texto = PLANTILLA.read_text(encoding="utf-8")
        self.assertIn("Los enlaces a otras plantillas valen dentro de `plantillas/`", texto)

    def test_the_final_report_links_to_it(self):
        self.assertIn("](acta-cierre-entrega.md)", REPORTE.read_text(encoding="utf-8"))

    def test_the_naming_table_lists_it_with_an_existing_example_file(self):
        fila = re.search(r"\| `acta-cierre-entrega.md` \| `([^`]+)` \|", README.read_text(encoding="utf-8"))
        self.assertIsNotNone(fila)
        self.assertTrue((EJEMPLO / fila.group(1)).is_file())

    def test_the_example_is_filled_and_says_its_signatures_are_not_real(self):
        texto = (EJEMPLO / "c4-acta-cierre-entrega.md").read_text(encoding="utf-8")
        self.assertIn("firmas del final son de ejemplo", texto)
        self.assertNotIn("______", texto)
        final = (EJEMPLO / "c3-reporte-final.md").read_text(encoding="utf-8")
        self.assertIn("](c4-acta-cierre-entrega.md)", final)
        self.assertNotIn("pendiente de adjuntar", final)


if __name__ == "__main__":
    unittest.main()
