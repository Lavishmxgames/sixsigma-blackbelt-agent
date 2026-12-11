"""Tests for the support roles in the charter team table (issue #126). Repository files only."""
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CHARTER = RAIZ / "plantillas" / "project-charter.md"
RACI = RAIZ / "plantillas" / "raci-comunicacion.md"
EJEMPLO = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas" / "entregables" / "d1-charter.md"


def equipo(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8").split("## Equipo")[1].split("\n## ")[0]


class RolesDeApoyo(unittest.TestCase):
    def test_the_charter_says_black_belt_and_finance_go_in_the_team_table(self):
        e = equipo(CHARTER)
        self.assertIn("Black Belt y Finanzas", e)
        self.assertIn("columna del RACI", e)
        self.assertIn("| Nombre | Rol | % dedicación |", e)

    def test_the_raci_says_the_same(self):
        self.assertIn("también el Black Belt y Finanzas, en la tabla de equipo", RACI.read_text(encoding="utf-8"))

    @unittest.skipUnless(EJEMPLO.is_file(), "the practice export removes the example")
    def test_the_example_has_both_roles_in_its_team_table(self):
        e = equipo(EJEMPLO)
        self.assertIn("Black Belt", e)
        self.assertIn("Finanzas", e)


if __name__ == "__main__":
    unittest.main()
