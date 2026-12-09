# Análisis de la fase Improve

Proyecto: scrap por peso de la tapa TR-38, línea 3. Caso inventado para práctica.

## Soluciones y causas raíz

| Solución | Causa raíz que ataca | Costo estimado |
|---|---|---|
| S1. Reemplazar el termorregulador de M3, calibrar el sensor de retorno y fijar en la hoja HA-L3-07 una ventana de temperatura de molde de 58 a 62 °C con alarma | Temperatura del molde de M3 fuera del setpoint | 38 000 MXN [SUPUESTO: cotización de mantenimiento] |
| S2. Capacitar al turno vespertino en la hoja HA-L3-07 y bloquear con clave el cambio de la presión de sostenimiento | Ajuste de presión a criterio en el turno vespertino | 6 000 MXN [SUPUESTO: horas de capacitación] |

## Selección

| Criterio | Peso | S1 | S2 |
|---|---|---|---|
| Ataca una causa raíz | 5 | 9 | 9 |
| Costo | 3 | 3 | 9 |
| Facilidad de implementar | 2 | 3 | 9 |
| Total ponderado | | 60 | 90 |

* Escala 1, 3, 9. Se implementan ambas soluciones; S1 se prueba primero en piloto porque cambia el equipo
* El análisis de riesgos de las soluciones está en `i2-fmea-solucion.csv`

## Piloto de S1 en M3

* Antes: 30 piezas de M3 del 4 al 9 de mayo de 2026, con el termorregulador original
* Después: 30 piezas de M3 del 18 al 23 de mayo de 2026, con el termorregulador nuevo y el setpoint de 60 °C
* Mismo molde, mismo lote de resina, mismos técnicos y la misma balanza BA-03 en ambas etapas
* Datos: `datos/piloto-antes-despues.csv` y, solo la etapa Después, `datos/piloto-despues.csv`

### Comparación antes contra después

* H0: la media del peso es igual antes y después
* H1: las medias son distintas
* Prueba t de 2 muestras (Welch), porque son piezas distintas en cada etapa y no mediciones pareadas

```bash
.venv/bin/python herramientas/sixsigma_stats.py prueba-t proyectos/ejemplo-dmaic/datos/piloto-antes-despues.csv --col Peso_g --grupo Etapa
```

| Etapa | n | Media (g) | Desv. est. (g) |
|---|---|---|---|
| Antes | 30 | 12.1784 | 0.0709 |
| Después | 30 | 11.9969 | 0.0708 |

* Diferencia de medias (Antes menos Después): 0.1815 g
* t = 9.9225, p = 4.139e-14: se rechaza H0, el peso bajó después del cambio
* Levene p = 0.9781: la dispersión no cambió; Mann-Whitney p < 0.000001 confirma el resultado
* La media después queda en 11.9969 g, a 0.0031 g del nominal de 12.00 g

### Estabilidad y capacidad después del piloto

```bash
.venv/bin/python herramientas/sixsigma_stats.py carta-imr proyectos/ejemplo-dmaic/datos/piloto-despues.csv --col Peso_g --grafica proyectos/ejemplo-dmaic/entregables/analisis/imr-piloto-despues.png
```

* Carta I: LC 11.9969, LCS 12.221, LCI 11.7727; carta MR: promedio 0.0843, LCS 0.2753
* Sin puntos fuera de límites, sin corridas de 9 y sin MR fuera de límite: proceso estable

```bash
.venv/bin/python herramientas/sixsigma_stats.py capacidad proyectos/ejemplo-dmaic/datos/piloto-despues.csv --col Peso_g --lie 11.6 --lse 12.4
```

| Índice | Valor |
|---|---|
| Cp / Cpk | 1.7846 / 1.7706 |
| Pp / Ppk | 1.8831 / 1.8683 |
| PPM esperado (largo plazo) | 0.0 |
| Normalidad | Anderson-Darling A² = 0.2212 (p = 0.8151), Shapiro-Wilk p = 0.9661; veredicto del script: normal |

* En M3 el Ppk después del piloto (1.8683) supera la meta del charter de 1.33
* El piloto es de 30 piezas en una máquina; la capacidad de toda la línea se confirma en Control

## Plan de implementación

| Acción | Responsable | Fecha |
|---|---|---|
| Reemplazar y calibrar los termorreguladores de M1 y M2 con el mismo modelo que M3 | Paola Núñez | 2026-06-12 |
| Actualizar la hoja HA-L3-07 a la revisión C con la ventana de 58 a 62 °C | Laura Méndez | 2026-06-05 |
| Configurar la alarma y el paro por temperatura de molde fuera de ventana | Paola Núñez | 2026-06-19 |
| Capacitar al turno vespertino y bloquear con clave la presión de sostenimiento | Jorge Ibarra | 2026-06-19 |
