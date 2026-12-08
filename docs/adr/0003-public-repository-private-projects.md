# 0003 Public repository, private projects

Español: [0003-public-repository-private-projects.es.md](0003-public-repository-private-projects.es.md)

* Status: accepted
* Date: 2026-12-08

## Context

* The owner wants real protection of `main`, and GitHub only offers it for free on public repositories
* The owner chose not to pay for GitHub Pro
* The Green Belts' projects hold company data that must never be public

## Options

* Private repository with GitHub Pro: real protection and private projects in the same place, but a monthly cost
* Private repository on the free plan: no cost, but `main` is protected by convention only
* Public repository, with real projects ignored by Git: real protection for free, but projects need another place to be shared and backed up

## Decision

* The repository is public and `main` is protected on GitHub
* `.gitignore` leaves out all of `proyectos/` except the readme, the template and the example with invented data
* Real projects live only in the Green Belt's local folder, or in a separate private repository or an approved shared folder when they need to be shared

## Consequences

* The agent, its criteria and its tools are public and protected
* A real project cannot be reviewed through this repository: it is shared another way
* A mistaken `git add -f` would publish data, so the rule is repeated in `CLAUDE.md`, the agent role and `SECURITY.md`
* If the owner enables GitHub Pro later, the repository can go back to private and this ADR is superseded
