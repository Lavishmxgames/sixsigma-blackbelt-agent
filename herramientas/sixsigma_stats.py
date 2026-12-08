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
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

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


def indices_capacidad(media: float, s: float, lie: float | None, lse: float | None) -> tuple:
    """Cp, Cpk, CPU, CPL for a normal process (AIAG SPC manual, 2nd ed., ch. 4):
    CPU = (LSE - mean) / 3s, CPL = (mean - LIE) / 3s, Cp = (LSE - LIE) / 6s, Cpk = min(CPU, CPL).
    With the overall sigma the same formulas give Pp, Ppk, PPU, PPL. One-sided specs give None."""
    cpu = (lse - media) / (3 * s) if lse is not None else None
    cpl = (media - lie) / (3 * s) if lie is not None else None
    cp = (lse - lie) / (6 * s) if lse is not None and lie is not None else None
    ck = min(v for v in (cpu, cpl) if v is not None)
    return cp, ck, cpu, cpl


def nivel_capacidad(c: float | None) -> str | None:
    if c is None:
        return None
    return "capaz (≥1.33)" if c >= 1.33 else "marginal (1.00 a 1.33)" if c >= 1.0 else "NO capaz (<1.00)"


def cmd_capacidad(a):
    # Non-normal methods, see the block "capacidad para datos no normales" below.
    if getattr(a, "transformacion", None) == "box-cox":
        return capacidad_box_cox(a)
    if getattr(a, "lambda_", None) is not None:
        sys.exit("Error: --lambda solo se usa con --transformacion box-cox")
    if getattr(a, "percentiles", None):
        return capacidad_percentiles(a)
    df = leer(a.archivo)
    x = columna(df, a.col)
    if a.lie is None and a.lse is None:
        sys.exit("Error: indica al menos --lie o --lse")
    media, s_total = x.mean(), x.std(ddof=1)
    s_dentro, metodo = sigma_dentro(df, a.col, a.subgrupo)
    cp, cpk, cpu, cpl = indices_capacidad(media, s_dentro, a.lie, a.lse)
    pp, ppk, ppu, ppl = indices_capacidad(media, s_total, a.lie, a.lse)
    # PPM esperados (largo plazo, desviación total)
    ppm = 0.0
    if a.lse is not None:
        ppm += stats.norm.sf((a.lse - media) / s_total) * 1e6
    if a.lie is not None:
        ppm += stats.norm.cdf((a.lie - media) / s_total) * 1e6
    observados = int((x > a.lse).sum() if a.lse is not None else 0) + \
        int((x < a.lie).sum() if a.lie is not None else 0)

    res = {
        "n": int(len(x)), "media": r(media), "LIE": a.lie, "LSE": a.lse,
        "sigma_dentro": r(s_dentro), "metodo_sigma_dentro": metodo, "sigma_total": r(s_total),
        "corto_plazo": {"Cp": r(cp), "Cpk": r(cpk), "CPU": r(cpu), "CPL": r(cpl), "evaluacion": nivel_capacidad(cpk)},
        "largo_plazo": {"Pp": r(pp), "Ppk": r(ppk), "PPU": r(ppu), "PPL": r(ppl), "evaluacion": nivel_capacidad(ppk)},
        "ppm_esperado_largo_plazo": r(ppm, 1), "fuera_de_especificacion_observados": observados,
        "nivel_sigma_aprox (Ppk*3 + 1.5)": r(3 * ppk + 1.5, 2),
        "normalidad": prueba_normalidad(x.values),
        "advertencia": "La capacidad solo es válida si el proceso es estable (revisa la carta de control) y los datos son normales.",
    }
    if normalidad_dudosa(res["normalidad"]):
        res["sugerencia"] = SUGERENCIA_NO_NORMAL
    return res


# ------------------------------------------------- capacidad para datos no normales
# Two methods for capability when the data are not normal (issue #17):
# * Box-Cox: transform the data and the spec limits with the same lambda, then the normal formulas.
#   Box and Cox (1964), "An analysis of transformations", JRSS B 26(2) 211-252.
# * Percentiles: fit a distribution and use the ISO 22514-2 percentile method (Clements 1989,
#   "Process capability calculations for non-normal distributions", Quality Progress 22(9) 95-100):
#   Pp = (LSE - LIE) / (P99.865 - P0.135), PPU = (LSE - P50) / (P99.865 - P50),
#   PPL = (P50 - LIE) / (P50 - P0.135), Ppk = min(PPU, PPL).
#   This is also Minitab's default ("Methods and formulas for Nonnormal Capability Analysis", ISO method).
SUGERENCIA_NO_NORMAL = ("La normalidad no está verificada, así que Cp, Cpk, Pp y Ppk calculados con la normal pueden "
                        "estar equivocados, sobre todo en las colas. Calcula la capacidad también con "
                        "--transformacion box-cox o con --percentiles (método ISO 22514-2) y compara.")
LAMBDA_MIN, LAMBDA_MAX = -5.0, 5.0  # Minitab searches lambda in [-5, 5]
N_MIN_NO_NORMAL = 100  # Minitab Assistant, Capability Analysis guidelines: at least 100 data points
# Tail probabilities of the ISO method: Φ(-3) and Φ(3), the 0.135 % and 99.865 % points. With a
# normal distribution P99.865 - P50 = 3σ exactly, so the method gives the classic Pp and Ppk.
P_BAJO, P_ALTO = stats.norm.cdf(-3), stats.norm.cdf(3)


def normalidad_dudosa(res: dict) -> bool:
    """True when the normality result does not support the normal capability formulas.

    Works with both forms of prueba_normalidad(): the "veredicto" field (normal, no normal,
    no concluyente) and the older normal_AD / normal_shapiro flags, where any rejection counts.
    """
    if "veredicto" in res:
        return res["veredicto"] in ("no normal", "no concluyente")
    banderas = [res[k] for k in ("normal_AD", "normal_shapiro") if k in res]
    return bool(banderas) and not all(banderas)


def datos_no_normales(a) -> tuple[pd.DataFrame, pd.Series]:
    """Reads the column for the non-normal methods and refuses data that cannot be analyzed."""
    df = leer(a.archivo)
    x = columna(df, a.col)
    infinitos = ~np.isfinite(x)
    if infinitos.any():
        print(f"Aviso: {int(infinitos.sum())} valores infinitos en '{a.col}' se ignoraron.", file=sys.stderr)
        x = x[~infinitos]
    if a.lie is None and a.lse is None:
        sys.exit("Error: indica al menos --lie o --lse")
    if a.lie is not None and a.lse is not None and a.lie >= a.lse:
        sys.exit("Error: --lie debe ser menor que --lse")
    if len(x) < 3:
        sys.exit("Error: se necesitan al menos 3 valores para estimar la capacidad")
    if np.ptp(x.values) == 0:
        sys.exit("Error: todos los valores son iguales; sin variación no se puede estimar la capacidad")
    return df, x


def aviso_tamano(n: int) -> str | None:
    if n >= N_MIN_NO_NORMAL:
        return None
    return (f"Solo hay {n} datos. Las colas (0.135 % y 99.865 %) se extrapolan del ajuste y el índice es "
            f"poco preciso; se recomiendan al menos {N_MIN_NO_NORMAL} datos.")


def fuera_observados(x: pd.Series, lie: float | None, lse: float | None) -> int:
    return int((x > lse).sum() if lse is not None else 0) + int((x < lie).sum() if lie is not None else 0)


def lambda_box_cox(x: np.ndarray) -> tuple[float, list]:
    """Maximum likelihood lambda and its 95 % confidence interval (Box and Cox 1964, section 3).

    Profile log likelihood: llf(λ) = (λ - 1) Σ ln x - (n/2) ln(σ̂²(λ)), with σ̂² the variance
    (divisor n) of the transformed data. The interval holds every λ with
    llf(λ) ≥ llf(λ̂) - χ²(0.95, 1) / 2. The search is bounded to [-5, 5], as in Minitab.
    Minitab estimates λ from the within subgroup sigma, so its λ can differ slightly; use --lambda
    to reproduce a given value.
    """
    from scipy import optimize
    menos_llf = lambda lam: -stats.boxcox_llf(lam, x)  # noqa: E731
    opt = optimize.minimize_scalar(menos_llf, bounds=(LAMBDA_MIN, LAMBDA_MAX), method="bounded",
                                   options={"xatol": 1e-10})
    lam, llf_max = float(opt.x), -float(opt.fun)
    corte = llf_max - stats.chi2.ppf(0.95, 1) / 2
    g = lambda l: -menos_llf(l) - corte  # noqa: E731
    bajo = optimize.brentq(g, LAMBDA_MIN, lam) if g(LAMBDA_MIN) < 0 < g(lam) else None
    alto = optimize.brentq(g, lam, LAMBDA_MAX) if g(LAMBDA_MAX) < 0 < g(lam) else None
    return lam, [bajo, alto]


def capacidad_box_cox(a):
    """Capability on Box-Cox transformed data (Minitab, "Methods and formulas for Normal Capability
    Analysis" with the Box-Cox transformation option; Montgomery, Introduction to Statistical Quality
    Control, 8th ed., section 8.2.4).

    The transformation is y(λ) = (x^λ - 1) / λ, or ln x when λ = 0. It is increasing for every λ, so
    LIE stays the lower limit. Minitab uses x^λ, which reverses the order when λ < 0 and swaps the
    limits; both give the same indices because a capability index does not change under a positive
    linear rescaling. The data and both limits must be greater than 0.
    """
    from scipy.special import boxcox
    df, x = datos_no_normales(a)
    no_positivos = int((x <= 0).sum())
    if no_positivos:
        sys.exit(f"Error: Box-Cox no aplica porque '{a.col}' tiene valores de 0 o menos ({no_positivos} de {len(x)}, "
                 f"mínimo {x.min():g}). Usa --percentiles con la distribución normal o pide ayuda para otra "
                 "transformación (por ejemplo Johnson). No sumes una constante sin justificarla: cambia el resultado.")
    for nombre, lim in (("--lie", a.lie), ("--lse", a.lse)):
        if lim is not None and lim <= 0:
            sys.exit(f"Error: Box-Cox no puede transformar {nombre} = {lim:g} porque no es mayor que 0. "
                     "Si 0 es un límite natural (no hay valores menores), quita ese límite y analiza solo el otro lado, "
                     "o usa --percentiles.")
    lam_opt, intervalo = lambda_box_cox(x.values)
    lam = lam_opt if a.lambda_ is None else a.lambda_
    if not LAMBDA_MIN <= lam <= LAMBDA_MAX:
        sys.exit(f"Error: --lambda debe estar entre {LAMBDA_MIN:g} y {LAMBDA_MAX:g}")
    xt = pd.Series(boxcox(x.values, lam), index=x.index)
    lie_t = float(boxcox(a.lie, lam)) if a.lie is not None else None
    lse_t = float(boxcox(a.lse, lam)) if a.lse is not None else None
    if not np.isfinite(xt).all() or any(v is not None and not math.isfinite(v) for v in (lie_t, lse_t)):
        sys.exit("Error: la transformación se desborda con estos datos y este λ; revisa las unidades o usa --percentiles")
    # Same columns as the original file, so sigma_dentro sees the same subgroups and the same order.
    dft = df.copy()
    dft[a.col] = np.nan
    dft.loc[xt.index, a.col] = xt.values
    media, s_total = xt.mean(), xt.std(ddof=1)
    s_dentro, metodo = sigma_dentro(dft, a.col, a.subgrupo)
    cp, cpk, cpu, cpl = indices_capacidad(media, s_dentro, lie_t, lse_t)
    pp, ppk, ppu, ppl = indices_capacidad(media, s_total, lie_t, lse_t)
    # PPM from the normal fit on the transformed scale. The transformation is increasing, so
    # P(x > LSE) = P(y > LSE transformed).
    ppm = (stats.norm.sf((lse_t - media) / s_total) if lse_t is not None else 0.0) + \
        (stats.norm.cdf((lie_t - media) / s_total) if lie_t is not None else 0.0)
    bajo, alto = intervalo
    lectura = []
    if (bajo is None or bajo <= 1) and (alto is None or alto >= 1):
        lectura.append("el intervalo incluye λ = 1: los datos quizá no necesitan transformación")
    if (bajo is None or bajo <= 0) and (alto is None or alto >= 0):
        lectura.append("el intervalo incluye λ = 0: el logaritmo natural (--lambda 0) es una opción más fácil de explicar")
    normalidad = prueba_normalidad(xt.values)
    res = {
        "metodo": "Transformación Box-Cox de datos y límites con el mismo λ; índices con la normal en la escala transformada",
        "n": int(len(x)), "LIE": a.lie, "LSE": a.lse,
        "lambda_usada": r(lam), "origen_lambda": "máxima verosimilitud en [-5, 5]" if a.lambda_ is None else "indicada con --lambda",
        "lambda_optima": r(lam_opt),
        "intervalo_95_lambda": [r(bajo) if bajo is not None else "< -5", r(alto) if alto is not None else "> 5"],
        "lectura_lambda": "; ".join(lectura) or "el intervalo no incluye 0 ni 1",
        "transformacion": "ln(x)" if lam == 0 else f"(x^{r(lam)} - 1) / {r(lam)}",
        "LIE_transformado": r(lie_t, 6), "LSE_transformado": r(lse_t, 6),
        "media_transformada": r(media, 6), "sigma_dentro_transformada": r(s_dentro, 6),
        "metodo_sigma_dentro": metodo, "sigma_total_transformada": r(s_total, 6),
        "corto_plazo": {"Cp": r(cp), "Cpk": r(cpk), "CPU": r(cpu), "CPL": r(cpl), "evaluacion": nivel_capacidad(cpk)},
        "largo_plazo": {"Pp": r(pp), "Ppk": r(ppk), "PPU": r(ppu), "PPL": r(ppl), "evaluacion": nivel_capacidad(ppk)},
        "ppm_esperado_largo_plazo": r(ppm * 1e6, 1),
        "fuera_de_especificacion_observados": fuera_observados(x, a.lie, a.lse),
        "normalidad_datos_transformados": normalidad,
    }
    avisos = [t for t in (aviso_tamano(len(x)),) if t]
    if normalidad_dudosa(normalidad):
        avisos.append("Los datos transformados tampoco parecen normales: los índices no son confiables. "
                      "Prueba --percentiles con otra distribución.")
    avisos.append("La capacidad solo es válida si el proceso es estable (revisa la carta de control).")
    res["advertencia"] = " ".join(avisos)
    return res


def _ajuste_normal(x):
    # Mean and s with divisor n - 1, as in the normal capability, so the ISO method reproduces Pp and Ppk.
    m, s = x.mean(), x.std(ddof=1)
    return stats.norm(loc=m, scale=s), {"media": r(m, 6), "desv_est": r(s, 6)}


def _ajuste_lognormal(x):
    # Closed form maximum likelihood: mean and standard deviation (divisor n) of ln x.
    ln = np.log(x)
    mu, sigma = ln.mean(), ln.std(ddof=0)
    return stats.lognorm(s=sigma, scale=math.exp(mu)), {"ubicacion (media de ln x)": r(mu, 6), "escala (desv. de ln x)": r(sigma, 6)}


def _ajuste_weibull(x):
    # Two parameter maximum likelihood, threshold fixed at 0.
    forma, _, escala = stats.weibull_min.fit(x, floc=0)
    return stats.weibull_min(forma, scale=escala), {"forma": r(forma, 6), "escala": r(escala, 6)}


def _ajuste_gamma(x):
    # Two parameter maximum likelihood, threshold fixed at 0.
    forma, _, escala = stats.gamma.fit(x, floc=0)
    return stats.gamma(forma, scale=escala), {"forma": r(forma, 6), "escala": r(escala, 6)}


# name: (fit function, needs every value > 0)
DISTRIBUCIONES = {"normal": (_ajuste_normal, False), "lognormal": (_ajuste_lognormal, True),
                  "weibull": (_ajuste_weibull, True), "gamma": (_ajuste_gamma, True)}


def anderson_darling_ajuste(x: np.ndarray, dist) -> float:
    """Anderson-Darling A² of the data against a fitted distribution, the statistic Minitab shows in
    Individual Distribution Identification: A² = -n - (1/n) Σ (2i - 1) [ln F(x_i) + ln(1 - F(x_(n+1-i)))].
    Lower means a closer fit. logcdf and logsf keep the tails finite."""
    z = np.sort(x)
    n = len(z)
    i = np.arange(1, n + 1)
    return float(-n - np.sum((2 * i - 1) * (dist.logcdf(z) + dist.logsf(z[::-1]))) / n)


def capacidad_percentiles(a):
    """Overall capability with the ISO 22514-2 percentile method on a fitted distribution.

    With --percentiles (auto) every candidate that fits the data is fitted by maximum likelihood and
    the one with the lowest Anderson-Darling A² is used. A² compares the candidates; it is not a p value,
    so look at the probability plot too. Only overall indices (Pp, Ppk) are given, as in Minitab.
    """
    df, x = datos_no_normales(a)
    v = x.values.astype(float)
    elegida = a.percentiles
    positivos = bool((v > 0).all())
    if elegida != "auto" and DISTRIBUCIONES[elegida][1] and not positivos:
        sys.exit(f"Error: la distribución {elegida} solo admite valores mayores que 0 y '{a.col}' tiene valores "
                 f"de 0 o menos ({int((v <= 0).sum())} de {len(v)}). Usa --percentiles normal o pide ayuda para otra distribución.")
    candidatas = list(DISTRIBUCIONES) if elegida == "auto" else [elegida]
    ajustes, descartadas = {}, []
    for nombre in candidatas:
        ajustar, solo_positivos = DISTRIBUCIONES[nombre]
        if solo_positivos and not positivos:
            descartadas.append(f"{nombre}: solo admite valores mayores que 0")
            continue
        dist, parametros = ajustar(v)
        a2 = anderson_darling_ajuste(v, dist)
        if math.isfinite(a2):
            ajustes[nombre] = (dist, parametros, a2)
        else:
            descartadas.append(f"{nombre}: el ajuste no converge con estos datos")
    if not ajustes:
        sys.exit("Error: ninguna distribución se pudo ajustar a estos datos")
    mejor = min(ajustes, key=lambda k: ajustes[k][2])
    dist = ajustes[mejor][0]
    p_bajo, p50, p_alto = (float(dist.ppf(q)) for q in (P_BAJO, 0.5, P_ALTO))
    ppu = (a.lse - p50) / (p_alto - p50) if a.lse is not None else None
    ppl = (p50 - a.lie) / (p50 - p_bajo) if a.lie is not None else None
    pp = (a.lse - a.lie) / (p_alto - p_bajo) if a.lse is not None and a.lie is not None else None
    ppk = min(c for c in (ppu, ppl) if c is not None)
    ppm = (float(dist.sf(a.lse)) if a.lse is not None else 0.0) + (float(dist.cdf(a.lie)) if a.lie is not None else 0.0)
    res = {
        "metodo": "Percentiles ISO 22514-2 (0.135 %, 50 % y 99.865 %) de la distribución ajustada",
        "n": int(len(v)), "LIE": a.lie, "LSE": a.lse,
        "distribucion": mejor,
        "seleccion": "menor Anderson-Darling entre las candidatas" if elegida == "auto" else "indicada con --percentiles",
        "ajustes": [{"distribucion": k, "anderson_darling_A2": r(ajustes[k][2]), **ajustes[k][1]}
                    for k in sorted(ajustes, key=lambda k: ajustes[k][2])],
        "percentiles": {"P0.135": r(p_bajo, 6), "P50 (mediana)": r(p50, 6), "P99.865": r(p_alto, 6)},
        "largo_plazo": {"Pp": r(pp), "Ppk": r(ppk), "PPU": r(ppu), "PPL": r(ppl), "evaluacion": nivel_capacidad(ppk)},
        "ppm_esperado_largo_plazo": r(ppm * 1e6, 1),
        "fuera_de_especificacion_observados": fuera_observados(x, a.lie, a.lse),
    }
    if descartadas:
        res["descartadas"] = descartadas
    avisos = [t for t in (aviso_tamano(len(v)),) if t]
    if a.subgrupo:
        avisos.append("El método de percentiles solo da índices de largo plazo (Pp, Ppk); --subgrupo no se usa.")
    avisos.append("Anderson-Darling compara las distribuciones entre sí pero no prueba que el ajuste sea bueno: "
                  "revisa la gráfica de probabilidad. La capacidad solo es válida si el proceso es estable.")
    res["advertencia"] = " ".join(avisos)
    return res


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
    g = s.add_mutually_exclusive_group()  # datos no normales
    g.add_argument("--transformacion", choices=["box-cox"], help="Transforma datos y límites con Box-Cox")
    g.add_argument("--percentiles", nargs="?", const="auto", choices=["auto", *DISTRIBUCIONES],
                   help="Método de percentiles ISO 22514-2 con la distribución indicada (auto: menor Anderson-Darling)")
    s.add_argument("--lambda", dest="lambda_", type=float, help="λ fijo para Box-Cox (si no, se estima)")
    s = nuevo("sigma", cmd_sigma, "DPMO y nivel sigma", archivo=False)
    s.add_argument("--defectos", type=int, required=True); s.add_argument("--unidades", type=int, required=True)
    s.add_argument("--oportunidades", type=int, default=1)
    s = nuevo("carta-imr", cmd_carta_imr, "Carta de control I-MR")
    s.add_argument("--col", required=True); s.add_argument("--grafica", help="Ruta PNG de salida")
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
