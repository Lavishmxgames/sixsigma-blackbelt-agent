"""Runs the test files of tests/ in parallel, one `unittest` process per file, standard library only.

Most tests start a subprocess of herramientas/sixsigma_stats.py and import scipy again, so the
suite is bound by process start-up, not by the tests themselves. Running the files side by side
uses every core. Each file runs exactly as CI runs it (`unittest discover -s tests`, same start
directory and same pattern), so a test cannot pass here and fail there because of the path.

Usage: python scripts/run_tests_parallel.py [-j N] [-p PATTERN] [--timeout SECONDS]
Exit code: 0 when every file passes, 1 otherwise (also when a file runs no test, takes longer than the
timeout, or when there is a test file in a subfolder of tests/, which would never run).
"""
import argparse
import os
import re
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TESTS = RAIZ / "tests"
# One BLAS thread per process: with N processes on N cores, the default of N threads each only
# oversubscribes the machine (measured on 8 cores: 197 s with one thread, 235 s with the defaults).
ENTORNO = {**os.environ, **{v: os.environ.get(v, "1") for v in
                            ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
RAN = re.compile(r"^Ran (\d+) tests? in", re.MULTILINE)
SKIPPED = re.compile(r"^(?:OK|FAILED) \(.*?skipped=(\d+)", re.MULTILINE)
TIEMPO_LIMITE = 600  # seconds per file; the slowest one takes about 2 minutes
ESPERA_FINAL = 10  # seconds to collect the output of a file that was stopped


def archivos(patron: str) -> list[Path]:
    """Test files that `unittest discover -s tests -p PATTERN` would load, largest first.

    Largest first is the classic longest-processing-time rule: the slow files start early, so no
    worker is left alone with a big file at the end. File size is a cheap proxy for run time.
    """
    return sorted(TESTS.glob(patron), key=lambda p: (-p.stat().st_size, p.name))


def en_subcarpetas(patron: str) -> list[Path]:
    """Test files below tests/: the runner and CI only load the files directly in tests/."""
    return sorted(p for p in TESTS.rglob(patron) if p.parent != TESTS)


def detener(p: subprocess.Popen) -> None:
    """Kill the file and the processes its tests started, which would keep the output pipes open."""
    if hasattr(os, "killpg"):
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:  # Windows
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)


class Vivos:
    """The files running now, so an interrupted run can stop them: they are in their own session and do not get
    the Ctrl+C of the terminal, and only the main thread sees KeyboardInterrupt."""

    def __init__(self):
        self.procesos: set[subprocess.Popen] = set()
        self.candado = threading.Lock()
        self.parando = False

    def abrir(self, *args, **kwargs) -> subprocess.Popen | None:
        with self.candado:
            if self.parando:
                return None
            p = subprocess.Popen(*args, **kwargs)
            self.procesos.add(p)
            return p

    def quitar(self, p: subprocess.Popen) -> None:
        with self.candado:
            self.procesos.discard(p)

    def detener_todos(self) -> None:
        with self.candado:
            self.parando = True
            for p in self.procesos:
                detener(p)


def correr(ruta: Path, vivos: Vivos, limite: float = TIEMPO_LIMITE) -> tuple[Path, int, int, float, str]:
    """Run one file. Return (file, exit code, tests run, seconds, combined output)."""
    inicio = time.monotonic()
    p = vivos.abrir([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", ruta.name],
                    cwd=RAIZ, env=ENTORNO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
                    errors="replace", start_new_session=True)
    if p is None:
        return ruta, 1, 0, 0.0, f"{ruta.name} did not start: the run was interrupted."
    try:
        out, err = p.communicate(timeout=limite)
        salida, codigo = out + err, p.returncode
        if codigo < 0:
            salida += f"\n{ruta.name} died with signal {-codigo} (exit code {codigo})."
    except subprocess.TimeoutExpired:
        detener(p)
        try:
            out, err = p.communicate(timeout=ESPERA_FINAL)
        except subprocess.TimeoutExpired:  # a process outside the group still holds the output pipes
            out, err = "", "Its output could not be read: a process it started is still running."
            p.stdout.close()
            p.stderr.close()
            p.wait()
        salida, codigo = f"{out}{err}\n{ruta.name} passed the timeout of {limite:g} s and was stopped.", 1
    finally:
        vivos.quitar(p)
    m = RAN.search(salida)
    return ruta, codigo, int(m.group(1)) if m else 0, time.monotonic() - inicio, salida


# kill, CI cancellation and closing the terminal (SIGHUP, POSIX only) stop the running files too
SENALES = [signal.SIGTERM, *([signal.SIGHUP] if hasattr(signal, "SIGHUP") else [])]


def interrumpir(*_):
    """Handler of SENALES. It ignores any later one, since a closing terminal can send two and the second would
    cut the cleanup short."""
    for s in SENALES:
        signal.signal(s, signal.SIG_IGN)
    raise KeyboardInterrupt


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 1, help="parallel processes")
    ap.add_argument("-p", "--pattern", default="test*.py", help="file pattern, as in unittest discover")
    ap.add_argument("--timeout", type=float, default=TIEMPO_LIMITE, help="seconds allowed to each file")
    args = ap.parse_args(argv)

    lejos = en_subcarpetas(args.pattern)
    if lejos:
        print("Test files in subfolders of tests/ never run. Move them to tests/: "
              + ", ".join(str(p.relative_to(TESTS)) for p in lejos))
        return 1
    lista = archivos(args.pattern)
    if not lista:
        print(f"No test files match '{args.pattern}' in {TESTS}")
        return 1
    inicio = time.monotonic()
    fallos: list[str] = []
    total = omitidas = 0
    vivos = Vivos()

    # A signal that is already ignored stays ignored, so nohup keeps working
    anteriores = {s: signal.signal(s, interrumpir) for s in SENALES if signal.getsignal(s) != signal.SIG_IGN}
    pool = ThreadPoolExecutor(max_workers=max(1, args.jobs))
    try:
        pendientes = [pool.submit(correr, ruta, vivos, args.timeout) for ruta in lista]
        for futuro in as_completed(pendientes):
            ruta, codigo, n, seg, salida = futuro.result()
            total += n
            m = SKIPPED.search(salida)
            saltadas = int(m.group(1)) if m else 0
            omitidas += saltadas
            estado = "ok" if codigo == 0 and n > 0 else "FAIL"
            detalle = f"{n} tests, {saltadas} skipped" if saltadas else f"{n} tests"
            print(f"{estado:4} {ruta.name} ({detalle}, {seg:.1f} s)", flush=True)
            if estado == "FAIL":
                fallos.append(ruta.name)
                print(salida if n else f"{salida}\nNo test ran in {ruta.name}.", flush=True)
    except BaseException:
        pool.shutdown(wait=False, cancel_futures=True)
        vivos.detener_todos()
        raise
    finally:
        pool.shutdown()
        for s, anterior in anteriores.items():
            signal.signal(s, anterior)
    seg = time.monotonic() - inicio
    resumen = f", {omitidas} skipped" if omitidas else ""
    print(f"\nRan {total} tests{resumen} in {len(lista)} files in {seg:.1f}s with {args.jobs} processes")
    if fallos:
        print(f"FAILED: {', '.join(sorted(fallos))}")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
