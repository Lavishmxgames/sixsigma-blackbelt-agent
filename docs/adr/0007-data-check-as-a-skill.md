# 0007 The data check is a skill

Español: [0007-data-check-as-a-skill.es.md](0007-data-check-as-a-skill.es.md)

* Status: proposed
* Date: 2026-12-15

## Context

* In a practice project a charter baseline could not be reproduced from the data, a time metric had two definitions and there were invalid dates, see issue #205
* The pieces exist: the operational definition template, criterion D11, `tiempo-habil` and `filas_ignoradas`
* Nothing checks in a systematic way that every figure of a project comes from its data
* `filas_ignoradas` only reports the columns a command reads, and empty rows and duplicates are not reported

## Options

* Only extend the audit skill: it runs at the end, too late
* Only a script: it can list rows, but figures and definitions are written in prose
* A subcommand of `sixsigma_stats.py`: that script drops empty rows when it reads, and it is already very large
* A new subagent: it would repeat the rules on work modes, confidentiality and calculations
* A new skill plus a small read only script

## Decision

* A new skill, `verificacion-datos`, holds the procedure
* `revision-tollgate` calls it at Define and Measure and whenever data or figures changed, and `auditoria-proyecto` calls it before recalculating
* A new read only script, `herramientas/revisar_datos.py`, lists the rows with problems by number, without cell values
* No new subagent

## Consequences

* The procedure lives in one place and both reviews use it
* The script reuses private helpers of `sixsigma_stats.py`, so a change there can affect it and its tests must run
* Finding the figures and their definitions still depends on the agent reading well: the tests check the script, the numbers of the invented case and the wording of the skill, not the judgment
* We would revisit this if projects outgrow the file limits of the script or if the check needs its own context
