Español: [SECURITY.es.md](SECURITY.es.md)

# Security policy

## Report a vulnerability

* Do not open a public issue with details of the problem
* Use GitHub private vulnerability reporting: Security tab, then Report a vulnerability
* Send a description, its impact and the steps to reproduce it
* Only the `main` branch receives fixes

## Project data

* This repository is public. Anything committed is visible to everyone, history included
* Real projects in `proyectos/` hold company data (measurements, defects, costs, names). Git ignores them and they are never committed, see [ADR 0003](docs/adr/0003-public-repository-private-projects.md)
* Only the template, the example with invented data and the folder readme are tracked
* The agent works with Claude: the files it reads are sent to the model to be analyzed. Use it only with data that the organization's policy allows to be processed with Claude
* Never paste real data in issues or pull requests, use invented data with the same shape
* If real data was committed by mistake, tell the owner at once. Deleting the file in a new commit is not enough, because the history keeps it

## Protections in place

* `main` is protected: pull request, 6 required checks and the code owner's approval
* Secret scanning with push protection, Dependabot alerts and security updates
* CI scans every change with Gitleaks and audits the Python dependencies
* GitHub Actions use a read only token and are pinned to a full commit SHA
