"""Data files must stay out of Git in every folder (issue #73). Only paths are checked, no data."""
import os
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def git(*args, entrada=None):
    return subprocess.run(["git", "-C", str(RAIZ), "-c", f"core.excludesFile={os.devnull}", *args], input=entrada, capture_output=True, text=True)


def ignorado(ruta):
    r = git("check-ignore", "--no-index", "-q", ruta)
    if r.returncode not in (0, 1):
        raise RuntimeError(r.stderr)
    return r.returncode == 0


@unittest.skipUnless((RAIZ / ".git").exists(), "not a Git clone")
class TestArchivosDeDatos(unittest.TestCase):
    def test_se_ignoran_fuera_de_proyectos(self):
        for carpeta in ("", "docs/", "herramientas/", "conocimiento/", "tests/"):
            for nombre in ("base.csv", "base.CSV", "base.tsv", "base.xls", "base.xlsx", "Base.XLSX",
                           "base.xlsm", "base.xlsb", "base.ods",
                           "base.fods", "base.xlt", "base.xltx", "base.xlam", "base.mpx", "base.MPX", "base.mpj",
                           "base.MPJ", "base.mwx", "base.MWX", "base.mtw", "base.MTW"):
                with self.subTest(ruta=carpeta + nombre):
                    self.assertTrue(ignorado(carpeta + nombre))

    def test_se_ignora_todo_en_un_proyecto_real(self):
        for nombre in ("estado.md", "datos/base.csv", "datos/base.xlsx", "entregables/a1-amef.csv"):
            with self.subTest(nombre=nombre):
                self.assertTrue(ignorado("proyectos/2026-inventado/" + nombre))

    def test_excel_tampoco_entra_en_carpetas_versionadas(self):
        for carpeta in ("plantillas", "proyectos/_plantilla-proyecto/datos", "proyectos/ejemplo-dmaic/datos", "tests/datos"):
            with self.subTest(carpeta=carpeta):
                self.assertTrue(ignorado(carpeta + "/base.xlsx"))

    def test_un_csv_nuevo_se_ignora_en_las_carpetas_versionadas(self):
        for ruta in ("plantillas/real.csv", "proyectos/_plantilla-proyecto/datos/real.csv",
                     "proyectos/ejemplo-dmaic/datos/real.csv",
                     "proyectos/ejemplo-plantillas-nuevas/entregables/real.csv", "tests/datos/verificacion/real.csv"):
            with self.subTest(ruta=ruta):
                self.assertTrue(ignorado(ruta))

    def test_ningun_archivo_versionado_queda_ignorado(self):
        r = git("ls-files", "-ci", "--exclude-standard")
        self.assertEqual(0, r.returncode, r.stderr)
        self.assertEqual("", r.stdout)


if __name__ == "__main__":
    unittest.main()
