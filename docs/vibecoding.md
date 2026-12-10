Español: [vibecoding.es.md](vibecoding.es.md)

# Vibecoding for Green Belts

Vibecoding means asking Claude Code for a change in plain words, then checking what it did. You do not need to know how to program. You are still responsible for what you publish.

## Two kinds of work

* Your project: it lives in `proyectos/`, Git ignores it, and it needs no issue, branch or pull request
* The agent itself: criteria, templates, statistics and docs. Every change starts from an issue and ends in a pull request

## Issue, branch and pull request

* Issue: a task written on GitHub, with its acceptance criteria
* Branch: a separate copy where you make the change without touching `main`
* Pull request (PR): your request to review the branch and add it to `main`
* The owner merges the PR. The issue then closes by itself if the PR says `Closes #n`

## Work an issue

1. Pick an issue assigned to you, see [work-batches.md](work-batches.md)
2. Ask: "Trabaja el issue #N siguiendo CONTRIBUTING.md"
3. Ask: "Explícame qué cambiaste"
4. Ask: "Corre las pruebas"
5. Ask: "Abre el PR"
6. Review the change on GitHub
7. Ask the owner for a review

* If something is not clear, ask again. "Explícalo más simple" is a good request
* Claude Code asks for permission before some actions. Read what it wants to do before you accept

## Review the change before the merge

* Open the PR on GitHub and go to the Files changed tab
* Green lines are added, red lines are removed
* Check that only the expected files changed
* Check that the change does what the issue asks, and nothing else
* Check that every automatic check is green
* To ask for a fix, tell Claude Code what is wrong, then review again

## What not to do

* Never put real company data in issues, PRs, tests or commits. Use invented data with the same shape
* Never change `main` directly
* Never merge a PR unless the owner asked for it in the conversation and ADR 0005 allows it
* Never accept changes to `conocimiento/` without the Black Belt, because they change how the agent judges projects
* Never paste passwords or access tokens in the chat
