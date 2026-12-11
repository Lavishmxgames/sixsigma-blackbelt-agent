"""Tests for the note about links in the templates and the naming table (issue #125).

The templates link to each other by their short name, which only works inside plantillas/. Each template
that has such a link says so and points to the naming table of proyectos/README.md. The table lists real
templates, and the names it gives exist in the example folder. No data, only repository files.
"""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLAS = RAIZ / "plantillas"
README = RAIZ / "proyectos" / "README.md"
NUEVO = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas"
ENLACE = re.compile(r"\]\(([^)#\s]+)\)")


def enlaces_a_plantillas(ruta: Path) -> list[str]:
    return [d for d in ENLACE.findall(ruta.read_text(encoding="utf-8"))
            if not re.match(r"[a-z]+:", d) and not d.startswith("..") and (PLANTILLAS / d).exists()]


class NotaDeEnlaces(unittest.TestCase):
    def test_every_template_that_links_to_another_has_the_note(self):
        con_enlaces = [p for p in sorted(PLANTILLAS.glob("*.md")) if enlaces_a_plantillas(p)]
        self.assertGreaterEqual(len(con_enlaces), 3)
        for ruta in con_enlaces:
            with self.subTest(plantilla=ruta.name):
                texto = ruta.read_text(encoding="utf-8")
                self.assertIn("Los enlaces a otras plantillas valen dentro de `plantillas/`", texto)
                self.assertIn("proyectos/README.md", texto)

    def test_the_link_to_the_readme_in_a_visible_note_resolves(self):
        for ruta in PLANTILLAS.glob("*.md"):
            for destino in ENLACE.findall(ruta.read_text(encoding="utf-8")):
                if destino.startswith(".."):
                    with self.subTest(plantilla=ruta.name):
                        self.assertTrue((ruta.parent / destino).resolve().exists())

    def test_links_between_templates_point_to_existing_templates(self):
        for ruta in sorted(PLANTILLAS.glob("*.md")):
            for destino in ENLACE.findall(ruta.read_text(encoding="utf-8")):
                if re.match(r"[a-z]+:", destino) or destino.startswith(".."):
                    continue
                with self.subTest(plantilla=ruta.name, enlace=destino):
                    self.assertTrue((PLANTILLAS / destino).exists())


class TablaDeNombres(unittest.TestCase):
    def filas(self):
        texto = README.read_text(encoding="utf-8")
        seccion = texto.split("## Nombres de los entregables")[1].split("\n## ")[0]
        return re.findall(r"^\| `([^`]+)` \| `([^`]+)` \|$", seccion, flags=re.MULTILINE)

    def test_the_table_exists_and_has_the_chain_of_templates(self):
        nombres = dict(self.filas())
        for plantilla in ("project-charter.md", "raci-comunicacion.md", "plan-de-piloto.md", "plan-de-control.md",
                          "calculo-ahorros.md", "reporte-final.md", "sipoc.md"):
            self.assertIn(plantilla, nombres)

    def test_every_template_in_the_table_exists(self):
        for plantilla, _ in self.filas():
            with self.subTest(plantilla=plantilla):
                self.assertTrue((PLANTILLAS / plantilla).is_file())

    @unittest.skipUnless(NUEVO.is_dir(), "the practice export deletes proyectos/ejemplo-plantillas-nuevas")
    def test_the_names_exist_in_an_example_folder(self):
        ejemplos = [NUEVO / "entregables",
                    RAIZ / "proyectos" / "ejemplo-dmaic" / "entregables"]
        for plantilla, nombre in self.filas():
            with self.subTest(nombre=nombre):
                self.assertTrue(any((e / nombre).is_file() for e in ejemplos))

    def test_names_start_with_the_phase_letter_and_a_number(self):
        for _, nombre in self.filas():
            self.assertRegex(nombre, r"^[dmaic]\d-")

    def test_the_worked_example_of_the_rename_is_in_the_readme(self):
        self.assertIn("[c1-plan-de-control.md](c1-plan-de-control.md)", README.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
