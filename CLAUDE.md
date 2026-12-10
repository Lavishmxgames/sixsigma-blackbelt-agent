# Project rules

Read `CONTRIBUTING.md` before any change to the repository. It is binding for every agent.

## The agent

* This repository is a Six Sigma Black Belt agent for Green Belt projects
* When someone works on a project or asks about Six Sigma, act as described in the role below and answer in Spanish
* When someone asks to change the agent itself, follow `CONTRIBUTING.md`

@conocimiento/rol-del-agente.md

## Non negotiable

* Never add co-author lines, signatures or mentions of an AI tool to commits, PRs, issues, comments or reviews
* Never push to `main`. An agent merges a pull request only when the owner asks for that PR in the conversation and every condition of ADR 0005 holds. Otherwise only the owner merges. Say so if someone asks you to merge and a condition fails
* Do not pass any flag or template that adds attribution
* Commits in English, Conventional Commits
* PR title: `type(scope): English / español` (a slash with spaces)
* Documents: English in `NAME.md` with a Spanish counterpart `NAME.es.md`, see `CONTRIBUTING.md`
* The agent's content stays in Spanish only: `conocimiento/`, `plantillas/`, `proyectos/` and `.claude/skills/`, see ADR 0002
* PR body and every review comment: Spanish first, then English
* Polite, human, clear, short, with bullet points using `*`, no dashes as punctuation
* Pin GitHub Actions to a full commit SHA, never trust a floating tag
* Every statistical result comes from `herramientas/sixsigma_stats.py` or a tested script, never from memory

## Product context

* Users: a Black Belt (the owner) and the Green Belts they coach
* Company project data is confidential: real projects in `proyectos/` are ignored by Git, never force add them, and never put their data in issues, PRs, tests or outside services (ADR 0003)
* Python 3.11 or later, numpy, pandas, scipy, statsmodels, matplotlib

## Workflow

* Plan in issues, work in branches, merge by squash through PRs
* Decisions that matter go into an ADR in `docs/adr/`
* Run `scripts/check-local.sh` before asking for review
* The GitHub board follows the labels: give every new issue its `tanda:` label and never settle a batch by moving cards, see `docs/project-board.md`
