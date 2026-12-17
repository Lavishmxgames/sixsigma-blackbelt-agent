Español: [external-contributors.es.md](external-contributors.es.md)

# Guide for outside contributors

Thank you for your interest. This guide is short.

* The repository is public. Anyone with a GitHub account can open an issue. For now, only collaborators can open pull requests
* The MIT license lets anyone fork the repository and use it, see [LICENSE](../LICENSE)
* To report a vulnerability in private, see [SECURITY.md](../SECURITY.md)

## Before you start

* These steps are for people the owner invited as collaborators
* Read [CONTRIBUTING.md](../CONTRIBUTING.md) and the [code of conduct](../CODE_OF_CONDUCT.md)
* Open an issue, or comment on an existing one, so we agree on the change first
* Never include real company data. Use invented data with the same shape, see [SECURITY.md](../SECURITY.md)

## Questions

* Ask in the issue you want to work on
* The owner answers when possible, with no fixed time

## Make a change

* Create a branch from `main`, for example `docs/short-name`
* Install the tools, see [setup.md](setup.md)
* Turn the hooks on: `git config core.hooksPath .githooks`
* Use your GitHub no reply email for commits, because commit emails are public
* Run `scripts/check-local.sh` before you open the pull request

## Open the pull request

* Commits are in English and follow Conventional Commits
* The title is `type(scope): English title / título en español`
* The scope is one of `agent`, `skills`, `knowledge`, `templates`, `stats`, `projects`, `repo`, `ci` or `docs`
* If you do not write Spanish, write the English part and ask for help in the pull request
* The body has two parts, Spanish first and then English. Use the template
* Link the issue with `Closes #n`
* Do not add co-author lines, signatures or mentions of an AI tool

## What the owner does

* Sets the labels and the milestone
* Reviews the change. Changes to `CLAUDE.md`, `.claude/`, `conocimiento/`, `.githooks/`, `.github/`, `CONTRIBUTING*`, `SECURITY*` and `docs/adr/` are merged only by the owner
* Decides the merge, always by squash
