# Reporte final del proyecto

Proyecto: ______  Green Belt: ______  Champion: ______  Dueño del proceso: ______  Fecha: ______

Cada sección dice qué evidencia va y de qué entregable sale. Los valores entre corchetes con la marca (EJEMPLO) son inventados: bórralos y pon los tuyos. Todo número estadístico sale del script, nunca de memoria.

* Los enlaces a otras plantillas valen dentro de `plantillas/`. Al copiar esta plantilla a tu proyecto, cambia cada enlace al nombre que tenga ese entregable en tu carpeta (ver la tabla de nombres en [proyectos/README.md](../proyectos/README.md)).

* Los ejemplos cuentan un solo caso inventado: piezas con la medida crítica sobre el límite superior de 14.0 mm. Los números son coherentes entre secciones
* Supuestos: lo que no sepas del proceso se pide, y lo que supongas se marca como supuesto en el texto
* Sirve también para DMADV (V5, Cierre): usa las secciones 1, 2, 3, 8, 10 y 11 y reemplaza la línea base, las causas raíz y la solución por el diseño, la validación y el piloto de tu checklist

## 1. Resumen
* Evidencia: 5 líneas con el problema, la meta, el resultado y el ahorro
* Sale de: las secciones 2, 7 y 8 de este reporte
* Ejemplo (EJEMPLO, inventado): "Las piezas rechazadas de la línea X bajaron de [8 %] a [0.03 %] y el ahorro duro anual es de [$120,000]."

## 2. Problema y meta
* Evidencia: enunciado del problema (qué, dónde, cuándo, cuánto), la métrica principal (Y) con su definición operacional y la meta SMART
* Sale de: [project-charter.md](project-charter.md), versión final
* Ejemplo (EJEMPLO, inventado): "Y = % de piezas con la medida sobre [14.0 mm] (LSE) por turno. Meta: de [8 %] a [1 %] antes del [fecha]."

## 3. Alcance
* Evidencia: qué entró y qué quedó fuera, y el SIPOC
* Sale de: [project-charter.md](project-charter.md) y [sipoc.md](sipoc.md)

## 4. Línea base
* Evidencia: sistema de medición validado, estabilidad, capacidad y nivel sigma antes de mejorar
* Sale de: Gage R&R o Kappa (`gage-rr`, `kappa`), carta de control (`carta-imr`), capacidad (`capacidad`) y `sigma`
* Ejemplo (EJEMPLO, inventado): "Gage R&R [9.8 %] de la variación del estudio, ndc [14]; proceso estable; media [12.6 mm], desviación total [1.0 mm], Ppk [0.47], unas [80,757] ppm sobre el LSE, o sea [8 %]. El Ppk es de largo plazo y no es el Cpk: mira la sección 7."
* Revisa la coherencia: ndc = floor(1.41 * parte / grr), así que un Gage R&R de [9.8 %] da ndc [14] y no [7]

## 5. Causas raíz: verificadas y no verificadas
* Evidencia: una fila por cada causa que el equipo consideró, con su prueba y su evidencia del proceso, el valor p o R², si quedó verificada y si el efecto importa en la práctica
* Sale de: [ishikawa.md](ishikawa.md) o [5-porques.md](5-porques.md), [matriz-causa-efecto.csv](matriz-causa-efecto.csv), `pareto`, `prueba-t`, `anova`, `regresion`
* Verificada es "Sí" solo si hay una prueba con datos que rechaza H0, con sus supuestos revisados (o una prueba alterna si no se cumplen). Una correlación o regresión sola no basta: agrega el experimento, el piloto o la evidencia del proceso, y anótala en la fila
* Si la prueba no concluye, la causa se aceptó por opinión o no se estudió, es "No", y dilo en la columna
* Una causa en "No" no se borra: se queda en la tabla, y la solución no se justifica con ella (reglas 4 y 5 del rol y criterio I1)

| Causa | Prueba y evidencia del proceso | Valor p o R² | Verificada (sí o no) | Efecto práctico |
|---|---|---|---|---|
| | | | | |

* Ejemplo (EJEMPLO, inventado): fila con "Temperatura del molde | regresión contra la medida, más el piloto con la temperatura corregida [bajó la medida 1.0 mm] | p = [0.003], R² = [0.41] | Sí | la temperatura se puede controlar"

## 6. Solución
* Evidencia: la solución elegida y por qué, el riesgo que queda y cómo se probó en el piloto
* Sale de: [matriz-pugh.csv](matriz-pugh.csv), [fmea.csv](fmea.csv) y [plan-de-piloto.md](plan-de-piloto.md)
* Ejemplo (EJEMPLO, inventado): "Controlar la temperatura del molde con alarma de límites, probado en [1 línea durante 2 semanas]."

## 7. Resultados antes y después
* Evidencia: la comparación estadística, el tamaño del efecto y la capacidad después, con los mismos datos y especificaciones de la línea base
* Sale de: `prueba-t` o `pareada`, `capacidad` y `carta-imr`, sobre los datos del piloto
* No repitas el detalle del piloto (tablas, comandos, supuestos): anota la métrica de la meta antes y después, la diferencia, el valor p y el Ppk con sus ppm, y enlaza a la sección 8 de [plan-de-piloto.md](plan-de-piloto.md)
* Ejemplo (EJEMPLO, inventado): "Media antes [12.6 mm] y después [11.6 mm], diferencia [1.0 mm], con [n = 30] por grupo (EJEMPLO) y la prueba `prueba-t` (Welch); p < [0.001] (el script da [0.00004]); desviación total después [0.7 mm], Ppk después [1.14] y unas [303] ppm sobre el LSE, o sea [0.03 %], dentro de la meta de [1 %]."
* Ppk y los ppm son de largo plazo: usan la desviación total (la de `sigma_total` de `capacidad`) y salen de la misma cuenta. Por eso se reportan juntos. Cpk usa la sigma dentro del subgrupo (corto plazo) y no cuadra con esos ppm
* Para reproducir el ejemplo: ppm = P(Z > (LSE - media) / desviación total) * 1,000,000. Antes: (14.0 - 12.6) / 1.0 = 1.4, y P(Z > 1.4) = 0.0808, o sea 80,757 ppm. Después: (14.0 - 11.6) / 0.7 = 3.43, y P(Z > 3.43) = 0.0003, o sea 303 ppm. Ppk = (LSE - media) / (3 * desviación total): 1.4 / 3 = 0.47 y 2.4 / 2.1 = 1.14

## 8. Ahorros
* Evidencia: ahorro duro y suave, supuestos y firma de Finanzas
* Sale de: [calculo-ahorros.md](calculo-ahorros.md). No lo repitas aquí: anota solo el total duro, el total suave y la fecha de la firma
* Si el proyecto es del programa de certificación, enlaza la carta de Finanzas ([carta-finanzas.md](carta-finanzas.md)) y la lista de entregables firmada ([lista-entregables.md](lista-entregables.md))

## 9. Plan de control y entrega
* Evidencia: qué se mide, con qué frecuencia, quién responde y el plan de reacción, más la carta de control en operación
* Sale de: [plan-de-control.md](plan-de-control.md) y `carta-imr` sobre los datos nuevos
* Anota aquí solo el enlace al plan y si el proceso sigue estable. No copies los límites de la carta: están en el plan de control
* Procedimientos e instrucciones de trabajo actualizados y personal entrenado (C3): lista los documentos y enlaza la sección Entrenamiento del plan de control; no copies la tabla
* Poka-yokes o controles a prueba de error (C4): descríbelos, o anota por qué no fue posible
* Entrega formal al dueño del proceso (C6): enlaza el acta de cierre firmada ([acta-cierre-entrega.md](acta-cierre-entrega.md))

## 10. Lecciones aprendidas
* Qué funcionó:
* Qué haría distinto:
* Dónde se puede replicar:

## 11. Firmas
Green Belt: ______  Champion: ______  Dueño del proceso: ______  Finanzas: ______  Fecha: ______
