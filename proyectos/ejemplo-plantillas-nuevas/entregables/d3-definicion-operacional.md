# Definición operacional y línea base

Proyecto: scrap por peso de la tapa TR-38, línea 3  Versión: 2  Fecha: 2026-02-27

Caso inventado para práctica. Empresa, personas y datos son ficticios. Es el mismo caso de [ejemplo-dmaic](../../ejemplo-dmaic/LEEME.md). Las cifras salen de `herramientas/sixsigma_stats.py` sobre `datos/linea-base.csv`.

## 1. La Y
| Campo | Contenido |
|---|---|
| Nombre de la Y | Peso de la tapa TR-38 |
| Tipo de dato | Continuo |
| Unidad | Gramos, con 3 decimales |
| Qué se mide o se cuenta | Peso de una tapa de la cavidad 1, en la balanza analítica BA-03 del laboratorio de la línea 3, después de 1 hora de enfriamiento |
| Defecto, si es atributo | No aplica a la Y principal. En el scrap, una tapa rechazada por peso fuera de especificación |
| Inicio del reloj, si es un tiempo | No aplica |
| Fin del reloj, si es un tiempo | No aplica |
| Pausas del reloj | No aplica |
| Umbral o especificación | LIE 11.60 g y LSE 12.40 g, igual para M1, M2 y M3 |
| Exclusiones | Piezas de ajuste del molde, que se hacen antes de liberar el arranque y no se empacan |
| Estratos | Máquina (M1, M2, M3) y turno (matutino, vespertino) |
| Fuente de los datos | Registro de laboratorio de la línea 3 para el peso. Registro de scrap de la línea 3 para el rechazo, mantenido por Jorge Ibarra |
| Periodo y frecuencia | Peso: 2 al 11 de febrero de 2026, una pieza cada 3 horas. Scrap: noviembre de 2025 a enero de 2026, conteo diario |
| Quién registra y cómo | Ana Torres pesa y anota en el registro de laboratorio. El supervisor anota los rechazos al cierre de cada turno |

## 2. Línea base recalculada
| Concepto | Valor |
|---|---|
| Archivo de datos | `datos/linea-base.csv` |
| n y registros ignorados | 50 piezas, ninguna ignorada |
| Periodo y frecuencia | 2 al 11 de febrero de 2026, una pieza cada 3 horas, rotando M1, M2 y M3 |
| Tendencia central | Media 12.1086 g |
| Dispersión | Desviación estándar 0.1651 g |
| Capacidad, DPMO o nivel sigma | Ppk 0.5882. Scrap por peso: DPMO 40 000, nivel sigma 3.25 a corto plazo |
| Comando usado | `capacidad datos/linea-base.csv --col Peso_g --lie 11.6 --lse 12.4` y `sigma --defectos 5520 --unidades 138000` |

## 3. Comparación con el charter
| Cifra del charter | De dónde sale | Cifra recalculada | ¿Coincide? | Acción |
|---|---|---|---|---|
| Media del peso 12.1086 g | [d1-charter.md](d1-charter.md) | 12.1086 g | Sí | Ninguna |
| Ppk del peso 0.5882 | [d1-charter.md](d1-charter.md) | 0.5882 | Sí | Ninguna |
| Scrap por peso 4.0 % | [d1-charter.md](d1-charter.md) | 5 520 de 138 000 = 4.0 % | Sí | Ninguna |
| DPMO del scrap 40 000 | [d1-charter.md](d1-charter.md) | 40 000 | Sí | Ninguna |

* El nivel sigma del scrap (3.25) está en la sección 2 y no en el charter de este ejemplo, que solo trae el DPMO. Se compara el DPMO porque es la cifra que el charter sí tiene
* En la versión 1 del charter, firmada en Define, la línea base decía "se medirá en la fase Measure". Esta tabla se llenó al inicio de Measure, con la versión 2

## 4. Reproducción
| Quién reprodujo la cifra | Fecha | Resultado |
|---|---|---|
| Elena Ríos, Black Belt, con el mismo archivo y los mismos comandos | 2026-02-27 | Mismas cifras |

## Supuestos pendientes de confirmar
* [ ] El registro de scrap no distingue las tapas ligeras de las pesadas, y esta definición no las separa [SUPUESTO: se confirma con Jorge Ibarra]
