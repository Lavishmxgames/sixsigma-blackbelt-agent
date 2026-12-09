# Reporte final del proyecto

Proyecto: ______  Green Belt: ______  Champion: ______  Dueño del proceso: ______  Fecha: ______

Cada sección dice qué evidencia va y de qué entregable sale. Los valores entre corchetes con la marca (EJEMPLO) son inventados: bórralos y pon los tuyos. Todo número estadístico sale del script, nunca de memoria.

## 1. Resumen
* Evidencia: 5 líneas con el problema, la meta, el resultado y el ahorro
* Sale de: las secciones 2, 6 y 7 de este reporte
* Ejemplo (EJEMPLO, inventado): "El scrap de la línea X bajó de [8 %] a [3 %] y el ahorro duro anual es de [$120,000]."

## 2. Problema y meta
* Evidencia: enunciado del problema (qué, dónde, cuándo, cuánto), la métrica principal (Y) con su definición operacional y la meta SMART
* Sale de: `project-charter.md`, versión final
* Ejemplo (EJEMPLO, inventado): "Y = % de piezas rechazadas por turno. Meta: de [8 %] a [3 %] antes del [fecha]."

## 3. Alcance
* Evidencia: qué entró y qué quedó fuera, y el SIPOC
* Sale de: `project-charter.md` y `sipoc.md`

## 4. Línea base
* Evidencia: sistema de medición validado, estabilidad, capacidad y nivel sigma antes de mejorar
* Sale de: Gage R&R o Kappa (`gage-rr`, `kappa`), carta de control (`carta-imr`), capacidad (`capacidad`) y `sigma`
* Ejemplo (EJEMPLO, inventado): "Gage R&R [8 %], ndc [7]; proceso estable; Cpk [0.82]."

## 5. Causas raíz verificadas
* Evidencia: cada causa con su prueba, el valor p o R², y si el efecto importa en la práctica
* Sale de: `ishikawa.md` o `5-porques.md`, `matriz-causa-efecto.csv`, `pareto`, `prueba-t`, `anova`, `regresion`
* Ejemplo (EJEMPLO, inventado): "Temperatura del molde: p = [0.003], R² = [0.41]."

## 6. Solución y resultados antes y después
* Evidencia: la solución elegida y por qué, el piloto, la comparación estadística y la capacidad después
* Sale de: `matriz-pugh.csv`, `fmea.csv`, el plan del piloto, `prueba-t` o `pareada`, `capacidad` y `carta-imr`
* Ejemplo (EJEMPLO, inventado): "Media antes [12.1], después [12.0]; p = [0.001]; Cpk después [1.41]."

## 7. Ahorros
* Evidencia: ahorro duro y suave, supuestos y firma de Finanzas
* Sale de: [calculo-ahorros.md](calculo-ahorros.md). No lo repitas aquí: anota solo el total duro, el total suave y la fecha de la firma

## 8. Plan de control
* Evidencia: qué se mide, con qué frecuencia, quién responde y el plan de reacción, más la carta de control en operación
* Sale de: [plan-de-control.md](plan-de-control.md) y `carta-imr` sobre los datos nuevos
* Anota aquí solo el enlace al plan y si el proceso sigue estable

## 9. Lecciones aprendidas
* Qué funcionó:
* Qué haría distinto:
* Dónde se puede replicar:

## 10. Firmas
Green Belt: ______  Champion: ______  Dueño del proceso: ______  Finanzas: ______  Fecha: ______
