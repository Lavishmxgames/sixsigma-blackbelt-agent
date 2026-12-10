Español: [SECURITY.es.md](SECURITY.es.md)

# Security policy

## Report a vulnerability

* Do not open an issue with details of the problem
* Use GitHub's private report: open the Security tab of this repository and choose Report a vulnerability
* The owner ([@Lavishmxgames](https://github.com/Lavishmxgames)) receives it, and people who already work with the owner can also use the private channel they agreed on
* Send a description, its impact and the steps to reproduce it
* Only the `main` branch receives fixes

## Project data

* Real projects in `proyectos/` hold company data (measurements, defects, costs, names). Git ignores them and they are never committed, whatever the visibility of the repository, see [ADR 0003](docs/adr/0003-real-projects-out-of-the-repository.md)
* Only the template, the example with invented data and the folder readme are tracked
* The agent works with Claude: the files it reads are sent to the model to be analyzed. Use it only with data that the organization's policy allows to be processed with Claude
* Never add a real project to a commit, not even with `git add -f`, and never put real data in `_plantilla-proyecto/` or `ejemplo-dmaic/`, which are tracked
* Never paste real data in issues or pull requests, use invented data with the same shape
* If real data was committed by mistake, tell the owner at once. Deleting the file in a new commit is not enough, because the history keeps it

## Protections in place

* `main` is protected by convention: only the owner merges or orders a merge under ADR 0005, and the `pre-push` hook rejects pushes to `main`
* CI scans every change with Gitleaks and audits the Python dependencies
* GitHub Actions use a read only token and are pinned to a full commit SHA
* ADR 0003 lists the GitHub settings to apply if the repository becomes public
