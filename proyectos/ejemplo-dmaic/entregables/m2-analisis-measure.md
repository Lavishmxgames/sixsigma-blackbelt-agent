# Análisis de la fase Measure

Proyecto: scrap por peso de la tapa TR-38, línea 3. Caso inventado para práctica.

Todos los comandos se corren desde la raíz del repositorio. Especificación del peso: LIE 11.60 g, LSE 12.40 g, tolerancia 0.80 g.

## 1. Sistema de medición (Gage R&R)

```bash
.venv/bin/python herramientas/sixsigma_stats.py gage-rr proyectos/ejemplo-dmaic/datos/gage-rr.csv --parte Parte --operador Operador --medicion Peso_g --tolerancia 0.8
```

| Resultado | Valor |
|---|---|
| Diseño | 10 partes, 3 operadores, 3 repeticiones |
| Interacción parte por operador | p = 0.2217, incluida en el modelo (p < 0.25) |
| Gage R&R total (% variación del estudio) | 2.33 % |
| Repetibilidad | 2.01 % |
| Reproducibilidad | 1.17 % |
| Parte a parte | 99.97 % |
| Gage R&R (% de la tolerancia, 6σ / 0.80) | 4.63 % |
| ndc | 60 |
| Conclusión del script | ACEPTABLE (< 10 %); ndc = 60 OK (≥ 5) |

* La balanza distingue bien entre piezas: casi toda la variación del estudio viene de las partes y no de la medición
* El sistema de medición es aceptable para la línea base y para el análisis

## 2. Estadística descriptiva de la línea base

```bash
.venv/bin/python herramientas/sixsigma_stats.py resumen proyectos/ejemplo-dmaic/datos/linea-base.csv --col Peso_g
```

| n | Media | Desv. est. | Mínimo | Q1 | Mediana | Q3 | Máximo |
|---|---|---|---|---|---|---|---|
| 50 | 12.1086 | 0.1651 | 11.536 | 12.0245 | 12.0905 | 12.2 | 12.4 |

* Asimetría -0.9225, curtosis 2.648

## 3. Capacidad de la línea base

```bash
.venv/bin/python herramientas/sixsigma_stats.py capacidad proyectos/ejemplo-dmaic/datos/linea-base.csv --col Peso_g --lie 11.6 --lse 12.4
```

| Índice | Valor |
|---|---|
| Media | 12.1086 g |
| Sigma dentro (rango móvil / 1.128) | 0.1659 g |
| Sigma total | 0.1651 g |
| Cp / Cpk | 0.8035 / 0.5853 |
| Pp / Ppk | 0.8075 / 0.5882 |
| PPM esperado (largo plazo) | 39 848.8 |
| Piezas fuera de especificación observadas | 1 de 50 |
| Nivel sigma aproximado (Ppk × 3 + 1.5) | 3.26 |

* Normalidad según el script: Anderson-Darling A² = 0.7361, valor crítico al 5 % = 0.74; Shapiro-Wilk W = 0.9289, p = 0.005; conclusión del script: consistente con una distribución normal
* El proceso no es capaz: el Ppk de 0.5882 está lejos de 1.33
* El lado alto (PPU 0.5882) es el que limita: la media está 0.1086 g arriba del nominal

## 4. Nivel sigma del scrap por peso

Registro de scrap de noviembre de 2025 a enero de 2026: 138 000 piezas producidas, 5 520 rechazadas por peso.

```bash
.venv/bin/python herramientas/sixsigma_stats.py sigma --defectos 5520 --unidades 138000
```

| DPU | DPMO | Rendimiento | Z largo plazo | Nivel sigma corto plazo (Z + 1.5) |
|---|---|---|---|---|
| 0.04 | 40 000 | 96.0 % | 1.75 | 3.25 |

* El scrap por peso de la línea base es 4.0 % de las piezas producidas

## 5. Carta de control I-MR de la línea base

Se deja como referencia para comparar en la fase Control.

```bash
.venv/bin/python herramientas/sixsigma_stats.py carta-imr proyectos/ejemplo-dmaic/datos/linea-base.csv --col Peso_g --grafica proyectos/ejemplo-dmaic/entregables/analisis/imr-linea-base.png
```

| Carta | LC | LCS | LCI |
|---|---|---|---|
| I | 12.1086 | 12.6065 | 11.6107 |
| MR | 0.1872 | 0.6115 | |

* Regla 1, punto fuera de límites: punto 17 (11.536 g)
* Regla 2, 9 puntos seguidos del mismo lado: ninguno
* MR fuera de límite: punto 39
* Conclusión del script: proceso INESTABLE, investigar causas especiales antes de calcular capacidad
* El punto 17 corresponde a un arranque después de un paro de la máquina M2

## Conclusiones de Measure

* El sistema de medición es aceptable (Gage R&R 2.33 %, ndc 60)
* La línea base del peso es Ppk 0.5882 y la del scrap por peso es 4.0 %, nivel sigma 3.25 a corto plazo
* Estos valores se usan como línea base en el charter versión 2 (`m3-charter-v2.md`)
