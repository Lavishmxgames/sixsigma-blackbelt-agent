Español: [setup.es.md](setup.es.md)

# Setup

## Tools

* Git and Python 3.11 or later
* On Ubuntu or Debian, also `sudo apt install python3-venv`
* On Windows, Git for Windows (it brings Git Bash), and optionally the GitHub CLI
* VS Code with the Claude Code extension, or Claude Code in the terminal, signed in with a Claude account

## Sign in to GitHub

The repository is public, so cloning needs no invitation. To push a branch you must be a collaborator: accept the invitation and sign in, in one of these ways:

* GitHub CLI: run `gh auth login` and choose GitHub.com, HTTPS and the web browser
* Git Credential Manager, included in Git for Windows: it opens the browser the first time you clone

## Clone and install

### Linux and macOS

```bash
git clone https://github.com/Lavishmxgames/sixsigma-blackbelt-agent.git
cd sixsigma-blackbelt-agent
python3 -m venv .venv
.venv/bin/pip install -r herramientas/requirements.txt
git config core.hooksPath .githooks
scripts/check-local.sh
```

### Windows (PowerShell)

```powershell
git clone https://github.com/Lavishmxgames/sixsigma-blackbelt-agent.git
cd sixsigma-blackbelt-agent
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r herramientas\requirements.txt
git config core.hooksPath .githooks
& "C:\Program Files\Git\bin\bash.exe" scripts/check-local.sh
```

* If `py` is not found, install Python with `winget install --id Python.Python.3.12 -e --source winget` and open a new terminal
* The last command runs the tests and the document checks in Git Bash. Adjust the path if Git is installed elsewhere
* There is no need to activate the virtual environment

### Both systems

* Claude Code can run these steps for you: ask it "Prepara mi entorno según docs/setup.md"

## Run the tests

* `scripts/check-local.sh` checks the document pairs and runs every test file in parallel with `scripts/run_tests_parallel.py`
* The runner uses only the standard library: one `unittest discover -s tests -p FILE` process per file, as many as cores. It fails if any file fails or runs no test
* On 8 cores the suite went from about 11 minutes to about 3 minutes
* CI runs the same `python scripts/run_tests_parallel.py`. The tests that need isolation still start `python -I herramientas/sixsigma_stats.py` themselves
* Run one file: `.venv/bin/python scripts/run_tests_parallel.py -p "test_mood.py"`. Use `-j N` to change the number of processes

## After updating the repository

* Run the `pip install -r` line of your system again: the minimum versions in `herramientas/requirements.txt` can go up

## Common errors

* `Authentication failed`: sign in again with `gh auth login`, then run `gh auth setup-git`
* `Repository not found` or a permission error when you push a branch: accept the invitation and check with `gh auth status` that you use the invited account. Cloning needs no invitation, pushing does
* `Permission denied (publickey)`: you are using the SSH address. Clone with the HTTPS address above, or run `git remote set-url origin https://github.com/Lavishmxgames/sixsigma-blackbelt-agent.git`

## First steps with the agent

* "Crea el proyecto 2026-practica" creates a project folder from the template
* Keep every data file inside your project folder in `proyectos/`. Git ignores everything in the folder of a real project. Outside it, Git ignores Excel, CSV and Minitab files but not other files
* Before you give the agent real data, read "Project data" in [SECURITY.md](../SECURITY.md)
* "¿Qué me falta en Define?" compares the project with the checklist
* "Calcula el Cpk de proyectos/2026-practica/datos/espesor.csv con LIE 9.5 y LSE 10.5" runs the statistics script

## Work on an issue

* Read the short guide first: [vibecoding.md](vibecoding.md)
* Pick an issue from the current batch, see [work-batches.md](work-batches.md)
* Ask Claude Code: "Trabaja el issue #N siguiendo CONTRIBUTING.md y abre el PR"
* Review the PR on GitHub, in the Files changed tab, before asking the owner to merge it
