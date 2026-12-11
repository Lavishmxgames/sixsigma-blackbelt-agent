# Plan de piloto y de implementación

Proyecto: ______  Green Belt: ______  Champion: ______  Dueño del proceso: ______  Fecha: ______

Los valores marcados (EJEMPLO) son inventados: bórralos y pon los tuyos. Todo número estadístico sale del script, nunca de memoria. Un piloto se compara con la línea base solo si se mide igual, así que anota aquí cómo.

Los enlaces a otras plantillas valen dentro de `plantillas/`. Al copiar esta plantilla a tu proyecto, cambia cada enlace al nombre que tenga ese entregable en tu carpeta (ver la tabla de nombres en [proyectos/README.md](../proyectos/README.md)).

Sirve también en DMADV: es el plan de piloto de D5 y de la verificación V1.

## 1. Qué se prueba
* Solución:
* Causa raíz verificada que ataca (de Analyze):
* Qué cambia respecto del proceso actual:

## 2. Dónde y cuándo
* Dónde (línea, turno, máquina):
* Fecha de inicio y de fin:
* Qué se mantiene igual que en la línea base (material, operadores, turno) para que la comparación sea justa:

## 3. Cuántos datos
* Prueba que se usará al final (`t2`, `pareada`, `prop2`, `anova`):
* Diferencia mínima que importa detectar (la define el negocio):
* Desviación estándar estimada y de dónde sale (piloto o histórico):
* Comando para `t2`: `tamano-muestra --prueba t2 --diferencia ___ --sigma ___` (n por grupo)
* Para `pareada`: mismas opciones, pero la sigma es la desviación de las diferencias (después menos antes) y no la de la Y
* Para `prop2`: `tamano-muestra --prueba prop2 --p1 ___ --p2 ___`
* Para `anova`: `tamano-muestra --prueba anova --grupos ___ --diferencia ___ --sigma ___` (la diferencia es entre la media más alta y la más baja)
* Tamaño de muestra resultante: ______
* Ejemplo (EJEMPLO, inventado): `tamano-muestra --prueba t2 --diferencia [0.5] --sigma [1]`

## 4. Cómo se mide
* Métrica (Y) y su definición operacional, la misma de la línea base:
* Instrumento y sistema de medición validado (MSA):
* Quién mide y con qué frecuencia:
* Dónde se guardan los datos: `proyectos/<proyecto>/datos/`

## 5. Criterio de éxito en números
* Línea base: ______ (fecha y fuente)
* La mejora se declara si la media de la Y llega a ______ o la capacidad (Cpk) a ______
* Y la prueba estadística da p < ______ (α)
* Ejemplo (EJEMPLO, inventado): "Peso medio dentro de [11.6 a 12.4 g], Cpk ≥ [1.33] y p < [0.05]."

## 6. Riesgos
| Riesgo | Efecto | Prevención | Responsable |
|---|---|---|---|
| | | | |

Si el riesgo es alto, evalúalo con `fmea.csv` antes de empezar.

## 7. Plan de regreso
* Qué señal hace detener el piloto:
* Cómo se vuelve al proceso anterior y quién lo decide:

## 8. Análisis al terminar
Cada comando lleva el archivo CSV de los datos del piloto. Cambia los nombres de columna por los tuyos.
* Dos grupos distintos (antes y después, con datos separados): `prueba-t datos/piloto.csv --col Y --grupo Etapa`
* Mismas piezas medidas antes y después: `pareada datos/piloto.csv --antes Antes --despues Despues`
* Dos proporciones (si planeaste `prop2`, por ejemplo defectuosos antes y después): `prueba-proporciones datos/piloto.csv --col Resultado --exito Defectuoso --grupo Etapa`
  * `--exito` es el valor de `Resultado` que cuenta como evento
  * El script usa la aproximación normal si las 4 frecuencias esperadas son al menos 5 y, si no, la exacta de Fisher. Lee las `advertencias` de la salida
  * Las piezas de antes y de después deben ser distintas. Si son las mismas piezas, esta prueba no aplica (haría falta McNemar, que el script no tiene): consúltalo con tu Black Belt
* Más de dos grupos (si planeaste `anova`): `anova datos/piloto.csv --col Y --grupo Etapa`
* Antes de interpretar una prueba t o el ANOVA, revisa la normalidad que reporta el script
* Estabilidad: `carta-imr datos/piloto.csv --col Y`
* Capacidad después, con al menos un límite: `capacidad datos/piloto.csv --col Y --lie ___ --lse ___`
* Interpreta con el criterio de éxito de la sección 5, y distingue lo estadístico de lo práctico

## 9. Implementación
| Actividad | Responsable | Fecha | Estado |
|---|---|---|---|
| | | | |

### Capacitación
* La tabla de quién se capacita, en qué tema y cuándo vive en un solo lugar: la sección Entrenamiento de [plan-de-control.md](plan-de-control.md). Aquí anota solo la actividad de capacitar en la tabla de arriba, con su responsable y fecha

### Comunicación
* A quién se informa, qué, cuándo y por qué medio: usa [raci-comunicacion.md](raci-comunicacion.md) o anótalo aquí
