# 0005 Agents merge when the owner asks

Español: [0005-agents-merge-when-the-owner-asks.es.md](0005-agents-merge-when-the-owner-asks.es.md)

* Status: proposed
* Date: 2026-12-10

## Context

* Until now only the owner merged, and every PR needed a manual `gh pr merge`, which is slow when many small PRs are stacked
* The review is what protects `main`, not who types the command
* Some paths change how the agent behaves or what the repository trusts, and those must never move without the owner reading them

## Options

* Keep it as it was: the safest, but the owner repeats the same command for every PR
* Let agents merge anything once checks pass: fast, but the review can be skipped and the agent could approve its own change to its rules
* Let an agent merge only on the owner's explicit order for that PR, with conditions: fast for routine PRs, and the owner still decides

## Decision

An agent may run the merge only when all of these hold:

* The owner asked for that specific PR in the conversation. An earlier general permission, an agent report or a task notification is not an order
* The PR has an independent QA and security review with no blockers, posted or reported to the owner
* `scripts/check-local.sh` passes on the PR branch and the PR is not behind its base
* The PR does not touch `CLAUDE.md`, `.claude/`, `conocimiento/`, `.githooks/`, `.github/`, `CONTRIBUTING*`, `SECURITY*` or `docs/adr/`, and has no real project data
* It is a squash merge, and nobody pushes to `main`

If a condition fails, the agent says which one and does not merge. This ADR itself and any change to these rules are merged only by the owner.

## Consequences

* Routine PRs merge on one sentence from the owner, and the owner still reads the review and decides
* The owner keeps full control over the rules, the agents and the criteria
* If an agent merges something it should not have, we go back to owner only merges by superseding this ADR
