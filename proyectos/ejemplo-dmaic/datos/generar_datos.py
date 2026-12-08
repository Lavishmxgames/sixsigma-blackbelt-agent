#!/usr/bin/env python3
"""Generates the INVENTED data of the DMAIC example project (injection molding, part weight).

Only the standard library is used, with a fixed seed, so every run writes the same CSV files.
Run from the repository root:

    python3 proyectos/ejemplo-dmaic/datos/generar_datos.py

The data is invented. It does not come from any company. The underlying model is:

* Y = part weight in grams, specification 12.00 +/- 0.40 g (LSL 11.60, USL 12.40)
* Weight grows with mold temperature: 0.025 g per degree C above 60 C (invented slope)
* Machine M3 runs hot because of a faulty temperature controller: the REAL effect
* Shift (Matutino, Vespertino) has NO effect on weight: the factor WITHOUT effect
* Baseline: a resin lot change from sample 31 onward (level shift) and two start-up
  short shots after stops (samples 17 and 38), so the baseline is NOT stable on purpose
* Gage R&R: crossed and balanced, 10 parts x 3 operators x 3 repetitions, analytical
  balance with 0.001 g resolution, parts chosen to cover the whole process range
* Pilot on M3: before and after replacing the controller and fixing the setpoint
  (piloto-despues.csv repeats the "after" rows, because capability reads a whole file)
* Control: line data after the change, all machines, stable

Each data set has its own generator, seeded from SEED and the data set name.
SEED is the first value from 20260119 upward for which herramientas/sixsigma_stats.py shows the
intended teaching patterns: baseline I-MR with signals, pilot "after" and control I-MR without
signals, Gage R&R acceptable, ANOVA by machine significant and t test by shift not significant.
Changing SEED or any parameter changes the files, and every deliverable must then be recalculated.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

SEED = 20260120
FOLDER = Path(__file__).resolve().parent

NOMINAL = 12.00          # g, nominal weight at 60 C
SLOPE = 0.025            # g per degree C above 60 C
NOISE_SD = 0.06          # g, piece to piece variation at constant temperature
MOLD_TEMP = {"M1": (60.0, 1.2), "M2": (60.5, 1.2), "M3": (67.5, 1.5)}  # mean and sd in C
SHIFT_HOURS = (7, 10, 13, 16, 19)  # one sample every 3 hours, 5 per day
MACHINES = ("M1", "M2", "M3")


def shift_of(hour: int) -> str:
    return "Matutino" if hour < 14 else "Vespertino"


def weight(rng: random.Random, temp: float, offset: float = 0.0) -> float:
    return NOMINAL + SLOPE * (temp - 60.0) + offset + rng.gauss(0.0, NOISE_SD)


def temperature(rng: random.Random, machine: str, temps: dict | None = None) -> float:
    mean, sd = (temps or MOLD_TEMP)[machine]
    return rng.gauss(mean, sd)


def timestamps(start: datetime, n: int):
    """Yields n sample times, SHIFT_HOURS per day, starting on the date of `start`."""
    day, produced = start, 0
    while produced < n:
        for hour in SHIFT_HOURS:
            if produced == n:
                return
            yield day.replace(hour=hour, minute=0)
            produced += 1
        day += timedelta(days=1)


def write(name: str, header: list[str], rows: list[list]) -> None:
    with open(FOLDER / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"{name}: {len(rows)} filas")


def g(x: float) -> str:
    return f"{x:.3f}"


def c(x: float) -> str:
    return f"{x:.1f}"


def baseline(rng: random.Random) -> None:
    rows = []
    for i, t in enumerate(timestamps(datetime(2026, 2, 2), 50), start=1):
        machine = MACHINES[(i - 1) % 3]
        temp = temperature(rng, machine)
        offset = 0.12 if i >= 31 else 0.0           # resin lot change (special cause)
        y = weight(rng, temp, offset)
        if i in (17, 38):                            # start-up short shot after a stop
            y -= 0.45
        rows.append([i, t.strftime("%Y-%m-%d"), t.strftime("%H:%M"), shift_of(t.hour), machine, g(y)])
    write("linea-base.csv", ["Muestra", "Fecha", "Hora", "Turno", "Maquina", "Peso_g"], rows)


def gage_rr(rng: random.Random) -> None:
    true_weight = [11.65, 11.74, 11.83, 11.92, 12.00, 12.08, 12.17, 12.26, 12.35, 12.45]
    operator_bias = {"Ana": 0.000, "Beto": 0.004, "Ciro": -0.003}
    repeat_sd = 0.006
    runs = [(p, o, k) for k in (1, 2, 3) for o in operator_bias for p in range(1, 11)]
    rng.shuffle(runs)                                # randomized run order
    rows = []
    for order, (part, op, rep) in enumerate(runs, start=1):
        y = true_weight[part - 1] + operator_bias[op] + rng.gauss(0.0, repeat_sd)
        rows.append([order, part, op, rep, f"{round(y, 3):.3f}"])
    rows.sort(key=lambda r: (r[1], r[2], r[3]))      # sorted for reading, run order kept
    write("gage-rr.csv", ["Orden", "Parte", "Operador", "Repeticion", "Peso_g"], rows)


def stratified(rng: random.Random) -> None:
    """Balanced design: 20 pieces per machine and shift, 120 rows. A cell stops sampling once it has 20."""
    per_cell = 20
    count = {(s, m): 0 for s in ("Matutino", "Vespertino") for m in MACHINES}
    rows, date = [], datetime(2026, 3, 2)
    while any(v < per_cell for v in count.values()):
        for hour in SHIFT_HOURS:
            for machine in MACHINES:
                key = (shift_of(hour), machine)
                if count[key] == per_cell:
                    continue
                count[key] += 1
                temp = temperature(rng, machine)
                rows.append([len(rows) + 1, date.strftime("%Y-%m-%d"), f"{hour:02d}:00", key[0], machine,
                             c(temp), g(weight(rng, temp))])
        date += timedelta(days=1)
    write("estratificado.csv",
          ["Muestra", "Fecha", "Hora", "Turno", "Maquina", "TempMolde_C", "Peso_g"], rows)


def pilot(rng: random.Random) -> None:
    after = {"M3": (60.2, 0.8)}                      # new controller, setpoint 60 C
    rows = []
    for stage, temps, start in (("Antes", None, datetime(2026, 5, 4)), ("Despues", after, datetime(2026, 5, 18))):
        for i, t in enumerate(timestamps(start, 30), start=1):
            temp = temperature(rng, "M3", temps)
            rows.append([stage, i, t.strftime("%Y-%m-%d"), t.strftime("%H:%M"), "M3", c(temp), g(weight(rng, temp))])
    header = ["Etapa", "Muestra", "Fecha", "Hora", "Maquina", "TempMolde_C", "Peso_g"]
    write("piloto-antes-despues.csv", header, rows)
    # Same "after" rows in their own file: the capability and I-MR commands read the whole file
    write("piloto-despues.csv", header, [r for r in rows if r[0] == "Despues"])


def control(rng: random.Random) -> None:
    temps = {"M1": (60.0, 0.8), "M2": (60.3, 0.8), "M3": (60.2, 0.8)}
    rows = []
    for i, t in enumerate(timestamps(datetime(2026, 7, 6), 30), start=1):
        machine = MACHINES[(i - 1) % 3]
        temp = temperature(rng, machine, temps)
        rows.append([i, t.strftime("%Y-%m-%d"), t.strftime("%H:%M"), shift_of(t.hour), machine, c(temp),
                     g(weight(rng, temp))])
    write("control.csv", ["Muestra", "Fecha", "Hora", "Turno", "Maquina", "TempMolde_C", "Peso_g"], rows)


def main() -> None:
    # One generator per data set, seeded from SEED and the data set name, so a change in one
    # data set does not change the others. String seeds are deterministic across runs.
    for build in (baseline, gage_rr, stratified, pilot, control):
        build(random.Random(f"{SEED}-{build.__name__}"))


if __name__ == "__main__":
    main()
