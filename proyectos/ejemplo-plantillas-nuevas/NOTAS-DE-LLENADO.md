# Notas de llenado

Qué estorbó, qué faltó y qué se repite al encadenar las plantillas nuevas con datos inventados (issue #95). Cada mejora tiene su issue y ninguna plantilla se cambió aquí.

## Cómo se encadenan
* Acta ([d1-charter.md](entregables/d1-charter.md)) enlaza al RACI ([d2-raci-comunicacion.md](entregables/d2-raci-comunicacion.md))
* El plan de piloto ([i1-plan-de-piloto.md](entregables/i1-plan-de-piloto.md)) enlaza al RACI y al reporte final
* El plan de control ([c1-plan-de-control.md](entregables/c1-plan-de-control.md)) enlaza al piloto y al reporte final
* El cálculo de ahorros ([c2-calculo-ahorros.md](entregables/c2-calculo-ahorros.md)) y el reporte final ([c3-reporte-final.md](entregables/c3-reporte-final.md)) cierran la cadena. El reporte enlaza a los cinco anteriores
* Lo que ya existía en `ejemplo-dmaic` (SIPOC, Ishikawa, FMEA, selección de soluciones) se enlaza desde ahí, sin copiarlo
* El acta de cierre y entrega ([c4-acta-cierre-entrega.md](entregables/c4-acta-cierre-entrega.md)) se agregó después (#132) y entrega el proceso al dueño
* El mapa de proceso por niveles ([m1-mapa-de-proceso.md](entregables/m1-mapa-de-proceso.md)) se agregó después (#179). Sus tiempos son de una observación inventada
* La definición operacional ([d3-definicion-operacional.md](entregables/d3-definicion-operacional.md)) se agregó después (#169). Compara cada cifra del acta con la que da el script sobre `datos/linea-base.csv`
* El AMEF ([a1-amef.csv](entregables/a1-amef.csv)) y el registro de pruebas de hipótesis ([a2-registro-pruebas-hipotesis.csv](entregables/a2-registro-pruebas-hipotesis.csv)) se agregaron después (#173). Cubren 2 de las 4 causas del AMEF, el 50 % justo, y `herramientas/cobertura_pruebas.py` lo comprueba. El AMEF es nuevo porque `ejemplo-dmaic` solo trae el AMEF de la solución (`i2-fmea-solucion.csv`) y la matriz de causas, no el AMEF del proceso con las causas que dejó el Pareto. Sus cuatro causas son las de la matriz y las del reporte final, con severidades, personas y fechas inventadas
* La carta de Finanzas ([c5-carta-finanzas.md](entregables/c5-carta-finanzas.md)) y la lista de entregables ([c6-lista-entregables.md](entregables/c6-lista-entregables.md)) se agregaron después (#170). Este caso no llega a los mínimos del programa (beneficio de $250,000 pesos al año y cuatro meses bajo control), y los dos archivos lo dicen
* El VSM ([m2-vsm.md](entregables/m2-vsm.md)) se agregó después (#179), con los pasos y los tiempos de ese mapa. Su VSM futuro es una propuesta y no se probó
* La hoja de trabajo estándar ([i2-trabajo-estandar.md](entregables/i2-trabajo-estandar.md)) y la auditoría 5S ([i3-auditoria-5s.md](entregables/i3-auditoria-5s.md)) se agregaron después (#179). Sus tiempos y calificaciones son inventados

## Lo que funcionó
* Los números coinciden entre plantillas: el Ppk, el scrap y el ahorro son los mismos en el piloto, el plan de control, los ahorros y el reporte
* El plan de piloto pidió el tamaño de muestra antes de medir y el comando `tamano-muestra` lo dio (9 por grupo; se tomaron 30)
* El reporte final dice de qué entregable sale cada sección: se llenó sin buscar

## Lo que estorbó, faltó o se repite
| Hallazgo | Issue |
|---|---|
| Los enlaces entre plantillas son nombres sueltos y se rompen al copiarlas a un proyecto con prefijos de fase | #125 |
| El RACI pide Black Belt y Finanzas, que no tienen lugar en la tabla de equipo del charter | #126 |
| La sección 8 del plan de piloto dice que el script no tiene prueba de 2 proporciones, y ya la tiene | #127 |
| El valor p sale `0.0` en `prueba-t`, `anova` y `regresion`; el reporte pide el valor exacto | #128 |
| La tabla de capacitación sale en tres plantillas y los resultados del piloto y del control en dos | #129 |
| El cálculo de ahorros no tiene periodo de recuperación y el primer año salió negativo | #130 |
| La sección 5 del reporte no distingue causas verificadas de las aceptadas por opinión | #131 |
| Falta la plantilla del acta de cierre y entrega (C6) | #132 |

## Lo que hereda el ejemplo de `ejemplo-dmaic`
* La línea base es inestable (punto 17 y MR del punto 39) y la normalidad es no concluyente. El reporte lo dice en la sección 4 y trata el Ppk como orientativo
* La presión del turno vespertino se aceptó como causa por opinión. El reporte no la presenta como verificada
* `ejemplo-dmaic` cuenta solo 114 000 MXN de costo; aquí se suman los 6 000 MXN supuestos de S2, así que el primer año y la recuperación difieren
