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
def corridas_mismo_lado(valores, lc: float, largo: int = 9) -> list[int]:
    """Positions (0 based) where a run of `largo` points on one side of the center line is reached.
    Rule 2 of Western Electric with 9 points, as Minitab test 2 and the carta-imr command.
    Same helper as in the Xbar charts branch (PR #42): keep a single copy when both are merged."""
    fin, lado, cuenta = [], 0, 0
    for i, v in enumerate(valores):
        s = 1 if v > lc else -1 if v < lc else 0
        cuenta = cuenta + 1 if s == lado and s != 0 else 1
        lado = s
        if cuenta == largo:
            fin.append(i)
    return fin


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
    s = nuevo("carta-p", cmd_carta_p, "Carta de control p (proporción de defectuosos, tamaño variable)")
    s.add_argument("--defectuosos", required=True, help="Columna con el número de piezas defectuosas por muestra")
    s.add_argument("--tamano", required=True, help="Columna con el número de piezas inspeccionadas por muestra")
    s.add_argument("--grafica", help="Ruta PNG de salida")
    s = nuevo("carta-u", cmd_carta_u, "Carta de control u (defectos por unidad, tamaño variable)")
    s.add_argument("--defectos", required=True, help="Columna con el número de defectos por muestra")
    s.add_argument("--unidades", required=True, help="Columna con las unidades de inspección por muestra")
    s.add_argument("--grafica", help="Ruta PNG de salida")

    a = ap.parse_args()
    salida(a.fn(a), a.json)


if __name__ == "__main__":
    main()
