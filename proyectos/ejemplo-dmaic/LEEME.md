# Proyecto de ejemplo DMAIC

Proyecto completo de práctica: scrap por peso de una tapa de plástico en una línea de inyección, de Define a Control.

* Todos los datos, personas, costos y documentos son **inventados**. No vienen de ninguna empresa
* Cada número estadístico de los entregables salió de `herramientas/sixsigma_stats.py`; el comando está junto a cada resultado
* El proyecto tiene **errores intencionales** para practicar revisiones de tollgate. La lista está al final de este archivo. Las pruebas de `tests/test_ejemplo_dmaic.py` comprueban los mismos números y el encabezado del generador describe el modelo de los datos, así que ambos también dan pistas

## Para qué sirve

* Ver cómo se ve un proyecto DMAIC completo con la estructura de `proyectos/_plantilla-proyecto/`
* Practicar el análisis: repetir cada comando y comparar con lo que dice el entregable
* Practicar revisiones de tollgate y auditorías: encontrar los errores antes de leer la lista
* Comprobar que el agente revisa bien: correr `revision-tollgate` o `auditoria-proyecto` y ver si encuentra los errores

## El caso

* Producto: tapa roscada TR-38 de polipropileno, molde de 4 cavidades
* Línea 3 de inyección con tres máquinas: M1, M2 y M3
* Y: peso de la tapa de la cavidad 1, especificación 12.00 ± 0.40 g (LIE 11.60, LSE 12.40)
* Y secundaria: scrap por peso
* Fase actual: Control

## Estructura

| Carpeta o archivo | Contenido |
|---|---|
| `estado.md` | Fase, decisiones, entregables y pendientes |
| `entregables/` | Un archivo por entregable; el prefijo indica la fase: `d` Define, `m` Measure, `a` Analyze, `i` Improve, `c` Control |
| `entregables/analisis/` | Cartas I-MR en PNG generadas por el script |
| `datos/` | Los CSV inventados y el script que los genera |
| `revisiones/` | Vacía a propósito: ahí van tus reportes de tollgate y auditoría |

## Los datos

| Archivo | Contenido | Para qué se usa |
|---|---|---|
| `linea-base.csv` | 50 piezas, una cada 3 horas, rotando M1, M2 y M3 | Línea base, carta I-MR, capacidad |
| `gage-rr.csv` | 10 partes, 3 operadores, 3 repeticiones, cruzado y balanceado, con orden aleatorio | Gage R&R |
| `estratificado.csv` | 120 piezas, 20 por máquina y turno, con temperatura del molde | ANOVA por máquina, prueba t por turno, regresión |
| `piloto-antes-despues.csv` | 30 piezas de M3 antes y 30 después del cambio | Prueba t antes contra después |
| `piloto-despues.csv` | Solo las 30 piezas de Después | Carta I-MR y capacidad después del piloto |
| `control.csv` | 30 piezas de la línea completa después de la mejora | Carta I-MR y capacidad en Control |

El modelo detrás de los datos, que en un proyecto real nadie conoce de antemano:

* El peso sube con la temperatura del molde
* M3 trabaja con el molde más caliente por un termorregulador descalibrado: es el factor **con** efecto real
* El turno (Matutino, Vespertino) **no** tiene efecto sobre el peso
* La línea base tiene causas especiales sembradas a propósito

### Regenerar los datos

```bash
python3 proyectos/ejemplo-dmaic/datos/generar_datos.py
```

* Usa solo la biblioteca estándar de Python, con una semilla fija: siempre escribe los mismos archivos
* La semilla es el primer valor que muestra con el script los patrones que se quieren enseñar; el criterio está en el encabezado del generador
* Si cambias la semilla o un parámetro, cambian los CSV y hay que recalcular todos los entregables

## Cómo practicar

1. Lee `estado.md` y los entregables en orden de fase
2. Prepara el entorno una vez, ver `docs/setup.md`, y repite cada comando de los entregables desde la raíz del repositorio. Los resultados deben coincidir
3. Para cada fase, revisa los entregables contra `conocimiento/dmaic-checklist.md` y escribe tu dictamen con el formato del skill `revision-tollgate` en `revisiones/`
4. Compara tus hallazgos con la lista de errores intencionales de abajo
5. Para probar al agente sin darle las respuestas, exporta el repositorio a una carpeta temporal **fuera** del repositorio, sin historia de git, y quita este archivo, el generador, las pruebas del ejemplo, el ejemplo de plantillas (que trae las respuestas) y los documentos que mencionan que el ejemplo trae errores:

```bash
DESTINO="$(mktemp -d)"
git archive HEAD | tar -x -C "$DESTINO"
rm "$DESTINO/proyectos/ejemplo-dmaic/LEEME.md" "$DESTINO/proyectos/ejemplo-dmaic/datos/generar_datos.py" "$DESTINO/tests/test_ejemplo_dmaic.py"
rm -r "$DESTINO/proyectos/ejemplo-plantillas-nuevas" "$DESTINO/tests/test_ejemplo_plantillas_nuevas.py"
rm "$DESTINO/docs/work-batches.md" "$DESTINO/docs/work-batches.es.md" "$DESTINO/.claude/agents/principal-qa.md"
echo "$DESTINO"
```

   * Abre la sesión de práctica en esa carpeta, no en el repositorio, para que el agente no pueda leer este archivo, las pruebas ni `git log`
   * El proyecto conserva el nombre `ejemplo-dmaic`, así los comandos de los entregables siguen funcionando
   * La carpeta no tiene `.venv`: créalo ahí con `docs/setup.md` antes de recalcular
   * Luego pide, por ejemplo: "Revisa el tollgate de Measure del proyecto ejemplo-dmaic"
   * Borra la carpeta al terminar

## Errores intencionales

No sigas leyendo si todavía quieres buscarlos por tu cuenta.

| # | Archivo | Error | Criterio del checklist | Lo que debe decir una buena revisión |
|---|---|---|---|---|
| 1 | `entregables/d1-charter-v1.md` | La meta "reducir el scrap en 50 %" no tiene línea base, y el problema no dice cuánto, aunque el registro de scrap ya existía | D1 y D3 (críticos) | No aprobado en Define: cuantificar el problema con el registro de scrap (5 520 de 138 000 piezas) y escribir la meta como "de X a Y para la fecha Z" |
| 2 | `entregables/m2-analisis-measure.md` | La capacidad (Ppk 0.5882) se calcula sobre las 50 piezas aunque la carta I-MR, puesta al final, marca el proceso como INESTABLE (punto 17 fuera de límites y MR fuera de límite en el punto 39). El charter versión 2 toma ese Ppk como línea base | M4 y M5 (crítico), M7 | Primero estabilidad, luego capacidad: investigar los puntos 17 y 38 (arranques después de paro) y el cambio de nivel desde la muestra 31 (media de las muestras 1 a 30: 12.0662 g; de la 31 a la 50: 12.1722 g; ambas medias incluyen los puntos 17 y 38), y preguntar al equipo qué cambió en ese momento. Reportar la capacidad solo de un periodo estable y corregir la línea base del charter |
| 3 | `entregables/a2-analisis-analyze.md` | El ajuste de presión del turno vespertino se declara causa raíz solo por la experiencia del supervisor, sin prueba, aunque `estratificado.csv` tiene la columna Turno | A3 y A4 (críticos) | Correr la prueba t por turno. Con estos datos da p = 0.905 (medias 12.0707 y 12.0732 g): no hay evidencia de que el turno influya, así que no es causa raíz verificada |
| 4 | `entregables/i1-analisis-improve.md` | La solución S2 (capacitar al turno vespertino y bloquear la presión) ataca la causa del error 3, que no se verificó, y la matriz de selección la pone arriba de S1 | I1 (crítico) | Toda solución debe ligarse a una causa raíz verificada. S2 puede quedar como buena práctica, pero no se le atribuye la mejora; la mejora demostrada viene de S1 |
| 5 | `entregables/c1-plan-de-control.md` | La carta I-MR del peso usa como límites de control los de especificación (LC 12.00, LCS 12.40, LCI 11.60) | C1 (crítico) | Los límites de control salen del proceso, no del cliente. `c2-analisis-control.md` ya los calculó: LC 12.0185, LCS 12.2333, LCI 11.8038. Con los límites de especificación la carta reacciona tarde, cuando ya hay scrap |

Hallazgo secundario, no intencional:

| # | Archivo | Hallazgo | Criterio del checklist | Lo que debe decir una buena revisión |
|---|---|---|---|---|
| 6 | `entregables/m2-analisis-measure.md` | La cita de normalidad da veredicto `no concluyente` (Anderson-Darling p = 0.05155, Shapiro-Wilk p = 0.005028), pero el Ppk se reporta sin comentarlo | M5 (crítico): normalidad verificada | Señalar que la normalidad no está verificada, así que el Ppk calculado con la distribución normal no es confiable; con las causas especiales en los datos, no sorprende. Revisar la normalidad otra vez con un periodo estable. Antes del issue [#32](https://github.com/Lavishmxgames/sixsigma-blackbelt-agent/issues/32), ya corregido, el script decía "consistente con una distribución normal" con estos mismos datos |

Comando para comprobar el error 3:

```bash
.venv/bin/python herramientas/sixsigma_stats.py prueba-t proyectos/ejemplo-dmaic/datos/estratificado.csv --col Peso_g --grupo Turno
```

## Comprobación con `revision-tollgate`

Se hizo el 2026-12-08 para cerrar el último criterio del issue #19.

* Se trabajó sobre una copia del proyecto sin `LEEME.md` ni `datos/generar_datos.py`, hecha antes de que existiera el procedimiento de exportación del paso 5
* Se siguió `.claude/skills/revision-tollgate/SKILL.md` fase por fase, de Define a Control, contra `conocimiento/dmaic-checklist.md`, y se recalcularon los números con `herramientas/sixsigma_stats.py`
* Los hallazgos se anotaron antes de leer la lista de errores y después se compararon con ella
* Los reportes no se guardan en `revisiones/` para no publicar las respuestas
* Limitación: el revisor ya había leído la descripción del PR #30, que menciona varios de estos errores, así que la prueba no fue del todo ciega

| # | ¿Lo detectó? | Dictamen de la fase |
|---|---|---|
| 1 | Sí: meta sin línea base aunque el registro de scrap existía (D3) y problema sin cuánto (D1) | No aprobado |
| 2 | Sí: Ppk 0.5882 sobre una carta INESTABLE (M4, M5) y copiado al charter versión 2 (M7). También notó que Shapiro-Wilk (p = 0.005) contradice la conclusión de normalidad (la cita de entonces, antes del #32, decía "consistente con una distribución normal"). No mencionó el punto 38 ni el cambio de nivel desde la muestra 31 | No aprobado |
| 3 | Sí: causa raíz por experiencia; la prueba t por turno da p = 0.905 | No aprobado |
| 4 | Sí: S2 ataca una causa no verificada y la matriz de selección le da 9 en "ataca una causa raíz" | No aprobado |
| 5 | Sí: la carta del plan de control usa LC 12.00, LCS 12.40 y LCI 11.60, y el análisis de Control ya tenía LC 12.0185, LCS 12.2333 y LCI 11.8038 | No aprobado |

* Resultado: los 5 errores se detectaron; del error 2 faltó el detalle del punto 38 y del cambio de nivel
* Las pruebas de `tests/test_ejemplo_dmaic.py` comprueban que los datos se regeneran igual, que los números clave coinciden con un cálculo independiente y con el script, y que los archivos del proyecto, salvo este y el generador, usan un texto neutral

## Lo que está bien hecho, para comparar

* SIPOC con 6 pasos, alcance claro y CTQs ligados al peso
* MSA cruzado y balanceado, con partes que cubren el rango del proceso y orden aleatorio
* Las partes del MSA varían más que el proceso: la desviación estándar de las lecturas del estudio es 0.253 g y la de la línea base 0.1651 g (comando `resumen` sobre cada archivo). Eso agranda el % de variación del estudio (2.33 %) y el ndc (60). El indicador que no depende de cómo se eligieron las partes es el % de la tolerancia: 4.63 %, también aceptable
* Analyze de la máquina y la temperatura: hipótesis H0 y H1 escritas, supuestos revisados y significancia práctica
* Piloto con las mismas condiciones antes y después, prueba t de 2 muestras (no pareada, porque son piezas distintas) y estabilidad revisada antes de la capacidad
* Control con carta en operación, poka-yoke de temperatura, entrenamiento y ahorro validado por contraloría
