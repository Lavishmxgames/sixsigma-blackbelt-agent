"""Guard for the practice export (issue #157, step 5 of proyectos/ejemplo-dmaic/LEEME.md).

The export deletes proyectos/ejemplo-plantillas-nuevas, tests/test_ejemplo_*.py, the LEEME and the data generator,
and it has no .git. Looking for a skip in the text of a test file is not enough: a new method without a skip in a
file that already has one would pass and fail in the export. So this test does what the export does: it copies the
repository to a temporary folder without those paths and runs there every test that mentions the folder.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
RAIZ = TESTS.parent
BORRADOS = ("proyectos/ejemplo-plantillas-nuevas", "proyectos/ejemplo-dmaic/LEEME.md",
            "proyectos/ejemplo-dmaic/datos/generar_datos.py", "tests/test_ejemplo_dmaic.py",
            "tests/test_ejemplo_plantillas_nuevas.py", "docs/work-batches.md", "docs/work-batches.es.md",
            ".claude/agents/principal-qa.md")
PROYECTOS_QUE_SE_COPIAN = ("_plantilla-proyecto", "ejemplo-dmaic")
NUNCA_SE_COPIA = (".git", ".venv", "__pycache__", "node_modules")
MENCIONA_EL_EJEMPLO = re.compile(r"ejemplo-plantillas-nuevas|ejemplo_plantillas_nuevas|ejemplo-dmaic")


def _ignorar(carpeta: str, nombres: list[str]) -> list[str]:
    """Never copy .git or .venv, and never copy a real project of proyectos/ (Git ignores them: ADR 0003)."""
    ignorados = [n for n in nombres if n in NUNCA_SE_COPIA]
    if Path(carpeta) == RAIZ / "proyectos":
        ignorados += [n for n in nombres if (RAIZ / "proyectos" / n).is_dir() and n not in PROYECTOS_QUE_SE_COPIAN]
    return ignorados


def exportar(destino: Path) -> None:
    """Copy the repository like step 5 does: no .git, no .venv, and without the deleted files."""
    shutil.copytree(RAIZ, destino, ignore=_ignorar, dirs_exist_ok=True)
    for ruta in BORRADOS:
        objetivo = destino / ruta
        if objetivo.is_dir():
            shutil.rmtree(objetivo)
        elif objetivo.exists():
            objetivo.unlink()
    for extra in destino.glob("tests/test_ejemplo_*.py"):
        extra.unlink()


def correr(destino: Path, modulos: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "unittest", *modulos], cwd=destino / "tests", capture_output=True,
                          text=True, encoding="utf-8")


def modulos_que_mencionan_el_ejemplo(destino: Path) -> list[str]:
    nombres = []
    for ruta in sorted((destino / "tests").glob("test_*.py")):
        if ruta.name != Path(__file__).name and MENCIONA_EL_EJEMPLO.search(ruta.read_text(encoding="utf-8")):
            nombres.append(ruta.stem)
    return nombres


class ExportacionDePractica(unittest.TestCase):
    def test_the_tests_that_mention_the_example_pass_in_the_export(self):
        with tempfile.TemporaryDirectory() as d:
            destino = Path(d) / "copia"
            exportar(destino)
            self.assertFalse((destino / "proyectos" / "ejemplo-plantillas-nuevas").exists())
            self.assertFalse((destino / ".git").exists())
            modulos = modulos_que_mencionan_el_ejemplo(destino)
            self.assertGreaterEqual(len(modulos), 3)
            r = correr(destino, modulos)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])

    def test_a_new_method_without_a_skip_in_a_file_that_has_one_fails_in_the_export(self):
        trampa = (
            "import unittest\nfrom pathlib import Path\n\n"
            "RAIZ = Path(__file__).resolve().parent.parent\n\n\n"
            "class Trampa(unittest.TestCase):\n"
            "    @unittest.skipUnless((RAIZ / 'proyectos' / 'ejemplo-plantillas-nuevas').is_dir(), 'x')\n"
            "    def test_guarded(self):\n        pass\n\n"
            "    def test_unguarded(self):\n"
            "        (RAIZ / 'proyectos' / 'ejemplo-plantillas-nuevas' / 'estado.md').read_text()\n")
        with tempfile.TemporaryDirectory() as d:
            destino = Path(d) / "copia"
            exportar(destino)
            (destino / "tests" / "test_trampa.py").write_text(trampa, encoding="utf-8")
            r = correr(destino, ["test_trampa"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("test_unguarded", r.stderr)

    def test_the_deleted_files_match_the_practice_steps(self):
        leeme = RAIZ / "proyectos" / "ejemplo-dmaic" / "LEEME.md"
        if not leeme.is_file():
            self.skipTest("the practice export deletes proyectos/ejemplo-dmaic/LEEME.md")
        texto = leeme.read_text(encoding="utf-8")
        for ruta in BORRADOS:
            self.assertIn(ruta.rsplit("/", 1)[-1], texto)


if __name__ == "__main__":
    unittest.main()
