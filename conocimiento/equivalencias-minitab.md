# Equivalencias entre Minitab y el script

El curso se imparte con Minitab. El agente calcula con `herramientas/sixsigma_stats.py`. Esta guía dice qué comando reproduce cada menú de Minitab, qué cifra comparar y a qué fase y criterio del checklist corresponde cada tema del curso.

## Reglas
* Todo número que se reporte sale del script, nunca de memoria ni de una captura. Si el Green Belt trae una salida de Minitab, se compara con la del script, no se reemplaza
* Los proyectos de Minitab (`.mpx`) se leen con `herramientas/leer_mpx.py`, que exporta las hojas a CSV y muestra las tablas de la sesión, sin calcular nada. No lee gráficas, modelos guardados ni los formatos `.mpj`, `.mtw` y `.mwx`: de esos pide los datos en Excel o CSV. Ver "Proyectos de Minitab (.mpx)" en la guía de herramientas
* Si Minitab y el script dan cifras distintas, no escojas una ni las promedies. Revisa primero las opciones: el método de sigma, el nivel de significancia, la transformación, el tratamiento de empates y los datos ignorados. Reporta las dos cifras y la causa de la diferencia
* Los nombres de menú con (verificar) no vienen en el material del curso. Confirma el nombre en tu versión de Minitab

## Equivalencias
| Comando | Menú de Minitab | Opciones del comando | Cifra que se compara |
|---|---|---|---|
| `resumen` | Estadísticas > Estadísticas básicas > Mostrar estadísticas descriptivas (verificar) | `--col` | Media, desviación estándar, mediana, Q1, Q3 |
| `normalidad` | Estadísticas > Estadísticas básicas > Prueba de normalidad | `--col` | Valor p de Anderson-Darling. El script suma Shapiro-Wilk y no tiene Ryan-Joiner |
| `capacidad` | Estadísticas > Herramientas de calidad > Análisis de capacidad > Normal (verificar) | `--col`, `--lie`, `--lse`, `--subgrupo` | Cp y Cpk (dentro del subgrupo), Pp y Ppk (general) |
| `sigma` | Estadísticas > Herramientas de calidad > Análisis de capacidad > Binomial o Poisson (verificar) | `--defectos`, `--unidades` | DPMO y nivel sigma |
| `carta-imr` | Estadísticas > Herramientas de calidad > Cartas de control > Variables para datos individuales (verificar) | `--col` | Línea central, límites y puntos fuera de control |
| `carta-xbar-r` | Estadísticas > Herramientas de calidad > Cartas de control > Variables para subgrupos (verificar) | `--col`, `--subgrupo` | Límites de la carta Xbar y de la carta R |
| `carta-xbar-s` | Estadísticas > Herramientas de calidad > Cartas de control > Variables para subgrupos (verificar) | `--col`, `--subgrupo` | Límites de la carta Xbar y de la carta S |
| `carta-p` | Estadísticas > Herramientas de calidad > Cartas de control > Atributos (verificar) | `--defectuosos`, `--tamano` | Límites por punto, si el tamaño del subgrupo cambia |
| `carta-u` | Estadísticas > Herramientas de calidad > Cartas de control > Atributos (verificar) | `--defectos`, `--unidades` | Límites por punto, si el tamaño cambia |
| `gage-rr` | Estadísticas > Herramientas de calidad > Estudio de Gage > Estudio R&R del sistema de medición, cruzado (verificar) | `--parte`, `--operador`, `--medicion`, `--tolerancia` | % de la variación del estudio, % de la tolerancia y ndc |
| `gage-sesgo` | Estadísticas > Herramientas de calidad > Estudio de Gage > Estudio de tipo 1 (verificar) | `--col`, `--referencia` | Sesgo y su valor p |
| `gage-linealidad` | Estadísticas > Herramientas de calidad > Estudio de Gage > Estudio de linealidad y sesgo (verificar) | `--col`, `--referencia` | Pendiente, sesgo por nivel y sus valores p |
| `gage-estabilidad` | Carta de control del patrón medido en el tiempo. Minitab no tiene un menú único (verificar) | `--col`, `--subgrupo`, `--referencia` | Puntos fuera de control del patrón |
| `kappa` | Estadísticas > Herramientas de calidad > Estudio de Gage > Análisis del sistema de medición por atributos (verificar) | `--parte`, `--evaluador`, `--resultado`, `--estandar` | Kappa por evaluador, contra el estándar y del sistema |
| `prueba-t` | Estadísticas > Estadísticas básicas > t de 1 muestra o t de 2 muestras | `--col`, `--grupo`, `--objetivo` | Diferencia, estadístico t y valor p. El método por defecto es Welch, sin suponer varianzas iguales |
| `prueba-z` | Estadísticas > Estadísticas básicas > Z de 1 muestra (verificar) | `--col`, `--objetivo`, `--sigma`, `--n`, `--media` | Estadístico Z, valor p e intervalo de la media |
| `prueba-varianza` | Estadísticas > Estadísticas básicas > 1 varianza (verificar) | `--col`, `--objetivo`, `--escala`, `--n`, `--desv`, `--varianza` | Estadístico chi cuadrada, valor p e intervalo. Minitab da además el método de Bonett, que el script no tiene: compara la línea de chi cuadrada |
| `prueba-signo` | Estadísticas > No paramétricos > Signos de 1 muestra (verificar) | `--col`, `--objetivo` | Conteos debajo, iguales y arriba, mediana y valor p. El script usa siempre la binomial exacta; con muestras grandes Minitab puede usar una aproximación normal |
| `pareada` | Estadísticas > Estadísticas básicas > t pareada | `--antes`, `--despues` | Diferencia media y valor p |
| `anova` | Estadísticas > ANOVA > Unidireccional (verificar) | `--col`, `--grupo`, `--tukey` | F y valor p. `--tukey` da las comparaciones por pares |
| `varianzas` | Estadísticas > Estadísticas básicas > Prueba de varianzas iguales (verificar) | `--col`, `--grupo` | Valor p de Levene y de Bartlett |
| `mann-whitney` | Estadísticas > No paramétricos > Mann-Whitney | `--col`, `--grupo` | Valor p y diferencia de medianas |
| `kruskal` | Estadísticas > No paramétricos > Kruskal-Wallis | `--col`, `--grupo` | Estadístico H y valor p |
| `mood` | Estadísticas > No paramétricos > Prueba de la mediana de Mood (verificar) | `--col`, `--grupo` | Estadístico chi cuadrada y valor p, con la mediana global y la tabla de conteos |
| `wilcoxon` | Estadísticas > No paramétricos > Wilcoxon de 1 muestra | `--antes`, `--despues` | Valor p de las diferencias |
| `tamano-muestra` | Estadísticas > Potencia y tamaño de la muestra | `--prueba`, `--diferencia`, `--sigma`, `--potencia` | Tamaño de muestra por grupo y potencia |
| `chi2` | Estadísticas > Tablas > Prueba chi-cuadrada | `--fila`, `--columna` | Estadístico chi-cuadrada y valor p |
| `prueba-proporciones` | Estadísticas > Estadísticas básicas > 1 proporción o 2 proporciones | `--eventos`, `--n`, `--p0`, `--metodo` | Proporción, intervalo y valor p |
| `correlacion` | Estadísticas > Estadísticas básicas > Correlación (verificar) | `--col` | Coeficiente y valor p |
| `regresion` | Estadísticas > Regresión > Regresión > Ajustar modelo de regresión (verificar) | `--y`, `--x` | Ecuación, R cuadrada y valor p |
| `regresion-logistica` | Estadísticas > Regresión > Regresión logística binaria > Ajustar modelo (verificar) | `--y`, `--x`, `--exito` | Coeficientes y razón de momios |
| `doe-diseno` | Estadísticas > DOE > Factorial > Crear diseño factorial (verificar) | `--factores`, `--replicas`, `--centros`, `--semilla` | Matriz de corridas |
| `doe` | Estadísticas > DOE > Factorial > Analizar diseño factorial (verificar) | `--y`, `--factores` | Efectos, interacciones y valores p |
| `pareto` | Estadísticas > Herramientas de calidad > Diagrama de Pareto (verificar) | `--categoria`, `--cantidad` | Porcentaje acumulado |
| `tiempo-habil` | Sin equivalente directo (verificar). En Minitab se calcula una columna de tiempo con la calculadora (Calc > Calculadora) y no descuenta fines de semana, festivos ni pausas | `--inicio`, `--fin`, `--dias`, `--hora-inicio`, `--hora-fin`, `--festivos`, `--pausas`, `--umbral-horas` | No se compara con Minitab: se valida contra un conteo minuto a minuto de las pruebas del script |

## Cómo se leen las salidas que cambian de nombre
Los números de esta sección salen del script, corrido sobre los datos inventados de `proyectos/ejemplo-dmaic/datos/`.

* `capacidad` sobre `linea-base.csv` (50 piezas, LIE 11.6 y LSE 12.4): el campo `corto_plazo` es la capacidad dentro del subgrupo, con Cp 0.8035 y Cpk 0.5853. El campo `largo_plazo` es la capacidad general, con Pp 0.8075 y Ppk 0.5882. Son los mismos pares que Minitab llama "dentro" y "general"
* `prueba-t` sobre `estratificado.csv`, peso por turno: p 0.905. Minitab y el script usan Welch por defecto, así que el valor p debe coincidir. Si no coincide, revisa si en Minitab marcaste "Suponer varianzas iguales"
* `anova` sobre `estratificado.csv`, peso por máquina: F 113.4403 y p 4.065e-28. El script informa el valor p en notación científica, y Minitab suele mostrar 0.000. Reporta el valor del script
* La regla de aceptación del Gage R&R y del Kappa es la del checklist (M2) y no la que Minitab sugiera en su salida

## Pruebas del curso que el script no tiene
* Ryan-Joiner (normalidad): el script usa Anderson-Darling y Shapiro-Wilk
* Bonett para 1 varianza: el script usa chi cuadrada, que supone datos normales
* No calcules a mano lo que falta. Dile al Green Belt que el comando falta, y usa la prueba más cercana que sí está, diciendo la diferencia

## Mapa del curso
La tabla sigue los títulos de las carpetas y de los módulos del curso. No copia su contenido.

| Carpeta del curso | Tema | Fase | Criterios | Comandos y plantillas |
|---|---|---|---|---|
| 1. Definir y Medir | Introducción y Definir: caso de negocio, cliente, proceso, proyecto | D | D1 a D10 | `project-charter.md`, `sipoc.md`, `arbol-ctq.md`, `pareto` |
| 1. Definir y Medir | Medir I: conocer el proceso, variables, causas importantes, análisis de riesgo | M | M1, M6, A2 | `plan-recoleccion-datos.md`, `ishikawa.md`, `matriz-causa-efecto.csv`, `fmea.csv` |
| 1. Definir y Medir | Medir II: análisis del sistema de medición, datos continuos y discretos | M | M2 | `gage-rr`, `gage-sesgo`, `gage-linealidad`, `gage-estabilidad`, `kappa` |
| 1. Definir y Medir | Medir III: entender los datos, métodos gráficos, capacidad | M | M3, M4, M5 | `resumen`, `normalidad`, `carta-imr`, `capacidad`, `sigma` |
| 2. Lean Manufacturing | Fundamentos, desperdicios, herramientas Lean y mapa de flujo de valor | M, I | M6 | Las plantillas Lean están en el issue #179 |
| 3. Analizar | Fundamentos de la prueba de hipótesis y pruebas de un parámetro | A | A3, A4, A6 | `prueba-z`, `prueba-t`, `prueba-proporciones`, `prueba-varianza`, `prueba-signo`, `tamano-muestra`, `normalidad` |
| 3. Analizar | Pruebas de dos parámetros | A | A3, A4, A5 | `prueba-t`, `pareada`, `anova`, `varianzas`, `prueba-proporciones` |
| 3. Analizar | Pruebas no paramétricas | A | A3, A4 | `mann-whitney`, `kruskal`, `wilcoxon`, `chi2` |
| 3. Analizar | Transición a Mejorar | A, I | A5, I1 | `regresion`, `correlacion` |
| 4. Mejorar | Ejercicios de DOE en Minitab | I | I7 | `doe-diseno`, `doe` |
| Controlar | Todavía no se recibe el material | C | C1 a C7 | `plan-de-control.md`, `carta-imr`, `carta-p`, `calculo-ahorros.md` |

* Faltan por recibir el material teórico de Mejorar y el módulo de Controlar. Pídelos al instructor cuando se necesiten
* Los PDF, los videos y los archivos de Minitab del curso no se suben al repositorio: son material con derechos reservados y el repositorio no es el lugar de los datos de nadie
