---
name: analisis-estadistico
description: Ejecutar e interpretar análisis estadísticos Six Sigma (estadística descriptiva, normalidad, capacidad Cp/Cpk/Pp/Ppk, nivel sigma y DPMO, cartas de control I-MR, Gage R&R por ANOVA, pruebas t, ANOVA, chi-cuadrada, correlación y regresión) sobre datos del proyecto con los scripts de herramientas/. Usar siempre que haya que calcular algo.
---

# Análisis estadístico

Todos los cálculos se hacen con `herramientas/sixsigma_stats.py`. **Nunca reportes un número que no salió del script.**

## Preparación (una vez)

```bash
python3 -m venv .venv && .venv/bin/pip install -r herramientas/requirements.txt
```

## Pasos

1. **Elige la herramienta** según el tipo de Y y de X: `conocimiento/guia-herramientas-estadisticas.md`.
2. **Revisa los datos** (`proyectos/<proyecto>/datos/`, CSV o Excel): columnas, unidades, faltantes, valores raros. Pregunta antes de eliminar datos atípicos.
3. **Verifica supuestos** primero: normalidad para capacidad y pruebas paramétricas, estabilidad (carta de control) antes de capacidad.
   * Si la normalidad no está verificada, `capacidad` lo dice en el campo `sugerencia`. Calcula la capacidad también con `--transformacion box-cox` o con `--percentiles` y reporta el método usado. Cómo elegir: `conocimiento/guia-herramientas-estadisticas.md`, sección "Capacidad con datos no normales".
   * Box-Cox necesita datos y límites mayores que 0; si no, el script se detiene y lo explica. Revisa que los datos transformados sí sean normales (`normalidad_datos_transformados`).
   * `--percentiles` sin nombre ajusta normal, lognormal, Weibull y gamma y usa la de menor Anderson-Darling; para forzar una, escribe su nombre. Solo da Pp y Ppk.
4. **Corre el comando** que corresponda:

```bash
P=".venv/bin/python herramientas/sixsigma_stats.py"
$P resumen      datos.csv --col Y
$P normalidad   datos.csv --col Y
$P capacidad    datos.csv --col Y --lie 9.5 --lse 10.5 [--subgrupo Lote]
$P capacidad    datos.csv --col Y --lse 15 --transformacion box-cox [--lambda 0] | --percentiles [lognormal|weibull|gamma|normal]
$P sigma        --defectos 37 --unidades 1200 --oportunidades 1
$P carta-imr    datos.csv --col Y [--grafica salida.png]
$P gage-rr      msa.csv --parte Parte --operador Operador --medicion Medicion [--tolerancia 1.0]
$P prueba-t     datos.csv --col Y --grupo Turno            # 2 muestras
$P prueba-t     datos.csv --col Y --objetivo 10             # 1 muestra
$P pareada      datos.csv --antes Antes --despues Despues
$P anova        datos.csv --col Y --grupo Maquina
$P chi2         datos.csv --fila Turno --columna Resultado
$P regresion    datos.csv --y Y --x X1 X2
```

Agrega `--json` para salida estructurada.

5. **Interpreta** en lenguaje de negocio: qué significa, si es estadística y prácticamente significativo, y qué decisión soporta. Usa α = 0.05 salvo que el proyecto defina otra.
6. Si el Green Belt está aprendiendo (modo coaching), pídele su interpretación antes de dar la tuya.
7. Guarda gráficas y resultados relevantes en `proyectos/<proyecto>/entregables/analisis/`.

## Criterios de referencia

* **Gage R&R** (% de variación del estudio): < 10 % aceptable, 10 a 30 % condicional, > 30 % no aceptable. Número de categorías distintas (ndc) ≥ 5.
* **Capacidad:** Cpk ≥ 1.33 capaz, 1.00 a 1.33 marginal, < 1.00 no capaz. Solo es válida si el proceso es estable.
* **Nivel sigma** se reporta a corto plazo (con el desplazamiento de 1.5σ); dilo explícitamente.

Si el análisis que se necesita no está en el script (p. ej. DOE factorial, Gage atributos, cartas Xbar-R o p/u), avísalo, haz el análisis con Python en un script nuevo dentro de `herramientas/` y documenta el método.
