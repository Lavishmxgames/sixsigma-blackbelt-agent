# 0001 The agent is a Claude Code repository

Español: [0001-agent-as-a-claude-code-repository.es.md](0001-agent-as-a-claude-code-repository.es.md)

* Status: accepted
* Date: 2026-12-08

## Context

* We need a Black Belt agent that reviews, audits and coaches Green Belt projects
* The owner and the Green Belt are not full time programmers
* Statistical results must be exact and reproducible

## Options

* A Claude Code repository: instructions in `CLAUDE.md`, workflows as skills, criteria as Markdown, calculations in a Python script
* A custom app on the Claude Agent SDK: more control, but code to build, host and maintain
* A claude.ai Project: easiest to share, but no scripts, no versioning and no review flow

## Decision

* A Claude Code repository, because it needs almost no code, keeps every criterion versioned in git, and lets the agent run tested scripts for the numbers

## Consequences

* Every user needs Claude Code and access to this private repository
* The criteria in `conocimiento/` can be reviewed like code
* A claude.ai Project can still be made later from the same files for people who do not use Claude Code
