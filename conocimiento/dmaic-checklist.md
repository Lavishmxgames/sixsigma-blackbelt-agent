# Checklist de tollgates DMAIC

Los criterios marcados (crítico) son obligatorios: sin ellos la fase no se aprueba.
Ajusta este archivo a los estándares de tu organización: es la fuente de verdad del agente.
Si el proyecto es del programa de certificación Green Belt, revisa también [certificacion-greenbelt.md](certificacion-greenbelt.md).

## D: Define

| # | Criterio | Evidencia esperada |
|---|---|---|
| D1 (crítico) | Enunciado del problema específico y medible (qué, dónde, cuándo, cuánto), sin causa ni solución | Project Charter |
| D2 (crítico) | Métrica principal (Y) definida operacionalmente, con unidad y fórmula, y con inicio, fin y pausas del reloj si es un tiempo, la misma en todos los entregables | Charter / `definicion-operacional.md` |
| D3 (crítico) | Meta SMART ligada a la Y, con línea base preliminar | Charter |
| D4 (crítico) | Alcance claro: qué entra y qué no | Charter, SIPOC |
| D5 | Caso de negocio con beneficio estimado ($ u otro impacto) | Charter |
| D6 | SIPOC del proceso | `sipoc.md` |
| D7 | Voz del cliente traducida a CTQs (árbol CTQ) | VOC / `arbol-ctq.md` |
| D8 (crítico) | Champion/sponsor y equipo identificados; charter firmado | Charter |
| D9 | Cronograma con fechas de tollgate | Charter / plan |
| D10 | Metodología correcta (DMAIC vs. DMADV) y proyecto del tamaño adecuado para Green Belt (3 a 6 meses) | Juicio del revisor |
| D11 (crítico) | Cada cifra de línea base del charter se recalcula con los datos crudos y la definición operacional, y coincide con el charter, o el charter se corrige. Si no hay cifra aún, dice "por medir" | `definicion-operacional.md`, sección 3 |

**Señales de alerta:** problema que ya contiene la solución ("falta un sistema nuevo"), alcance de "toda la planta", meta sin línea base, línea base que nadie puede reproducir con los datos.

## M: Measure

| # | Criterio | Evidencia esperada |
|---|---|---|
| M1 (crítico) | Plan de recolección de datos (qué, cómo, quién, cuándo, cuántos, estratificación). Si los datos se usarán para comparar o estimar, el "cuántos" se justifica con `tamano-muestra` | Plan de datos |
| M2 (crítico) | MSA del sistema de medición de la Y: Gage R&R ≤ 30 % (ideal < 10 %) y ndc ≥ 5; si es atributo, Kappa ≥ 0.7 en cada evaluador (contra el estándar y consigo mismo) y en el sistema; un solo evaluador debajo de 0.7 reprueba el MSA | Estudio MSA |
| M3 (crítico) | Línea base de la Y con datos suficientes (≥ 30 datos o ≥ 20 subgrupos) | Datos + análisis |
| M4 | Estabilidad evaluada con carta de control antes de calcular capacidad | Carta I-MR / Xbar-R |
| M5 (crítico) | Capacidad / nivel sigma / DPMO de línea base, con normalidad verificada. Con datos no normales también se cumple con Box-Cox, si `normalidad_datos_transformados` da veredicto `normal` (`no concluyente` no basta), o con percentiles, si la distribución usada no es la normal y ajusta bien según la gráfica de probabilidad (`--grafica`), que se guarda con el análisis. Con percentiles y menos de 100 datos el reporte dice que el índice es poco preciso, sin que por eso deje de cumplirse. `no concluyente` cuenta como no normal. El método (Box-Cox o percentiles) se elige por la forma de los datos y lo que se sabe del proceso, antes de ver los índices de Box-Cox o de percentiles, y es el mismo antes y después de la mejora. Si los datos de después salen `normal`, se usa la capacidad normal: el reporte dice por qué cambió el método y compara también las PPM esperadas. Con Box-Cox y con percentiles, además, `advertencia` no dice que el modelo subestima las colas ni que ninguna distribución ajusta bien. El reporte dice el método y por qué. Si no se cumple, M5 no se cumple | Análisis de capacidad |
| M6 | Mapa de proceso detallado (VSM o flujo) con posibles X identificadas | `mapa-de-proceso.md` o `vsm.md` |
| M7 | Meta y beneficio del charter actualizados con la línea base real | Charter v2 |

**Señales de alerta:** capacidad calculada sobre proceso inestable, MSA hecho con piezas que no cubren el rango del proceso, datos "históricos" sin saber cómo se midieron.

## A: Analyze

| # | Criterio | Evidencia esperada |
|---|---|---|
| A1 | Lluvia de causas potenciales estructurada (Ishikawa / 5 porqués) | `ishikawa.md` / `5-porques.md` |
| A2 | Priorización de causas (matriz causa-efecto, FMEA, Pareto) | Matriz / Pareto |
| A3 (crítico) | Causas raíz verificadas **con datos** y la prueba estadística adecuada (valor p, R², etc.) | Análisis estadístico |
| A4 (crítico) | Hipótesis planteadas correctamente (H0/H1) y supuestos de la prueba verificados | Análisis |
| A5 | Cuantificación del impacto de cada X vital sobre la Y | Regresión / ANOVA / Pareto |
| A6 | Se distingue significancia estadística de significancia práctica | Interpretación |

**Señales de alerta:** causas raíz "por experiencia" sin datos, una sola prueba para todo, correlación presentada como causalidad.

## I: Improve

| # | Criterio | Evidencia esperada |
|---|---|---|
| I1 (crítico) | Soluciones ligadas a las causas raíz verificadas en Analyze | Matriz solución y causa |
| I2 | Selección de soluciones con criterios (matriz de Pugh, costo/beneficio) | `matriz-pugh.csv` |
| I3 | Riesgos de la solución evaluados (FMEA de la solución) | FMEA |
| I4 (crítico) | Piloto con datos y comparación antes vs. después con prueba estadística | `plan-de-piloto.md`, análisis del piloto |
| I5 (crítico) | La mejora alcanza o se acerca a la meta del charter | Capacidad / sigma después |
| I6 | Plan de implementación completo (responsables, fechas) | `plan-de-piloto.md`, `raci-comunicacion.md` |
| I7 | DOE cuando hay múltiples factores e interacciones probables | DOE (si aplica) |

**Señales de alerta:** soluciones que no atacan ninguna X verificada, "mejora" sin piloto, comparación antes/después en condiciones distintas.

## C: Control

| # | Criterio | Evidencia esperada |
|---|---|---|
| C1 (crítico) | Plan de control (qué se mide, cómo, frecuencia, responsable, límites, plan de reacción) | `plan-de-control.md` |
| C2 (crítico) | Carta de control en operación mostrando el proceso estable en el nuevo nivel | Carta |
| C3 | Procedimientos/instrucciones de trabajo actualizados y personal entrenado | Documentos, registros |
| C4 | Poka-yokes o controles a prueba de error donde fue posible | Evidencia |
| C5 (crítico) | Beneficio validado (de preferencia por Finanzas) | `calculo-ahorros.md` |
| C6 | Entrega formal al dueño del proceso | Acta de cierre |
| C7 | Lecciones aprendidas y oportunidades de replicación | `reporte-final.md` |
