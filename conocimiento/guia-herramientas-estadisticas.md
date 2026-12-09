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

## Pareto

* Prioriza categorías (defectos, quejas, causas) por conteo o por una cantidad, como piezas o costo: comando `pareto`.
* El script lista las categorías hasta alcanzar el 80 % acumulado. Es una guía para priorizar, no prueba una causa raíz.

## Recordatorios

* Primero estabilidad, luego capacidad.
* Verifica normalidad antes de pruebas paramétricas y de capacidad normal; si no es normal, considera transformación o pruebas no paramétricas.
* Normalidad con dos pruebas, Anderson-Darling y Shapiro-Wilk. Si no coinciden, el resultado es no concluyente: no asumas normalidad, revisa la gráfica de probabilidad y los datos atípicos, y confirma con un método no paramétrico o una transformación. Con más de 5000 datos solo corre Anderson-Darling, porque el valor p de Shapiro-Wilk solo es válido hasta n = 5000.
* p < α → se rechaza H0. "No rechazar" no es lo mismo que "probar que son iguales".
* Revisa el tamaño de muestra: con pocos datos, no encontrar diferencia no dice mucho.
