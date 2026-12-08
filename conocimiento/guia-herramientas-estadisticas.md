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

## Capacidad con datos no normales

Si la normalidad no está verificada, el Cpk y el Ppk de la normal pueden estar muy lejos de la realidad, sobre todo en las colas. Es común en tiempos, planitud, rugosidad y otras Y que no pueden bajar de 0.

| Método | Cuándo | Opción de `capacidad` |
|---|---|---|
| Transformación Box-Cox | Datos mayores que 0, y los datos transformados sí son normales | `--transformacion box-cox` |
| Percentiles (ISO 22514-2) | Una distribución ajusta bien (lognormal, Weibull, gamma), o hay valores de 0 o menos | `--percentiles` |

* Box-Cox transforma los datos y los límites con el mismo λ y luego usa las fórmulas normales. Si el intervalo de λ incluye 0, el logaritmo (`--lambda 0`) es más fácil de explicar.
* El método de percentiles cambia 6σ por la distancia entre los percentiles 0.135 % y 99.865 % de la distribución ajustada, y la media por la mediana. Solo da Pp y Ppk.
* Los dos métodos no dan el mismo índice, porque miden en escalas distintas. Reporta el método y compara también las PPM esperadas.
* Se recomiendan al menos 100 datos: con menos, las colas se extrapolan y el índice es poco preciso.
* No sumes una constante a los datos para poder usar Box-Cox sin justificarla: cambia el resultado.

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
* Revisa el tamaño de muestra: con pocos datos, no encontrar diferencia no dice mucho.
