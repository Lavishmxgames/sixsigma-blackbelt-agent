Español: [SECURITY.es.md](SECURITY.es.md)

# Security policy

## Report a vulnerability

* Do not open an issue with details of the problem
* Contact the owner ([@Lavishmxgames](https://github.com/Lavishmxgames)) through a private channel you already agreed on
* Send a description, its impact and the steps to reproduce it
* Only the `main` branch receives fixes

## Project data

* This repository is private. The data in `proyectos/` (measurements, defects, costs, names) belongs to the organization
* Only people who take part in the projects get access: the Black Belt, the Green Belts and the champions
* The agent works with Claude: the files it reads are sent to the model to be analyzed. Use it only with data that the organization's policy allows to be processed with Claude
* Never paste real data in issues or pull requests, use invented data with the same shape
* For very sensitive projects, anonymize the data (for example `Operador A` instead of names) or uncomment the rule in `.gitignore` that leaves `proyectos/*/datos/` out
* CI scans every change with Gitleaks and audits the Python dependencies
