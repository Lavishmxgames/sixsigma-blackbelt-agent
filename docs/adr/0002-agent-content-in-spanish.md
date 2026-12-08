# 0002 The agent's content is in Spanish

Español: [0002-agent-content-in-spanish.es.md](0002-agent-content-in-spanish.es.md)

* Status: accepted
* Date: 2026-12-08

## Context

* The repository documents follow the English plus Spanish pair rule of the owner's other projects
* The Black Belt and the Green Belts work in Spanish, and the agent answers in Spanish
* Keeping two copies of every checklist and template would let them drift apart, and the agent would judge with two sources

## Decision

* The agent's content is Spanish only, with no English counterpart: `conocimiento/`, `plantillas/`, `proyectos/`, `.claude/skills/` and the output of the statistics script
* Repository documents, `CLAUDE.md`, `.claude/agents/`, code comments, tests and commits follow the usual English rules

## Consequences

* One source of truth for the criteria
* Contributors who do not read Spanish cannot review the criteria without a translation
