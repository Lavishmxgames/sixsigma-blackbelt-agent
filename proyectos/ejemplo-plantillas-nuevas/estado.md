# Estado del proyecto

Proyecto de ejemplo con datos inventados. Es el caso de `proyectos/ejemplo-dmaic/` llenado con las plantillas de acta, RACI, plan de piloto, plan de control, cálculo de ahorros, reporte final, acta de cierre y entrega y definición operacional, para comprobar que se encadenan. Lee primero `NOTAS-DE-LLENADO.md`.

| Campo | Valor |
|---|---|
| Proyecto | Reducir el scrap por peso de la tapa TR-38 en la línea 3 de inyección |
| Green Belt | Laura Méndez |
| Champion | Roberto Salas |
| Metodología | DMAIC |
| Fase actual | Control |
| Modo de trabajo | Hacer y explicar |
| Última actualización | 2026-08-14 |

## Tollgates
| Fase | Fecha | Dictamen | Reporte |
|---|---|---|---|
| Control | 2026-08-14 | Sin reporte: este ejemplo prueba las plantillas y no se revisa por fase | |

## Entregables de este ejemplo
| Fase | Entregable | Archivo |
|---|---|---|
| Define | Project Charter | `entregables/d1-charter.md` |
| Define | RACI y plan de comunicación | `entregables/d2-raci-comunicacion.md` |
| Define | Definición operacional y línea base | `entregables/d3-definicion-operacional.md` |
| Measure | Mapa de proceso por niveles | `entregables/m1-mapa-de-proceso.md` |
| Measure | VSM actual y futuro | `entregables/m2-vsm.md` |
| Analyze | AMEF del proceso | `entregables/a1-amef.csv` |
| Analyze | Registro de pruebas de hipótesis | `entregables/a2-registro-pruebas-hipotesis.csv` |
| Improve | Plan de piloto y de implementación | `entregables/i1-plan-de-piloto.md` |
| Improve | Hoja de trabajo estándar | `entregables/i2-trabajo-estandar.md` |
| Improve | Auditoría 5S | `entregables/i3-auditoria-5s.md` |
| Control | Plan de control | `entregables/c1-plan-de-control.md` |
| Control | Cálculo de ahorros | `entregables/c2-calculo-ahorros.md` |
| Control | Reporte final | `entregables/c3-reporte-final.md` |
| Control | Acta de cierre y entrega | `entregables/c4-acta-cierre-entrega.md` |
| Control | Carta de Finanzas | `entregables/c5-carta-finanzas.md` |
| Control | Lista de entregables | `entregables/c6-lista-entregables.md` |

## Entregables hechos por el agente
| Entregable | Fecha | Supuestos pendientes de confirmar |
|---|---|---|
| Todos los de la tabla anterior, llenados con datos de `proyectos/ejemplo-dmaic/` | 2026-12-10 | Todos los datos, personas y costos son inventados. Las firmas del acta de cierre son de ejemplo |

## Decisiones clave
* Se reutiliza el caso de `ejemplo-dmaic` para que los números ya probados encadenen entre las plantillas. Los CSV de `datos/` son copias
* Las secciones del reporte que piden SIPOC, Ishikawa, matriz causa y efecto, Pugh y FMEA enlazan a los archivos de `ejemplo-dmaic`, que ya los tienen
* Los comandos de `herramientas/` salen en cada entregable con su resultado, y `tests/test_ejemplo_plantillas_nuevas.py` los vuelve a correr

## Pendientes
* [ ] Probar el paro automático por temperatura: hay 3 lecturas sobre 62 °C en `datos/control.csv` sin registro de paro
* [ ] Recalcular el Ppk con 100 piezas en septiembre de 2026
* [ ] Medir las quejas del cliente por tapas que no sellan
* [ ] Estudiar con datos el índice de fluidez del lote de resina y los arranques sin purga, causas priorizadas en la matriz que no se estudiaron en este proyecto (también están en los pendientes de `ejemplo-dmaic/estado.md`)
* [ ] Las mejoras a las plantillas están en los issues #125 a #132. Al llenar el ejemplo no se cambió ninguna plantilla; la del acta de cierre (#132) se agregó después
