Español: [SECURITY.es.md](SECURITY.es.md)

# Security policy

## Report a vulnerability

* Do not open an issue with details of the problem
* Use GitHub's private report: open the Security and quality tab of this repository and choose Report a vulnerability
* The owner ([@Lavishmxgames](https://github.com/Lavishmxgames)) receives it, and people who already work with the owner can also use the private channel they agreed on
* Send a description, its impact and the steps to reproduce it
* Only the `main` branch receives fixes

## Project data

* Real projects in `proyectos/` hold company data (measurements, defects, costs, names). Git ignores them and they are never committed, whatever the visibility of the repository, see [ADR 0003](docs/adr/0003-real-projects-out-of-the-repository.md)
* Only the template, the example with invented data and the folder readme are tracked
* The agent works with Claude: the files it reads are sent to the model to be analyzed. Use it only with data that the organization's policy allows to be processed with Claude
* The company of this repository's Green Belts authorized processing project data with Claude. The owner confirmed it on 2026-12-16
* The data files stay on the local computer, inside `proyectos/<year>-<name>/`, or in the places ADR 0003 allows
* Git also ignores Excel, CSV, TSV, ODS and Minitab files in other folders. It does not ignore changes to files that are already tracked. It is a safety net, not a reason to keep data outside `proyectos/`
* Removing names of people and customers, and part numbers that identify a customer, is recommended before the agent reads a file
* With a personal Claude account, turn off in the privacy settings the use of your conversations to train models
* Never add a real project to a commit, not even with `git add -f`, and never put real data in `_plantilla-proyecto/` or `ejemplo-dmaic/`, which are tracked
* Never paste real data in issues or pull requests, use invented data with the same shape
* If real data was committed by mistake, tell the owner at once. Deleting the file in a new commit is not enough, because the history keeps it

### Authorization details to confirm

* Until this table is filled, use only invented data

| Detail | Answer |
|---|---|
| Position of who authorized, without names | To be confirmed |
| Date of the authorization | To be confirmed |
| Types of data covered, such as measurements, defects, costs and names | To be confirmed |
| Claude account used, personal or company | To be confirmed |
| What is removed or anonymized before the agent reads a file: names, customers, part numbers, costs | To be confirmed |

## Protections in place

* `main` has GitHub branch protection: changes need a pull request and the 6 checks, history is linear, and force pushes and deletion are blocked. The owner, as administrator, can bypass it
* Only the owner merges or orders a merge under ADR 0005, and the `pre-push` hook rejects pushes to `main`
* CI scans every change with Gitleaks and audits the Python dependencies
* GitHub secret scanning with push protection, Dependabot alerts and CodeQL code scanning are on
* GitHub Actions use a read only token and are pinned to a full commit SHA
* None of these detect company data, which depends on the rules in Project data
* ADR 0003 records the GitHub settings of the public repository
