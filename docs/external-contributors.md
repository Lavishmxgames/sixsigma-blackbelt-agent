Español: [external-contributors.es.md](external-contributors.es.md)

# Guide for outside contributors

Thank you for your interest. This guide is short.

## Before you start

* Read [CONTRIBUTING.md](../CONTRIBUTING.md) and the [code of conduct](../CODE_OF_CONDUCT.md)
* Open an issue, or comment on an existing one, so we agree on the change first
* Never include real company data. Use invented data with the same shape, see [SECURITY.md](../SECURITY.md)

## Make a change

* Fork the repository and create a branch from `main`, for example `docs/short-name`
* Install the tools, see [setup.md](setup.md)
* Turn the hooks on: `git config core.hooksPath .githooks`
* Use your GitHub no reply email for commits, because commit emails are public
* Run `scripts/check-local.sh` before you open the pull request

## Open the pull request

* Commits are in English and follow Conventional Commits
* The title is `type(scope): English title / título en español`
* If you do not write Spanish, write the English part and ask for help in the pull request
* The body has two parts, Spanish first and then English. Use the template
* Link the issue with `Closes #n`
* Do not add co-author lines, signatures or mentions of an AI tool

## What the owner does

* Adds the labels and the milestone, because outside contributors cannot set them
* Approves the workflows before they run on a fork
* Reviews the change. Changes to `CLAUDE.md`, `.claude/`, `conocimiento/` and `.githooks/` also need the Black Belt's approval
* Merges by squash. Nobody else merges
