# Análisis de la fase Control

Proyecto: scrap por peso de la tapa TR-38, línea 3. Caso inventado para práctica.

Datos: `datos/control.csv`, 30 piezas de la línea completa (M1, M2 y M3) del 6 al 11 de julio de 2026, después de implementar todas las soluciones.

## 1. Carta I-MR del peso en el nuevo nivel

```bash
.venv/bin/python herramientas/sixsigma_stats.py carta-imr proyectos/ejemplo-dmaic/datos/control.csv --col Peso_g --grafica proyectos/ejemplo-dmaic/entregables/analisis/imr-control.png
```

| Carta | LC | LCS | LCI |
|---|---|---|---|
| I | 12.0185 | 12.2333 | 11.8038 |
| MR | 0.0807 | 0.2637 | |

* Sin puntos fuera de límites, sin corridas de 9 y sin MR fuera de límite
* Conclusión del script: proceso estable (sin señales de causas especiales)

## 2. Carta I-MR de la temperatura del molde

```bash
.venv/bin/python herramientas/sixsigma_stats.py carta-imr proyectos/ejemplo-dmaic/datos/control.csv --col TempMolde_C
```

* Carta I: LC 60.5867 °C, LCS 63.5402 °C, LCI 57.6331 °C; MR promedio 1.1103, LCS 3.6275
* Conclusión del script: proceso estable

## 3. Capacidad de la línea después de la mejora

```bash
.venv/bin/python herramientas/sixsigma_stats.py capacidad proyectos/ejemplo-dmaic/datos/control.csv --col Peso_g --lie 11.6 --lse 12.4
```

| Índice | Línea base (`m2-analisis-measure.md`) | Control |
|---|---|---|
| Media | 12.1086 g | 12.0185 g |
| Sigma total | 0.1651 g | 0.0746 g |
| Cp / Cpk | 0.8035 / 0.5853 | 1.8631 / 1.7768 |
| Pp / Ppk | 0.8075 / 0.5882 | 1.7866 / 1.7038 |
| PPM esperado (largo plazo) | 39 848.8 | 0.2 |

* Normalidad en Control: Anderson-Darling A² = 0.2946 (p = 0.5749), Shapiro-Wilk p = 0.644; veredicto del script: normal
* El Ppk de 1.7038 supera la meta del charter (1.33 o más)
* 30 piezas son pocas para un Ppk definitivo; la carta sigue en operación y la capacidad se recalcula con 100 piezas en septiembre

## 4. Scrap por peso después de la mejora

Registro de scrap de julio de 2026: 46 000 piezas producidas, 23 rechazadas por peso.

```bash
.venv/bin/python herramientas/sixsigma_stats.py sigma --defectos 23 --unidades 46000
```

| Periodo | DPU | DPMO | Nivel sigma corto plazo (Z + 1.5) |
|---|---|---|---|
| Línea base, nov. 2025 a ene. 2026 | 0.04 | 40 000 | 3.25 |
| Julio de 2026 | 0.0005 | 500 | 4.79 |

* El scrap por peso bajó de 4.0 % a 0.05 %, debajo de la meta de 0.5 %

## 5. Beneficio validado

* Beneficio = (scrap de línea base menos scrap actual) × volumen anual × costo por pieza = (4.0 % menos 0.05 %) × 550 000 × 4.20 MXN = 91 245 MXN al año, ahorro duro
* Inversión: 3 termorreguladores y su instalación, 114 000 MXN
* Validado por Marta Gil, contraloría de planta, el 2026-08-10, con el costo estándar de 4.20 MXN por pieza y el plan de producción 2026

## 6. Cierre

* Entrega formal al dueño del proceso, Jorge Ibarra, en la junta de calidad del 2026-08-14
* Lección aprendida: los termorreguladores no tenían calibración programada; se propone revisar las líneas 1 y 2
* Oportunidad de replicación: la ventana de temperatura de molde con paro automático aplica a las otras tapas de la familia TR
