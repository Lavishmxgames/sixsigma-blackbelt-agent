---
name: analisis-estadistico
description: Ejecutar e interpretar análisis estadísticos Six Sigma (estadística descriptiva, normalidad, capacidad Cp/Cpk/Pp/Ppk, nivel sigma y DPMO, cartas de control I-MR, Xbar-R y Xbar-S, Gage R&R por ANOVA, pruebas t, ANOVA, chi-cuadrada, correlación y regresión) sobre datos del proyecto con los scripts de herramientas/. Usar siempre que haya que calcular algo.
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
4. **Corre el comando** que corresponda:

```bash
P=".venv/bin/python herramientas/sixsigma_stats.py"
$P resumen      datos.csv --col Y
$P normalidad   datos.csv --col Y
$P capacidad    datos.csv --col Y --lie 9.5 --lse 10.5 [--subgrupo Lote]
$P sigma        --defectos 37 --unidades 1200 --oportunidades 1
$P carta-imr    datos.csv --col Y [--grafica salida.png]
$P carta-xbar-r datos.csv --col Y --subgrupo Lote [--grafica salida.png]   # subgrupos de 2 a 9
$P carta-xbar-s datos.csv --col Y --subgrupo Lote [--grafica salida.png]   # subgrupos de 10 o más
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
* **Cartas Xbar-R y Xbar-S:** el archivo va en orden de tiempo, una fila por medición y una columna que identifica el subgrupo. Cada subgrupo es un bloque de filas seguidas con la misma etiqueta: si una etiqueta reaparece más adelante (por ejemplo lotes que reinician cada día), el script se detiene y hay que hacer las etiquetas únicas, por ejemplo con la fecha. Lee primero la carta R o S: si tiene señales, los límites de la Xbar no son confiables. Xbar-R exige subgrupos del mismo tamaño; con tamaños distintos usa Xbar-S, que da límites por tamaño.
* **Nivel sigma** se reporta a corto plazo (con el desplazamiento de 1.5σ); dilo explícitamente.

Si el análisis que se necesita no está en el script (p. ej. DOE factorial, Gage atributos, cartas p/u), avísalo, haz el análisis con Python en un script nuevo dentro de `herramientas/` y documenta el método.
