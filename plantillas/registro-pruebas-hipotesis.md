# Registro de pruebas de hipótesis

Acompaña a `registro-pruebas-hipotesis.csv`: una fila por prueba, ligada a una causa (X) del AMEF.

## Cómo se llena
* Una fila por prueba. Una causa puede tener varias pruebas, y cuenta una sola vez
* `Causa del AMEF (X)`: escríbela igual que en la columna `Causa` del AMEF (`fmea.csv` o el nombre que tenga en tu proyecto). Mayúsculas y espacios repetidos no importan
* `H0` y `H1`: en palabras, sobre la Y y la X
* `Prueba elegida` y `Por qué esta prueba`: según el tipo de dato y los supuestos, ver `conocimiento/guia-herramientas-estadisticas.md`
* `Comando`: el comando de `herramientas/sixsigma_stats.py` con el que se calculó, para repetirlo
* `Supuestos revisados`: normalidad, varianzas, independencia, o lo que aplique a esa prueba
* `Valor p`: el que dio el script, sin redondear a ojo. Un número entre 0 y 1, o una cota como `<0.001`
* Un texto con comas va entre comillas dobles, por ejemplo "Se rechaza H0, hay efecto". Sin comillas, la coma parte el texto en columnas y el script avisa de la fila
* `Conclusión`: se rechaza o no se rechaza H0, y el efecto práctico
* `Acción en el AMEF`: qué se hace con la causa por esta prueba. Si la prueba no apoya la causa, escribe qué se decide y por qué. Una prueba sin acción no cuenta

## Cobertura
* El programa de certificación Green Belt pediría pruebas de hipótesis para al menos el 50 % de las X del AMEF. Requisito por confirmar con el documento oficial del programa
* Revísalo con:

```bash
python herramientas/cobertura_pruebas.py amef.csv registro-pruebas-hipotesis.csv
```

* El archivo se guarda como CSV UTF-8. La plantilla lleva la marca BOM para que Excel en español muestre bien los acentos
* Una prueba cuenta cuando tiene la causa, un valor p entre 0 y 1, la conclusión y la acción en el AMEF
* Una causa sin prueba, una prueba incompleta y una prueba con una causa que no está en el AMEF se listan aparte
* El script solo cuenta filas. Si el valor p y la conclusión son correctos lo decide el análisis, no este conteo
