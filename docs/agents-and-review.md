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
* `principal-qa`: designs the test plan, verifies numbers against independent references, adds edge case tests and checks the agent's behavior. It edits tests and examples, not the code under test unless whoever calls it asks for the fix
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
* The reviewer gives a verdict with no blockers only with CI green and no blocking finding open

## Real files used only for validation

* Read them only. Never modify them or write next to them
* Never send them or their data to outside services, see [ADR 0003](adr/0003-real-projects-out-of-the-repository.md)
* Exports and scripts that hold their data go in a temporary folder outside the repository, and are deleted when the check ends
* No data values, file names, column names or person names from them in the repository, commits, issues, PRs or reports. Report counts and matches

## Checklist for untrusted input files

* Compression bombs: declared sizes can lie, limit what is really read and the methods accepted
* Memory and time: a small file must not build a huge table, repeat work or grow text without limit
* Regular expressions: time them with long runs of spaces and repeated groups
* CSV formulas: `=`, `+`, `-`, `@`, tab and carriage return at the start of a cell or a header, also after each separator a spreadsheet may use (`,` `;` tab), without changing real negative numbers
* Wrong types, missing keys, deep nesting and huge numbers
* Paths: nothing written outside the intended folder
* Every failure ends in a clear Spanish message, never a traceback, and nothing is dropped without saying so

## Hand off without a pull request

* Give the branch, the commit, what changed, what was verified and against what, what was not verified, and what is still needed before the PR

## Severity of findings

* A wrong or silently missing value that can reach a result is blocking
* Denial of service: blocking when a file of realistic size or smaller, crafted or not, hangs the script or exhausts memory. Suggestion when it needs a file far larger than real ones
* A partly met acceptance criterion is blocking. It is not blocking only when the PR says what is missing, uses `Refs` instead of `Closes` or names a follow up issue, no result depends on it and the owner accepts it

## Fixing a Green Belt's pull request

* Apply the review corrections right away, in small commits, and do not wait for the Green Belt
* Agents apply the technical and repetitive changes, such as tests, format and wording
* What teaches a method, such as the examples of a template, is left to the Green Belt with guidance
* Explain each correction in the PR under "Para aprender", so the Green Belt sees what changed and why
* The Green Belt catches up afterwards: reads what changed and leaves a comment with what was clear and what was not
* Never rewrite the history of a Green Belt's branch, and never force push it
* The Green Belt does not merge, the owner does
* Two review rounds are normal. More than three means the PR is too big and should be split

## Working from two computers

* Both computers use the same GitHub account, so everything looks like it comes from the owner. The state lives in GitHub, in the `status:` label, the assignee and the board lane, and not in what each session remembers
* The rules live in this repository and not in the memory of a session, so every session reads the same
* Before pushing to a branch, run `git fetch` and look at who touched it last. If it changed recently, ask first
* One session per pull request at a time. Say in a comment on the PR that you start a round of corrections
* The commits use the noreply email of the owner, whoever makes them

## The review computer

* One computer is the review computer. The owner picks it, usually the most powerful one. Implementation runs on the others
* It runs `scripts/check-local.sh` and the final review of `reviewer-qa-security` on each pull request
* It writes the verdict as a PR comment, Spanish first, then English, and names the exact commit it reviewed
* A verdict is valid only for that commit. A new commit needs a new review
* It starts only when the PR has the label `status: needs review`, and it says so in a comment before it starts, like the rule "Say in a comment on the PR that you start a round of corrections"
* Its verdict is either no blockers or blockers. It does not approve or merge on GitHub
* A verdict with no blockers is the independent review that [CONTRIBUTING.md](../CONTRIBUTING.md) and [ADR 0005](adr/0005-agents-merge-when-the-owner-asks.md) ask for, with CI green or as the billing section of CONTRIBUTING.md says. Only the owner can change this rule
* GitHub CI still runs. The review computer adds to it and does not replace it
* "It does not merge" describes this role only. ADR 0005 still lets an agent merge when the owner asks for that PR
* The review computer does not decide a merge. The owner does, and says it for each PR, for example "merge #182"
* One computer runs merges at a time, preferably the review computer, because it has the verdict and the exact commit. It checks that no commit came after the verdict
* Merge one PR, then rebase the next on `main`. PRs that touch `herramientas/sixsigma_stats.py` go one by one

## Decisions only for the owner

* Changes to `conocimiento/`, ADRs, the license, GitHub settings and every merge
* Agents prepare them and mark them for the owner, see [ADR 0005](adr/0005-agents-merge-when-the-owner-asks.md)
