# Carta de Finanzas

Proyecto: ______  Fecha de la carta: ______

Esta plantilla sigue el formato oficial del programa. La carta final se imprime en papel membretado de la empresa y la firma el Director o el Contralor de Finanzas.

* Los enlaces a otras plantillas valen dentro de `plantillas/`. Al copiar esta plantilla a tu proyecto, cambia cada enlace al nombre que tenga ese entregable en tu carpeta (ver la tabla de nombres en [proyectos/README.md](../proyectos/README.md)).

## 1. Datos que debe llevar la carta
| Dato | Contenido | De dónde sale |
|---|---|---|
| Nombre del candidato | | |
| Título del proyecto | | Charter |
| Beneficio anualizado (pesos o dólares) | | Ahorro duro anual de [calculo-ahorros.md](calculo-ahorros.md) |
| Cómo se calculó el beneficio | Fórmula, periodo evaluado, supuestos y quién firmó el cálculo | Secciones Ahorro duro, Supuestos y Firma de Finanzas de [calculo-ahorros.md](calculo-ahorros.md) |
| Fecha de inicio y de término del proyecto | | Charter y acta de cierre |
| Nivel sigma, Cp, Cpk y DPMO iniciales | | Línea base, comando `capacidad` y `sigma` |
| Nivel sigma, Cp, Cpk y DPMO finales | | Fase Control, mismos comandos |
| Meses en que el proceso estuvo bajo control | | Cartas de control de Control, al menos cuatro meses |
| Nombre, puesto, dirección, correo y teléfono de quien firma | | Papel membretado |
| Fecha de la firma | | |

<!-- El beneficio es el ahorro duro anualizado que Finanzas validó, no el suave. El mínimo del programa para un Green Belt es de $250,000 pesos al año y para un Black Belt de $500,000. Si el valor de la carta no es el mismo que el del cálculo de ahorros, una de las dos está mal. -->

## 2. Texto de la carta
<!-- Escríbela en español, sin cambiar el sentido del formato oficial. -->

Coordinador académico del programa en Lean Six Sigma, Instituto Tecnológico y de Estudios Superiores de Monterrey.

Por este medio hacemos constar que ______ (nombre del candidato) realizó en esta empresa el proyecto ______ (título del proyecto), el cual dio como beneficio ______ (cantidad en pesos o dólares).

También avalamos que toda la información con relación a este proyecto es cierta.

* Fecha de inicio y término del proyecto:
* Nivel sigma, Cp, Cpk y DPMO
  * Inicial:
  * Final:
* Meses en los que el proceso ha estado bajo control (por lo menos cuatro):

Atentamente.

Firma del Director o Contralor de Finanzas: ______

## 3. Antes de pedir la firma
* [ ] El beneficio es igual al ahorro duro anual de [calculo-ahorros.md](calculo-ahorros.md), y Finanzas firmó ese cálculo
* [ ] El beneficio llega al mínimo del programa
* [ ] Las cifras iniciales y finales salen de `herramientas/sixsigma_stats.py` y coinciden con el reporte final. La carta pide Cp y Cpk (corto plazo, campo `corto_plazo` de `capacidad`). Si el reporte final trae Pp y Ppk (largo plazo), no las mezcles: anota cuál es cuál en la carta
* [ ] Los meses bajo control son al menos cuatro, con la carta de control que lo muestra
* [ ] Va en papel membretado, con los datos de quien firma y la fecha de la firma
* [ ] El proyecto completo está en español

## Supuestos pendientes de confirmar
* [ ]
