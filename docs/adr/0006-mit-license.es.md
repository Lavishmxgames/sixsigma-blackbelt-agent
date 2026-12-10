# 0006 Licencia MIT

English: [0006-mit-license.md](0006-mit-license.md)

* Estado: aceptado
* Fecha: 2026-12-10

## Contexto

* El repositorio es público y `LICENSE` decía "All rights reserved", así que nadie tenía permiso para usarlo, copiarlo o mejorarlo
* El proyecto es personal y no es de una empresa, y la Green Belt que colabora fue avisada y está de acuerdo
* El código son scripts de Python, además de plantillas y documentos, y no hay patentes de por medio
* Los datos de proyectos reales de una empresa nunca entran al repositorio, ver [ADR 0003](0003-real-projects-out-of-the-repository.es.md)

## Opciones

* Mantener la licencia propietaria: control total, pero nadie puede usarlo ni contribuir con términos claros
* MIT: corta, la más común en el mundo de Python y fácil de aceptar para cualquier Green Belt o empresa
* Apache 2.0: agrega una concesión de patentes y una cláusula de contribuciones, pero es más larga y pide más avisos
* Solo lectura y sin contribuciones externas: seguro, pero el repositorio no ayudaría a nadie más

## Decisión

* El repositorio usa la licencia MIT, en `LICENSE`, con el copyright de Jesús Baeza
* En GitHub, quien contribuye acepta la licencia del repositorio para esa contribución
* La licencia cubre el código y los documentos, y nunca los datos de un proyecto de una empresa

## Consecuencias

* Cualquiera puede usar, copiar, modificar y distribuir el proyecto, conservando el aviso de copyright
* El dueño sigue decidiendo cada fusión, ver [ADR 0005](0005-agents-merge-when-the-owner-asks.es.md)
* Las versiones publicadas antes de esta decisión se vieron bajo la licencia propietaria, y esto no cambia lo que alguien ya copió
* Si más adelante hace falta una cláusula de patentes o un acuerdo de contribución, este ADR se sustituye
