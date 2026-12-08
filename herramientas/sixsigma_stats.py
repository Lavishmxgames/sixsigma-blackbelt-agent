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


# ------------------------------------------------- tamaño de muestra y potencia
# Power of each test as a function of n, the smallest n that reaches the target power, and the
# achieved power for an existing n. Equal n per group, sigma known from a pilot or history.
# References:
# * t tests: exact power with the noncentral t, ncp = delta / (sigma * sqrt(1/n)) for one sample or
#   paired, and delta / (sigma * sqrt(2/n)) per group for two samples (Montgomery, Design and
#   Analysis of Experiments, 8th ed., sec. 2.4; Cohen 1988, ch. 2; Minitab, Methods and formulas
#   for Power and Sample Size for 1-Sample t and 2-Sample t).
# * One proportion and two proportions: normal approximation, pooled p under H0 for two samples
#   (Montgomery and Runger, Applied Statistics and Probability for Engineers, sec. 9-5 and 10-6).
#   Minitab 17 and later uses the exact binomial for one proportion, so small n may differ by a few.
# * One way ANOVA: noncentral F with lambda = n * D^2 / (2 * sigma^2), D the largest difference
#   between two means, the least favorable case (Montgomery, DOE, sec. 3.7.1, Phi^2 = n D^2 / (2 a
#   sigma^2) and lambda = a * Phi^2; Minitab, Power and Sample Size for One-Way ANOVA).
# * Estimating a mean within a margin E: smallest n with t(1 - alpha/2, n - 1) * sigma / sqrt(n) <= E
#   (Minitab, Sample Size for Estimation, mean with sigma as a planning value).
N_MAXIMO = 10_000_000

PRUEBAS_MUESTRA = {
    "t1": "t de 1 muestra", "pareada": "t pareada (sigma = desviación de las diferencias)",
    "t2": "t de 2 muestras (n igual por grupo)", "prop1": "1 proporción (aproximación normal)",
    "prop2": "2 proporciones (aproximación normal)", "anova": "ANOVA de 1 factor (n igual por grupo)",
    "margen": "estimar una media con un margen de error",
}


def _potencia_t(delta: float, sigma: float, n: int, alfa: float, unilateral: bool, dos_muestras: bool) -> float:
    gl = 2 * n - 2 if dos_muestras else n - 1
    ncp = delta / (sigma * math.sqrt((2 if dos_muestras else 1) / n))
    if unilateral:
        return _finita(stats.nct.sf(stats.t.ppf(1 - alfa, gl), gl, ncp))
    tc = stats.t.ppf(1 - alfa / 2, gl)
    # Opposite tail: P(T < -tc) <= P(Z + ncp < 0) = Phi(-ncp). SciPy's nct.cdf can return NaN deep in
    # that tail for large ncp, so the term is skipped when its bound is negligible.
    lejos = stats.nct.cdf(-tc, gl, ncp) if stats.norm.cdf(-ncp) > 1e-12 else 0.0
    return _finita(stats.nct.sf(tc, gl, ncp) + lejos)


def _finita(p) -> float:
    p = float(p)
    if not math.isfinite(p):
        sys.exit("Error: el cálculo de potencia no convergió con estos valores. Revisa la diferencia y la desviación.")
    return p


def _potencia_prop(s0: float, s1: float, d: float, alfa: float, unilateral: bool) -> float:
    # s0: standard error under H0, s1: under H1, d: |true difference|. Both tails when two sided.
    if unilateral:
        return float(stats.norm.cdf((d - stats.norm.ppf(1 - alfa) * s0) / s1))
    z = stats.norm.ppf(1 - alfa / 2)
    return float(stats.norm.cdf((d - z * s0) / s1) + stats.norm.cdf((-d - z * s0) / s1))


def _potencia_prop1(p0: float, p1: float, n: int, alfa: float, unilateral: bool) -> float:
    return _potencia_prop(math.sqrt(p0 * (1 - p0) / n), math.sqrt(p1 * (1 - p1) / n), abs(p1 - p0), alfa, unilateral)


def _potencia_prop2(p1: float, p2: float, n: int, alfa: float, unilateral: bool) -> float:
    pm = (p1 + p2) / 2
    s0 = math.sqrt(2 * pm * (1 - pm) / n)
    s1 = math.sqrt((p1 * (1 - p1) + p2 * (1 - p2)) / n)
    return _potencia_prop(s0, s1, abs(p1 - p2), alfa, unilateral)


def _potencia_anova(diferencia: float, sigma: float, k: int, n: int, alfa: float) -> float:
    gl1, gl2 = k - 1, k * (n - 1)
    lam = n * diferencia ** 2 / (2 * sigma ** 2)
    return _finita(stats.ncf.sf(stats.f.ppf(1 - alfa, gl1, gl2), gl1, gl2, lam))


def _margen_t(sigma: float, n: int, alfa: float) -> float:
    return float(stats.t.ppf(1 - alfa / 2, n - 1) * sigma / math.sqrt(n))


def _menor_n(cumple, n_min: int) -> int:
    """Smallest integer n >= n_min where cumple(n) is true. cumple must be monotone in n."""
    if cumple(n_min):
        return n_min
    bajo, alto = n_min, n_min * 2
    while not cumple(alto):
        if alto >= N_MAXIMO:
            sys.exit("Error: se necesitarían más de 10 millones de datos. Revisa la diferencia a detectar y la desviación.")
        bajo, alto = alto, min(alto * 2, N_MAXIMO)
    while alto - bajo > 1:
        medio = (bajo + alto) // 2
        bajo, alto = (bajo, medio) if cumple(medio) else (medio, alto)
    return alto


def _validar_muestra(a) -> None:
    def falta(*nombres):
        faltan = [f"--{x}" for x in nombres if getattr(a, x) is None]
        if faltan:
            sys.exit(f"Error: la prueba '{a.prueba}' necesita {', '.join(faltan)}.")

    if not 0 < a.alfa < 1:
        sys.exit("Error: --alfa debe estar entre 0 y 1 (por ejemplo 0.05).")
    if not 0 < a.potencia < 1:
        sys.exit("Error: --potencia debe estar entre 0 y 1 (por ejemplo 0.80).")
    if a.prueba != "margen" and a.potencia <= a.alfa:
        sys.exit("Error: --potencia debe ser mayor que --alfa; lo usual es 0.80 o 0.90.")
    if a.n is not None and a.n < 2:
        sys.exit("Error: --n debe ser al menos 2.")
    if a.prueba in ("t1", "pareada", "t2", "anova"):
        falta("diferencia", "sigma")
    elif a.prueba == "prop1":
        falta("p0", "p1")
    elif a.prueba == "prop2":
        falta("p1", "p2")
    else:
        falta("margen", "sigma")
    if a.diferencia is not None and a.diferencia <= 0:
        sys.exit("Error: --diferencia debe ser mayor que 0 (es la diferencia mínima que importa detectar).")
    if a.sigma is not None and a.sigma <= 0:
        sys.exit("Error: --sigma debe ser mayor que 0 (usa la desviación estándar de un piloto o de datos históricos).")
    if a.margen is not None and a.margen <= 0:
        sys.exit("Error: --margen debe ser mayor que 0.")
    for nombre in ("p0", "p1", "p2"):
        v = getattr(a, nombre)
        if v is not None and not 0 < v < 1:
            sys.exit(f"Error: --{nombre} debe ser una proporción entre 0 y 1 (sin incluirlos), por ejemplo 0.05.")
    if a.prueba == "prop1" and a.p0 == a.p1:
        sys.exit("Error: --p0 y --p1 son iguales; no hay diferencia que detectar.")
    if a.prueba == "prop2" and a.p1 == a.p2:
        sys.exit("Error: --p1 y --p2 son iguales; no hay diferencia que detectar.")
    if a.prueba == "anova" and (a.grupos is None or a.grupos < 2):
        sys.exit("Error: la prueba 'anova' necesita --grupos con 2 o más niveles.")


def cmd_tamano_muestra(a):
    _validar_muestra(a)
    alfa, objetivo = a.alfa, a.potencia
    res: dict = {"tipo": f"tamaño de muestra y potencia: {PRUEBAS_MUESTRA[a.prueba]}", "alfa": alfa}

    if a.prueba == "margen":
        cumple = lambda n: _margen_t(a.sigma, n, alfa) <= a.margen
        n_req = _menor_n(cumple, 2)
        res.update({"confianza": r(1 - alfa, 4), "sigma": a.sigma, "margen_deseado": a.margen,
                    "n_requerido": n_req, "margen_logrado_con_n_requerido": r(_margen_t(a.sigma, n_req, alfa))})
        if a.n is not None:
            res["con_n_actual"] = {"n": a.n, "margen_logrado": r(_margen_t(a.sigma, a.n, alfa)),
                                   "suficiente": bool(cumple(a.n))}
        res["interpretacion"] = (f"Con {n_req} datos, el intervalo de confianza del {100 * (1 - alfa):g} % para la media "
                                 f"queda dentro de ±{a.margen} si la desviación real es cercana a {a.sigma}.")
        return res

    lado = "unilateral" if a.unilateral else "bilateral"
    if a.prueba in ("t1", "pareada", "t2"):
        dos = a.prueba == "t2"
        potencia = lambda n: _potencia_t(a.diferencia, a.sigma, n, alfa, a.unilateral, dos)
        res.update({"hipotesis": lado, "diferencia_a_detectar": a.diferencia, "sigma": a.sigma,
                    "d_de_Cohen (diferencia/sigma)": r(a.diferencia / a.sigma)})
        que = f"una diferencia de {a.diferencia}"
    elif a.prueba == "anova":
        potencia = lambda n: _potencia_anova(a.diferencia, a.sigma, a.grupos, n, alfa)
        res.update({"hipotesis": "bilateral (F)", "grupos": a.grupos, "diferencia_maxima_entre_medias": a.diferencia,
                    "sigma": a.sigma})
        que = f"una diferencia de {a.diferencia} entre la media más alta y la más baja"
    elif a.prueba == "prop1":
        potencia = lambda n: _potencia_prop1(a.p0, a.p1, n, alfa, a.unilateral)
        res.update({"hipotesis": lado, "p0 (referencia)": a.p0, "p1 (a detectar)": a.p1})
        que = f"un cambio de proporción de {a.p0} a {a.p1}"
    else:
        potencia = lambda n: _potencia_prop2(a.p1, a.p2, n, alfa, a.unilateral)
        res.update({"hipotesis": lado, "p1": a.p1, "p2": a.p2})
        que = f"una diferencia entre {a.p1} y {a.p2}"

    por_grupo = a.prueba in ("t2", "prop2", "anova")
    grupos = a.grupos if a.prueba == "anova" else 2 if por_grupo else 1
    etiqueta = "n_por_grupo" if por_grupo else "n"
    n_req = _menor_n(lambda n: potencia(n) >= objetivo, 2)
    res.update({"potencia_objetivo": objetivo, f"{etiqueta}_requerido": n_req,
                "potencia_lograda_con_n_requerido": r(potencia(n_req))})
    if por_grupo:
        res["n_total_requerido"] = n_req * grupos
    if a.n is not None:
        p_actual = potencia(a.n)
        res["con_n_actual"] = {etiqueta: a.n, "potencia_lograda": r(p_actual),
                               "suficiente": bool(p_actual >= objetivo)}
    if a.prueba in ("prop1", "prop2"):
        ps = [v for v in (a.p0, a.p1, a.p2) if v is not None]
        if n_req * min(min(ps), 1 - max(ps)) < 5:
            res["advertencia"] = ("n·p < 5: la aproximación normal es pobre con proporciones tan extremas; "
                                  "confirma con un método exacto (binomial).")
    sufijo = " por grupo" if por_grupo else ""
    texto = [f"Se necesitan {n_req} datos{sufijo} para detectar {que} con potencia {objetivo} y α = {alfa}."]
    if a.n is not None:
        texto.insert(0, f"Con n = {a.n}{sufijo}, la potencia para detectar {que} es {p_actual:.2f}." + (
            "" if p_actual >= objetivo else
            f" Es menor que {objetivo}: si la prueba no encuentra diferencia, puede ser solo falta de muestra."))
    res["interpretacion"] = " ".join(texto)
    return res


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
    s = nuevo("gage-rr", cmd_gage_rr, "Gage R&R cruzado (ANOVA)")
    s.add_argument("--parte", required=True); s.add_argument("--operador", required=True)
    s.add_argument("--medicion", required=True); s.add_argument("--tolerancia", type=float)
    s = nuevo("prueba-t", cmd_prueba_t, "Prueba t de 1 o 2 muestras")
    s.add_argument("--col", required=True); s.add_argument("--grupo"); s.add_argument("--objetivo", type=float)
    s = nuevo("pareada", cmd_pareada, "Prueba t pareada (antes/después)")
    s.add_argument("--antes", required=True); s.add_argument("--despues", required=True)
    s = nuevo("anova", cmd_anova, "ANOVA de 1 factor")
    s.add_argument("--col", required=True); s.add_argument("--grupo", required=True)
    s = nuevo("tamano-muestra", cmd_tamano_muestra, "Tamaño de muestra y potencia", archivo=False)
    s.add_argument("--prueba", required=True, choices=list(PRUEBAS_MUESTRA),
                   help="t1, pareada, t2, prop1, prop2, anova o margen")
    s.add_argument("--diferencia", type=float, help="Diferencia mínima que importa detectar (en unidades de la Y)")
    s.add_argument("--sigma", type=float, help="Desviación estándar estimada (piloto o histórico)")
    s.add_argument("--p0", type=float, help="Proporción de referencia (prop1)")
    s.add_argument("--p1", type=float, help="Proporción a detectar (prop1) o del grupo 1 (prop2)")
    s.add_argument("--p2", type=float, help="Proporción del grupo 2 (prop2)")
    s.add_argument("--grupos", type=int, help="Número de grupos (anova)")
    s.add_argument("--margen", type=float, help="Margen de error deseado para la media (margen)")
    s.add_argument("--alfa", type=float, default=ALFA); s.add_argument("--potencia", type=float, default=0.80)
    s.add_argument("--n", type=int, help="Tamaño de muestra existente (por grupo): calcula la potencia lograda")
    s.add_argument("--unilateral", action="store_true", help="Prueba de una cola en la dirección de la diferencia")
    s = nuevo("chi2", cmd_chi2, "Chi-cuadrada de independencia")
    s.add_argument("--fila", required=True); s.add_argument("--columna", required=True)
    s = nuevo("regresion", cmd_regresion, "Regresión lineal")
    s.add_argument("--y", required=True); s.add_argument("--x", nargs="+", required=True)

    a = ap.parse_args()
    salida(a.fn(a), a.json)


if __name__ == "__main__":
    main()
