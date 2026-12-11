"""Test for the 2 proportion line of the pilot plan template (issue #127).

The template must name the prueba-proporciones command, and the command line it shows must run on invented data.
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLAN = RAIZ / "plantillas" / "plan-de-piloto.md"
SCRIPT = RAIZ / "herramientas" / "sixsigma_stats.py"


class PlanDePilotoProporciones(unittest.TestCase):
    def linea(self) -> str:
        texto = PLAN.read_text(encoding="utf-8")
        return next(l for l in texto.splitlines() if l.startswith("* Dos proporciones"))

    def test_it_names_the_proportion_test_and_not_chi2(self):
        linea = self.linea()
        self.assertIn("prueba-proporciones", linea)
        self.assertNotIn("no tiene una prueba de 2 proporciones", linea)
        self.assertNotIn("chi2", linea)

    def test_it_only_offers_the_methods_that_exist_for_two_proportions(self):
        texto = PLAN.read_text(encoding="utf-8")
        bloque = texto[texto.index("* Dos proporciones"):texto.index("* Más de dos grupos")]
        self.assertIn("aproximación normal", bloque)
        self.assertIn("exacta de Fisher", bloque)
        self.assertNotIn("Fisher y la exacta", bloque)

    def test_the_command_in_the_template_runs(self):
        comando = re.search(r"`(prueba-proporciones [^`]+)`", self.linea()).group(1).split()
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "datos").mkdir()
            filas = ["Etapa,Resultado"]
            filas += ["Antes,Defectuoso"] * 12 + ["Antes,Bueno"] * 28
            filas += ["Despues,Defectuoso"] * 4 + ["Despues,Bueno"] * 36
            (Path(d) / "datos" / "piloto.csv").write_text("\n".join(filas) + "\n", encoding="utf-8")
            r = subprocess.run([sys.executable, str(SCRIPT)] + comando, cwd=d, capture_output=True,
                               text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("prueba de 2 proporciones", r.stdout)
        self.assertIn("Antes", r.stdout)


if __name__ == "__main__":
    unittest.main()
