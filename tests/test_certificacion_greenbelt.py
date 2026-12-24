"""Every requirement of the certification program has a phase, a review criterion and a status (issue #168)."""
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARCHIVO = "certificacion-greenbelt.md"


def leer(ruta):
    return (RAIZ / ruta).read_text(encoding="utf-8")


def requisitos():
    filas = []
    for linea in leer("conocimiento/" + ARCHIVO).splitlines():
        if re.match(r"\| P\d+ \|", linea):
            filas.append([c.strip() for c in linea.strip("|").split("|")])
    return filas


class TestRequisitos(unittest.TestCase):
    def test_numerados_sin_huecos(self):
        ids = [f[0] for f in requisitos()]
        self.assertTrue(ids)
        self.assertEqual([f"P{n}" for n in range(1, len(ids) + 1)], ids)

    def test_cada_uno_tiene_fase_criterio_y_estado(self):
        for fila in requisitos():
            with self.subTest(requisito=fila[0]):
                self.assertEqual(5, len(fila))
                _, fases, texto, criterio, estado = fila
                self.assertTrue(set(fases.split(", ")) <= {"D", "M", "A", "I", "C"})
                self.assertTrue(texto)
                self.assertTrue(criterio)
                self.assertIn(estado, ("Por confirmar", "Confirmado"))


class TestEnlaces(unittest.TestCase):
    def test_los_criterios_y_los_skills_lo_leen(self):
        for ruta in ("conocimiento/dmaic-checklist.md", "conocimiento/dmadv-checklist.md",
                     "conocimiento/rubrica-auditoria.md", ".claude/skills/revision-tollgate/SKILL.md",
                     ".claude/skills/auditoria-proyecto/SKILL.md"):
            with self.subTest(ruta=ruta):
                self.assertIn(ARCHIVO, leer(ruta))


if __name__ == "__main__":
    unittest.main()
