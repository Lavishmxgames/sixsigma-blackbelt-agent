Español: [agents-and-review.es.md](agents-and-review.es.md)

# Agents and review

How work on the repository runs. The binding rules are in [CONTRIBUTING.md](../CONTRIBUTING.md) and `CLAUDE.md`.

## Two kinds of agent

* The Black Belt agent works on Six Sigma projects: coaching, do and explain, tollgates, audits and statistics. Its role is in `conocimiento/rol-del-agente.md` and its workflows in `.claude/skills/`
* The repository agents change the Black Belt agent itself: its code, criteria, templates and docs. They live in `.claude/agents/`

## Repository agent roles

* `tech-lead`: plans work, splits it into issues, writes ADRs and reviews design
  * Tools: Read, Grep, Glob, Bash, WebSearch, WebFetch
* `principal-dev`: implements issues with correct, cited and tested statistics, and explains its decisions in the PR under "Para aprender"
  * Tools: Read, Write, Edit, Grep, Glob, Bash
* `principal-qa`: designs the test plan, verifies numbers against independent references, adds edge case tests and checks the agent's behavior. It edits tests and examples, never the code under test
  * Tools: Read, Write, Edit, Grep, Glob, Bash
* `reviewer-qa-security`: the final independent review of statistics, quality, criteria and confidentiality. Read only by role
  * Tools: Read, Grep, Glob, Bash
* All roles follow CONTRIBUTING.md, write Spanish first and then English, and never add attribution

## How an issue flows

1. `tech-lead` makes sure the issue is ready, see [work-batches.md](work-batches.md)
2. `principal-dev` works it in a branch and opens the PR
3. `principal-qa` verifies it and writes the QA report in the PR
4. `principal-dev` fixes the blocking findings
5. `reviewer-qa-security` does the final review
6. The owner confirms and the PR is squash merged

* Ask for each step in plain words, for example "Trabaja el issue #15 con principal-dev" or "Que principal-qa verifique el PR #30"

## Findings

* Each finding is labeled blocking, suggestion or question
* Blocking means the PR cannot be merged until it is fixed
* The reviewer approves only with CI green and no blocking finding open
