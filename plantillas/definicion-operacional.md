# Definición operacional y línea base

Proyecto: ____________  Versión: ______  Fecha: ______

<!-- Úsala en Define, para escribir la Y de modo que otra persona llegue al mismo número, y otra vez al inicio de Measure, para recalcular la línea base con los datos crudos. Una cifra que nadie puede reproducir no cuenta. -->

## 1. La Y
| Campo | Contenido |
|---|---|
| Nombre de la Y | |
| Tipo de dato | Continuo / atributo (defecto o defectuoso) |
| Unidad | |
| Qué se mide o se cuenta | |
| Defecto, si es atributo | |
| Inicio del reloj, si es un tiempo | |
| Fin del reloj, si es un tiempo | |
| Pausas del reloj | Cuándo se detiene, quién lo decide y dónde queda registrado |
| Umbral o especificación | Si cambia por estrato (tipo de caso, producto, turno), una fila por estrato |
| Exclusiones | Qué registros no cuentan y por qué |
| Estratos | Variables por las que se separan los datos |
| Fuente de los datos | Sistema, archivo o reporte, y quién lo mantiene |
| Periodo y frecuencia | Desde, hasta y cada cuánto se registra |
| Quién registra y cómo | Captura a mano o automática |

<!-- Pregunta de control: si dos personas aplican esta definición al mismo archivo, ¿obtienen el mismo resultado? Si la respuesta depende de su criterio, la definición todavía no está terminada. -->

## 2. Línea base recalculada
<!-- Todo sale de `herramientas/sixsigma_stats.py` corrido sobre los datos crudos. No copies cifras de un reporte ni las estimes. -->
| Concepto | Valor |
|---|---|
| Archivo de datos | |
| n y registros ignorados | |
| Periodo y frecuencia | |
| Tendencia central | |
| Dispersión | |
| Capacidad, DPMO o nivel sigma | |
| Comando usado | |

## 3. Comparación con el charter
| Cifra del charter | De dónde sale | Cifra recalculada | ¿Coincide? | Acción |
|---|---|---|---|---|
| | | | Sí / No / Sin cifra aún | |

* Coincide cuando la definición de la sección 1, aplicada a los datos crudos, da la cifra del charter con el mismo redondeo
* Si no coincide, no se avanza con esa cifra: se encuentra de qué reporte o filtro salió, o se reemplaza por la recalculada y se corrige el charter
* Si el charter no trae cifra, se escribe "por medir" y se recalcula en Measure
* Si cambia la definición, sube la versión y vuelve a calcular todas las cifras del proyecto que la usan
* Anota qué definiciones probaste cuando una cifra no se pudo reproducir, para que no se repita la búsqueda

## 4. Reproducción
| Quién reprodujo la cifra | Fecha | Resultado |
|---|---|---|
| | | |

## Supuestos pendientes de confirmar
* [ ]
