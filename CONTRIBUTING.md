# Contributing

Binding for every person and AI session.

## Hard rules

* Commits use the owner's git identity
* Never commit directly to `main`. Merges are squash merges, made only after the owner explicitly confirms
* Never add a co-author line, a tool signature or a mention of an AI tool as an author to commits, PRs, issues, comments or reviews
* The hook in `.githooks/commit-msg` enforces it for commits. Turn it on once per clone: `git config core.hooksPath .githooks`
* No secrets and no real company or personal data in issues, PRs or tests: use invented data with the same shape
* Project data in `proyectos/` stays in this private repository and is never sent to outside services

## Language

* English: commits, branch names, issue titles, code comments, tests, and this file
* Spanish: the agent's content, because the Green Belts work in Spanish: `CLAUDE.md`, `.claude/skills/`, `conocimiento/`, `plantillas/`, `proyectos/` and the script's output
* Spanish and English: PR titles, PR descriptions, issue bodies and READMEs. In PRs, Spanish goes first

## Commits and branches

* Conventional Commits in English: `type(scope): subject`, imperative, up to 72 characters, one logical change each
* Types: feat, fix, docs, chore, refactor, test, perf, ci, build
* Suggested scopes: `agent`, `skills`, `knowledge`, `templates`, `stats`, `projects`
* Branches: `type/short-name`, from an up to date `main`, for example `feat/xbar-r-chart`
* The history is not rewritten

## Pull requests

* Title: `type(scope): English title / título en español`
* Body: the template, `## Resumen` first and then `## Summary`
* Link an issue with `Closes #N`, or `Part of #N` when it is partial

## Verify before saying done

```bash
.venv/bin/python -m unittest discover -s tests -v
```

* A statistical change needs a test whose expected value is computed by hand or checked against a reference tool (for example Minitab)
* Say what could not be checked

## Changes that steer the agent

`CLAUDE.md`, `.claude/`, `conocimiento/` and `.githooks/` are instructions for every future session and the criteria the agent uses to judge projects: read a change to them in full before approving it.
