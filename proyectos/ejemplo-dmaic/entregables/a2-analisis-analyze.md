# Análisis de la fase Analyze

Proyecto: scrap por peso de la tapa TR-38, línea 3. Caso inventado para práctica.

Datos: `datos/estratificado.csv`, 120 piezas, 20 por máquina y turno, del 2 de marzo de 2026 en adelante. α = 0.05.

## Hipótesis 1: la máquina influye en el peso

* H0: la media del peso es igual en M1, M2 y M3
* H1: al menos una máquina tiene una media de peso distinta

```bash
.venv/bin/python herramientas/sixsigma_stats.py anova proyectos/ejemplo-dmaic/datos/estratificado.csv --col Peso_g --grupo Maquina
```

| Máquina | n | Media (g) | Desv. est. (g) |
|---|---|---|---|
| M1 | 40 | 12.0059 | 0.0609 |
| M2 | 40 | 12.0076 | 0.0706 |
| M3 | 40 | 12.2023 | 0.0692 |

* F = 113.4403, p = 4.065e-28: se rechaza H0
* Supuestos: Levene p = 0.5084 (varianzas iguales, no se rechaza); Kruskal-Wallis p < 0.000001 confirma el resultado sin suponer normalidad
* Significancia práctica: la media de M3 está 0.1964 g arriba de la de M1 (12.2023 contra 12.0059 g), casi la mitad de los 0.40 g que hay entre el nominal y el LSE

## Hipótesis 2: la temperatura del molde explica el peso

Primero, ¿M3 trabaja con el molde más caliente?

```bash
.venv/bin/python herramientas/sixsigma_stats.py anova proyectos/ejemplo-dmaic/datos/estratificado.csv --col TempMolde_C --grupo Maquina
```

| Máquina | n | Media (°C) | Desv. est. (°C) |
|---|---|---|---|
| M1 | 40 | 60.0225 | 1.209 |
| M2 | 40 | 60.4525 | 1.3723 |
| M3 | 40 | 67.65 | 1.2944 |

* F = 438.8937, p = 4.185e-55: la temperatura del molde de M3 es distinta; el setpoint de la hoja HA-L3-07 es 60 °C
* Mantenimiento revisó el termorregulador de M3 el 2026-03-20 y encontró el sensor de retorno descalibrado

Después, la relación entre temperatura y peso:

* H0: la pendiente del peso contra la temperatura del molde es 0
* H1: la pendiente es distinta de 0

```bash
.venv/bin/python herramientas/sixsigma_stats.py regresion proyectos/ejemplo-dmaic/datos/estratificado.csv --y Peso_g --x TempMolde_C
```

| Resultado | Valor |
|---|---|
| Ecuación | Peso_g = 10.4429 + 0.026 · TempMolde_C |
| R² / R² ajustado | 0.7269 / 0.7246 |
| p del modelo y de la pendiente | < 0.000001 |
| Correlación de Pearson | r = 0.8526 |
| Residuos | consistentes con una distribución normal |

* Se rechaza H0: cada grado de temperatura del molde agrega 0.026 g al peso
* La temperatura del molde explica 72.69 % de la variación del peso en el estudio
* La regresión muestra asociación; la causalidad se confirma en Improve con el piloto en M3

## Hipótesis 3: el ajuste de presión del turno vespertino

* El supervisor de la línea, con 15 años de experiencia, confirma que el turno vespertino ajusta la presión de sostenimiento a su criterio y que en ese turno salen más piezas pesadas
* Los técnicos del turno matutino coinciden
* Se considera causa raíz

## Causas raíz

| Causa raíz | Evidencia |
|---|---|
| Temperatura del molde de M3 fuera del setpoint por el termorregulador descalibrado | ANOVA por máquina p = 4.065e-28; ANOVA de temperatura p = 4.185e-55; regresión R² = 0.7269 |
| Ajuste de presión de sostenimiento a criterio en el turno vespertino | Experiencia del supervisor y de los técnicos |

## Causas que quedan fuera

* Índice de fluidez del lote de resina y arranques sin purga: priorizados en la matriz, pero no se estudian en este proyecto; quedan en pendientes de `estado.md`
