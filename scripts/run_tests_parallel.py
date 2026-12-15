"""Runs the test files of tests/ in parallel, one `unittest` process per file, standard library only.

Most tests start a subprocess of herramientas/sixsigma_stats.py and import scipy again, so the
suite is bound by process start-up, not by the tests themselves. Running the files side by side
uses every core. Each file runs exactly as CI runs it (`unittest discover -s tests`, same start
directory and same pattern), so a test cannot pass here and fail there because of the path.

Usage: python scripts/run_tests_parallel.py [-j N] [-p PATTERN]
Exit code: 0 when every file passes, 1 otherwise (also when a file runs no test).
"""
import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TESTS = RAIZ / "tests"
# One BLAS thread per process: with N processes on N cores, the default of N threads each only
# oversubscribes the machine (measured on 8 cores: 197 s with one thread, 235 s with the defaults).
ENTORNO = {**os.environ, **{v: os.environ.get(v, "1") for v in
                            ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
RAN = re.compile(r"^Ran (\d+) tests? in", re.MULTILINE)


def archivos(patron: str) -> list[Path]:
    """Test files that `unittest discover -s tests -p PATTERN` would load, largest first.

    Largest first is the classic longest-processing-time rule: the slow files start early, so no
    worker is left alone with a big file at the end. File size is a cheap proxy for run time.
    """
    return sorted(TESTS.glob(patron), key=lambda p: (-p.stat().st_size, p.name))


def correr(ruta: Path) -> tuple[Path, int, int, float, str]:
    """Run one file. Return (file, exit code, tests run, seconds, combined output)."""
    inicio = time.monotonic()
    p = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", ruta.name],
                       cwd=RAIZ, env=ENTORNO, capture_output=True, encoding="utf-8", errors="replace")
    salida = p.stdout + p.stderr
    m = RAN.search(salida)
    return ruta, p.returncode, int(m.group(1)) if m else 0, time.monotonic() - inicio, salida


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 1, help="parallel processes")
    ap.add_argument("-p", "--pattern", default="test*.py", help="file pattern, as in unittest discover")
    args = ap.parse_args(argv)

    lista = archivos(args.pattern)
    if not lista:
        print(f"No test files match '{args.pattern}' in {TESTS}")
        return 1
    inicio = time.monotonic()
    fallos: list[str] = []
    total = 0
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for ruta, codigo, n, seg, salida in pool.map(correr, lista):
            total += n
            estado = "ok" if codigo == 0 and n > 0 else "FAIL"
            print(f"{estado:4} {ruta.name} ({n} tests, {seg:.1f} s)", flush=True)
            if estado == "FAIL":
                fallos.append(ruta.name)
                print(salida if n else f"{salida}\nNo test ran in {ruta.name}.", flush=True)
    seg = time.monotonic() - inicio
    print(f"\nRan {total} tests in {len(lista)} files in {seg:.1f}s with {args.jobs} processes")
    if fallos:
        print(f"FAILED: {', '.join(fallos)}")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
