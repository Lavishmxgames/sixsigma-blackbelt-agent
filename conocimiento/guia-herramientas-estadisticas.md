# Qué herramienta usar

## Según el tipo de Y (salida) y X (entrada)

| Y \ X | X discreta (grupos) | X continua |
|---|---|---|
| **Y continua** | 1 muestra vs. objetivo: **prueba t 1 muestra** · 2 grupos: **prueba t 2 muestras** (o Mann-Whitney si no normal) · 2 mediciones del mismo objeto: **t pareada** · 3+ grupos: **ANOVA** (o Kruskal-Wallis) · varianzas: **Levene** | **Correlación / regresión** |
| **Y discreta** (pasa/falla, categorías) | **Chi-cuadrada** · proporciones: **prueba de proporciones** | **Regresión logística** |

## Por fase

| Fase | Herramientas típicas |
|---|---|
| Define | Charter, SIPOC, VOC → CTQ, Kano, Pareto de quejas |
| Measure | Plan de datos, MSA (Gage R&R continuo, Kappa atributos), carta de control, normalidad, capacidad, sigma/DPMO |
| Analyze | Ishikawa, 5 porqués, matriz C&E, FMEA, pruebas de hipótesis, regresión, análisis multivari |
| Improve | Lluvia de soluciones, Pugh, DOE, FMEA de la solución, piloto + antes/después |
| Control | Plan de control, cartas de control (I-MR, Xbar-R, p, u), poka-yoke, procedimientos |

## Cartas de control

| Dato | Subgrupo | Carta |
|---|---|---|
| Continuo | 1 | I-MR |
| Continuo | 2 a 9 | Xbar-R |
| Continuo | ≥ 10 | Xbar-S |
| Defectuosos (proporción) | variable | p |
| Defectos por unidad | variable | u |

## Recordatorios

* Primero estabilidad, luego capacidad.
* Verifica normalidad antes de pruebas paramétricas y de capacidad normal; si no es normal, considera transformación o pruebas no paramétricas.
* p < α → se rechaza H0. "No rechazar" no es lo mismo que "probar que son iguales".
* Revisa el tamaño de muestra con `tamano-muestra`: con pocos datos, no encontrar diferencia no dice mucho.

## Tamaño de muestra y potencia

Comando `tamano-muestra` de `herramientas/sixsigma_stats.py`.

| Cuándo | Para qué |
|---|---|
| Measure, plan de datos (M1) | Decidir cuántos datos juntar para estimar la media de la línea base (`margen`) o para comparar estratos después |
| Analyze, antes de una prueba de hipótesis | Saber si los datos alcanzan para detectar la diferencia que importa |
| Analyze, después de "no se rechaza H0" | Calcular la potencia lograda con el n que se usó (`--n`). Si es baja, la conclusión es "no sabemos", no "no hay diferencia" |
| Improve, diseño del piloto (I4) | Fijar cuántas piezas o días medir antes y después |

| Prueba que se hará | `--prueba` | Datos que pide |
|---|---|---|
| t 1 muestra vs. objetivo | `t1` | `--diferencia`, `--sigma` |
| t pareada (antes y después en la misma pieza) | `pareada` | `--diferencia`, `--sigma` de las diferencias |
| t 2 muestras | `t2` | `--diferencia`, `--sigma` (n por grupo) |
| ANOVA de 1 factor | `anova` | `--grupos`, `--diferencia` entre la media más alta y la más baja, `--sigma` |
| 1 proporción | `prop1` | `--p0` referencia, `--p1` valor a detectar |
| 2 proporciones | `prop2` | `--p1`, `--p2` |
| Estimar una media con margen de error | `margen` | `--sigma`, `--margen` |

* Valores usuales: α = 0.05 y potencia 0.80. Usa `--unilateral` solo si la dirección se decidió antes de ver los datos.
* La diferencia a detectar es la mínima que tiene valor para el negocio. La sigma sale de un piloto o de datos históricos, nunca se inventa.
* Las pruebas t y ANOVA usan la potencia exacta (t y F no centrales). Las proporciones usan la aproximación normal; con n·p < 5 el script avisa.
