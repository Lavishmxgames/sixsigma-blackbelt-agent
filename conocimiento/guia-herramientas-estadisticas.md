# Qué herramienta usar

## Según el tipo de Y (salida) y X (entrada)

| Y \ X | X discreta (grupos) | X continua |
|---|---|---|
| **Y continua** | 1 muestra vs. objetivo: **prueba t 1 muestra** (media; `prueba-z` si sigma es conocida, `prueba-signo` para la mediana, `prueba-varianza` para la dispersión) · 2 grupos: **prueba t 2 muestras** (o `mann-whitney` si no normal) · 2 mediciones del mismo objeto: **t pareada** (o `wilcoxon` si las diferencias no son normales) · 3+ grupos: **ANOVA** (o `kruskal`; `mood`, que también sirve con 2 grupos, si hay colas largas) · varianzas: **Levene** | **Correlación / regresión** |
| **Y discreta** (pasa/falla, categorías) | **Chi-cuadrada** · proporciones: **prueba de proporciones** | **Regresión logística** |

## Si el Green Belt trabaja con Minitab

* `conocimiento/equivalencias-minitab.md` dice qué comando reproduce cada menú de Minitab, qué cifra comparar y qué tema del curso corresponde a cada fase

## Por fase

| Fase | Herramientas típicas |
|---|---|
| Define | Charter, SIPOC, VOC → CTQ, Kano, Pareto de quejas |
| Measure | Plan de datos, MSA (Gage R&R continuo, Kappa atributos), carta de control, normalidad, capacidad, sigma/DPMO |
| Analyze | Ishikawa, 5 porqués, matriz C&E, FMEA, pruebas de hipótesis, regresión, análisis multivari |
| Improve | Lluvia de soluciones, Pugh, DOE, FMEA de la solución, piloto + antes/después |
| Control | Plan de control, cartas de control (I-MR, Xbar-R, p, u), poka-yoke, procedimientos |

## Estratificar con --grupo

Cuando los datos mezclan estratos con especificaciones o comportamientos distintos (un tiempo límite según la complejidad del caso, dos líneas, dos turnos), corre el comando por grupo en vez de partir el archivo a mano.

| Comando | Cómo estratificar |
|---|---|
| `resumen`, `capacidad`, `carta-imr`, `carta-xbar-r`, `carta-xbar-s`, `carta-p`, `carta-u` | `--grupo COL` |
| `sigma` | `sigma datos.csv --grupo COL --defectos ColDefectos --unidades ColUnidades`: suma las filas de cada grupo |
| `capacidad` con límites distintos por grupo | `--grupo COL --limites limites.csv`, un CSV con las columnas COL, `LIE` y `LSE` (una celda vacía es que ese lado no tiene límite) |
| `prueba-t`, `anova`, `varianzas`, `mann-whitney`, `kruskal`, `prueba-proporciones` | Ya comparan grupos con `--grupo`: no hace falta estratificar |

* El resultado trae un bloque por grupo en `grupos`, un `comparativo` con una fila por grupo y `no_calculados` con el motivo de cada grupo que se quedó sin cálculo. No hay un índice global: un Cpk de estratos con especificaciones distintas no significa nada
* Con `--limites`, los grupos que no están en el archivo usan `--lie` y `--lse` si se dieron; si no, quedan en `no_calculados`
* Un grupo con pocos datos no recibe índice: `capacidad` y las cartas piden al menos 10 datos por grupo, y `sigma` al menos 10 unidades. Entre 10 y 29 datos, `capacidad` calcula pero avisa que el índice es poco preciso
* Con `--grafica`, cada grupo guarda su propia carta con el nombre del grupo al final (`carta_A.png`)
* `capacidad` acepta `--grupo` también con `--transformacion box-cox` y `--percentiles`
* Las filas con el grupo vacío se ignoran y se informan en `filas_ignoradas`
* En las cartas, `--grupo` no se combina con `--etapa` ni con `--fecha`: el comando se detiene con un error. Usa uno solo, `--grupo` para un resultado por grupo o `--etapa` para límites por etapa
* Se comprobó con valores calculados a mano. No se contrastó con Minitab

## Capacidad con datos no normales

Si la normalidad no está verificada, el Cpk y el Ppk de la normal pueden estar muy lejos de la realidad, sobre todo en las colas. Es común en tiempos, planitud, rugosidad y otras Y que no pueden bajar de 0.

| Método | Cuándo | Opción de `capacidad` |
|---|---|---|
| Transformación Box-Cox | Datos mayores que 0, y los datos transformados sí son normales | `--transformacion box-cox` |
| Percentiles (ISO 22514-2) | Una distribución ajusta bien (lognormal, Weibull, gamma) | `--percentiles` |

* Box-Cox transforma los datos y los límites con el mismo λ y luego usa las fórmulas normales. Si el intervalo de λ incluye 0, el logaritmo (`--lambda 0`) es más fácil de explicar.
* Por defecto λ sale de máxima verosimilitud. Minitab lo elige distinto: el λ que minimiza la sigma dentro de subgrupos, y lo redondea a un valor común (2, 0.5, 0, -0.5, -1) si cae dentro del intervalo de 95 %. Para comparar con Minitab usa `--lambda-metodo minitab` (no se combina con `--lambda`); la salida dice el método en `metodo_lambda`. Minitab no documenta cómo calcula ese intervalo ni qué valor elige si hay varios, y el script usa su propio criterio: si el Ppk difiere de Minitab, fija el λ de Minitab con `--lambda`.
* El método de percentiles cambia 6σ por la distancia entre los percentiles 0.135 % y 99.865 % de la distribución ajustada, y la media por la mediana. Solo da Pp y Ppk.
* Para el criterio M5: con datos no normales también se cumple con Box-Cox, si `normalidad_datos_transformados` da veredicto `normal` (`no concluyente` no basta), o con percentiles, si la distribución usada no es la normal y ajusta bien según la gráfica de probabilidad. `no concluyente` cuenta como no normal. Con Box-Cox y con percentiles, además, `advertencia` no dice que el modelo subestima las colas ni que ninguna distribución ajusta bien. El reporte dice el método y por qué. Si no se cumple, M5 no se cumple.
* Los dos métodos no dan el mismo índice, porque miden en escalas distintas. Reporta siempre el método y las PPM esperadas. No calcules los dos para quedarte con el que dé el mejor índice.
* Se recomiendan al menos 100 datos: con menos, las colas se extrapolan y el índice es poco preciso. El script lo avisa y el reporte lo repite, sin que por eso deje de cumplirse M5.
* Con percentiles mira la gráfica de probabilidad (`--percentiles --grafica probabilidad.png`): los puntos deben seguir la recta, sobre todo en los extremos. Guárdala con el análisis.
* El método (Box-Cox o percentiles) se elige por la forma de los datos y lo que se sabe del proceso, antes de ver los índices de Box-Cox o de percentiles, y es el mismo antes y después de la mejora. Si los datos de después salen `normal`, se usa la capacidad normal: el reporte dice por qué cambió el método y compara también las PPM esperadas. En cada periodo reporta la distribución o el λ usados. Probar métodos hasta que el índice mejore no es un análisis.
* Si el intervalo de λ llega a los dos extremos (de -5 a 5), los datos no permiten estimar λ: usa la capacidad normal o `--lambda 1`.
* Con valores de 0 o menos ninguno de los dos métodos corrige la falta de normalidad: Box-Cox no aplica y `--percentiles` solo puede usar la normal, que da el mismo Pp y Ppk que la capacidad normal. Hace falta otra distribución (Johnson o con umbral) que el script no tiene: pide ayuda al Black Belt. No sumes una constante a los datos sin una justificación física: cambia el resultado.
* Si el campo `advertencia` dice que hay más piezas fuera de especificación de las que el modelo espera, o que ninguna distribución ajusta bien, las colas son más pesadas que el modelo y el índice es optimista: no lo reportes como confiable.

## Cartas de control

* Xbar-R y Xbar-S necesitan subgrupos racionales: piezas hechas casi al mismo tiempo y en las mismas condiciones, para que la variación dentro del subgrupo sea solo la común.
* Se recomiendan 20 a 25 subgrupos o más antes de fijar límites.
* Comandos: `carta-imr`, `carta-xbar-r` y `carta-xbar-s` en el skill `analisis-estadistico`.

| Dato | Subgrupo | Carta |
|---|---|---|
| Continuo | 1 | I-MR |
| Continuo | 2 a 9 | Xbar-R |
| Continuo | ≥ 10 | Xbar-S |
| Defectuosos (proporción) | variable | p (`carta-p`) |
| Defectos por unidad | variable | u (`carta-u`) |

### Cartas por etapas: antes y después de la mejora

En Control hay que mostrar el proceso antes y después de la mejora, y que se mantiene en control. Con `--etapa COL` cada etapa tiene sus propios límites y la gráfica muestra una línea de cambio:

* Una etapa es un bloque de filas seguidas con la misma etiqueta, en orden de tiempo. Los límites de una etapa salen solo de sus puntos: ni una corrida de la regla 2 ni un rango móvil cruzan el cambio
* Usa una etapa nueva solo cuando el proceso cambió de verdad (la mejora). Partir la serie para que "se vea mejor" esconde señales: la etapa debe justificarse por una causa, no por la gráfica
* Con menos de 9 puntos en una etapa el script no da veredicto: no se puede decir "en control". El mínimo de 9 es una decisión del dueño del repositorio, no un estándar: es la cantidad que necesita la regla 2 para poder dispararse. De 9 a 19 puntos es provisional; se recomiendan 20 a 25 o más para fijar límites
* Los límites de la etapa "Después" se calculan con sus propios puntos. Eso no sustituye a fijar los límites con una línea base y vigilar con ellos; si el proyecto lo hace así, dilo en el plan de control
* Con `--fecha COL` el script reporta los meses consecutivos en control de la última etapa. **Mes en control:** mes calendario con al menos 1 punto de la última etapa y ninguno con señal (regla 1 o regla 2 en la carta principal y la misma regla en R, S o MR). La cuenta va hacia atrás desde el mes más reciente y se detiene en el primer mes con señal o sin datos. Se compara con 4 meses, la meta pedida para Control (no está en el checklist: confirma con el Black Belt si el proyecto pide otra). Es un conteo de meses, no un método estadístico: el primer y el último mes pueden estar incompletos, así que revisa las fechas y los puntos por mes
* Con una etapa sin veredicto no se cuentan meses en control

## Sesgo, linealidad y estabilidad

El Gage R&R mide cuánto varía la medición, no si da el valor correcto. Con patrones de valor conocido se revisan además estas tres cosas (manual MSA de AIAG, 4.ª edición):

* **Estabilidad** (`gage-estabilidad`): un patrón medido en el tiempo, en una carta de control. Va primero: si la medición cambia en el tiempo, lo demás no vale
* **Sesgo** (`gage-sesgo`): el mismo patrón medido al menos 10 veces, con prueba t contra su valor de referencia (con la desviación estándar de las lecturas; el manual también la estima con rangos, y el valor p cambia un poco). Si la repetibilidad es mala, casi cualquier sesgo pasa la prueba: arréglala antes
* **Linealidad** (`gage-linealidad`): al menos 5 patrones que cubran el rango de operación, 10 mediciones o más cada uno. Es la recta del sesgo contra el valor de referencia. Está bien si la pendiente no es significativa y la línea de sesgo 0 queda dentro de la banda de confianza
* La recta no detecta un sesgo en curva: mira la gráfica y el sesgo de cada referencia. Como se prueba cada referencia por separado, alguna puede salir significativa por azar
* Con repetibilidad mala (6s mayor que 30 % de la tolerancia o de la variación del proceso) no se concluye. Da `--tolerancia` o `--variacion-proceso` para que el script lo revise
* Un sesgo significativo pero muy pequeño frente a la tolerancia puede no importar. Decide con el tamaño, no solo con el valor p
* El valor de referencia lo da un instrumento más preciso o un patrón certificado, no el mismo instrumento que se estudia

## MSA por atributos (Kappa)

Se usa cuando la Y es pasa/falla o una categoría y la decide una persona o un equipo.

* **Datos:** una fila por calificación, con columnas de parte, evaluador, resultado y, si existe, el estándar (la respuesta correcta). Cada evaluador califica cada parte el mismo número de veces, sin ver sus respuestas anteriores. Pide siempre una columna con el número de ensayo y pásala con `--ensayo`, como en Minitab: así el resultado no depende del orden de las filas. Sin ella, los ensayos se numeran en el orden del archivo, el kappa contra el estándar puede cambiar al reordenar las filas (ejemplo de 4 partes calculado a mano en `tests/test_kappa_ensayo.py`: 0.5 con el número de ensayo y 0.4667 si el orden del archivo pone primero la calificación equivocada) y el comando avisa. Con `--ensayo` el comando se detiene con un error si un evaluador repite un número de ensayo en la misma parte, o si las partes o los evaluadores no tienen el mismo conjunto de números de ensayo; el error del estudio desbalanceado indica también los ensayos que sí hay. La verificación de que parte, evaluador, resultado, estándar y ensayo sean columnas distintas se hace siempre, con o sin `--ensayo`.
* **Diseño recomendado:** partes buenas y malas, incluidas algunas cercanas al límite, al menos 2 evaluadores y 2 ensayos. Con pocas partes el intervalo de confianza del % de acuerdo es muy amplio.
* **Comando:** `kappa` en el skill `analisis-estadistico`.

| Resultado | Qué mide | Kappa |
|---|---|---|
| Dentro de cada evaluador | Repetibilidad: el evaluador coincide consigo mismo | Fleiss, con los ensayos como calificadores |
| Cada evaluador contra el estándar | Exactitud de cada evaluador | Fleiss de cada ensayo con el estándar como segunda calificación, promedio de los ensayos (método de Minitab) |
| Entre evaluadores | Reproducibilidad: los evaluadores coinciden entre sí | Fleiss con todas las calificaciones; Cohen por pares solo con un ensayo por evaluador |
| Todos contra el estándar | Exactitud del sistema completo | Promedio de los kappas de cada ensayo de cada evaluador contra el estándar |

* **Contra el estándar:** el kappa sigue el método por defecto de Minitab, así que coincide con lo que el Green Belt ve en Minitab. La tabla cruzada de AIAG (Cohen) da valores un poco distintos y algo más permisivos cuando un evaluador tiene sesgo.
* **% de acuerdo:** partes en las que todas las calificaciones coinciden (entre sí o con el estándar), con su intervalo de confianza del 95 %.
* **Criterio:** kappa ≥ 0.9 excelente, 0.7 a 0.9 aceptable, < 0.7 no aceptable.
* **Conclusión:** el sistema es **NO ACEPTABLE** si cualquier evaluador tiene kappa < 0.7, aunque el global sea aceptable o excelente (decisión del Black Belt, issue #55). La conclusión nombra a esos evaluadores y muestra el kappa global. Cuentan, por evaluador:
  * su kappa contra el estándar, cuando hay estándar
  * su kappa consigo mismo (repetibilidad), con o sin estándar, cuando hay 2 o más ensayos
* **Kappa global:** el de todos contra el estándar; sin estándar, el de Fleiss entre evaluadores. Si el global es < 0.7, el sistema también es no aceptable. Entre evaluadores (reproducibilidad) con estándar y los pares de Cohen no nombran a nadie: solo salen como alertas. La decisión usa el kappa sin redondear, así que 0.6996 no pasa como 0.70.
* **Evaluador débil:** capacitación o una definición operacional más clara, y repetir el estudio.
* **Etiquetas parecidas:** "OK" y "ok", o "1" y "1.0" en una columna de texto, cuentan como categorías distintas y bajan el kappa. El comando avisa y no las une: limpia los datos y vuelve a correrlo.
* **Kappa no calculable:** si todas las calificaciones caen en una sola categoría, el kappa no existe. Agrega partes de todas las categorías. Si el global no existe, no hay conclusión. Si no existe el de un evaluador, no cuenta como débil ni como aprobado: sale en la conclusión y en las alertas como "sin juzgar", y hay que repetir el estudio con partes de todas las categorías.

## Cobertura de pruebas de hipótesis sobre el AMEF

* El programa de certificación Green Belt pediría pruebas de hipótesis para al menos el 50 % de las X del AMEF, cada una con su acción. Requisito por confirmar (P2 en `certificacion-greenbelt.md`): no lo presentes como confirmado
* Registra cada prueba en `plantillas/registro-pruebas-hipotesis.csv` y revisa la cobertura con `herramientas/cobertura_pruebas.py amef.csv registro.csv`
* El script cuenta filas completas (causa, valor p entre 0 y 1, conclusión y acción). No calcula estadística ni revisa que la prueba sea la correcta

## Pareto

* Prioriza categorías (defectos, quejas, causas) por conteo o por una cantidad, como piezas o costo: comando `pareto`.
* El script lista las categorías hasta alcanzar el 80 % acumulado. Es una guía para priorizar, no prueba una causa raíz.

## Tiempo hábil (servicios)

* En servicios la Y suele ser un tiempo de respuesta entre dos fechas capturadas a mano. `tiempo-habil` lo calcula en horas hábiles y días hábiles por registro, con un resumen y una auditoría de los registros
* La definición es de la herramienta, no de un estándar: solo cuentan las horas dentro de la jornada, en días laborales que no son festivos. Días hábiles = horas hábiles / horas de la jornada (da fracciones). La salida repite la jornada usada
* `--dias` acepta la abreviatura de 3 letras o el nombre completo, y rangos de dos días como `lun-vie`; otra cosa (`marzo`, `lun-mar-mie`) da error en vez de leerse como otro día
* Define con el dueño del proceso la jornada (`--dias`, `--hora-inicio`, `--hora-fin`) y los festivos (`--festivos`). Cada valor que no das se completa por defecto (lunes a viernes, 09:00, 17:00, sin festivos) y el script avisa por cada uno: esa jornada puede no ser la real. Los festivos se escriben solo como `AAAA-MM-DD`; otro formato da error
* `--pausas` toma columnas con horas hábiles de pausa (por ejemplo espera del cliente) que se restan a cada registro. Una pausa vacía se toma como 0 y se avisa; una pausa ilegible, negativa o mayor que el tiempo hábil deja el registro fuera
* Fechas en texto: `AAAA-MM-DD HH:MM` o `DD/MM/AAAA HH:MM` (el día va primero). Otro formato, un número o una zona horaria se marcan como ilegibles y no se adivinan. También se leen los segundos con fracción (`HH:MM:SS.fff`). Una fecha sin hora cuenta como las 00:00: el script avisa por registro (cuántos y en qué filas, también en una columna donde solo algunas fechas no traen hora) y la lista `fechas_sin_hora` de la auditoría los trae. Esos registros sí entran al resumen, pero su tiempo es dudoso hasta aclarar la hora
* La auditoría cuenta y lista, con la fila del archivo, los registros con fin antes del inicio, fechas vacías o ilegibles, pausas inválidas y tiempos sobre `--umbral-horas` (horas hábiles; sin umbral no se revisan los tiempos largos). Nada se descarta en silencio
* Qué entra al resumen: los registros sin tiempo calculable (fechas vacías o ilegibles, fin antes del inicio, pausa inválida) quedan fuera y la salida dice cuántos. Los que pasan del umbral sí entran, y `resumen_sin_sobre_umbral` da el mismo resumen sin ellos. Reporta los dos y pregunta si son casos reales o errores de captura
* `--salida` guarda todos los registros con su estado en un CSV que no sobrescribe. Con él puedes correr `resumen`, `normalidad` o `carta-imr` sobre `horas_habiles`. Los tiempos casi siempre son asimétricos: revisa la normalidad antes de capacidad o pruebas paramétricas
* Verificado con fechas inventadas y valores calculados a mano (fines de semana, festivos y cambio de día). No se comparó con otra herramienta

## Recordatorios

* Primero estabilidad, luego capacidad.
* Verifica normalidad antes de pruebas paramétricas y de capacidad normal; si no es normal, considera transformación o pruebas no paramétricas.
* Normalidad con dos pruebas, Anderson-Darling y Shapiro-Wilk. Si no coinciden, el resultado es no concluyente: no asumas normalidad, revisa la gráfica de probabilidad y los datos atípicos, y confirma con un método no paramétrico o una transformación. Con más de 5000 datos solo corre Anderson-Darling, porque el valor p de Shapiro-Wilk solo es válido hasta n = 5000.
* p < α → se rechaza H0. "No rechazar" no es lo mismo que "probar que son iguales".
* Revisa el tamaño de muestra con `tamano-muestra`: con pocos datos, no encontrar diferencia no dice mucho.

## DOE factorial 2^k (Improve)

Comandos `doe-diseno` y `doe` de `herramientas/sixsigma_stats.py`.

| Cuándo | Para qué |
|---|---|
| Improve, después de verificar las X vitales en Analyze | Encontrar los niveles de 2 a 7 factores que mejoran la Y y ver si interactúan (criterio I7) |
| Antes de fijar parámetros del piloto (I4) | Saber qué combinación de niveles llevar al piloto |
| Cuando una prueba de un solo factor no explica la Y | Revisar si el efecto de un factor depende del nivel de otro |

* Primero `doe-diseno`: genera la hoja de corridas en orden aleatorio (el script muestra la `semilla` usada y con `--semilla` se repite el mismo orden). Se guarda en `.csv` o `.xlsx`. Se corre en ese orden y se anota la Y.
* Factores en -1 (bajo) y +1 (alto); 0 para puntos centrales. Si la hoja trae valores reales (150 y 200 °C), el script los codifica solo.
* Con réplicas o puntos centrales hay ANOVA con valores p. Sin réplicas y con el modelo completo no hay error; el script usa el método de Lenth.
* Puntos centrales (3 a 5) prueban la curvatura sin repetir todo el diseño. Solo sirven si todos los factores son numéricos. Los factores de texto (proveedor A y B) todavía no se admiten: codifícalos como -1 y +1.
* Bloques: cuando hay una variable de ruido que no es un factor (complejidad del caso, ubicación, turno), córrela como bloque. `doe-diseno --replicas 2 --bloques 2` da a cada bloque réplicas completas del diseño, agrega la columna `Bloque`, corre un bloque tras otro y aleatoriza el orden dentro de cada bloque. `--replicas` y `--centros` deben ser múltiplos de `--bloques`
* `doe --bloque Bloque` mete el bloque al modelo como un término más: los efectos no cambian, pero la variación entre bloques sale del error y la ANOVA trae su propia fila `bloques` con valor p. Sin `--bloque`, esa variación se queda en el error y los valores p salen más débiles
* No se analiza, y el script lo dice sin dar veredicto, cuando el bloque está confundido con un efecto (por ejemplo, un archivo de 2^3 de una sola réplica partido en 2 bloques: el bloque es A*B*C) o cuando, con el bloque como término, no quedan grados de libertad para el error. Con un efecto confundido, quítalo con `--orden` o repite el experimento con réplicas completas por bloque
* El resultado trae `pareto_efectos`: los efectos estandarizados de mayor a menor con su línea de referencia, y con `--graficas` el mismo Pareto en PNG
* Se comprobó con totales y sumas de cuadrados calculados a mano (2^2 con 2 bloques). No se contrastó con Minitab
* Quita los términos de orden alto que no aporten con `--orden 2` y vuelve a correr: ganan gl de error.
* El diseño debe estar completo y balanceado. Si falta una corrida, se repite; el script no estima con huecos.
* Más de 7 factores o pocas corridas posibles: diseño fraccionado, que este script todavía no genera.

## Pruebas de proporciones

Comando `prueba-proporciones` de `herramientas/sixsigma_stats.py`.

| Pregunta | Qué hacer |
|---|---|
| ¿La proporción de defectuosos es distinta del objetivo? | 1 proporción: `--col`, `--exito` y `--p0` (o `--eventos` y `--n`) |
| ¿Dos líneas, turnos o antes y después tienen la misma proporción? | 2 proporciones: agrega `--grupo` (o `--eventos2` y `--n2`) |
| ¿Quiero saber si mejoró (bajó)? | `--alternativa menor` o `mayor`, definida antes de ver los datos |

* Método según los datos: la aproximación normal si n·p0 y n·(1-p0) (1 proporción) o las 4 frecuencias esperadas (2 proporciones) son al menos 5. Con menos, la prueba exacta binomial (1 proporción) o la de Fisher (2 proporciones). El resultado dice cuál usó y por qué.
* Con proporciones chicas (defectos de 1 a 2 %) y muestras de decenas, casi siempre aplica el método exacto: no uses la normal.
* El intervalo de 1 proporción es de Clopper-Pearson con el método exacto y de Wald con el normal. El de la diferencia es siempre de Wald. La z de 2 proporciones usa la proporción agrupada (libro de texto) y el exacto es binomtest de scipy con Clopper-Pearson; Fisher usa la regla de dos colas de scipy.
* En 1 proporción exacta de dos colas, el valor p y el intervalo de Clopper-Pearson pueden no coincidir en casos límite. El valor p suma las probabilidades de ambas colas que no superan la observada; el intervalo deja alfa/2 en cada cola. Ejemplo: 4 de 5 contra p0 = 0.3 da p = 0.0308 (rechaza con alfa 0.05) y el intervalo es 0.2836 a 0.9949, que incluye 0.3. No es un error del script: reporta ambos. Si no coinciden, reporta primero el valor p exacto y lee el intervalo como información complementaria.
* Sin corrección por continuidad.
* Los resultados pueden diferir de Minitab (por defecto usa proporciones separadas en la z de 2 proporciones y Blaker ajustado en el exacto de 1 proporción) y no se comparó con él.
* No rechazar H0 con pocos datos no prueba que las proporciones sean iguales: revisa el intervalo y corre `tamano-muestra` con `--n`.
* Una columna de resultados debe tener 2 valores. Con más, corrige los datos: contar "todo lo demás" como bueno esconde errores de captura.

## Pruebas de un parámetro

| Pregunta | Comando |
|---|---|
| ¿La media es distinta del objetivo y la sigma del proceso ya se conoce? | `prueba-z --objetivo --sigma` |
| ¿La media es distinta del objetivo y la sigma sale de la muestra? | `prueba-t --objetivo` |
| ¿La variación es distinta de un valor? | `prueba-varianza --objetivo --escala desv` (o `varianza`) |
| ¿La mediana es distinta del objetivo, sin suponer normalidad ni simetría? | `prueba-signo --objetivo` |

* `prueba-z` y `prueba-varianza` aceptan un archivo con `--col` o datos resumidos (`--n` con `--media`, `--desv` o `--varianza`), no ambos
* La hipótesis de una cola (`--alternativa menor` o `mayor`) se define antes de ver los datos. El intervalo es entonces una cota de un solo lado
* `prueba-z`: la sigma conocida viene del historial del proceso. Si se calcula de la misma muestra, la prueba correcta es la t
* `prueba-varianza`: supone datos normales y es muy sensible a que no lo sean, también con muestras grandes. Con la normalidad no verificada no presentes el valor p como definitivo. Con datos resumidos no se puede revisar. El script no tiene el método de Bonett
* `prueba-signo`: descarta los datos iguales al objetivo y usa la binomial exacta. Con pocos datos puede que ningún resultado baje de 0.05 (con 5 datos el menor valor p de dos colas es 0.0625): la salida dice que no se puede concluir

## Tamaño de muestra y potencia

Comando `tamano-muestra` de `herramientas/sixsigma_stats.py`.

| Cuándo | Para qué |
|---|---|
| Measure, plan de datos (M1) | Decidir cuántos datos juntar para estimar la media de la línea base (`margen`) o para comparar estratos después |
| Analyze, antes de una prueba de hipótesis | Saber si los datos alcanzan para detectar la diferencia que importa |
| Analyze, después de "no se rechaza H0" | Calcular la potencia lograda con el n que se usó (`--n`). Si es baja, la conclusión es "no sabemos", no "no hay diferencia" |
| Improve, diseño del piloto (I4) | Fijar cuántas piezas o días medir antes y después |

| Prueba que se hará | `--prueba` | Datos que pide |
|---|---|---|
| t 1 muestra vs. objetivo | `t1` | `--diferencia`, `--sigma` |
| t pareada (antes y después en la misma pieza) | `pareada` | `--diferencia`, `--sigma` de las diferencias |
| t 2 muestras | `t2` | `--diferencia`, `--sigma` (n por grupo) |
| ANOVA de 1 factor | `anova` | `--grupos`, `--diferencia` entre la media más alta y la más baja, `--sigma` |
| 1 proporción | `prop1` | `--p0` referencia, `--p1` valor a detectar |
| 2 proporciones | `prop2` | `--p1`, `--p2` |
| Estimar una media con margen de error | `margen` | `--sigma`, `--margen` |

* Valores usuales: α = 0.05 y potencia 0.80. Usa `--unilateral` solo si la dirección se decidió antes de ver los datos.
* La diferencia a detectar es la mínima que tiene valor para el negocio. La sigma sale de un piloto o de datos históricos, nunca se inventa.
* Las pruebas t y ANOVA usan la potencia exacta (t y F no centrales). Las proporciones usan la aproximación normal; con n·p < 5 el script avisa.
* La prueba de 1 proporción de Minitab es exacta (binomial) por defecto y con n chico tiene menos potencia que la aproximación normal del script, igual que la fórmula de potencia de Minitab. Ejemplos: de 0.5 a 0.65 el script da 85 y la binomial exacta necesita 90; de 0.10 a 0.30 da 24 y necesita 29. Con n chico, suma unos datos o confirma con un método exacto.
* Cada prueba usa solo sus opciones: si das una que no le aplica (por ejemplo `--unilateral` con `anova` o `margen`, `--potencia` con `margen`, `--grupos` con una t), el script se detiene con un error en vez de ignorarla.

## Filas ignoradas y avisos de lectura

* Todo comando que lee un archivo agrega a su salida `filas_ignoradas`: `cantidad`, y en `detalle` la columna, la fila del archivo (la fila 1 es el encabezado) y el valor de cada celda que no se pudo leer como número. Un valor `null` es una celda en blanco o con NA, n/a o null, y los valores largos se cortan a 40 caracteres
* `detalle` muestra hasta 50 celdas; `cantidad` siempre es el total
* Una celda de texto como `n/d` o `50 pzas`, un `inf` o una celda en blanco se ignoran, y el `n` del resultado baja
* En un CSV con `;` la coma es el decimal. Si una celda como `1.200` puede usar el punto como separador de miles, el script la lee como 1.2 y lo dice en `avisos_lectura`, con las filas pero sin los valores. Confirma con quien captó los datos
* Una celda como `1.234,5` se ignora y aparece en `filas_ignoradas`
* En un CSV con `;`, un decimal escrito con punto como `1.250` se lee como 1.25 y puede avisar como posible separador de miles. Un número que empieza en 0, como `0.125`, no avisa. El aviso solo sale para las columnas que usa el comando
* Las celdas vacías de parte, evaluador, categoría o de las columnas de una tabla cruzada también aparecen en `filas_ignoradas`. `kappa` y `gage-rr` se detienen si se ignora una fila, porque el estudio queda desbalanceado, y su error dice cuántas y cuáles filas del archivo
* Las líneas vacías de un CSV no cuentan: el número de fila es el de la línea del archivo
* `pareto` ya no devuelve su propio contador `filas_ignoradas`: usa el mismo campo que los demás comandos

## Proyectos de Minitab (.mpx)

* `leer_mpx.py` lista las hojas y los análisis, exporta las hojas a CSV y muestra los títulos y tablas de la sesión. No calcula nada
* **Las cifras de Minitab no son el resultado del proyecto.** Exporta los datos, calcula con `sixsigma_stats.py` y usa las de Minitab solo para comparar, marcadas como "Minitab". Si difieren, revisa opciones (alternativa, igualdad de varianzas, método del valor p) antes de concluir
* Un `.mpx` no tiene formato publicado: el lector se comprobó con archivos de una sola versión. Con otra versión avisa, y conviene comparar los datos contra Minitab
* No lee gráficas, modelos guardados, constantes, matrices ni los formatos `.mpj`, `.mtw` y `.mwx`. Lo que no lee lo dice
* Las columnas de fecha u hora no se probaron con un archivo real. Un formato que el lector no reconoce se exporta como número y lo avisa: confirma en Minitab que es una fecha y usa `--fecha` (Minitab cuenta los días desde 1899-12-30)

## Varianzas iguales y comparaciones de Tukey

* `varianzas` da Levene con la mediana (poco sensible a la falta de normalidad) y Bartlett (más potente, pero solo con datos normales). Si no coinciden, manda Levene
* Con varianzas distintas, la t de 2 muestras de `prueba-t` ya usa Welch por defecto y no las supone iguales
* Con 3 o más grupos y varianzas distintas la t de Welch no alcanza, porque solo compara 2 grupos, y el script no tiene ANOVA de Welch. No presentes el ANOVA clásico como definitivo: compara los grupos de 2 en 2 con `prueba-t` (más pruebas, más riesgo de un falso positivo), confirma con `kruskal` y busca por qué un grupo varía más
* `anova --tukey` compara todos los pares con intervalos simultáneos del 95 % (Tukey-Kramer, vale con grupos desiguales). Si el intervalo de un par no contiene el 0, ese par difiere. El p ajustado ya cuenta el número de comparaciones
* Verificado contra `scipy` y `statsmodels` y contra el ejemplo de grabado por plasma de Montgomery, *Design and Analysis of Experiments*, tabla 3.1. No se comparó con Minitab

## Normalidad de los supuestos de las pruebas

* Las pruebas t, ANOVA y t pareada suponen normalidad. El script la prueba con la misma regla de Anderson-Darling y Shapiro-Wilk, sobre lo que cada prueba supone:
  * `prueba-t` de 2 muestras: cada grupo, en `normalidad_por_grupo`
  * `anova`: los residuos (cada dato menos la media de su grupo), en `normalidad_residuos`
  * `pareada`: las diferencias, en `normalidad_diferencias`
  * `regresion`: los residuos del modelo. Con un ajuste perfecto dice que la prueba no aplica
* Con `no normal` o `no concluyente`, el resultado trae el campo `sugerencia` con el comando no paramétrico que corresponde: `mann-whitney`, `kruskal` o `wilcoxon`. Córrelo y compara los dos resultados
* `prueba-t`, `anova` (con 2 grupos) y `pareada` agregan `nota_mann_whitney` o `nota_wilcoxon` cuando el menor valor p posible de la prueba por rangos no baja de 0.05. Entonces ese valor p no permite concluir, aunque salga menor que 0.05
* Con 3 a 10 datos por grupo, `normal` es evidencia débil: las pruebas de normalidad casi no rechazan con tan pocos datos. No lo presentes como confirmación; apóyate en la gráfica y en la prueba no paramétrica

## Correlación

* `correlacion` da Pearson (relación lineal) y Spearman (relación monótona, resiste mejor los datos atípicos), con intervalo de confianza del 95 % y valor p
* Mira siempre la gráfica con `--grafica`: un solo dato atípico o una curva engañan al coeficiente
* Significativo no es lo mismo que importante: con muchos datos una relación mínima sale significativa. Mira `r2`
* El valor p y el intervalo de Pearson suponen datos normales
* Con menos de 10 filas el valor p de Spearman es el exacto y no hay intervalo de Spearman. Con 4 o menos no se concluye
* Una fila con un hueco en cualquiera de las columnas se quita de todos los pares: revisa `n`
* Correlación no es causa. Para verificar una causa raíz en Analyze hace falta además un experimento o evidencia del proceso
* Con 3 o más columnas se prueban varios pares sin corregir el valor p: alguno puede salir significativo por azar

## Regresión logística

* `regresion-logistica` se usa cuando la Y tiene 2 resultados (pasa o falla) y las X son numéricas. Para una X con categorías usa `chi2` o `prueba-proporciones`
* La razón de momios dice por cuánto se multiplican los momios del evento por cada unidad más de la X, con las demás fijas. Mayor que 1 suben, menor que 1 bajan
* Para decidir si una X tiene efecto manda `p_razon_de_verosimilitud`. El valor p de Wald y el intervalo fallan cuando el efecto es muy fuerte: una causa casi perfecta puede salir con un intervalo que incluye 1. Si las dos pruebas no coinciden, el script lo dice
* Momios no es probabilidad: momios 1 a 4 es probabilidad de 20 %. No digas "la probabilidad se duplica" cuando se duplican los momios
* El tamaño del efecto depende de la unidad de la X: di la unidad (por °C, por bar). Si el número no se lee, cambia la unidad o usa la razón por desviación estándar
* El script avisa de X colineales con VIF mayor que 5
* `p_modelo` prueba si el modelo en conjunto explica algo. El pseudo R² de McFadden no es el R² de la regresión lineal y suele ser mucho menor
* La tabla de clasificación usa el corte 0.5. Con un evento raro se acierta mucho sin modelo: compara con `aciertos_sin_modelo_pct`. Se calcula con los mismos datos del ajuste, así que es optimista
* Con menos de 10 casos del resultado menos frecuente por cada X, no confíes en los coeficientes
* Si las X separan los dos resultados sin error, no existen coeficientes finitos y el script se detiene
* El modelo supone observaciones independientes y una relación lineal de la X con el logaritmo de los momios. Una relación no prueba causa

## Pruebas no paramétricas

* `mann-whitney` (2 grupos independientes), `kruskal` (3 o más grupos) y `wilcoxon` (pareada) trabajan con rangos y no suponen normalidad
* Dan la mediana de cada grupo, el estadístico, el valor p bilateral y una lectura. Los valores coinciden con `scipy.stats` y con ejemplos publicados de Hollander y Wolfe, Nonparametric Statistical Methods
* Empates: con empates el valor p exacto no existe, y el script usa la aproximación normal con corrección de continuidad y de empates (en `kruskal`, H corregido por empates)
* Muestras pequeñas: sin empates y con menos de 50 datos el valor p es exacto. Con pocos datos el menor valor p posible puede ser mayor que 0.05, y la salida lo avisa, también con empates: con 5 pares, `wilcoxon` nunca baja de 0.0625, y si el valor p sale menor que 0.05 pero el menor posible no lo es, la salida dice que no se puede concluir y no rechaza H0
* Diferencia con Minitab: sin empates y con menos de 50 datos estos comandos dan el valor p exacto (la regla de `wilcox.test` de R), mientras que Minitab documenta la aproximación normal con corrección de continuidad. Un Green Belt que compare con Minitab puede ver diferencias pequeñas en muestras chicas (por ejemplo 0.4025 contra 0.3961, o con [1, 2, 3] contra [4, 5, 6, 7] 0.0571 contra 0.0518). Ninguna de las dos es un error
* `kruskal` usa la chi-cuadrada, que es débil con grupos de menos de 5 datos. No dice cuál grupo difiere
* `mood` (mediana de Mood, 2 o más grupos) cuenta cuántos datos de cada grupo quedan arriba de la mediana global y cuántos en o abajo, y aplica la chi-cuadrada de Pearson sin corrección de continuidad, como Minitab. Los datos iguales a la mediana global cuentan como "en o abajo"
* Úsala con datos muy sesgados y de colas largas, como los tiempos de respuesta, porque solo importa de qué lado de la mediana cae cada dato. Con datos poco sesgados tiene menos potencia que `kruskal`
* Da la mediana de cada grupo, la mediana global, la tabla de conteos y el valor p. Avisa cuando algún conteo esperado es menor que 5. Si no hay datos arriba o en o abajo de la mediana global, o todos los valores son iguales, no corre y no da veredicto
* No dice cuál grupo difiere. Se comprobó con `scipy.stats.median_test` y con cálculos a mano
* Solo hablan de medianas si los grupos tienen la misma forma de distribución. Si no, dicen si un grupo tiende a dar valores mayores. `wilcoxon` supone diferencias simétricas
* Con menos potencia que la prueba t cuando los datos sí son normales: úsalas cuando la normalidad no se sostiene, no por costumbre
* Un grupo con menos de 3 datos no tiene veredicto
