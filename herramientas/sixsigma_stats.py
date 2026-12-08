#!/usr/bin/env python3
"""Cálculos estadísticos Six Sigma para el agente Black Belt.

Uso: python herramientas/sixsigma_stats.py <comando> [opciones]
Ejecuta con --help o <comando> --help para ver las opciones.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import integrate, special, stats

ALFA = 0.05


# ---------------------------------------------------------------- utilidades
def leer(ruta: str) -> pd.DataFrame:
    p = Path(ruta)
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p)
    # El separador se elige por el encabezado (coma, punto y coma o tabulador). La detección
    # automática de pandas falla con archivos de una sola columna.
    with open(p, encoding="utf-8-sig") as f:
        encabezado = f.readline()
    sep = max((",", ";", "\t"), key=encabezado.count) if any(c in encabezado for c in ",;\t") else ","
    # Con punto y coma (Excel en configuración europea) la coma es el separador decimal.
    return pd.read_csv(p, sep=sep, decimal="," if sep == ";" else ".", encoding="utf-8-sig")


def columna(df: pd.DataFrame, nombre: str) -> pd.Series:
    if nombre not in df.columns:
        sys.exit(f"Error: no existe la columna '{nombre}'. Columnas: {list(df.columns)}")
    s = pd.to_numeric(df[nombre], errors="coerce")
    faltantes = int(s.isna().sum())
    if faltantes:
        print(f"Aviso: {faltantes} valores vacíos o no numéricos en '{nombre}' se ignoraron.", file=sys.stderr)
    return s.dropna()


def r(x, n=4):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), n)


def salida(res: dict, como_json: bool) -> None:
    if como_json:
        print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
        return
    def imprimir(d, sangria=0):
        for k, v in d.items():
            if isinstance(v, dict):
                print(" " * sangria + f"{k}:")
                imprimir(v, sangria + 2)
            elif isinstance(v, list) and v and isinstance(v[0], dict):
                print(" " * sangria + f"{k}:")
                for item in v:
                    print(" " * (sangria + 2) + "- " + ", ".join(f"{a}={b}" for a, b in item.items()))
            else:
                print(" " * sangria + f"{k}: {v}")
    imprimir(res)


def decision(p: float, alfa: float = ALFA) -> str:
    return (f"p={p:.4g} < {alfa}: se rechaza H0 (diferencia/efecto significativo)"
            if p < alfa else f"p={p:.4g} ≥ {alfa}: no se rechaza H0 (sin evidencia suficiente)")


def prueba_normalidad(x: np.ndarray) -> dict:
    x = np.asarray(x, dtype=float)
    res: dict = {}
    try:  # valor crítico al 5 % de Anderson-Darling
        ad = stats.anderson(x, dist="norm")
        idx = list(ad.significance_level).index(5.0)
        res.update({"anderson_darling_A2": r(ad.statistic), "critico_5pct": r(ad.critical_values[idx]),
                    "normal_AD": bool(ad.statistic < ad.critical_values[idx])})
    except (AttributeError, ValueError):
        pass  # versiones de SciPy sin valores críticos tabulados: se usa Shapiro-Wilk
    if 3 <= len(x) <= 5000:
        w, p = stats.shapiro(x)
        res.update({"shapiro_W": r(w), "shapiro_p": r(p), "normal_shapiro": bool(p >= ALFA)})
    normal = res.get("normal_AD", res.get("normal_shapiro"))
    res["conclusion"] = ("No hay datos suficientes para evaluar normalidad" if normal is None
                         else "Los datos son consistentes con una distribución normal" if normal
                         else "Los datos NO parecen normales (considera transformar o métodos no paramétricos)")
    return res


# ------------------------------------------------------------------ comandos
def cmd_resumen(a):
    x = columna(leer(a.archivo), a.col)
    q1, q3 = np.percentile(x, [25, 75])
    return {"n": int(len(x)), "media": r(x.mean()), "desv_est": r(x.std(ddof=1)),
            "minimo": r(x.min()), "Q1": r(q1), "mediana": r(x.median()), "Q3": r(q3),
            "maximo": r(x.max()), "rango": r(x.max() - x.min()),
            "asimetria": r(stats.skew(x, bias=False)), "curtosis": r(stats.kurtosis(x, bias=False))}


def cmd_normalidad(a):
    x = columna(leer(a.archivo), a.col)
    return {"n": int(len(x)), **prueba_normalidad(x.values)}


def sigma_dentro(df: pd.DataFrame, col: str, subgrupo: str | None) -> tuple[float, str]:
    if subgrupo:
        g = df[[subgrupo, col]].dropna().groupby(subgrupo)[col]
        ss = sum(((v - v.mean()) ** 2).sum() for _, v in g)
        gl = sum(len(v) - 1 for _, v in g)
        return math.sqrt(ss / gl), "desviación agrupada (pooled) de subgrupos"
    x = pd.to_numeric(df[col], errors="coerce").dropna().values
    mr = np.abs(np.diff(x))
    return mr.mean() / 1.128, "rango móvil promedio / d2 (1.128)"


def cmd_capacidad(a):
    df = leer(a.archivo)
    x = columna(df, a.col)
    if a.lie is None and a.lse is None:
        sys.exit("Error: indica al menos --lie o --lse")
    media, s_total = x.mean(), x.std(ddof=1)
    s_dentro, metodo = sigma_dentro(df, a.col, a.subgrupo)

    def indices(s):
        cpu = (a.lse - media) / (3 * s) if a.lse is not None else None
        cpl = (media - a.lie) / (3 * s) if a.lie is not None else None
        cp = (a.lse - a.lie) / (6 * s) if a.lse is not None and a.lie is not None else None
        ck = min(v for v in (cpu, cpl) if v is not None)
        return cp, ck, cpu, cpl

    cp, cpk, cpu, cpl = indices(s_dentro)
    pp, ppk, ppu, ppl = indices(s_total)
    # PPM esperados (largo plazo, desviación total)
    ppm = 0.0
    if a.lse is not None:
        ppm += stats.norm.sf((a.lse - media) / s_total) * 1e6
    if a.lie is not None:
        ppm += stats.norm.cdf((a.lie - media) / s_total) * 1e6
    observados = int((x > a.lse).sum() if a.lse is not None else 0) + \
        int((x < a.lie).sum() if a.lie is not None else 0)

    def nivel(c):
        if c is None:
            return None
        return "capaz (≥1.33)" if c >= 1.33 else "marginal (1.00 a 1.33)" if c >= 1.0 else "NO capaz (<1.00)"

    return {
        "n": int(len(x)), "media": r(media), "LIE": a.lie, "LSE": a.lse,
        "sigma_dentro": r(s_dentro), "metodo_sigma_dentro": metodo, "sigma_total": r(s_total),
        "corto_plazo": {"Cp": r(cp), "Cpk": r(cpk), "CPU": r(cpu), "CPL": r(cpl), "evaluacion": nivel(cpk)},
        "largo_plazo": {"Pp": r(pp), "Ppk": r(ppk), "PPU": r(ppu), "PPL": r(ppl), "evaluacion": nivel(ppk)},
        "ppm_esperado_largo_plazo": r(ppm, 1), "fuera_de_especificacion_observados": observados,
        "nivel_sigma_aprox (Ppk*3 + 1.5)": r(3 * ppk + 1.5, 2),
        "normalidad": prueba_normalidad(x.values),
        "advertencia": "La capacidad solo es válida si el proceso es estable (revisa la carta de control) y los datos son normales.",
    }


def cmd_sigma(a):
    oportunidades = a.unidades * a.oportunidades
    dpmo = a.defectos / oportunidades * 1e6
    rendimiento = 1 - a.defectos / oportunidades
    z_lp = stats.norm.ppf(rendimiento) if 0 < rendimiento < 1 else float("inf")
    return {"defectos": a.defectos, "unidades": a.unidades, "oportunidades_por_unidad": a.oportunidades,
            "DPU": r(a.defectos / a.unidades), "DPMO": r(dpmo, 1), "rendimiento_pct": r(rendimiento * 100, 4),
            "Z_largo_plazo": r(z_lp, 2), "nivel_sigma_corto_plazo (Z+1.5)": r(z_lp + 1.5, 2)}


def cmd_carta_imr(a):
    x = columna(leer(a.archivo), a.col).values
    mr = np.abs(np.diff(x))
    lc, mrb = x.mean(), mr.mean()
    lcs, lci = lc + 2.66 * mrb, lc - 2.66 * mrb
    mr_lcs = 3.267 * mrb
    fuera = [{"punto": i + 1, "valor": r(v)} for i, v in enumerate(x) if v > lcs or v < lci]
    # Regla 2: 9 puntos seguidos del mismo lado de la línea central
    corridas, lado, cuenta = [], 0, 0
    for i, v in enumerate(x):
        s = 1 if v > lc else -1 if v < lc else 0
        cuenta = cuenta + 1 if s == lado and s != 0 else 1
        lado = s
        if cuenta == 9:
            corridas.append(i + 1)
    mr_fuera = [i + 2 for i, v in enumerate(mr) if v > mr_lcs]
    estable = not fuera and not corridas and not mr_fuera
    res = {"n": int(len(x)),
           "carta_I": {"LC": r(lc), "LCS": r(lcs), "LCI": r(lci)},
           "carta_MR": {"MR_promedio": r(mrb), "LCS": r(mr_lcs)},
           "regla1_puntos_fuera_de_limites": fuera or "ninguno",
           "regla2_9_seguidos_mismo_lado_termina_en_punto": corridas or "ninguno",
           "MR_fuera_de_limite_en_punto": mr_fuera or "ninguno",
           "conclusion": "Proceso estable (sin señales de causas especiales)" if estable
           else "Proceso INESTABLE: investigar causas especiales antes de calcular capacidad"}
    if a.grafica:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
        n = np.arange(1, len(x) + 1)
        ax1.plot(n, x, "o-", ms=3)
        for y, e in ((lc, "-"), (lcs, "--"), (lci, "--")):
            ax1.axhline(y, ls=e, c="r" if e == "--" else "g")
        ax1.set_title(f"Carta I: {a.col}")
        ax2.plot(n[1:], mr, "o-", ms=3)
        ax2.axhline(mrb, c="g"); ax2.axhline(mr_lcs, ls="--", c="r")
        ax2.set_title("Carta MR")
        fig.tight_layout(); fig.savefig(a.grafica, dpi=120)
        res["grafica"] = a.grafica
    return res


# ------------------------------------------------- cartas Xbar-R y Xbar-S
# Control chart constants are computed from their definitions instead of being copied from a
# table, so they keep full precision for any subgroup size. The tests check them against the
# NIST/SEMATECH e-Handbook of Statistical Methods, sections 6.3.2 and 6.3.2.1 (n = 2 to 10),
# the usual rounded table (Montgomery, Introduction to Statistical Quality Control, chapter 6
# and appendix) and closed forms for n = 2 and 3.
#   d2(n) = E[R]/sigma = integral over x of 1 - Phi(x)^n - (1 - Phi(x))^n        (Tippett, 1925)
#   d3(n) = sd(R)/sigma, from E[R^2] = integral over w > 0 of 2 w P(R > w) dw, with
#           P(R <= w) = n * integral over x of phi(x) (Phi(x + w) - Phi(x))^(n - 1)
#           (David and Nagaraja, Order Statistics, 3rd ed., section 2.3)
#   c4(n) = sqrt(2 / (n - 1)) Gamma(n / 2) / Gamma((n - 1) / 2) = E[s]/sigma
#   A2 = 3 / (d2 sqrt(n)), D3 = max(0, 1 - 3 d3 / d2), D4 = 1 + 3 d3 / d2
#   A3 = 3 / (c4 sqrt(n)), B3 = max(0, 1 - 3 sqrt(1 - c4^2) / c4), B4 = 1 + 3 sqrt(1 - c4^2) / c4
@lru_cache(maxsize=None)
def constantes_s(n: int) -> dict:
    """Only the S chart constants (c4, A3, B3, B4). They are closed forms, so Xbar-S stays fast
    with many distinct subgroup sizes; it never needs d2 or d3."""
    if n < 2:
        raise ValueError("n must be at least 2")
    c4 = math.sqrt(2 / (n - 1)) * math.exp(math.lgamma(n / 2) - math.lgamma((n - 1) / 2))
    k_s = 3 * math.sqrt(1 - c4 * c4) / c4
    return {"c4": c4, "A3": 3 / (c4 * math.sqrt(n)), "B3": max(0.0, 1 - k_s), "B4": 1 + k_s}


@lru_cache(maxsize=None)
def constantes_carta(n: int) -> dict:
    if n < 2:
        raise ValueError("n must be at least 2")
    d2 = integrate.quad(lambda x: 1 - special.ndtr(x) ** n - special.ndtr(-x) ** n,
                        -math.inf, math.inf, epsabs=1e-12, epsrel=1e-12)[0]
    # d3 by the trapezoid rule on a fine grid. The integrands are smooth and vanish beyond
    # |x| = 8 (Phi(-8) is about 6e-16). The only sizable error is the Euler-Maclaurin end term
    # at w = 0, where g(w) = 2 w P(R > w) has slope 2, so h^2 / 6 is added back. The result
    # agrees with a grid of h = 0.004 to 1e-10, and gives d3(2) = sqrt(2 - 4 / pi) exactly.
    h = 0.01
    x = np.arange(-8.0, 8.0 + h / 2, h)
    w = np.arange(0.0, 16.0 + h / 2, h)
    phi = np.exp(-x * x / 2) / math.sqrt(2 * math.pi)
    cdf_x = special.ndtr(x)
    p_r_menor = n * h * ((special.ndtr(x[None, :] + w[:, None]) - cdf_x[None, :]) ** (n - 1) @ phi)
    e_r2 = h * float(np.sum(2 * w * (1 - p_r_menor))) + h * h / 6
    d3 = math.sqrt(e_r2 - d2 * d2)
    return {"n": n, "d2": d2, "d3": d3,
            "A2": 3 / (d2 * math.sqrt(n)), "D3": max(0.0, 1 - 3 * d3 / d2), "D4": 1 + 3 * d3 / d2,
            **constantes_s(n)}


def limites_xbar_r(media_global: float, r_prom: float, n: int) -> dict:
    """Xbar-R limits for subgroups of equal size n: mean +- A2 Rbar, D3 Rbar and D4 Rbar, sigma = Rbar / d2
    (Montgomery, Introduction to Statistical Quality Control, chapter 6; NIST e-Handbook 6.3.2.1)."""
    k = constantes_carta(n)
    return {"Xbar": {"LC": media_global, "LCS": media_global + k["A2"] * r_prom, "LCI": media_global - k["A2"] * r_prom},
            "R": {"LC": r_prom, "LCS": k["D4"] * r_prom, "LCI": k["D3"] * r_prom},
            "sigma": r_prom / k["d2"]}


def limites_xbar_s(media_global: float, sigma: float, n: int) -> dict:
    """Xbar-S limits for subgroups of size n, given the within subgroup sigma.

    Minitab, Xbar-S chart, methods and formulas: Xbar limits mean +- 3 sigma / sqrt(n),
    S chart center c4 sigma and limits c4 sigma +- 3 sigma sqrt(1 - c4^2), lower one cut at 0.
    With equal sizes and sigma = Sbar / c4 these are Montgomery's mean +- A3 Sbar, B3 Sbar
    and B4 Sbar (chapter 6; NIST e-Handbook 6.3.2).
    """
    c4 = constantes_s(n)["c4"]
    return {"Xbar": {"LC": media_global, "LCS": media_global + 3 * sigma / math.sqrt(n),
                     "LCI": media_global - 3 * sigma / math.sqrt(n)},
            "S": {"LC": c4 * sigma, "LCS": c4 * sigma + 3 * sigma * math.sqrt(1 - c4 * c4),
                  "LCI": max(0.0, c4 * sigma - 3 * sigma * math.sqrt(1 - c4 * c4))}}


def sigma_sbar(desv: np.ndarray, tamanos: np.ndarray) -> float:
    """Within subgroup sigma with Minitab's unbiased Sbar method (Xbar-S, methods and formulas):
    sigma = sum(h_i s_i / c4(n_i)) / sum(h_i), with h_i = c4(n_i)^2 / (1 - c4(n_i)^2).
    With equal sizes it reduces to Sbar / c4."""
    c4 = np.array([constantes_s(int(n))["c4"] for n in tamanos])
    h = c4 ** 2 / (1 - c4 ** 2)
    return float(np.sum(h * desv / c4) / np.sum(h))


def etiqueta(g):
    """Subgroup label as a plain value for the output: dates as text, whole numbers as int."""
    if isinstance(g, pd.Timestamp):
        return g.date().isoformat() if g == g.normalize() else g.isoformat(sep=" ")
    if hasattr(g, "item"):
        g = g.item()
    if isinstance(g, float) and g.is_integer():
        return int(g)
    return g if isinstance(g, (int, float, str)) else str(g)


def subgrupos_de(df: pd.DataFrame, col: str, subgrupo: str) -> list[tuple[object, np.ndarray]]:
    """Subgroups as consecutive runs of the same label, in file order, which is taken as time order.

    A label that comes back after a different one is an error, not a merge: joining rows taken at
    different times would put the variation between them into the within subgroup sigma and widen
    the limits (for example lot numbers that restart every day)."""
    for c in (col, subgrupo):
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    datos = pd.DataFrame({"g": df[subgrupo], "y": pd.to_numeric(df[col], errors="coerce")})
    faltantes = int(datos.isna().any(axis=1).sum())
    if faltantes:
        print(f"Aviso: {faltantes} filas sin subgrupo o con un valor vacío o no numérico en '{col}' se ignoraron.",
              file=sys.stderr)
    # File row of each value: the header is row 1, so data row i (0 based) is row i + 2.
    datos["fila"] = np.arange(len(datos)) + 2
    # Runs are found on the rows that have a label, before dropping missing values, so a label
    # whose values are all missing still splits the label around it (A, A, B empty, A, A is an
    # error, not one A subgroup). A missing value inside one run keeps the run whole.
    datos = datos[datos["g"].notna()]
    datos = datos.assign(bloque=(datos["g"] != datos["g"].shift()).cumsum()).dropna(subset=["y"])
    bloques = datos.groupby("bloque", sort=False).agg(g=("g", "first"), desde=("fila", "min"), hasta=("fila", "max"))
    repetidas = bloques[bloques["g"].duplicated(keep=False)]
    if not repetidas.empty:
        detalle = []
        # At most 3 labels and 3 row ranges per label, so the message stays short with many repeats.
        for g, b in list(repetidas.groupby("g", sort=False))[:3]:
            tramos = [f"{d}" if d == h else f"{d} a {h}" for d, h in zip(b["desde"], b["hasta"])]
            texto = (", ".join(tramos[:3]) + f" y {len(tramos) - 3} tramos más" if len(tramos) > 3
                     else " y ".join(tramos))
            detalle.append(f"'{etiqueta(g)}' (filas {texto})")
        otras = repetidas["g"].nunique() - len(detalle)
        sys.exit("Error: cada subgrupo debe ser un bloque de filas seguidas con la misma etiqueta, en orden de "
                 f"tiempo, y estas etiquetas reaparecen después de otras: {', '.join(detalle)}"
                 + (f" y {otras} más" if otras > 0 else "") + ". "
                 "Juntarlas mezclaría datos de momentos distintos en un solo subgrupo. Si la numeración reinicia "
                 "(por día, turno o lote), haz cada etiqueta única, por ejemplo agregando la fecha: '2026-01-09 L01'.")
    return [(etiqueta(g), v.to_numpy(dtype=float)) for g, v in datos.groupby("g", sort=False)["y"]]


def corridas_mismo_lado(valores, lc: float, largo: int = 9) -> list[int]:
    """Positions (0 based) where a run of `largo` points on one side of the center line is reached.
    Rule 2 of Western Electric with 9 points, as Minitab test 2 and the carta-imr command."""
    fin, lado, cuenta = [], 0, 0
    for i, v in enumerate(valores):
        s = 1 if v > lc else -1 if v < lc else 0
        cuenta = cuenta + 1 if s == lado and s != 0 else 1
        lado = s
        if cuenta == largo:
            fin.append(i)
    return fin


def carta_xbar(a, tipo: str) -> dict:
    """Xbar-R (tipo "R") or Xbar-S (tipo "S") chart with rules 1 and 2, as carta-imr."""
    grupos = subgrupos_de(leer(a.archivo), a.col, a.subgrupo)
    if len(grupos) < 2:
        sys.exit("Error: se necesitan al menos 2 subgrupos para calcular límites de control.")
    etiquetas = [g for g, _ in grupos]
    tamanos = np.array([len(v) for _, v in grupos])
    chicos = [str(g) for g, v in grupos if len(v) < 2]
    if chicos:
        sys.exit(f"Error: cada subgrupo necesita al menos 2 datos. Subgrupos con 1 dato: {chicos}. "
                 "Si los datos son individuales, usa carta-imr.")
    medias = np.array([v.mean() for _, v in grupos])
    media_global = float(np.concatenate([v for _, v in grupos]).mean())
    avisos = []
    if tipo == "R":
        if len(set(tamanos)) > 1:
            sys.exit(f"Error: la carta Xbar-R necesita subgrupos del mismo tamaño y aquí van de {tamanos.min()} "
                     f"a {tamanos.max()}. Usa carta-xbar-s, que acepta tamaños distintos.")
        n = int(tamanos[0])
        disp = np.array([v.max() - v.min() for _, v in grupos])
        prom = float(disp.mean())
        if prom == 0:
            sys.exit("Error: todos los rangos son cero, no se pueden calcular límites. "
                     "Revisa la resolución del instrumento de medición.")
        lim = limites_xbar_r(media_global, prom, n)
        sigma = lim["sigma"]
        por_n = {n: lim}
        metodo = f"R promedio / d2 (d2 = {r(constantes_carta(n)['d2'], 4)})"
        if n >= 10:
            avisos.append(f"Los subgrupos son de {n} datos. Con subgrupos de 10 o más la guía recomienda carta-xbar-s.")
    else:
        disp = np.array([v.std(ddof=1) for _, v in grupos])
        prom = float(disp.mean())
        if prom == 0:
            sys.exit("Error: todas las desviaciones estándar son cero, no se pueden calcular límites. "
                     "Revisa la resolución del instrumento de medición.")
        sigma = sigma_sbar(disp, tamanos)
        por_n = {int(n): limites_xbar_s(media_global, sigma, int(n)) for n in sorted(set(tamanos))}
        metodo = "S promedio insesgada (Sbar / c4, ponderada por tamaño de subgrupo)"
    if len(grupos) < 20:
        avisos.append(f"Solo hay {len(grupos)} subgrupos; se recomiendan 20 a 25 o más para fijar límites confiables.")

    def de(i, carta, lim_):
        return por_n[int(tamanos[i])][carta][lim_]

    xbar_fuera = [{"subgrupo": etiquetas[i], "media": r(m, 6)} for i, m in enumerate(medias)
                  if m > de(i, "Xbar", "LCS") or m < de(i, "Xbar", "LCI")]
    corridas = [etiquetas[i] for i in corridas_mismo_lado(medias, media_global)]
    disp_fuera = [{"subgrupo": etiquetas[i], "rango" if tipo == "R" else "desv_est": r(d, 6)} for i, d in enumerate(disp)
                  if d > de(i, tipo, "LCS") or d < de(i, tipo, "LCI")]
    nombre_disp = "R" if tipo == "R" else "S"
    if len(por_n) == 1:
        lim = next(iter(por_n.values()))
        carta_m = {k: r(v, 6) for k, v in lim["Xbar"].items()}
        carta_d = {k: r(v, 6) for k, v in lim[tipo].items()}
        tamano = int(tamanos[0])
        if tipo == "R":
            k = constantes_carta(tamano)
            constantes = {c: r(k[c], 4) for c in ("d2", "d3", "A2", "D3", "D4")}
        else:
            constantes = {c: r(v, 4) for c, v in constantes_s(tamano).items()}
    else:
        carta_m = {"LC": r(media_global, 6), "limites_por_tamano": [
            {"n": n, "LCS": r(l["Xbar"]["LCS"], 6), "LCI": r(l["Xbar"]["LCI"], 6)} for n, l in por_n.items()]}
        carta_d = {"limites_por_tamano": [
            {"n": n, "LC": r(l[tipo]["LC"], 6), "LCS": r(l[tipo]["LCS"], 6), "LCI": r(l[tipo]["LCI"], 6)}
            for n, l in por_n.items()]}
        tamano = f"variable ({tamanos.min()} a {tamanos.max()})"
        constantes = None
    estable = not xbar_fuera and not corridas and not disp_fuera
    conclusion = ("Proceso estable (sin señales de causas especiales)" if estable
                  else "Proceso INESTABLE: investigar causas especiales antes de calcular capacidad")
    if disp_fuera:
        conclusion += (f". La carta {nombre_disp} tiene señales: atiéndelas primero, porque los límites "
                       "de la carta Xbar dependen de ella")
    res = {"tipo": f"Xbar-{nombre_disp}", "subgrupos": len(grupos), "tamano_subgrupo": tamano,
           "n_total": int(tamanos.sum()),
           "carta_Xbar": carta_m, f"carta_{nombre_disp}": carta_d,
           "sigma_dentro": r(sigma, 6), "metodo_sigma_dentro": metodo}
    if constantes:
        res["constantes"] = constantes
    res.update({"regla1_Xbar_fuera_de_limites": xbar_fuera or "ninguno",
                "regla2_9_seguidos_mismo_lado_termina_en_subgrupo": corridas or "ninguno",
                f"regla1_{nombre_disp}_fuera_de_limites": disp_fuera or "ninguno"})
    if avisos:
        res["avisos"] = avisos
    res["conclusion"] = conclusion
    if a.grafica:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
        i = np.arange(1, len(grupos) + 1)
        for ax, valores, carta, titulo in ((ax1, medias, "Xbar", f"Carta Xbar: {a.col}"),
                                           (ax2, disp, tipo, f"Carta {nombre_disp}")):
            ax.plot(i, valores, "o-", ms=3)
            ax.plot(i, [de(j, carta, "LC") for j in range(len(i))], c="g", drawstyle="steps-mid")
            for lim_ in ("LCS", "LCI"):
                ax.plot(i, [de(j, carta, lim_) for j in range(len(i))], ls="--", c="r", drawstyle="steps-mid")
            ax.set_title(titulo)
        ax2.set_xlabel(f"Subgrupo ({a.subgrupo}, en orden del archivo)")
        fig.tight_layout(); fig.savefig(a.grafica, dpi=120)
        plt.close(fig)
        res["grafica"] = a.grafica
    return res


def cmd_carta_xbar_r(a):
    return carta_xbar(a, "R")


def cmd_carta_xbar_s(a):
    return carta_xbar(a, "S")


def cmd_gage_rr(a):
    df = leer(a.archivo)[[a.parte, a.operador, a.medicion]].dropna()
    df[a.medicion] = pd.to_numeric(df[a.medicion], errors="coerce")
    df = df.dropna()
    p, o = df[a.parte].nunique(), df[a.operador].nunique()
    reps = df.groupby([a.parte, a.operador]).size()
    if reps.nunique() != 1 or reps.iloc[0] < 2:
        sys.exit("Error: el estudio debe ser balanceado (mismas repeticiones por parte y operador, mínimo 2).")
    rep = int(reps.iloc[0])
    y = df[a.medicion]
    gm = y.mean()
    ss_t = ((y - gm) ** 2).sum()
    ss_p = o * rep * ((df.groupby(a.parte)[a.medicion].mean() - gm) ** 2).sum()
    ss_o = p * rep * ((df.groupby(a.operador)[a.medicion].mean() - gm) ** 2).sum()
    celdas = df.groupby([a.parte, a.operador])[a.medicion].mean()
    ss_po = rep * ((celdas - gm) ** 2).sum() - ss_p - ss_o
    ss_e = ss_t - ss_p - ss_o - ss_po
    gl_p, gl_o, gl_po, gl_e = p - 1, o - 1, (p - 1) * (o - 1), p * o * (rep - 1)
    ms_p, ms_o, ms_po, ms_e = ss_p / gl_p, ss_o / gl_o, ss_po / gl_po, ss_e / gl_e
    p_inter = stats.f.sf(ms_po / ms_e, gl_po, gl_e)
    interaccion = p_inter < 0.25  # criterio habitual (Minitab/AIAG) para conservar la interacción
    if interaccion:
        v_rep = ms_e
        v_po = max((ms_po - ms_e) / rep, 0)
        v_o = max((ms_o - ms_po) / (p * rep), 0)
        v_p = max((ms_p - ms_po) / (o * rep), 0)
    else:
        ms_e2 = (ss_po + ss_e) / (gl_po + gl_e)
        v_rep, v_po = ms_e2, 0.0
        v_o = max((ms_o - ms_e2) / (p * rep), 0)
        v_p = max((ms_p - ms_e2) / (o * rep), 0)
    v_repro = v_o + v_po
    v_grr = v_rep + v_repro
    v_tot = v_grr + v_p
    sd = {k: math.sqrt(v) for k, v in {"grr": v_grr, "rep": v_rep, "repro": v_repro, "parte": v_p, "total": v_tot}.items()}
    pct = lambda s: r(100 * s / sd["total"], 2)
    pct_grr = 100 * sd["grr"] / sd["total"]
    ndc = int(math.floor(1.41 * sd["parte"] / sd["grr"])) if sd["grr"] > 0 else None
    res = {
        "diseno": {"partes": p, "operadores": o, "repeticiones": rep},
        "interaccion_parte_operador": {"p": r(p_inter), "incluida": interaccion},
        "pct_variacion_estudio": {"Gage_RR_total": pct(sd["grr"]), "Repetibilidad": pct(sd["rep"]),
                                  "Reproducibilidad": pct(sd["repro"]), "Parte_a_parte": pct(sd["parte"])},
        "pct_contribucion_varianza": {"Gage_RR_total": r(100 * v_grr / v_tot, 2), "Parte_a_parte": r(100 * v_p / v_tot, 2)},
        "ndc": ndc,
    }
    if a.tolerancia:
        res["pct_tolerancia_Gage_RR (6σ/tol)"] = r(100 * 6 * sd["grr"] / a.tolerancia, 2)
    res["conclusion"] = ("ACEPTABLE (<10 %)" if pct_grr < 10 else "CONDICIONAL (10 a 30 %)" if pct_grr <= 30
                         else "NO ACEPTABLE (>30 %)") + (f"; ndc={ndc} " + ("OK (≥5)" if ndc and ndc >= 5 else "insuficiente (<5)"))
    return res


def cmd_prueba_t(a):
    df = leer(a.archivo)
    if a.objetivo is not None:
        x = columna(df, a.col)
        t, p = stats.ttest_1samp(x, a.objetivo)
        return {"tipo": "t de 1 muestra", "H0": f"media = {a.objetivo}", "n": int(len(x)), "media": r(x.mean()),
                "t": r(t), "p": r(p, 6), "decision": decision(p), "normalidad": prueba_normalidad(x.values)["conclusion"]}
    if not a.grupo:
        sys.exit("Error: usa --objetivo (1 muestra) o --grupo (2 muestras)")
    grupos = {k: pd.to_numeric(v, errors="coerce").dropna() for k, v in df.groupby(a.grupo)[a.col]}
    if len(grupos) != 2:
        sys.exit(f"Error: --grupo debe tener exactamente 2 niveles; tiene {list(grupos)}. Usa 'anova' para 3 o más.")
    (n1, g1), (n2, g2) = grupos.items()
    lev_p = stats.levene(g1, g2).pvalue
    t, p = stats.ttest_ind(g1, g2, equal_var=False)
    u_p = stats.mannwhitneyu(g1, g2).pvalue
    return {"tipo": "t de 2 muestras (Welch, varianzas no asumidas iguales)", "H0": "las medias son iguales",
            "grupos": {str(n1): {"n": len(g1), "media": r(g1.mean()), "desv": r(g1.std())},
                       str(n2): {"n": len(g2), "media": r(g2.mean()), "desv": r(g2.std())}},
            "diferencia_medias": r(g1.mean() - g2.mean()), "t": r(t), "p": r(p, 6), "decision": decision(p),
            "levene_p (varianzas)": r(lev_p), "mann_whitney_p (no paramétrica)": r(u_p, 6)}


def cmd_pareada(a):
    df = leer(a.archivo)[[a.antes, a.despues]].apply(pd.to_numeric, errors="coerce").dropna()
    d = df[a.despues] - df[a.antes]
    t, p = stats.ttest_rel(df[a.despues], df[a.antes])
    w_p = stats.wilcoxon(d).pvalue if len(d) > 5 else None
    return {"tipo": "t pareada", "H0": "la diferencia media es 0", "n": int(len(d)),
            "media_antes": r(df[a.antes].mean()), "media_despues": r(df[a.despues].mean()),
            "diferencia_media (después-antes)": r(d.mean()), "t": r(t), "p": r(p, 6), "decision": decision(p),
            "wilcoxon_p (no paramétrica)": r(w_p, 6)}


def cmd_anova(a):
    df = leer(a.archivo)
    grupos = {str(k): pd.to_numeric(v, errors="coerce").dropna() for k, v in df.groupby(a.grupo)[a.col]}
    f, p = stats.f_oneway(*grupos.values())
    return {"tipo": "ANOVA de 1 factor", "H0": "todas las medias son iguales",
            "grupos": {k: {"n": len(v), "media": r(v.mean()), "desv": r(v.std())} for k, v in grupos.items()},
            "F": r(f), "p": r(p, 6), "decision": decision(p),
            "levene_p (varianzas iguales)": r(stats.levene(*grupos.values()).pvalue),
            "kruskal_wallis_p (no paramétrica)": r(stats.kruskal(*grupos.values()).pvalue, 6)}


def cmd_chi2(a):
    df = leer(a.archivo)
    tabla = pd.crosstab(df[a.fila], df[a.columna])
    chi, p, gl, esperados = stats.chi2_contingency(tabla)
    res = {"tipo": "chi-cuadrada de independencia", "H0": f"'{a.fila}' y '{a.columna}' son independientes",
           "tabla_observada": tabla.to_dict(), "chi2": r(chi), "gl": int(gl), "p": r(p, 6), "decision": decision(p)}
    if (esperados < 5).any():
        res["advertencia"] = "Hay frecuencias esperadas < 5; el resultado puede no ser confiable."
    return res


def cmd_regresion(a):
    import statsmodels.api as sm
    df = leer(a.archivo)[[a.y, *a.x]].apply(pd.to_numeric, errors="coerce").dropna()
    modelo = sm.OLS(df[a.y], sm.add_constant(df[a.x])).fit()
    coef = [{"termino": k, "coef": r(modelo.params[k]), "p": r(modelo.pvalues[k], 6),
             "significativo": bool(modelo.pvalues[k] < ALFA)} for k in modelo.params.index]
    res = {"tipo": "regresión lineal (mínimos cuadrados)", "n": int(modelo.nobs),
           "ecuacion": f"{a.y} = " + " + ".join(f"{r(modelo.params[k])}·{k}" if k != "const" else f"{r(modelo.params[k])}"
                                                 for k in modelo.params.index),
           "R2": r(modelo.rsquared), "R2_ajustado": r(modelo.rsquared_adj), "p_modelo": r(modelo.f_pvalue, 6),
           "coeficientes": coef, "normalidad_residuos": prueba_normalidad(modelo.resid.values)["conclusion"]}
    if len(a.x) == 1:
        rr, pr = stats.pearsonr(df[a.x[0]], df[a.y])
        res["correlacion_pearson"] = {"r": r(rr), "p": r(pr, 6)}
    return res


# ----------------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description="Estadística Six Sigma")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def nuevo(nombre, fn, ayuda, archivo=True):
        s = sub.add_parser(nombre, help=ayuda)
        if archivo:
            s.add_argument("archivo", help="CSV o Excel")
        s.add_argument("--json", action="store_true")
        s.set_defaults(fn=fn)
        return s

    s = nuevo("resumen", cmd_resumen, "Estadística descriptiva"); s.add_argument("--col", required=True)
    s = nuevo("normalidad", cmd_normalidad, "Prueba de normalidad"); s.add_argument("--col", required=True)
    s = nuevo("capacidad", cmd_capacidad, "Cp, Cpk, Pp, Ppk")
    s.add_argument("--col", required=True); s.add_argument("--lie", type=float); s.add_argument("--lse", type=float)
    s.add_argument("--subgrupo", help="Columna de subgrupo (si no, se usa rango móvil)")
    s = nuevo("sigma", cmd_sigma, "DPMO y nivel sigma", archivo=False)
    s.add_argument("--defectos", type=int, required=True); s.add_argument("--unidades", type=int, required=True)
    s.add_argument("--oportunidades", type=int, default=1)
    s = nuevo("carta-imr", cmd_carta_imr, "Carta de control I-MR")
    s.add_argument("--col", required=True); s.add_argument("--grafica", help="Ruta PNG de salida")
    for nombre, fn, ayuda in (("carta-xbar-r", cmd_carta_xbar_r, "Carta de control Xbar-R (subgrupos de 2 a 9)"),
                              ("carta-xbar-s", cmd_carta_xbar_s, "Carta de control Xbar-S (subgrupos de 10 o más)")):
        s = nuevo(nombre, fn, ayuda)
        s.add_argument("--col", required=True)
        s.add_argument("--subgrupo", required=True, help="Columna que identifica el subgrupo, en orden de tiempo")
        s.add_argument("--grafica", help="Ruta PNG de salida")
    s = nuevo("gage-rr", cmd_gage_rr, "Gage R&R cruzado (ANOVA)")
    s.add_argument("--parte", required=True); s.add_argument("--operador", required=True)
    s.add_argument("--medicion", required=True); s.add_argument("--tolerancia", type=float)
    s = nuevo("prueba-t", cmd_prueba_t, "Prueba t de 1 o 2 muestras")
    s.add_argument("--col", required=True); s.add_argument("--grupo"); s.add_argument("--objetivo", type=float)
    s = nuevo("pareada", cmd_pareada, "Prueba t pareada (antes/después)")
    s.add_argument("--antes", required=True); s.add_argument("--despues", required=True)
    s = nuevo("anova", cmd_anova, "ANOVA de 1 factor")
    s.add_argument("--col", required=True); s.add_argument("--grupo", required=True)
    s = nuevo("chi2", cmd_chi2, "Chi-cuadrada de independencia")
    s.add_argument("--fila", required=True); s.add_argument("--columna", required=True)
    s = nuevo("regresion", cmd_regresion, "Regresión lineal")
    s.add_argument("--y", required=True); s.add_argument("--x", nargs="+", required=True)

    a = ap.parse_args()
    salida(a.fn(a), a.json)


if __name__ == "__main__":
    main()
