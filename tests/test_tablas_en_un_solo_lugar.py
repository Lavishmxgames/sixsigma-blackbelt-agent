"""Tests for the single home of the training table and the results (issue #129). Repository files only."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
P = RAIZ / "plantillas"
E = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas" / "entregables"
ENCABEZADO_CAPACITACION = "| Persona o rol | Tema | Fecha |"


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


class TablaDeCapacitacion(unittest.TestCase):
    def test_templates_have_the_training_table_only_in_the_control_plan(self):
        self.assertIn("| Persona | Tema | Fecha |", leer(P / "plan-de-control.md"))
        for nombre in ("plan-de-piloto.md", "reporte-final.md"):
            with self.subTest(plantilla=nombre):
                texto = leer(P / nombre)
                self.assertNotIn(ENCABEZADO_CAPACITACION, texto)
                self.assertNotIn("| Persona | Tema | Fecha |", texto)

    def test_the_pilot_plan_points_to_the_control_plan(self):
        piloto = leer(P / "plan-de-piloto.md").split("### Capacitación")[1].split("###")[0]
        self.assertIn("](plan-de-control.md)", piloto)

    def test_the_control_plan_says_it_is_the_only_place(self):
        self.assertIn("Único lugar de la tabla de capacitación", leer(P / "plan-de-control.md"))

    @unittest.skipUnless(E.is_dir(), "the practice export removes the example")
    def test_the_example_has_the_training_table_only_in_the_control_plan(self):
        filas = [l for l in leer(E / "c1-plan-de-control.md").split("## Entrenamiento")[1].splitlines() if l.startswith("| ") and "Persona" not in l and "---" not in l]
        self.assertGreaterEqual(len(filas), 4)
        for nombre in ("i1-plan-de-piloto.md", "c3-reporte-final.md"):
            with self.subTest(archivo=nombre):
                texto = leer(E / nombre)
                self.assertNotIn("| Persona", texto)
                for fila in filas:
                    self.assertNotIn(fila.split("|")[1].strip(), texto)
        self.assertIn("](c1-plan-de-control.md)", leer(E / "i1-plan-de-piloto.md").split("### Capacitación")[1])


class ResultadosYCarta(unittest.TestCase):
    def test_the_final_report_says_not_to_repeat_results_and_chart_limits(self):
        r = leer(P / "reporte-final.md")
        self.assertIn("No repitas el detalle del piloto", r.split("## 7.")[1].split("## 8.")[0])
        self.assertIn("](plan-de-piloto.md)", r.split("## 7.")[1].split("## 8.")[0])
        self.assertIn("la métrica de la meta antes y después", r.split("## 7.")[1].split("## 8.")[0])
        nueve = r.split("## 9.")[1].split("## 10.")[0]
        self.assertIn("No copies los límites de la carta", nueve)
        self.assertIn("no copies la tabla", nueve)

    @unittest.skipUnless(E.is_dir(), "the practice export removes the example")
    def test_the_example_keeps_the_chart_limits_only_in_the_control_plan(self):
        plan = leer(E / "c1-plan-de-control.md")
        final = leer(E / "c3-reporte-final.md")
        for limite in ("12.2333", "11.8038", "0.0807", "0.2637"):
            self.assertIn(limite, plan)
            self.assertNotIn(limite, final)


if __name__ == "__main__":
    unittest.main()
