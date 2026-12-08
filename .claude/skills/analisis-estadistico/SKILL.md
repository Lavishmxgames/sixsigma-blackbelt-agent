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
4. **Corre el comando** que corresponda:

```bash
P=".venv/bin/python herramientas/sixsigma_stats.py"
$P resumen      datos.csv --col Y
$P normalidad   datos.csv --col Y
$P capacidad    datos.csv --col Y --lie 9.5 --lse 10.5 [--subgrupo Lote]
$P sigma        --defectos 37 --unidades 1200 --oportunidades 1
$P carta-imr    datos.csv --col Y [--grafica salida.png]
$P gage-rr      msa.csv --parte Parte --operador Operador --medicion Medicion [--tolerancia 1.0]
$P prueba-t     datos.csv --col Y --grupo Turno            # 2 muestras
$P prueba-t     datos.csv --col Y --objetivo 10             # 1 muestra
$P pareada      datos.csv --antes Antes --despues Despues
$P anova        datos.csv --col Y --grupo Maquina
$P chi2         datos.csv --fila Turno --columna Resultado
$P regresion    datos.csv --y Y --x X1 X2
$P tamano-muestra --prueba t2 --diferencia 0.5 --sigma 1 [--n 30]       # t1, pareada, t2, anova
$P tamano-muestra --prueba prop2 --p1 0.10 --p2 0.05                    # prop1 usa --p0 y --p1
$P tamano-muestra --prueba anova --grupos 3 --diferencia 2 --sigma 1.5
$P tamano-muestra --prueba margen --sigma 1.2 --margen 0.5             # estimar una media
```

Agrega `--json` para salida estructurada.

5. **Interpreta** en lenguaje de negocio: qué significa, si es estadística y prácticamente significativo, y qué decisión soporta. Usa α = 0.05 salvo que el proyecto defina otra.
6. Si el Green Belt está aprendiendo (modo coaching), pídele su interpretación antes de dar la tuya.
7. Guarda gráficas y resultados relevantes en `proyectos/<proyecto>/entregables/analisis/`.

## Criterios de referencia

* **Gage R&R** (% de variación del estudio): < 10 % aceptable, 10 a 30 % condicional, > 30 % no aceptable. Número de categorías distintas (ndc) ≥ 5.
* **Capacidad:** Cpk ≥ 1.33 capaz, 1.00 a 1.33 marginal, < 1.00 no capaz. Solo es válida si el proceso es estable.
* **Nivel sigma** se reporta a corto plazo (con el desplazamiento de 1.5σ); dilo explícitamente.
* **Tamaño de muestra:** potencia ≥ 0.80 (0.90 si el error es caro). La diferencia a detectar la define el negocio, no la estadística, y la sigma sale de un piloto o de datos históricos. Si una prueba no encuentra diferencia, corre `tamano-muestra` con `--n` para ver la potencia lograda antes de concluir "no hay efecto".

Si el análisis que se necesita no está en el script (p. ej. DOE factorial, Gage atributos, cartas Xbar-R o p/u), avísalo, haz el análisis con Python en un script nuevo dentro de `herramientas/` y documenta el método.
