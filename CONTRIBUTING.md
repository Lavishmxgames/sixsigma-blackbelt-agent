Español: [CONTRIBUTING.es.md](CONTRIBUTING.es.md)

# Contributing

* Setup guide: [docs/setup.md](docs/setup.md)
* Code of conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
* Outside contributors: [docs/external-contributors.md](docs/external-contributors.md)
* README: [README.md](README.md)
* Documentation index: [docs/README.md](docs/README.md)

## Hard rules

* Never add a co-author line, a signature or any mention of an AI tool to commits, PRs, issues, comments or reviews
* The local hook in `.githooks/commit-msg` and the Policy workflow in CI enforce this
* Turn the hooks on once per clone: `git config core.hooksPath .githooks`
* The owner decides every merge. An agent merges a PR only when the owner asks for that PR in the conversation and every condition of [ADR 0005](docs/adr/0005-agents-merge-when-the-owner-asks.md) holds. PRs that touch `CLAUDE.md`, `.claude/`, `conocimiento/`, `.githooks/`, `.github/`, `CONTRIBUTING*`, `SECURITY*` or `docs/adr/` are merged only by the owner. Nobody merges a PR that nobody reviewed
* Nobody pushes to `main`. The hook in `.githooks/pre-push` rejects it
* Never put real company data in issues, PRs or tests. Use invented data with the same shape
* Real projects in `proyectos/` are ignored by Git and never committed, and their data is never sent to outside services other than the model the agent runs on, see [ADR 0003](docs/adr/0003-real-projects-out-of-the-repository.md)

## Language of the documents

* Every document is written in plain, polite, clear and short English, in `NAME.md`
* Next to it sits a Spanish counterpart, `NAME.es.md`, with the same structure and headings
* One exception: the Spanish code of conduct is `CODIGO_DE_CONDUCTA.md`, because GitHub shows `CODE_OF_CONDUCT.es.md` instead of the English file
* The Spanish text is natural neutral Spanish with accents and the letter n with tilde, not a machine translation
* Each file has one link line to its counterpart within its first 5 lines. ADRs put it right below the title
  * In the English file: `Español: [NAME.es.md](NAME.es.md)`
  * In the Spanish file: `English: [NAME.md](NAME.md)`
* ADRs are the exception. The Spanish counterpart has only the status, a short summary and the decision, in 2 to 4 lines
* The agent's content is Spanish only and has no counterpart: `conocimiento/`, `plantillas/`, `proyectos/` and `.claude/skills/`, see [ADR 0002](docs/adr/0002-agent-content-in-spanish.md)
* `CLAUDE.md`, `.claude/agents/` and `docs/adr/0000-template.md` have no counterpart either
* The Spanish counterpart is updated in the same PR as the English file

### Check the pairs

* Run `python3 scripts/check_docs_pairs.py` from the repository root
* It fails when a file has no counterpart, or when the first 5 lines have no link to it
* CI runs it on every pull request

## Writing style

* Polite, human, clear, short and concise
* Short sentences and short paragraphs
* Bullet points with `*`, never `-` and never long paragraphs
* No dashes as punctuation. A hyphen is fine inside compound words, file names, command flags and code
* No em dashes or en dashes, no emojis, no decorative symbols, no exclamation marks, no hype
* No history stories in reference docs, say what is true now
* PR bodies and review comments follow a different order: Spanish first, then English

## Commits

* Language: English
* Format: Conventional Commits, for example `feat(stats): add the Pareto chart`
* Types: feat, fix, docs, chore, refactor, test, ci, perf, build
* Scopes: `agent`, `skills`, `knowledge`, `templates`, `stats`, `projects`, `repo`, `ci`, `docs`
* One logical change per commit
* Short subject, up to 72 characters, imperative mood
* The hook checks the format and the attribution rule

## Branches

* `feat/short-name`, `fix/short-name`, `chore/short-name`, `docs/short-name`
* Work from an issue
* `main` has GitHub branch protection. Changes go through a pull request that the owner merges or asks an agent to merge under ADR 0005, and the `pre-push` hook rejects pushes to `main`
* The settings of the public repository are recorded in [ADR 0003](docs/adr/0003-real-projects-out-of-the-repository.md)
* Only squash merge is allowed, and the branch is deleted after the merge
* `.github/CODEOWNERS` lists the owner of every path

## Pull requests

* Title format: `type(scope): English title / título en español`
  * A slash with one space on each side separates the two languages
  * The Policy workflow checks this format
* No number needed in the title, GitHub adds `(#N)` at the end when squashing
* Body is bilingual: `## Resumen` first, then `## Summary`. Use the template in `.github/PULL_REQUEST_TEMPLATE.md`
* Link the issue with `Closes #n`
* Labels and milestone are copied from the issue the PR closes
  * The Policy workflow checks for a `type:`, an `area:` and a `phase:` label and a milestone
* Use `status: needs review` while waiting for a review and `status: blocked` when it cannot move
* Squash merge, CI must be green, and only after the owner confirms

## Python and dependencies

* Supported Python: 3.11 or later. CI tests 3.13, and 3.11 with the minimum versions
* CI also runs the tests on 3.11 with exactly each floor of `herramientas/requirements.txt`
* `herramientas/requirements.txt` holds floors (`>=`), not pins. pip installs the newest version that each Python allows
* A floor is raised only when the code needs a newer feature or a fix, and never above what Python 3.11 can install
* Dependabot only proposes a change when a new release falls outside the allowed range. With floors and no upper cap that does not happen, so in practice it opens no pip PRs
* New releases are caught by CI instead: it installs the newest versions and also runs every Monday
* A security fix wins: if it only ships for Python 3.12 or later, the Python floor is raised under its own issue

## Verify before asking for review

* Run `scripts/check-local.sh`: the tests and the document pairs
* A statistical change needs a test whose expected value is computed by hand or checked against a reference tool such as Minitab
* A test for new behavior must fail against the previous code
* `tests/test_nombres_unicos.py` fails when `herramientas/sixsigma_stats.py` defines two top-level functions with the same name. Python keeps the last one without a warning, so rename one of them
* Say what could not be checked

### When CI cannot run because of billing

* If every job fails to start with the message about failed payments or the spending limit, it is a billing block and not a code failure
* The owner may merge only if `scripts/check-local.sh` passes on the exact head commit, after merging the latest `main`, and an independent review approved
* When billing is fixed, CI runs again, and any failure is fixed in a new PR

## Reviews and comments

* Every review comment is written in Spanish first, then in English
* `principal-qa` verifies the change and writes a QA report in the PR, see [docs/agents-and-review.md](docs/agents-and-review.md)
* An independent review is done by the `reviewer-qa-security` agent, and by a human when one is available
* Changes to `CLAUDE.md`, `.claude/`, `conocimiento/` and `.githooks/` steer every future session and the way the agent judges projects. Read them in full and have the Black Belt approve them
* Example:

```
ES
* Gracias por el cambio. ¿Podrías agregar una prueba con un valor calculado a mano?

EN
* Thanks for the change. Could you add a test with a hand-computed value?
```

## Issues and labels

* Use the templates, one per type
* Labels: `type:`, `area:`, `priority:`, `phase:`, and `status:` or `risk:` when it applies
* The script `scripts/setup-github.sh` creates the project labels and the milestones. The GitHub default labels are not used
* Dependabot pull requests get `type: chore` and `area: infra`
* Every issue belongs to a milestone that matches a roadmap phase
* `status: needs owner` is for issues that wait for the owner: a decision, an account or an approval
* `status: blocked` is for issues and pull requests that cannot move
* `tanda: NAME` puts an issue in a work batch. One per issue. See [docs/work-batches.md](docs/work-batches.md)
* `risk: company data` means the change needs the independent security review. Apply it when the change:
  * changes how project data is read, stored, exported or sent to an outside service
  * changes `.gitignore` rules for `proyectos/`
  * adds a connector or integration, such as Notion
* Do not apply it to wording, templates, docs, dependency updates or tests with invented data
