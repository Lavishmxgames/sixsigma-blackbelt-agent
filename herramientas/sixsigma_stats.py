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
import unicodedata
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
    # The text "inf" becomes infinity, which is not a measurement and breaks every statistic:
    # it is dropped like a blank, with the same warning.
    s = s.where(np.isfinite(s))
    faltantes = int(s.isna().sum())
    if faltantes:
        print(f"Aviso: {faltantes} valores vacíos, no numéricos o infinitos en '{nombre}' se ignoraron.", file=sys.stderr)
    return s.dropna()


def r(x, n=4):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    return round(float(x), n)


def r_p(p: float, alfa: float = ALFA, cifras: int = 4) -> float | None:
    """p value with 4 significant figures, or more when needed so the shown value stays on the
    same side of alfa as the exact one (0.04996 is shown as 0.04996, never as 0.05)."""
    if p is None or not math.isfinite(p):
        return None
    while cifras < 17 and (float(f"{p:.{cifras}g}") >= alfa) != (p >= alfa):
        cifras += 1
    return float(f"{p:.{cifras}g}")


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


def anderson_darling_normal(x: np.ndarray) -> tuple[float, float]:
    """Anderson-Darling statistic A² and p value for normality, mean and sigma estimated.

    A² = -n - (1/n) Σ (2i-1) [ln F(z_i) + ln(1 - F(z_(n+1-i)))], z = (x - mean) / s with s (n-1).
    p value from the modified statistic A*² = A²(1 + 0.75/n + 2.25/n²) and the piecewise
    exponential fit of D'Agostino and Stephens (1986), Goodness-of-Fit Techniques, Table 4.9,
    the same formulas Minitab documents in "Methods and formulas for Normality Test".
    The fit reproduces the published case 3 critical values A*² 0.631, 0.752, 0.873, 1.035
    for 10 %, 5 %, 2.5 % and 1 %. It does not use SciPy's tabulated critical values, which
    SciPy 1.18 deprecates and 1.19 removes.
    """
    z = np.sort(x)
    n = len(z)
    z = (z - z.mean()) / z.std(ddof=1)
    i = np.arange(1, n + 1)
    # logcdf and logsf stay finite in the tails, where ln(F) and ln(1 - F) lose precision.
    a2 = -n - np.sum((2 * i - 1) * (stats.norm.logcdf(z) + stats.norm.logsf(z[::-1]))) / n
    return float(a2), anderson_darling_p(float(a2), n)


def anderson_darling_p(a2: float, n: int) -> float:
    """p value of the Anderson-Darling normality test, D'Agostino and Stephens (1986) Table 4.9."""
    a = a2 * (1 + 0.75 / n + 2.25 / n ** 2)
    if a >= 0.6:
        # The quadratic term turns upward after its vertex at A*² = 5.709 / (2 * 0.0186), about 153.5.
        # Beyond it the fit is meaningless, so it is held at the vertex to keep p decreasing (p < 1e-150).
        a = min(a, 5.709 / (2 * 0.0186))
        p = math.exp(1.2937 - 5.709 * a + 0.0186 * a ** 2)
    elif a >= 0.34:
        p = math.exp(0.9177 - 4.279 * a - 1.38 * a ** 2)
    elif a >= 0.2:
        p = 1 - math.exp(-8.318 + 42.796 * a - 59.938 * a ** 2)
    else:
        p = 1 - math.exp(-13.436 + 101.14 * a - 223.73 * a ** 2)
    return min(max(p, 0.0), 1.0)


def prueba_normalidad(x: np.ndarray) -> dict:
    """Anderson-Darling and Shapiro-Wilk at ALFA, with an explicit rule when they disagree.

    Rule: both normal -> "normal"; both reject -> "no normal"; they disagree -> "no concluyente".
    A disagreement is reported as such, not as normal and not as a rejection, because each test
    is sensitive to a different kind of departure (Shapiro-Wilk is usually the more powerful one,
    Razali and Wah 2011, J. Stat. Modeling and Analytics 2(1) 21-33) and requiring both to reject
    or either to reject would change the 5 % error rate. The advice is conservative: do not assume
    normality, look at the probability plot and confirm with a non parametric method or a
    transformation, since capability indices assume normal data (AIAG SPC manual, 2nd ed., ch. 4;
    Montgomery, Introduction to Statistical Quality Control, ch. 8).
    """
    x = np.asarray(x, dtype=float)
    finitos = np.isfinite(x)
    res: dict = {}
    if not finitos.all():
        # Blanks, text and infinite values are dropped, as columna() does for the command line.
        res["valores_ignorados"] = int((~finitos).sum())
        x = x[finitos]
    if len(x) < 3:
        res.update({"veredicto": None, "conclusion": "No hay datos suficientes para evaluar normalidad (se necesitan al menos 3 valores)"})
        return res
    if np.ptp(x) == 0:
        res.update({"veredicto": None, "conclusion": "Todos los valores son iguales: no hay variación y no se puede evaluar normalidad"})
        return res
    a2, p_ad = anderson_darling_normal(x)
    solo_ad = len(x) > 5000
    # Shapiro-Wilk p value (Royston 1995, AS R94) is only valid up to n = 5000.
    w, p_sw = stats.shapiro(x) if not solo_ad else (None, None)
    if not all(math.isfinite(v) for v in (a2, p_ad) + (() if solo_ad else (w, p_sw))):
        # Only reachable with values so large that the arithmetic overflows. A test that did not
        # run gives no verdict: never report "no normal" without a p value.
        res.update({"veredicto": None, "conclusion": "No se pudo calcular la prueba de normalidad: "
                    "revisa que los datos no tengan valores fuera de escala"})
        return res
    # p values are shown with r_p so the rounded value never contradicts the decision at ALFA.
    res.update({"anderson_darling_A2": r(a2), "anderson_darling_p": r_p(p_ad), "normal_AD": bool(p_ad >= ALFA)})
    if not solo_ad:
        res.update({"shapiro_W": r(w), "shapiro_p": r_p(p_sw), "normal_shapiro": bool(p_sw >= ALFA)})
    veredictos = {res["normal_AD"], res.get("normal_shapiro", res["normal_AD"])}
    if veredictos == {True}:
        res["veredicto"] = "normal"
        res["conclusion"] = "Los datos son consistentes con una distribución normal"
    elif veredictos == {False}:
        res["veredicto"] = "no normal"
        res["conclusion"] = "Los datos NO parecen normales (considera transformar o métodos no paramétricos)"
    else:
        res["veredicto"] = "no concluyente"
        res["conclusion"] = ("Resultado NO CONCLUYENTE: Anderson-Darling y Shapiro-Wilk no coinciden. "
                             "No asumas normalidad: revisa la gráfica de probabilidad normal y los datos atípicos, "
                             "y confirma con un método no paramétrico o una transformación")
    if solo_ad:
        res["regla"] = (f"α = {ALFA}; con n > 5000 Shapiro-Wilk no aplica (su valor p solo es válido hasta n = 5000), "
                        "así que el veredicto sale solo de Anderson-Darling")
    else:
        res["regla"] = f"α = {ALFA}; si las dos pruebas no coinciden, el resultado es no concluyente"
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


def etiqueta_subgrupo(g):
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
            detalle.append(f"'{etiqueta_subgrupo(g)}' (filas {texto})")
        otras = repetidas["g"].nunique() - len(detalle)
        sys.exit("Error: cada subgrupo debe ser un bloque de filas seguidas con la misma etiqueta, en orden de "
                 f"tiempo, y estas etiquetas reaparecen después de otras: {', '.join(detalle)}"
                 + (f" y {otras} más" if otras > 0 else "") + ". "
                 "Juntarlas mezclaría datos de momentos distintos en un solo subgrupo. Si la numeración reinicia "
                 "(por día, turno o lote), haz cada etiqueta única, por ejemplo agregando la fecha: '2026-01-09 L01'.")
    return [(etiqueta_subgrupo(g), v.to_numpy(dtype=float)) for g, v in datos.groupby("g", sort=False)["y"]]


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


def etiqueta(v) -> str:
    """Category label as text, so that 1, 1.0 and "1" are the same category."""
    if isinstance(v, (float, np.floating)) and float(v).is_integer():
        return str(int(v))
    return str(v).strip()


def etiquetas_parecidas(etiquetas) -> list[list[str]]:
    """Groups of distinct labels that look like one category typed in different ways.

    Two labels match when they are equal after ignoring case, accents and repeated spaces, or when
    both read as the same number ("1", "1.0", "1,0"). They are only reported, never merged: merging
    could hide a real difference, so the Green Belt decides and cleans the data.
    """
    def clave(t: str) -> str:
        t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
        t = " ".join(t.casefold().split())
        try:
            return etiqueta(float(t.replace(",", ".")))
        except ValueError:
            return t
    grupos: dict[str, set] = {}
    for t in set(etiquetas):
        grupos.setdefault(clave(t), set()).add(t)
    return sorted(sorted(g) for g in grupos.values() if len(g) > 1)


def kappa_fleiss(conteos: np.ndarray) -> float | None:
    """Fleiss' kappa for N subjects rated n times each into k categories.

    Source: Fleiss, J. L. (1971), "Measuring nominal scale agreement among many raters",
    Psychological Bulletin 76(5), 378-382, equations 2 to 9.
    conteos[i, j] = number of ratings of subject i in category j; every row sums to n.
      P_i  = (sum_j n_ij^2 - n) / (n (n - 1))     agreement on subject i
      P_o  = mean(P_i)                            observed agreement
      p_j  = sum_i n_ij / (N n)                   share of category j
      P_e  = sum_j p_j^2                          chance agreement
      kappa = (P_o - P_e) / (1 - P_e)
    Returns None when kappa is undefined: fewer than 2 ratings per subject, or a single
    category in every rating (P_e = 1, 0/0). Minitab reports "*" in that case.
    """
    conteos = np.asarray(conteos, dtype=float)
    n = conteos.sum(axis=1)
    if conteos.size == 0 or n.min() < 2 or n.min() != n.max():
        return None
    n = n[0]
    p_i = ((conteos ** 2).sum(axis=1) - n) / (n * (n - 1))
    p_j = conteos.sum(axis=0) / conteos.sum()
    p_e = float((p_j ** 2).sum())
    if math.isclose(p_e, 1.0):
        return None
    return (p_i.mean() - p_e) / (1 - p_e)


def kappa_cohen(x, y) -> float | None:
    """Cohen's kappa between two paired lists of ratings.

    Source: Cohen, J. (1960), "A coefficient of agreement for nominal scales", Educational and
    Psychological Measurement 20(1), 37-46. Used between pairs of appraisers only when each has one
    trial, as Minitab does (Attribute Agreement Analysis, methods and formulas for kappa statistics).
      P_o = share of pairs on the diagonal
      P_e = sum_k p_x(k) p_y(k), with each rater's own marginal shares
      kappa = (P_o - P_e) / (1 - P_e)
    Returns None when P_e = 1 (both raters used one and the same category).
    """
    x, y = np.asarray(x, dtype=object), np.asarray(y, dtype=object)
    cats = sorted(set(x) | set(y))
    p_o = float(np.mean(x == y))
    p_e = sum(float(np.mean(x == c)) * float(np.mean(y == c)) for c in cats)
    if math.isclose(p_e, 1.0):
        return None
    return (p_o - p_e) / (1 - p_e)


def nivel_kappa(k: float | None) -> str:
    # Criteria of conocimiento/dmaic-checklist.md (M2), the source of truth for this agent, and of
    # issue #12: 0.9 or more excellent, 0.7 to 0.9 acceptable, below 0.7 not acceptable. These are
    # common practice thresholds, not AIAG's: AIAG MSA 4th ed. (as quoted in Minitab's help for
    # Attribute Agreement Analysis) suggests kappa of at least 0.75 for good agreement.
    # The 1e-9 tolerance keeps an exact 0.7 from failing because of floating point error.
    if k is None:
        return "no calculable (una sola categoría en las calificaciones)"
    return ("excelente (≥0.9)" if k >= 0.9 - 1e-9 else "aceptable (0.7 a 0.9)" if k >= 0.7 - 1e-9
            else "NO aceptable (<0.7)")


def acuerdo(coinciden: int, partes: int, alfa: float = ALFA) -> dict:
    """Percent agreement with its exact 95 % confidence interval (Clopper-Pearson), as Minitab reports it.

    Source: Minitab, "Methods and formulas for assessment agreement in Attribute Agreement Analysis".
    With x of n parts in agreement and F the beta quantile function:
      0 < x < n:  lower = F(alfa/2; x, n - x + 1),  upper = F(1 - alfa/2; x + 1, n - x)
      x = 0:      lower = 0,                         upper = F(1 - alfa; 1, n) = 1 - alfa^(1/n)
      x = n:      lower = F(alfa; n, 1) = alfa^(1/n), upper = 1
    At 0 % and 100 % Minitab uses alfa instead of alfa/2, because only one side of the interval exists.
    """
    if coinciden == 0:
        bajo, alto = 0.0, float(stats.beta.ppf(1 - alfa, 1, partes))
    elif coinciden == partes:
        bajo, alto = float(stats.beta.ppf(alfa, partes, 1)), 1.0
    else:
        bajo = float(stats.beta.ppf(alfa / 2, coinciden, partes - coinciden + 1))
        alto = float(stats.beta.ppf(1 - alfa / 2, coinciden + 1, partes - coinciden))
    return {"partes_coinciden": coinciden, "partes": partes, "pct_acuerdo": r(100 * coinciden / partes, 2),
            "IC95_pct": [r(100 * bajo, 2), r(100 * alto, 2)]}


def cmd_kappa(a):
    """Attribute agreement analysis, as in Minitab "Attribute Agreement Analysis" and AIAG MSA 4th ed.

    * Within each appraiser: % of parts where all the appraiser's trials agree, and Fleiss' kappa
      with the trials as raters (Minitab, Attribute Agreement Analysis, methods and formulas)
    * Each appraiser vs standard: % of parts where every trial equals the standard, and Fleiss' kappa
      with a known standard: for each trial, the standard is a second rating of every part, then the
      mean over trials (Minitab default, "Methods and formulas for kappa statistics in Attribute
      Agreement Analysis"). AIAG MSA 4th ed. cross tabulates all trials against the reference with
      Cohen's kappa instead; the two differ slightly and Minitab's is the stricter one when an
      appraiser is biased, so the Green Belt sees the same number as in Minitab
    * Between appraisers: % of parts where every rating agrees, and Fleiss' kappa with every rating
      of every appraiser as a rater. Cohen's kappa for each pair of appraisers only when each has one
      trial, as Minitab does: with several trials, trial 1 of A and trial 1 of B are not linked, so
      pairing them would make kappa depend on the row order
    * All appraisers vs standard: % of parts where every rating equals the standard, and the mean of
      the per trial kappas of every appraiser against the standard (Minitab, same source)
    Trials are numbered in file order within each part and appraiser. The study must be balanced.
    """
    df = leer(a.archivo)
    cols = [a.parte, a.evaluador, a.resultado] + ([a.estandar] if a.estandar else [])
    for c in cols:
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    df = df[cols].copy()
    vacias = df[[a.parte, a.evaluador, a.resultado]].isna().any(axis=1)
    if vacias.all():
        sys.exit("Error: no hay filas completas con parte, evaluador y resultado.")
    if vacias.any():
        print(f"Aviso: {int(vacias.sum())} filas con parte, evaluador o resultado vacío se ignoraron.",
              file=sys.stderr)
    df = df[~vacias].copy()
    for c in cols:
        df[c] = df[c].map(lambda v: v if pd.isna(v) else etiqueta(v))
    df["_ensayo"] = df.groupby([a.parte, a.evaluador]).cumcount()
    parecidas = etiquetas_parecidas(list(df[a.resultado]) + (list(df[a.estandar].dropna()) if a.estandar else []))
    aviso_etiquetas = None
    if parecidas:
        aviso_etiquetas = ("Etiquetas que parecen la misma categoría escrita de distinta forma (mayúsculas, "
                           f"acentos, espacios o formato numérico): {parecidas}. Se tratan como categorías "
                           "distintas; si son la misma, corrige los datos y vuelve a correr el análisis.")
        print(f"Aviso: {aviso_etiquetas}", file=sys.stderr)

    partes = list(dict.fromkeys(df[a.parte]))
    evaluadores = list(dict.fromkeys(df[a.evaluador]))
    reps = df.groupby([a.parte, a.evaluador]).size().reindex(
        pd.MultiIndex.from_product([partes, evaluadores]), fill_value=0)
    if reps.nunique() != 1:
        # The expected count is the most common one; ties go to the larger count.
        esperado = int(reps.value_counts().sort_index(ascending=False).idxmax())
        malas = [f"parte {p}, evaluador {e}: {n}" for (p, e), n in reps.items() if n != esperado]
        lista = "; ".join(malas[:10]) + (f"; y {len(malas) - 10} más" if len(malas) > 10 else "")
        sys.exit("Error: el estudio debe ser balanceado: cada evaluador califica cada parte el mismo número "
                 f"de veces. Se esperaban {esperado} calificaciones y hay otro número en: {lista}. "
                 "Revisa calificaciones faltantes o repetidas.")
    ensayos = int(reps.iloc[0])
    categorias = sorted(set(df[a.resultado]) | (set(df[a.estandar].dropna()) if a.estandar else set()))

    estandar = None
    if a.estandar:
        por_parte = df.groupby(a.parte)[a.estandar].agg(lambda s: set(s.dropna()))
        malas = [str(p) for p, v in por_parte.items() if len(v) != 1]
        if malas:
            sys.exit(f"Error: cada parte necesita un solo valor de estándar; revisa las partes {malas}.")
        estandar = {p: next(iter(v)) for p, v in por_parte.items()}

    def matriz(sub: pd.DataFrame) -> np.ndarray:
        return pd.crosstab(sub[a.parte], sub[a.resultado]).reindex(columns=categorias, fill_value=0).values

    def todas_igual(sub: pd.DataFrame) -> int:
        return int((sub.groupby(a.parte)[a.resultado].nunique() == 1).sum())

    def kappas_vs_estandar(sub: pd.DataFrame) -> list:
        # Fleiss with a known standard (Minitab): each trial plus the standard gives 2 ratings per part.
        ref = pd.DataFrame({a.parte: list(estandar), a.resultado: list(estandar.values())})
        return [kappa_fleiss(matriz(pd.concat([t[[a.parte, a.resultado]], ref])))
                for _, t in sub.groupby("_ensayo")]

    def vs_estandar(sub: pd.DataFrame, kappas: list) -> dict:
        ref = sub[a.parte].map(estandar)
        ok = int((sub.assign(_ok=sub[a.resultado] == ref).groupby(a.parte)["_ok"].all()).sum())
        # The mean is undefined when any trial's kappa is (a single category in that trial and the standard).
        k = None if any(x is None for x in kappas) else float(np.mean(kappas))
        return {**acuerdo(ok, len(partes)), "kappa_fleiss": r(k), "evaluacion": nivel_kappa(k)}

    res: dict = {"diseno": {"partes": len(partes), "evaluadores": len(evaluadores), "ensayos": ensayos,
                            "categorias": categorias, "con_estandar": bool(a.estandar)}}
    alertas = [aviso_etiquetas] if aviso_etiquetas else []

    if ensayos >= 2:
        dentro = []
        for ev in evaluadores:
            sub = df[df[a.evaluador] == ev]
            k = kappa_fleiss(matriz(sub))
            dentro.append({"evaluador": ev, **acuerdo(todas_igual(sub), len(partes)),
                           "kappa_fleiss": r(k), "evaluacion": nivel_kappa(k)})
            if nivel_kappa(k).startswith("NO"):
                alertas.append(f"Repetibilidad de {ev}: kappa {r(k)} < 0.7")
        res["dentro_de_cada_evaluador"] = dentro
    else:
        res["dentro_de_cada_evaluador"] = "no aplica: se necesitan al menos 2 ensayos por evaluador"

    kappas_todos = []
    if estandar:
        cada = []
        for ev in evaluadores:
            sub = df[df[a.evaluador] == ev]
            ks = kappas_vs_estandar(sub)
            kappas_todos += ks
            fila = {"evaluador": ev, **vs_estandar(sub, ks)}
            cada.append(fila)
            if fila["evaluacion"].startswith("NO"):
                alertas.append(f"{ev} contra el estándar: kappa {fila['kappa_fleiss']} < 0.7")
        res["cada_evaluador_vs_estandar"] = cada

    if len(evaluadores) >= 2:
        k = kappa_fleiss(matriz(df))
        res["entre_evaluadores"] = {**acuerdo(todas_igual(df), len(partes)), "kappa_fleiss": r(k),
                                    "evaluacion": nivel_kappa(k)}
        if nivel_kappa(k).startswith("NO"):
            alertas.append(f"Entre evaluadores: kappa de Fleiss {r(k)} < 0.7")
        if ensayos == 1:
            pares = []
            for i, e1 in enumerate(evaluadores):
                for e2 in evaluadores[i + 1:]:
                    x = df[df[a.evaluador] == e1].set_index(a.parte)[a.resultado]
                    y = df[df[a.evaluador] == e2].set_index(a.parte)[a.resultado].reindex(x.index)
                    kc = kappa_cohen(x.values, y.values)
                    pares.append({"par": f"{e1} vs {e2}", "kappa_cohen": r(kc), "evaluacion": nivel_kappa(kc)})
                    if nivel_kappa(kc).startswith("NO"):
                        alertas.append(f"{e1} vs {e2}: kappa {r(kc)} < 0.7")
            res["pares_de_evaluadores_cohen"] = pares
        else:
            res["pares_de_evaluadores_cohen"] = (
                "no aplica: con varios ensayos, el ensayo 1 de un evaluador no está ligado al ensayo 1 "
                "de otro, y el kappa cambiaría con el orden de las filas (Minitab tampoco lo calcula). "
                "Usa el kappa de Fleiss entre evaluadores")
    else:
        res["entre_evaluadores"] = "no aplica: hay un solo evaluador"

    if estandar:
        res["todos_vs_estandar"] = vs_estandar(df, kappas_todos)
        global_, base = res["todos_vs_estandar"], "todos los evaluadores contra el estándar"
    elif len(evaluadores) >= 2:
        global_, base = res["entre_evaluadores"], "entre evaluadores (sin estándar)"
    else:
        global_, base = None, None
        res["conclusion"] = ("No se puede evaluar: con un solo evaluador y sin estándar solo hay repetibilidad. "
                             "Agrega el estándar o más evaluadores.")
    if base:
        # The level comes from the unrounded kappa (the "evaluacion" field), never from the rounded value,
        # so 0.69996 is not reported as acceptable.
        k_global = global_["kappa_fleiss"]
        if k_global is None:
            res["conclusion"] = ("No se puede evaluar: el kappa no existe porque las calificaciones (o un "
                                 "ensayo junto con el estándar) tienen una sola categoría. Incluye partes "
                                 "buenas y malas en el estudio.")
        else:
            res["conclusion"] = (f"Sistema de medición {global_['evaluacion'].split(' (')[0].upper()} "
                                 f"según kappa {base} = {k_global}"
                                 + ("; revisa las alertas" if alertas else ""))
    res["alertas"] = alertas or "ninguna"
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


# --------------------------------------------- DOE factorial completo 2^k
# Two level full factorial designs: generation of the run sheet and analysis of the results.
# References:
# * Effects, coefficients and sums of squares of a 2^k design: effect = contrast / (n 2^(k-1)),
#   coefficient = effect / 2, SS = contrast^2 / (n 2^k) = N_f * coefficient^2 (Montgomery, Design
#   and Analysis of Experiments, 8th ed., sec. 6.2 to 6.4, eq. 6.22 and 6.23).
# * Center points: the model keeps the intercept at the mean of the factorial runs and adds a
#   center point indicator; SS_curvature = n_F n_C (ybar_F - ybar_C)^2 / (n_F + n_C) with 1 df
#   (Montgomery, sec. 6.8; Minitab, Analyze Factorial Design, "Curvature" row).
# * Pure error and lack of fit: SS_PE pools the variation inside each repeated design point
#   (Montgomery, sec. 11.4.1; NIST/SEMATECH e-Handbook 4.4.4.3).
# * Unreplicated designs without error df: Lenth's pseudo standard error, s0 = 1.5 median|c|,
#   PSE = 1.5 median{|c| : |c| < 2.5 s0}, ME = t(0.975, m/3) PSE and
#   SME = t((1 + 0.95^(1/m)) / 2, m/3) PSE (Lenth, Technometrics 31(4), 1989, pp. 469-473;
#   Montgomery, sec. 6.5). Minitab uses the same PSE in its Pareto chart of effects.
# * Worked examples used in the tests: NIST/SEMATECH e-Handbook of Statistical Methods,
#   sec. 5.4.7.1 (ceramic strength 2^5) and sec. 5.5.9 (defective springs 2^3, Box and Bisgaard
#   1987), https://www.itl.nist.gov/div898/handbook/pri/section4/pri471.htm and
#   https://www.itl.nist.gov/div898/handbook/pri/section5/pri59.htm; Montgomery, Example 6.1
#   (plasma etch 2^3 with 2 replicates).
DOE_K_MAX = 7  # 128 runs per replicate; beyond this a fractional design is the usual choice
DOE_TOL = 1e-9


def _doe_terminos(factores: list[str], orden: int) -> list[tuple[int, ...]]:
    """Main effects and interactions up to `orden`, in the usual order (A, B, AB, ...)."""
    from itertools import combinations
    return [c for o in range(1, orden + 1) for c in combinations(range(len(factores)), o)]


def _doe_nombre(factores: list[str], termino: tuple[int, ...]) -> str:
    return "*".join(factores[i] for i in termino)


DOE_RESERVADOS = ("Constante", "PtCentral", "OrdenEstandar", "OrdenCorrida")


def _doe_sig(x, cifras: int = 4) -> float | None:
    """Rounds to 4 decimals, or to 4 significant figures when the value is below 1: a 3e-7 effect
    stays 3e-7 instead of rounding to 0.0, and 94402.5625 keeps its decimals."""
    if x is None or not math.isfinite(x):
        return None
    x = float(x)
    if x == 0:
        return 0.0
    decimales = max(cifras, cifras - 1 - math.floor(math.log10(abs(x))))
    return round(x, decimales) + 0.0  # "+ 0.0" turns -0.0 into 0.0


def _doe_validar_nombres(factores: list[str], y: str) -> None:
    if len(set(factores)) != len(factores):
        sys.exit("Error: hay factores repetidos en --factores; cada factor debe aparecer una sola vez.")
    if y in factores:
        sys.exit(f"Error: la respuesta '{y}' no puede ser también un factor.")
    for nombre in (*factores, y):
        if nombre in DOE_RESERVADOS or "*" in nombre:
            sys.exit(f"Error: el nombre '{nombre}' no se puede usar. Los nombres reservados son "
                     f"{', '.join(DOE_RESERVADOS)} y no puede llevar '*'. Elige otro nombre.")


def _doe_validar_k(k: int) -> None:
    if k < 2:
        sys.exit("Error: un DOE factorial necesita al menos 2 factores. Con 1 factor usa 'prueba-t' o 'anova'.")
    if k > DOE_K_MAX:
        sys.exit(f"Error: {k} factores dan {2 ** k} corridas por réplica. El máximo es {DOE_K_MAX} factores; "
                 "con más factores usa un diseño fraccionado o un tamizado previo.")


def cmd_doe_diseno(a):
    factores = a.factores
    _doe_validar_k(len(factores))
    _doe_validar_nombres(factores, a.y)
    if a.replicas < 1 or a.centros < 0:
        sys.exit("Error: --replicas debe ser ≥ 1 y --centros ≥ 0.")
    salida_csv = Path(a.salida)
    if salida_csv.suffix.lower() not in (".csv", ".xlsx"):
        sys.exit(f"Error: --salida debe terminar en .csv o .xlsx, no en '{salida_csv.suffix}'.")
    if salida_csv.exists():
        sys.exit(f"Error: '{salida_csv}' ya existe. Elige otro nombre para no borrar datos capturados.")
    k = len(factores)
    # Standard (Yates) order: the first factor alternates fastest.
    base = [[1 if (i >> j) & 1 else -1 for j in range(k)] for i in range(2 ** k)]
    filas = [fila for _ in range(a.replicas) for fila in base] + [[0] * k] * a.centros
    df = pd.DataFrame(filas, columns=factores)
    df.insert(0, "OrdenEstandar", np.arange(1, len(df) + 1))
    # Without --semilla a seed is drawn and reported, so the random order can be reproduced.
    semilla = a.semilla if a.semilla is not None else int(np.random.SeedSequence().entropy % 2 ** 32)
    rng = np.random.default_rng(semilla)
    df.insert(1, "OrdenCorrida", rng.permutation(len(df)) + 1)
    df[a.y] = np.nan
    df = df.sort_values("OrdenCorrida")
    salida_csv.parent.mkdir(parents=True, exist_ok=True)
    if salida_csv.suffix.lower() == ".xlsx":
        df.to_excel(salida_csv, index=False)  # openpyxl; leer() reads it back
    else:
        df.to_csv(salida_csv, index=False)
    return {"tipo": f"diseño factorial completo 2^{k}", "factores": factores, "replicas": a.replicas,
            "puntos_centrales": a.centros, "corridas": int(len(df)), "semilla": semilla, "archivo": str(salida_csv),
            "instrucciones": f"Corre el experimento en el orden de 'OrdenCorrida' y anota la respuesta en '{a.y}'. "
                             "-1 es el nivel bajo, +1 el alto y 0 el punto central de cada factor."}


def _doe_codificar(df: pd.DataFrame, factores: list[str]) -> tuple[pd.DataFrame, dict]:
    """Codes each factor to -1, 0, +1 with (x - middle) / half range. Already coded columns stay the same."""
    codigos, conversion = pd.DataFrame(index=df.index), {}
    for f in factores:
        x = pd.to_numeric(df[f], errors="coerce")
        if x.isna().any():
            sys.exit(f"Error: el factor '{f}' tiene celdas vacías o no numéricas. Usa -1 y +1 (y 0 para puntos "
                     "centrales) o los valores numéricos de los niveles.")
        bajo, alto = float(x.min()), float(x.max())
        if alto - bajo <= DOE_TOL:
            sys.exit(f"Error: el factor '{f}' tiene un solo nivel; un factor del DOE necesita dos.")
        c = (x - (bajo + alto) / 2) / ((alto - bajo) / 2)
        redondo = c.round()
        if not (np.abs(c - redondo) < 1e-6).all():
            sys.exit(f"Error: el factor '{f}' tiene niveles que no son bajo, alto o el punto medio exacto "
                     f"({sorted(x.unique().tolist())}). Un DOE de 2 niveles solo admite esos tres valores.")
        codigos[f] = redondo.astype(int)
        if not (math.isclose(bajo, -1) and math.isclose(alto, 1)):
            conversion[f] = {"-1": bajo, "+1": alto}
    return codigos, conversion


def _doe_lenth(efectos: np.ndarray, alfa: float) -> dict:
    m = len(efectos)
    c = np.abs(efectos)
    s0 = 1.5 * np.median(c)
    pse = 1.5 * np.median(c[c < 2.5 * s0]) if (c < 2.5 * s0).any() else 0.0
    if pse <= 0:
        return {"PSE": 0.0, "ME": None, "SME": None}
    d = m / 3
    me = stats.t.ppf(1 - alfa / 2, d) * pse
    sme = stats.t.ppf((1 + (1 - alfa) ** (1 / m)) / 2, d) * pse
    return {"PSE": pse, "ME": me, "SME": sme, "gl": d}


def cmd_doe(a):
    import statsmodels.api as sm
    factores = a.factores
    k = len(factores)
    _doe_validar_k(k)
    _doe_validar_nombres(factores, a.y)
    df = leer(a.archivo)
    for c in [*factores, a.y]:
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    y = pd.to_numeric(df[a.y], errors="coerce")
    y = y.where(np.isfinite(y))  # "inf" is not a measurement: it is dropped like a blank
    faltantes = int(y.isna().sum())
    if faltantes:
        print(f"Aviso: {faltantes} corridas con respuesta vacía, no numérica o infinita en '{a.y}' se ignoraron.",
              file=sys.stderr)
    df = df.loc[y.notna()]
    y = y.loc[y.notna()].astype(float)
    if len(df) == 0:
        sys.exit(f"Error: la columna '{a.y}' no tiene respuestas numéricas.")
    x, conversion = _doe_codificar(df, factores)

    centro = (x == 0).all(axis=1)
    factorial = (x != 0).all(axis=1)
    if not (centro | factorial).all():
        sys.exit("Error: hay corridas con unos factores en 0 y otros en ±1. Solo se admiten puntos factoriales "
                 "(todos en ±1) y puntos centrales (todos en 0).")
    xf = x.loc[factorial]
    celdas = xf.groupby(factores).size()
    if len(celdas) < 2 ** k:
        sys.exit(f"Error: faltan combinaciones del diseño: hay {len(celdas)} de {2 ** k}. Revisa las corridas "
                 "perdidas o sin respuesta; un factorial completo necesita todas.")
    if celdas.nunique() != 1:
        tipica = int(celdas.value_counts().idxmax())  # the most common count; ties go to the first seen
        raras = [(comb, int(n)) for comb, n in celdas.items() if n != tipica]
        detalle = "; ".join(f"{dict(zip(factores, comb))} tiene {n}" for comb, n in raras[:3])
        if len(raras) > 3:
            detalle += f"; y {len(raras) - 3} más"
        sys.exit(f"Error: el diseño no está balanceado: la mayoría de las combinaciones tiene {tipica} corridas con "
                 f"respuesta y {detalle}. Quita la corrida de más o repite las que faltan.")
    replicas = int(celdas.iloc[0])
    n_f, n_c = int(factorial.sum()), int(centro.sum())

    orden = a.orden if a.orden is not None else k
    if not 1 <= orden <= k:
        sys.exit(f"Error: --orden debe estar entre 1 y {k}.")
    terminos = _doe_terminos(factores, orden)
    nombres = [_doe_nombre(factores, t) for t in terminos]
    X = pd.DataFrame({nm: x[[factores[i] for i in t]].prod(axis=1).astype(float) for nm, t in zip(nombres, terminos)},
                     index=x.index)
    if n_c:
        X["PtCentral"] = centro.astype(float)
    X.insert(0, "Constante", 1.0)
    n, p = len(y), X.shape[1]
    gl_e = n - p
    ss_t = float(((y - y.mean()) ** 2).sum())
    # The response does not vary when its range is within a few units of the float resolution at its
    # magnitude. Comparing to the sum of y^2 would reject 1000.067 to 1000.090 mm (large mean, small spread).
    if float(y.max() - y.min()) <= 64 * float(np.spacing(float(np.abs(y).max()))):
        sys.exit(f"Error: la respuesta '{a.y}' no varía entre corridas; no hay efectos que estimar.")

    modelo = sm.OLS(y, X).fit()
    coef = modelo.params
    efectos = {nm: 2 * float(coef[nm]) for nm in nombres}
    ss = {nm: n_f * float(coef[nm]) ** 2 for nm in nombres}  # orthogonal columns, Montgomery eq. 6.23
    ss_curv = None
    if n_c:
        yf, yc = y.loc[factorial].mean(), y.loc[centro].mean()
        ss_curv = n_f * n_c * (yf - yc) ** 2 / (n_f + n_c)
    ss_e = float((modelo.resid ** 2).sum())
    ms_e = ss_e / gl_e if gl_e > 0 else None

    res = {"tipo": f"DOE factorial completo 2^{k}", "respuesta": a.y,
           "diseno": {"factores": factores, "replicas": replicas, "corridas_factoriales": n_f,
                      "puntos_centrales": n_c, "orden_maximo_del_modelo": orden}}
    if conversion:
        res["codificacion"] = conversion
    tabla = []
    for nm in nombres:
        fila = {"termino": nm, "efecto": _doe_sig(efectos[nm]), "coef": _doe_sig(coef[nm]), "SS": _doe_sig(ss[nm])}
        tabla.append(fila)

    if ms_e is not None and ms_e > DOE_TOL * ss_t:
        se = math.sqrt(ms_e / n_f)  # standard error of a coefficient
        for fila, nm in zip(tabla, nombres):
            f_val = ss[nm] / ms_e
            pv = float(stats.f.sf(f_val, 1, gl_e))
            fila.update({"t": _doe_sig(coef[nm] / se), "F": _doe_sig(f_val), "p": r_p(pv), "significativo": bool(pv < ALFA)})
        anova = {"error": {"gl": gl_e, "SS": _doe_sig(ss_e), "MS": _doe_sig(ms_e)},
                 "total": {"gl": n - 1, "SS": _doe_sig(ss_t)}}
        if ss_curv is not None:
            p_curv = float(stats.f.sf(ss_curv / ms_e, 1, gl_e))
            anova["curvatura"] = {"gl": 1, "SS": _doe_sig(ss_curv), "F": _doe_sig(ss_curv / ms_e), "p": r_p(p_curv),
                                  "conclusion": "Hay curvatura: el modelo lineal no basta en el centro; considera "
                                                "una superficie de respuesta" if p_curv < ALFA
                                  else "Sin evidencia de curvatura en el centro del diseño"}
        # Pure error: replicated design points (factorial cells and the center group).
        grupos = y.groupby([x[f] for f in factores])
        ss_pe = float(sum(((g - g.mean()) ** 2).sum() for _, g in grupos))
        gl_pe = int(sum(len(g) - 1 for _, g in grupos))
        gl_lof = gl_e - gl_pe
        if gl_pe > 0 and gl_lof > 0 and ss_pe > 0:
            ss_lof = ss_e - ss_pe
            p_lof = float(stats.f.sf((ss_lof / gl_lof) / (ss_pe / gl_pe), gl_lof, gl_pe))
            anova["falta_de_ajuste"] = {"gl": gl_lof, "SS": _doe_sig(ss_lof), "p": r_p(p_lof)}
            anova["error_puro"] = {"gl": gl_pe, "SS": _doe_sig(ss_pe)}
        res["metodo_significancia"] = f"ANOVA con {gl_e} gl de error, F = MS término / MS error"
        res["anova"] = anova
        res["S"] = _doe_sig(math.sqrt(ms_e))
        res["R2"] = r(1 - ss_e / ss_t)
        res["R2_ajustado"] = r(1 - ms_e / (ss_t / (n - 1)))
        res["normalidad_residuos"] = (prueba_normalidad(modelo.resid.values)["conclusion"] if gl_e >= 3
                                      else "Pocos grados de libertad de error para evaluar normalidad")
        umbral, etiqueta = stats.t.ppf(1 - ALFA / 2, gl_e), "t crítico"
        estandarizados = {nm: coef[nm] / se for nm in nombres}
    else:
        if ms_e is not None:
            print("Aviso: el modelo ajusta los datos sin error (residuos en cero); se usa el método de Lenth.",
                  file=sys.stderr)
        lenth = _doe_lenth(np.array([efectos[nm] for nm in nombres]), ALFA)
        if lenth["ME"] is None:
            sys.exit("Error: el pseudo error estándar de Lenth es 0 (la mayoría de los efectos valen 0). "
                     "Revisa los datos; no se puede juzgar la significancia.")
        for fila, nm in zip(tabla, nombres):
            fila.update({"t_Lenth": _doe_sig(efectos[nm] / lenth["PSE"]),
                         "significativo": bool(abs(efectos[nm]) > lenth["ME"])})
        res["metodo_significancia"] = ("Sin réplicas ni gl de error: método de Lenth (PSE). Un efecto es "
                                       "significativo si |efecto| > ME; si además supera SME, la evidencia es fuerte.")
        res["lenth"] = {"PSE": _doe_sig(lenth["PSE"]), "gl": r(lenth["gl"], 2), "ME": _doe_sig(lenth["ME"]),
                        "SME": _doe_sig(lenth["SME"])}
        if n_c:
            causa = ("hay un solo punto central" if n_c == 1 else
                     f"los {n_c} puntos centrales no dan un error estimable con el modelo completo")
            res["curvatura"] = (f"No se puede probar la curvatura: {causa}. Agrega puntos centrales con respuestas "
                                "propias o usa --orden menor.")
        umbral, etiqueta = lenth["ME"] / lenth["PSE"], "ME de Lenth / PSE"
        estandarizados = {nm: efectos[nm] / lenth["PSE"] for nm in nombres}

    res["efectos"] = tabla
    significativos = [f["termino"] for f in tabla if f["significativo"]]
    res["terminos_significativos"] = significativos or "ninguno"
    res["ecuacion_codificada"] = f"{a.y} = {_doe_sig(coef['Constante'])}" + "".join(
        f" {'+' if coef[nm] >= 0 else '-'} {_doe_sig(abs(coef[nm]))}·{nm}" for nm in nombres)
    res["nota"] = ("Interpreta primero las interacciones significativas con su gráfica: si A*B es significativa, "
                   "el efecto de A depende del nivel de B. Quita los términos de orden alto que no aporten "
                   "(por ejemplo --orden 2) y vuelve a correr para tener más gl de error.")
    if a.graficas:
        res["graficas"] = _doe_graficas(Path(a.graficas), factores, x.loc[factorial], y.loc[factorial],
                                        y.loc[centro] if n_c else None, nombres, efectos, estandarizados,
                                        umbral, etiqueta, a.y, conversion)
    return res


def _doe_graficas(carpeta: Path, factores, xf, yf, yc, nombres, efectos, estandarizados, umbral, etiqueta, ny,
                  conversion=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    carpeta.mkdir(parents=True, exist_ok=True)
    rutas = {}
    k = len(factores)
    media = yf.mean()
    lo, hi = float(yf.min()), float(yf.max())
    conversion = conversion or {}

    def nivel(f, v):  # real level of a factor when the file had them, else -1 / +1
        return f"{conversion[f]['-1' if v < 0 else '+1']:g}" if f in conversion else f"{v:+d}"

    # Main effects: mean response at each level of each factor.
    fig, ejes = plt.subplots(1, k, figsize=(2.6 * k + 1, 3.4), sharey=True)
    for ax, f in zip(ejes, factores):
        m = yf.groupby(xf[f]).mean()
        ax.plot([-1, 1], [m[-1], m[1]], "o-")
        ax.axhline(media, ls="--", c="gray", lw=0.8)
        if yc is not None:
            ax.plot([0], [yc.mean()], "s", c="r", ms=5)
        ax.set_xticks([-1, 1]); ax.set_xticklabels([nivel(f, -1), nivel(f, 1)])
        ax.set_title(f); ax.set_xlim(-1.4, 1.4)
    ejes[0].set_ylabel(f"Media de {ny}")
    fig.suptitle("Gráfica de efectos principales"); fig.tight_layout()
    rutas["efectos_principales"] = str(carpeta / "doe_efectos_principales.png")
    fig.savefig(rutas["efectos_principales"], dpi=120); plt.close(fig)

    # Interactions: one panel per pair, lines for each level of the second factor.
    pares = [(i, j) for i in range(k) for j in range(i + 1, k)]
    cols = min(3, len(pares)); filas = math.ceil(len(pares) / cols)
    fig, ejes = plt.subplots(filas, cols, figsize=(3.6 * cols, 3.2 * filas), squeeze=False)
    for ax, (i, j) in zip(ejes.flat, pares):
        m = yf.groupby([xf[factores[i]], xf[factores[j]]]).mean()
        for nv, estilo in ((-1, "o-"), (1, "s--")):
            ax.plot([-1, 1], [m[(-1, nv)], m[(1, nv)]], estilo, label=f"{factores[j]} = {nivel(factores[j], nv)}")
        ax.set_xticks([-1, 1]); ax.set_xticklabels([nivel(factores[i], -1), nivel(factores[i], 1)])
        ax.set_xlabel(factores[i]); ax.set_title(f"{factores[i]}*{factores[j]}")
        ax.set_ylim(lo - 0.05 * (hi - lo), hi + 0.05 * (hi - lo)); ax.legend(fontsize=7)
    for ax in list(ejes.flat)[len(pares):]:
        ax.axis("off")
    fig.suptitle(f"Gráfica de interacciones (media de {ny})"); fig.tight_layout()
    rutas["interacciones"] = str(carpeta / "doe_interacciones.png")
    fig.savefig(rutas["interacciones"], dpi=120); plt.close(fig)

    # Pareto of standardized effects with the reference line.
    orden = sorted(nombres, key=lambda nm: abs(estandarizados[nm]))
    fig, ax = plt.subplots(figsize=(7, 0.35 * len(nombres) + 1.5))
    ax.barh(orden, [abs(estandarizados[nm]) for nm in orden],
            color=["tab:red" if abs(estandarizados[nm]) > umbral else "tab:blue" for nm in orden])
    ax.axvline(umbral, ls="--", c="k", label=f"{etiqueta} = {umbral:.3g}")
    ax.set_xlabel("|efecto estandarizado|"); ax.set_title(f"Pareto de efectos estandarizados (α = {ALFA})")
    ax.legend(); fig.tight_layout()
    rutas["pareto"] = str(carpeta / "doe_pareto_efectos.png")
    fig.savefig(rutas["pareto"], dpi=120); plt.close(fig)

    # Normal probability plot of the effects (Daniel's plot).
    e = np.array([efectos[nm] for nm in nombres])
    idx = np.argsort(e)
    m = len(e)
    z = stats.norm.ppf((np.arange(1, m + 1) - 0.5) / m)
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.plot(e[idx], z, "o")
    for pos, i in enumerate(idx):
        if abs(estandarizados[nombres[i]]) > umbral:
            ax.annotate(nombres[i], (e[i], z[pos]), xytext=(4, 2), textcoords="offset points", fontsize=8, c="tab:red")
    ax.axvline(0, c="gray", lw=0.8)
    ax.set_xlabel("Efecto"); ax.set_ylabel("Cuantil normal"); ax.set_title("Gráfica normal de efectos")
    fig.tight_layout()
    rutas["normal_efectos"] = str(carpeta / "doe_normal_efectos.png")
    fig.savefig(rutas["normal_efectos"], dpi=120); plt.close(fig)
    return rutas


def cmd_pareto(a):
    df = leer(a.archivo)
    for nombre in filter(None, (a.categoria, a.cantidad)):
        if nombre not in df.columns:
            sys.exit(f"Error: no existe la columna '{nombre}'. Columnas: {list(df.columns)}")
    categoria = df[a.categoria]
    # Un vacío convierte los códigos enteros en decimales (101 pasa a 101.0): se restauran.
    if pd.api.types.is_float_dtype(categoria) and (categoria.dropna() % 1 == 0).all():
        categoria = categoria.astype("Int64")
    categoria = categoria.astype("string").str.strip().replace("", pd.NA)
    cantidad = pd.to_numeric(df[a.cantidad], errors="coerce") if a.cantidad else pd.Series(1, index=df.index)
    validas = categoria.notna() & cantidad.notna()
    ignoradas = int((~validas).sum())
    if ignoradas:
        print(f"Aviso: {ignoradas} filas sin categoría o sin cantidad numérica se ignoraron.", file=sys.stderr)
    if (cantidad[validas] < 0).any():
        sys.exit("Error: la cantidad no puede ser negativa")
    # Orden de mayor a menor; los empates quedan en orden alfabético.
    totales = cantidad[validas].groupby(categoria[validas]).sum().sort_index().sort_values(
        ascending=False, kind="stable")
    total = totales.sum()
    if not total > 0:
        sys.exit("Error: no hay datos para el Pareto (el total es 0)")
    pct = 100 * totales / total
    acumulado = 100 * totales.cumsum() / total
    # Incluye la categoría con la que se alcanza el 80 %.
    hasta_80 = int((acumulado < 80 - 1e-9).sum()) + 1
    numero = lambda v: int(v) if float(v).is_integer() else r(v)
    res = {"total": numero(total), "filas_ignoradas": ignoradas,
           "tabla": [{"categoria": str(k), "conteo": numero(v), "pct": r(pct[k], 2),
                      "pct_acumulado": r(acumulado[k], 2)} for k, v in totales.items()],
           "categorias_hasta_80pct": [str(k) for k in totales.index[:hasta_80]]}
    if a.grafica:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 6))
        posiciones = np.arange(len(totales))
        ax.bar(posiciones, totales.values)
        ax.set_xticks(posiciones, [str(k) for k in totales.index], rotation=45, ha="right")
        ax.set_ylim(0, total)  # misma escala que el eje de porcentaje
        ax.set_ylabel(a.cantidad or "Conteo")
        ax.set_title(f"Pareto: {a.categoria}")
        derecho = ax.twinx()
        derecho.plot(posiciones, acumulado.values, "o-", c="r")
        derecho.axhline(80, ls="--", c="gray")
        derecho.set_ylim(0, 100)
        derecho.set_ylabel("% acumulado")
        fig.tight_layout(); fig.savefig(a.grafica, dpi=120); plt.close(fig)
        res["grafica"] = a.grafica
    return res


# --------------------------------------------------- cartas p y u (atributos)
# One row per sample, in time order. Each point gets its own limits from its own size:
#   p chart: pbar = sum(d_i) / sum(n_i), limits pbar +- 3 sqrt(pbar (1 - pbar) / n_i)
#   u chart: ubar = sum(c_i) / sum(n_i), limits ubar +- 3 sqrt(ubar / n_i)
# A negative lower limit is set to 0, and on the p chart an upper limit above 1 is set to 1,
# since a proportion can never be outside [0, 1]: the qcc R package (limits.p uses pmax(0, .) and
# pmin(1, .)) and Minitab do the same. The cap never changes a signal, because no point can pass 1.
# Sources: Montgomery, Introduction to Statistical Quality
# Control, 7th ed. (2013), sections 7.2.1, 7.2.2 (variable sample size) and 7.3.1;
# NIST/SEMATECH e-Handbook of Statistical Methods, sections 6.3.3.1 and 6.3.3.2;
# Minitab, P chart and U chart, methods and formulas.
def datos_atributos(df: pd.DataFrame, conteo: str, tamano: str, tamano_entero: bool) -> pd.DataFrame:
    """Counts and sizes per sample, with the data row number (1 based) kept as the sample label."""
    for c in (conteo, tamano):
        if c not in df.columns:
            sys.exit(f"Error: no existe la columna '{c}'. Columnas: {list(df.columns)}")
    datos = pd.DataFrame({"c": pd.to_numeric(df[conteo], errors="coerce"),
                          "n": pd.to_numeric(df[tamano], errors="coerce")})
    # The text "inf" or "-inf" becomes infinity, which is not a count or a size: it is dropped like a
    # blank, with the same warning, as columna() does (PR #38).
    datos = datos.where(np.isfinite(datos))
    datos.index = datos.index + 1
    faltantes = int(datos.isna().any(axis=1).sum())
    if faltantes:
        print(f"Aviso: {faltantes} filas con un valor vacío, no numérico o infinito en '{conteo}' o '{tamano}' "
              "se ignoraron.", file=sys.stderr)
    datos = datos.dropna()
    if len(datos) < 2:
        sys.exit("Error: se necesitan al menos 2 muestras para calcular límites de control.")
    malas = list(datos.index[datos["n"] <= 0])
    if malas:
        sys.exit(f"Error: '{tamano}' debe ser mayor que 0. Revisa las filas de datos {malas}.")
    malas = list(datos.index[(datos["c"] < 0) | (datos["c"] != datos["c"].round())])
    if malas:
        sys.exit(f"Error: '{conteo}' debe ser un conteo entero de 0 o más. Revisa las filas de datos {malas}.")
    if tamano_entero:
        malas = list(datos.index[datos["n"] != datos["n"].round()])
        if malas:
            sys.exit(f"Error: '{tamano}' debe ser un número entero de piezas. Revisa las filas de datos {malas}.")
    return datos


def carta_atributos(a, tipo: str) -> dict:
    """p chart (tipo "p") or u chart (tipo "u") with per point limits and rules 1 and 2."""
    if tipo == "p":
        conteo, tamano = a.defectuosos, a.tamano
    else:
        conteo, tamano = a.defectos, a.unidades
    datos = datos_atributos(leer(a.archivo), conteo, tamano, tamano_entero=(tipo == "p"))
    c, n = datos["c"].to_numpy(dtype=float), datos["n"].to_numpy(dtype=float)
    if tipo == "p":
        malas = list(datos.index[c > n])
        if malas:
            sys.exit(f"Error: hay más defectuosos que piezas inspeccionadas en las filas de datos {malas}.")
    if not (np.isfinite(c.sum()) and np.isfinite(n.sum())):
        # Finite values so large that their sum overflows: no valid chart can come out of them.
        sys.exit(f"Error: los valores de '{conteo}' o '{tamano}' son demasiado grandes para sumarlos. "
                 "Revisa que los datos no tengan valores fuera de escala.")
    lc = float(c.sum() / n.sum())
    if lc == 0:
        sys.exit(f"Error: no hay ningún {'defectuoso' if tipo == 'p' else 'defecto'} en los datos, así que "
                 "la línea central es 0 y no se pueden calcular límites. Junta más muestras o muestras más grandes.")
    if tipo == "p" and lc == 1:
        sys.exit("Error: todas las piezas son defectuosas, así que p promedio es 1 y no se pueden calcular "
                 "límites. Revisa los datos o la definición de defectuoso.")
    sigma = np.sqrt(lc * (1 - lc) / n) if tipo == "p" else np.sqrt(lc / n)
    tope = 1.0 if tipo == "p" else math.inf  # a proportion cannot pass 1, see the sources above
    lcs, lci = np.minimum(tope, lc + 3 * sigma), np.maximum(0.0, lc - 3 * sigma)
    valores = c / n
    muestras = [int(m) for m in datos.index]

    def tam(x):
        return int(x) if float(x).is_integer() else r(x, 6)

    fuera = [{"muestra": muestras[i], "n": tam(n[i]), tipo: r(valores[i], 6),
              "LCI": r(lci[i], 6), "LCS": r(lcs[i], 6)}
             for i in range(len(valores)) if valores[i] > lcs[i] or valores[i] < lci[i]]
    corridas = [muestras[i] for i in corridas_mismo_lado(valores, lc)]
    tamanos = sorted(set(n.tolist()))
    if len(tamanos) == 1:
        carta = {"LC": r(lc, 6), "LCS": r(lcs[0], 6), "LCI": r(lci[0], 6)}
        tamano_txt = tam(tamanos[0])
    else:
        carta = {"LC": r(lc, 6), "limites_por_tamano": [
            {"n": tam(t), "LCS": r(min(tope, lc + 3 * s), 6), "LCI": r(max(0.0, lc - 3 * s), 6)}
            for t in tamanos
            for s in [math.sqrt(lc * (1 - lc) / t) if tipo == "p" else math.sqrt(lc / t)]]}
        tamano_txt = f"variable ({tam(tamanos[0])} a {tam(tamanos[-1])})"
    avisos = []
    if len(valores) < 20:
        avisos.append(f"Solo hay {len(valores)} muestras; se recomiendan 20 a 25 o más para fijar límites confiables.")
    estable = not fuera and not corridas
    res = {"tipo": tipo, "muestras": len(valores),
           ("tamano_muestra" if tipo == "p" else "unidades_por_muestra"): tamano_txt,
           ("total_inspeccionado" if tipo == "p" else "total_unidades"): tam(n.sum()),
           ("total_defectuosos" if tipo == "p" else "total_defectos"): int(c.sum()),
           f"carta_{tipo}": carta,
           "regla1_puntos_fuera_de_limites": fuera or "ninguno",
           "regla2_9_seguidos_mismo_lado_termina_en_muestra": corridas or "ninguno"}
    if avisos:
        res["avisos"] = avisos
    res["conclusion"] = ("Proceso estable (sin señales de causas especiales)" if estable
                         else "Proceso INESTABLE: investigar causas especiales antes de calcular capacidad")
    if a.grafica:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.ticker import MaxNLocator
        fig, ax = plt.subplots(figsize=(10, 4))
        i = np.array(muestras)  # same labels as the text output
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.plot(i, valores, "o-", ms=3)
        ax.axhline(lc, c="g")
        for lim_ in (lcs, lci):
            ax.plot(i, lim_, ls="--", c="r", drawstyle="steps-mid")
        ax.set_title(f"Carta {tipo}: {conteo} / {tamano}")
        ax.set_xlabel("Muestra (fila de datos, en orden del archivo)")
        fig.tight_layout(); fig.savefig(a.grafica, dpi=120)
        plt.close(fig)
        res["grafica"] = a.grafica
    return res


def cmd_carta_p(a):
    return carta_atributos(a, "p")


def cmd_carta_u(a):
    return carta_atributos(a, "u")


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
    s = nuevo("kappa", cmd_kappa, "Concordancia por atributos (Kappa de Fleiss y Cohen)")
    s.add_argument("--parte", required=True); s.add_argument("--evaluador", required=True)
    s.add_argument("--resultado", required=True); s.add_argument("--estandar", help="Columna del valor de referencia")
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
    s = nuevo("carta-p", cmd_carta_p, "Carta de control p (proporción de defectuosos, tamaño variable)")
    s.add_argument("--defectuosos", required=True, help="Columna con el número de piezas defectuosas por muestra")
    s.add_argument("--tamano", required=True, help="Columna con el número de piezas inspeccionadas por muestra")
    s.add_argument("--grafica", help="Ruta PNG de salida")
    s = nuevo("carta-u", cmd_carta_u, "Carta de control u (defectos por unidad, tamaño variable)")
    s.add_argument("--defectos", required=True, help="Columna con el número de defectos por muestra")
    s.add_argument("--unidades", required=True, help="Columna con las unidades de inspección por muestra")
    s.add_argument("--grafica", help="Ruta PNG de salida")

    # DOE 2^k
    s = nuevo("doe-diseno", cmd_doe_diseno, "Genera la hoja de corridas de un factorial 2^k", archivo=False)
    s.add_argument("--factores", nargs="+", required=True); s.add_argument("--salida", required=True)
    s.add_argument("--replicas", type=int, default=1); s.add_argument("--centros", type=int, default=0)
    s.add_argument("--semilla", type=int); s.add_argument("--y", default="Y")
    s = nuevo("doe", cmd_doe, "Analiza un factorial 2^k: efectos, ANOVA, Lenth y gráficas")
    s.add_argument("--y", required=True); s.add_argument("--factores", nargs="+", required=True)
    s.add_argument("--orden", type=int, help="Orden máximo de interacción en el modelo (por defecto, todas)")
    s.add_argument("--graficas", help="Carpeta donde guardar las gráficas PNG")

    s = nuevo("pareto", cmd_pareto, "Análisis de Pareto")
    s.add_argument("--categoria", required=True)
    s.add_argument("--cantidad", help="Columna con la cantidad (si no, se cuentan filas)")
    s.add_argument("--grafica", help="Ruta PNG de salida")

    a = ap.parse_args()
    salida(a.fn(a), a.json)


if __name__ == "__main__":
    main()
