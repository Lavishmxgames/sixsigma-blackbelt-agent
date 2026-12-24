# Requisitos del programa de certificación Green Belt

Requisitos del programa de certificación Green Belt del Tec de Monterrey (2025 CLSSGB). Se suman al checklist de la metodología, no lo reemplazan, y solo aplican a proyectos del programa.

**Borrador sin cotejar.** Estos requisitos salen del issue #168 y falta compararlos con el PDF oficial de fases y entregables.

La lista de entregables por fase está en [lista-entregables.md](../plantillas/lista-entregables.md).

## Cómo saber si aplica
* Aplica cuando `estado.md` dice que el proyecto es del programa de certificación, en la tabla del proyecto o en "Requisitos generales"
* Si no lo dice y no queda claro, pregunta una vez y anótalo en "Requisitos generales"

## Cómo se usa
* Fases: D (Define), M (Measure), A (Analyze), I (Improve) y C (Control). Revisa en cada tollgate los requisitos de esa fase, y en la auditoría los de las fases hasta la actual
* Estado `Por confirmar`: reporta lo que falte como observación, di que el requisito está por confirmar con el PDF y no cambies el dictamen ni el puntaje solo por él. Lo que ya exige un checklist, un skill o una plantilla se evalúa como siempre. No recomiendes "certificable" sin listar los requisitos que faltan
* Estado `Confirmado`: un requisito sin cumplir es un hallazgo mayor (en el tollgate cuenta al menos como Parcial; si además es un criterio crítico del checklist, manda el checklist), y el proyecto no se declara certificable mientras siga abierto

## Requisitos
| # | Fase | Requisito | Cómo se revisa | Estado |
|---|---|---|---|---|
| P1 | D, C | Beneficio económico anualizado de al menos $250,000 pesos, avalado por una carta de Finanzas firmada | En Define, el charter trae el beneficio validado por Finanzas y llega al mínimo. En Control, la carta firmada ([carta-finanzas.md](../plantillas/carta-finanzas.md)) coincide con el cálculo de ahorros | Por confirmar |
| P2 | A | Pruebas de hipótesis para al menos el 50 % de las X del AMEF, cada una con su acción en el AMEF | Correr `herramientas/cobertura_pruebas.py` con el AMEF y el registro de pruebas. El script cuenta filas; el análisis se revisa aparte | Por confirmar |
| P3 | A, I | Herramientas Lean y Six Sigma, incluidas pruebas de hipótesis y DOE | Hay pruebas de hipótesis en Analyze y un DOE con análisis e interpretación en Improve | Por confirmar |
| P4 | M, A | Diagrama de Ishikawa con al menos 20 causas | Contar las causas distintas del Ishikawa | Por confirmar |
| P5 | M, A | El AMEF sale del Pareto 80-20 | Cada causa del AMEF está entre las que quedaron en el Pareto | Por confirmar |
| P6 | M | Datos históricos de al menos 1 año | El periodo de los datos cubre un año o más antes del inicio del proyecto | Por confirmar |
| P7 | D, M, A, I, C | Toda tabla y gráfica indica el periodo y la frecuencia de los datos | Revisar cada tabla y gráfica de los entregables de la fase | Por confirmar |
| P8 | C | Proceso en control estadístico al menos 4 meses | `meses_en_control_ultima_etapa` (carta con `--fecha`) es de 4 o más: meses calendario consecutivos, con datos y sin ninguna señal. Ver "Mes en control" en [guia-herramientas-estadisticas.md](guia-herramientas-estadisticas.md) | Por confirmar |
| P9 | C | Una sola presentación de PowerPoint, en español y sin protección | Está la presentación final y el Green Belt confirma que no tiene protección | Por confirmar |
| P10 | C | Lista de entregables firmada | [lista-entregables.md](../plantillas/lista-entregables.md) completa, firmada y con fecha de enterado | Por confirmar |
| P11 | D, M, A, I, C | Plazo de 1 año desde el examen de certificación | La fecha del examen está en "Requisitos generales" de `estado.md` y las fechas meta del cronograma caben en el plazo | Por confirmar |

## Para confirmar con el PDF
* [ ] Cada requisito de la tabla: cifra, condición y si falta alguno
* [ ] En qué fase pide el programa cada entregable. La lista de entregables pone el Ishikawa y el AMEF en Measure, y el checklist DMAIC en Analyze
* [ ] Lo que pide la lista de entregables y no está en la tabla: mapas de proceso de tres niveles, validación de la medición, estadística descriptiva, formato de DOE, RPN recalculado y gráficos antes y después
* [ ] Cómo aplica a un proyecto DMADV

Al confirmar un requisito, cambia su estado a `Confirmado` y ajusta el texto a lo que diga el PDF.
