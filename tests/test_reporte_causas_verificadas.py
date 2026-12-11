"""Tests for section 5 of the final report: verified and not verified causes (issue #131).

Repository files only. The tests that read the example folder skip when the practice export deletes it.
"""
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "plantillas" / "reporte-final.md"
EJEMPLO = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas" / "entregables" / "c3-reporte-final.md"
COLUMNAS = ["Causa", "Prueba", "Valor p o R²", "Verificada (sí o no)", "Efecto práctico"]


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
        self.assertIn('Verificada es "Sí" solo si hay una prueba con datos', s)
        self.assertIn("la prueba no concluye o la causa se aceptó por opinión", s)
        self.assertIn("no se borra", s)
        self.assertIn("regla 4 del rol y criterio I1", s)


class EjemploSeccion5(unittest.TestCase):
    @unittest.skipUnless(EJEMPLO.is_file(), "the practice export deletes proyectos/ejemplo-plantillas-nuevas")
    def test_the_example_follows_the_template_table(self):
        tabla = filas(seccion5(EJEMPLO))
        self.assertEqual(tabla[0], COLUMNAS)
        datos = tabla[2:]
        self.assertGreaterEqual(len(datos), 2)
        for fila in datos:
            with self.subTest(causa=fila[0]):
                self.assertEqual(len(fila), 5)
                self.assertRegex(fila[3], r"^(Sí|No)\b")
                self.assertTrue(all(fila))

    @unittest.skipUnless(EJEMPLO.is_file(), "the practice export deletes proyectos/ejemplo-plantillas-nuevas")
    def test_the_example_has_one_verified_and_one_not_verified_cause_with_its_reason(self):
        datos = filas(seccion5(EJEMPLO))[2:]
        veredictos = {f[0]: f[3] for f in datos}
        self.assertEqual(sum(v.startswith("Sí") for v in veredictos.values()), 1)
        no = [v for v in veredictos.values() if v.startswith("No")]
        self.assertEqual(len(no), 1)
        self.assertIn("opinión", no[0])

    @unittest.skipUnless(EJEMPLO.is_file(), "the practice export deletes proyectos/ejemplo-plantillas-nuevas")
    def test_the_not_verified_cause_is_not_used_to_justify_the_solution(self):
        texto = EJEMPLO.read_text(encoding="utf-8")
        s6 = texto.split("## 6.")[1].split("## 7.")[0]
        self.assertIn("no se le atribuye la mejora", s6)


if __name__ == "__main__":
    unittest.main()
