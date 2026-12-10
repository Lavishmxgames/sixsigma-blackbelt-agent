"""Fails when herramientas/sixsigma_stats.py defines two top-level functions with the same name.

Python keeps the last definition and says nothing, so a merge between two branches can
silently replace a function. See issue #58.
"""
import ast
import unittest
from collections import defaultdict
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "herramientas" / "sixsigma_stats.py"


def nombres_repetidos(codigo: str) -> dict[str, list[int]]:
    """Return {name: [lines]} for every top-level function defined more than once."""
    lineas: dict[str, list[int]] = defaultdict(list)
    for nodo in ast.parse(codigo).body:
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lineas[nodo.name].append(nodo.lineno)
    return {nombre: n for nombre, n in lineas.items() if len(n) > 1}


def mensaje(repetidos: dict[str, list[int]]) -> str:
    detalle = "; ".join(f"'{n}' en las líneas {', '.join(map(str, l))}" for n, l in sorted(repetidos.items()))
    return (f"Funciones repetidas en {SCRIPT.name}: {detalle}. Python usa la última sin avisar: "
            "renombra una de ellas.")


class TestNombresUnicos(unittest.TestCase):
    def test_script_has_no_repeated_function_names(self):
        repetidos = nombres_repetidos(SCRIPT.read_text(encoding="utf-8"))
        self.assertEqual(repetidos, {}, mensaje(repetidos))

    def test_detects_repeated_names_with_their_lines(self):
        codigo = "def etiqueta():\n    pass\n\n\ndef otra():\n    pass\n\n\ndef etiqueta():\n    pass\n"
        self.assertEqual(nombres_repetidos(codigo), {"etiqueta": [1, 9]})

    def test_message_names_the_functions_and_lines(self):
        texto = mensaje({"etiqueta": [1, 9], "otra": [3, 4]})
        self.assertIn("'etiqueta' en las líneas 1, 9", texto)
        self.assertIn("'otra' en las líneas 3, 4", texto)

    def test_methods_and_nested_functions_are_not_counted(self):
        codigo = ("class A:\n    def f(self): pass\n\n\nclass B:\n    def f(self): pass\n\n\n"
                  "def g():\n    def h(): pass\n\n\ndef i():\n    def h(): pass\n")
        self.assertEqual(nombres_repetidos(codigo), {})


if __name__ == "__main__":
    unittest.main()
