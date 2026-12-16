# Reporte final del proyecto

Proyecto: scrap por peso de la tapa TR-38, línea 3  Green Belt: Laura Méndez  Champion: Roberto Salas  Dueño del proceso: Jorge Ibarra  Fecha: 2026-08-14

Caso inventado para práctica. Empresa, personas, datos y costos son ficticios. Los comandos se corren desde la raíz del repositorio y los números salen de `herramientas/sixsigma_stats.py`.

## 1. Resumen
* El scrap por peso de la tapa TR-38 en la línea 3 bajó de 4.0 % a 0.05 % y el Ppk del peso subió de 0.5882 a 1.7038, con la meta de 0.5 % y de 1.33 cumplida
* La causa verificada fue la temperatura del molde de M3, por un termorregulador descalibrado; se reemplazó y se controla con alarma y paro automático
* Ahorro duro: 91 245 MXN al año, validado por Finanzas. La inversión fue de 120 000 MXN (6 000 de ellos supuestos), así que el primer año queda en menos 28 755 MXN y se recupera en 15.8 meses

## 2. Problema y meta
* Problema: de noviembre de 2025 a enero de 2026 se rechazaron 5 520 de 138 000 tapas TR-38 por peso fuera de 12.00 ± 0.40 g
* Y: peso de la tapa de la cavidad 1 en la balanza BA-03, en gramos con 3 decimales. Y secundaria: scrap por peso
* Meta: Ppk de 1.33 o más y scrap de 0.5 % o menos, para el 31 de julio de 2026
* Sale de: [d1-charter.md](d1-charter.md)

## 3. Alcance
* Dentro: línea 3, máquinas M1, M2 y M3, tapa TR-38, de la carga de resina al empaque. Fuera: otras líneas, el diseño del molde y máquinas nuevas
* Sale de: [d1-charter.md](d1-charter.md) y el [SIPOC del ejemplo](../../ejemplo-dmaic/entregables/d2-sipoc.md)

## 4. Línea base
* Sistema de medición: Gage R&R 2.33 % de la variación del estudio y 4.63 % de la tolerancia, ndc 60 (`gage-rr`)
* Estabilidad: la carta I-MR de 50 piezas es inestable, con el punto 17 (11.536 g) fuera de límites y el MR del punto 39 fuera de límite (`carta-imr`). La capacidad se calcula igual como referencia, con esa reserva
* Capacidad: media 12.1086 g, desviación total 0.1651 g, Ppk 0.5882 y unas 39 849 ppm. La normalidad es no concluyente (Anderson-Darling p = 0.05155, Shapiro-Wilk p = 0.005028): los índices son orientativos (`capacidad`)
* Scrap: 4.0 %, DPMO 40 000, nivel sigma 3.25 (`sigma`)
* Datos: `datos/gage-rr.csv` y `datos/linea-base.csv`

## 5. Causas raíz: verificadas y no verificadas
| Causa | Prueba y evidencia del proceso | Valor p o R² | Verificada (sí o no) | Efecto práctico |
|---|---|---|---|---|
| Temperatura del molde de M3 | ANOVA del peso por máquina y regresión del peso contra la temperatura (residuos normales). Evidencia del proceso: el termorregulador de M3 estaba descalibrado (67.65 °C contra un setpoint de 60 °C) y el piloto en M3 con el termorregulador reemplazado bajó el peso 0.1815 g (p = 4.139e-14), ver [i1-plan-de-piloto.md](i1-plan-de-piloto.md) | p = 4.065e-28 (ANOVA del peso por máquina), R² = 0.7269 (regresión); el p = 4.139e-14 del piloto está en la columna de evidencia | Sí | M3 pesa 0.1964 g más que M1 y cada grado suma 0.026 g. La temperatura se puede controlar |
| Ajuste de presión del turno vespertino | `prueba-t` del peso por turno y Mann-Whitney (la normalidad por turno no se cumple) | p = 0.905 (t) y p = 0.8051 (Mann-Whitney) | No: se apoyó en la opinión del supervisor y los datos no la respaldan | Ninguno demostrado: no hay evidencia de que el peso cambie con el turno |
| Índice de fluidez del lote de resina | Ninguna: no se estudió en este proyecto | No aplica | No: está priorizada en la matriz (132) y queda en pendientes | Sin dato |
| Arranques después de paro sin purga | Ninguna: no se estudió en este proyecto | No aplica | No: está priorizada en la matriz (114) y queda en pendientes | Sin dato |

* ANOVA de la temperatura: M3 en 67.65 °C contra un setpoint de 60 °C (el valor p = 4.185e-55 compara las tres máquinas entre sí)
* Las causas en "No" se quedan en la tabla y no se usan para justificar la solución: ver la sección 6
* Datos: `datos/estratificado.csv`. Las causas vienen del [Ishikawa y la matriz causa y efecto del ejemplo](../../ejemplo-dmaic/entregables/a1-ishikawa-causas.md)

## 6. Solución
* S1: reemplazar el termorregulador de M3, calibrar el sensor de retorno y fijar una ventana de 58 a 62 °C con alarma y paro. Se extendió a M1 y M2 con el mismo modelo. Se supone que esa extensión fue preventiva [SUPUESTO]; los datos no muestran que lo necesitaran: sus temperaturas medias eran 60.0225 y 60.4525 °C, dentro de la ventana, y suma 76 000 MXN al costo
* S2: capacitar al turno vespertino en la hoja HA-L3-07 y bloquear con clave la presión de sostenimiento
* Se implementaron las dos. En la tabla de selección de [i1-analisis-improve.md](../../ejemplo-dmaic/entregables/i1-analisis-improve.md) S2 puntuó más alto (90 contra 60), pero ataca una causa no verificada: queda como buena práctica y no se le atribuye la mejora. S1 es la ligada a la causa verificada y la única probada en piloto
* Riesgos revisados en el [FMEA de la solución](../../ejemplo-dmaic/entregables/i2-fmea-solucion.csv)
* S1 se probó en el piloto de M3: [i1-plan-de-piloto.md](i1-plan-de-piloto.md)
* Riesgo que queda: si el sensor se descalibra de nuevo, la carta I-MR y la calibración trimestral lo detectan

## 7. Resultados antes y después
* El detalle del piloto está en la sección 8 de [i1-plan-de-piloto.md](i1-plan-de-piloto.md)
* Antes (línea base, secciones 2 y 4; proceso inestable y normalidad no concluyente, índice orientativo): Ppk 0.5882 y scrap por peso de 4.0 % (5 520 de 138 000 piezas, DPMO 40 000). Después, línea completa: Ppk 1.7038 y scrap de 0.05 %, con la misma especificación
* Piloto en M3, 30 piezas por etapa (`prueba-t`, Welch): media antes 12.1784 g y después 11.9969 g, diferencia 0.1815 g, p = 4.139e-14
* Capacidad después del piloto: Ppk 1.8683, estable. Es de una sola máquina y 30 piezas
* Línea completa después de la mejora, `datos/control.csv`, 30 piezas, del 6 al 11 de julio de 2026 (`capacidad`): media 12.0185 g, desviación total 0.0746 g, Cpk 1.7768, Ppk 1.7038 y 0.2 ppm. Misma especificación (LIE 11.60 g, LSE 12.40 g) que la línea base
* Scrap de julio de 2026: 23 de 46 000 piezas, DPMO 500, nivel sigma 4.79 (`sigma`)
* El Ppk y los ppm son de largo plazo y salen de la desviación total. Con 30 piezas el Ppk no es definitivo: se recalcula con 100 piezas en septiembre de 2026

## 8. Ahorros
* Ahorro duro: 91 245 MXN al año. Ahorro suave: sin importe. Firma de Finanzas: Marta Gil, 2026-08-10. Carta de Finanzas: [c5-carta-finanzas.md](c5-carta-finanzas.md). Lista de entregables: [c6-lista-entregables.md](c6-lista-entregables.md)
* Sale de: [c2-calculo-ahorros.md](c2-calculo-ahorros.md)

## 9. Plan de control y entrega
* Plan de control: [c1-plan-de-control.md](c1-plan-de-control.md)
* Carta I-MR sobre `datos/control.csv` (`carta-imr`): proceso estable. Los límites están en [c1-plan-de-control.md](c1-plan-de-control.md)
* Procedimientos actualizados y personal entrenado (C3): hoja HA-L3-07 rev. C, instrucción IT-L3-12 y programa de mantenimiento preventivo; entrenamientos del 2026-06-15 al 2026-06-26, en la sección Entrenamiento del [plan de control](c1-plan-de-control.md)
* Controles a prueba de error (C4): alarma y paro automático de la máquina con la temperatura de molde fuera de 58 a 62 °C, y bloqueo con clave de la presión de sostenimiento
* Pendiente de verificar: en `datos/control.csv` hay 3 lecturas de temperatura de molde sobre 62 °C (62.1 a 62.2 °C) y no hay registro de que la máquina se haya detenido. Antes de dar por probado el paro automático, mantenimiento debe probarlo
* Entrega formal al dueño del proceso (C6): junta de calidad del 2026-08-14. Acta de cierre y entrega: [c4-acta-cierre-entrega.md](c4-acta-cierre-entrega.md), con firmas de ejemplo

## 10. Lecciones aprendidas
* Qué funcionó: estratificar por máquina mostró el efecto de M3 que el promedio de la línea escondía, y el piloto en una sola máquina confirmó la causa antes de comprar para toda la línea
* Qué haría distinto: separar el efecto de cada solución para saber cuánto aportó cada una, y medir las quejas del cliente desde la línea base
* Dónde se puede replicar: las líneas 1 y 2 y las otras tapas de la familia TR, que tampoco tienen calibración programada de los termorreguladores

## 11. Firmas
Green Belt: Laura Méndez  Champion: Roberto Salas  Dueño del proceso: Jorge Ibarra  Finanzas: Marta Gil  Fecha: 2026-08-14
