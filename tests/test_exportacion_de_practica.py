"""Guard for the practice export (issue #157, step 5 of proyectos/ejemplo-dmaic/LEEME.md).

The export deletes proyectos/ejemplo-plantillas-nuevas and tests/test_ejemplo_plantillas_nuevas.py. Any other
test that reads that folder must skip when it is missing, or the suite fails in the exported copy for reasons that
are not the practitioner's. A test that builds a path to the folder without a skip fails here.
"""
import re
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
RAIZ = TESTS.parent
BORRADOS_POR_LA_EXPORTACION = {"test_ejemplo_plantillas_nuevas.py", "test_ejemplo_dmaic.py"}
RUTA_AL_EJEMPLO = re.compile(r"""["']ejemplo-plantillas-nuevas["']""")
SALTO = re.compile(r"skipUnless|skipIf|skipTest")


class ExportacionDePractica(unittest.TestCase):
    def test_every_test_that_reads_the_example_folder_skips_when_it_is_missing(self):
        lectores = 0
        for ruta in sorted(TESTS.glob("test_*.py")):
            if ruta.name in BORRADOS_POR_LA_EXPORTACION or ruta.name == Path(__file__).name:
                continue
            texto = ruta.read_text(encoding="utf-8")
            if RUTA_AL_EJEMPLO.search(texto):
                lectores += 1
                with self.subTest(archivo=ruta.name):
                    self.assertRegex(texto, SALTO, "lee ejemplo-plantillas-nuevas sin saltarse si no existe")
        self.assertGreaterEqual(lectores, 2)

    def test_the_guard_catches_a_reader_without_a_skip(self):
        malo = 'EJEMPLO = RAIZ / "proyectos" / "ejemplo-plantillas-nuevas"\n'
        bueno = malo + '@unittest.skipUnless(EJEMPLO.is_dir(), "x")\n'
        self.assertTrue(RUTA_AL_EJEMPLO.search(malo) and not SALTO.search(malo))
        self.assertTrue(RUTA_AL_EJEMPLO.search(bueno) and SALTO.search(bueno))

    def test_the_list_of_deleted_tests_matches_the_practice_steps(self):
        leeme = (RAIZ / "proyectos" / "ejemplo-dmaic" / "LEEME.md")
        if not leeme.is_file():
            self.skipTest("the practice export deletes proyectos/ejemplo-dmaic/LEEME.md")
        texto = leeme.read_text(encoding="utf-8")
        for nombre in BORRADOS_POR_LA_EXPORTACION:
            self.assertIn(f"tests/{nombre}", texto)


if __name__ == "__main__":
    unittest.main()
