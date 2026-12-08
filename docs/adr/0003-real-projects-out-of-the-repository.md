# 0003 Real projects stay out of the repository

Español: [0003-real-projects-out-of-the-repository.es.md](0003-real-projects-out-of-the-repository.es.md)

* Status: accepted
* Date: 2026-12-08

## Context

* The Green Belts' projects hold company data that must never be exposed
* The owner made the repository public for a few hours to get branch protection for free, and then made it private again
* The visibility may change again, and anything in the history would then become public

## Options

* Keep real projects in the repository while it is private: easy to share and review, but one change of visibility exposes them, history included
* Keep real projects out of the repository: safe whatever the visibility, but projects need another place to be shared and backed up

## Decision

* `.gitignore` leaves out all of `proyectos/` except the readme, the template and the example with invented data
* Real projects live only in the Green Belt's local folder, or in a separate private repository or an approved shared folder when they need to be shared
* The repository stays private, and `main` is protected by convention: the `pre-push` hook and the rule that only the owner merges

## If the repository becomes public

* Protect `main`: required pull request, the 6 checks (tests on Python 3.11 and 3.13, document pairs, Gitleaks, dependency audit and policy), code owner approval, linear history, no force push and no deletion
* Turn on secret scanning with push protection, Dependabot alerts and security updates, and private vulnerability reporting
* Set the Actions token to read only, and require approval of workflows for all external contributors
* Use the GitHub no reply address for commits, because commit emails become public

## Consequences

* The agent, its criteria and its tools can be public at any time without exposing company data
* A real project cannot be reviewed through this repository: it is shared another way
* A mistaken `git add -f` would commit data, so the rule is repeated in `CLAUDE.md`, the agent role and `SECURITY.md`
