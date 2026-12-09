# Qué herramienta usar

## Según el tipo de Y (salida) y X (entrada)

| Y \ X | X discreta (grupos) | X continua |
|---|---|---|
| **Y continua** | 1 muestra vs. objetivo: **prueba t 1 muestra** · 2 grupos: **prueba t 2 muestras** (o Mann-Whitney si no normal) · 2 mediciones del mismo objeto: **t pareada** · 3+ grupos: **ANOVA** (o Kruskal-Wallis) · varianzas: **Levene** | **Correlación / regresión** |
| **Y discreta** (pasa/falla, categorías) | **Chi-cuadrada** · proporciones: **prueba de proporciones** | **Regresión logística** |

## Por fase

| Fase | Herramientas típicas |
|---|---|
| Define | Charter, SIPOC, VOC → CTQ, Kano, Pareto de quejas |
| Measure | Plan de datos, MSA (Gage R&R continuo, Kappa atributos), carta de control, normalidad, capacidad, sigma/DPMO |
| Analyze | Ishikawa, 5 porqués, matriz C&E, FMEA, pruebas de hipótesis, regresión, análisis multivari |
| Improve | Lluvia de soluciones, Pugh, DOE, FMEA de la solución, piloto + antes/después |
| Control | Plan de control, cartas de control (I-MR, Xbar-R, p, u), poka-yoke, procedimientos |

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

## MSA por atributos (Kappa)

Se usa cuando la Y es pasa/falla o una categoría y la decide una persona o un equipo.

* **Datos:** una fila por calificación, con columnas de parte, evaluador, resultado y, si existe, el estándar (la respuesta correcta). Cada evaluador califica cada parte el mismo número de veces, sin ver sus respuestas anteriores. Los ensayos se numeran en el orden del archivo.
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
* **Conclusión global:** kappa de todos contra el estándar; sin estándar, kappa de Fleiss entre evaluadores. Revisa también las alertas: un evaluador con kappa < 0.7 necesita capacitación o una definición operacional más clara aunque el global sea aceptable.
* **Etiquetas parecidas:** "OK" y "ok", o "1" y "1.0" en una columna de texto, cuentan como categorías distintas y bajan el kappa. El comando avisa y no las une: limpia los datos y vuelve a correrlo.
* **Kappa no calculable:** si todas las calificaciones caen en una sola categoría, el kappa no existe. Agrega partes de todas las categorías.

## Pareto

* Prioriza categorías (defectos, quejas, causas) por conteo o por una cantidad, como piezas o costo: comando `pareto`.
* El script lista las categorías hasta alcanzar el 80 % acumulado. Es una guía para priorizar, no prueba una causa raíz.

## Recordatorios

* Primero estabilidad, luego capacidad.
* Verifica normalidad antes de pruebas paramétricas y de capacidad normal; si no es normal, considera transformación o pruebas no paramétricas.
* Normalidad con dos pruebas, Anderson-Darling y Shapiro-Wilk. Si no coinciden, el resultado es no concluyente: no asumas normalidad, revisa la gráfica de probabilidad y los datos atípicos, y confirma con un método no paramétrico o una transformación. Con más de 5000 datos solo corre Anderson-Darling, porque el valor p de Shapiro-Wilk solo es válido hasta n = 5000.
* p < α → se rechaza H0. "No rechazar" no es lo mismo que "probar que son iguales".
* Revisa el tamaño de muestra: con pocos datos, no encontrar diferencia no dice mucho.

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
* Quita los términos de orden alto que no aporten con `--orden 2` y vuelve a correr: ganan gl de error.
* El diseño debe estar completo y balanceado. Si falta una corrida, se repite; el script no estima con huecos.
* Más de 7 factores o pocas corridas posibles: diseño fraccionado, que este script todavía no genera.
