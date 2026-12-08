Español: [setup.es.md](setup.es.md)

# Setup

## Tools

* Git and Python 3.11 or later
* On Ubuntu or Debian, also `sudo apt install python3-venv`
* VS Code with the Claude Code extension, or Claude Code in the terminal, signed in with a Claude account

## Clone and install

```bash
git clone https://github.com/Lavishmxgames/sixsigma-blackbelt-agent.git
cd sixsigma-blackbelt-agent
python3 -m venv .venv
.venv/bin/pip install -r herramientas/requirements.txt
git config core.hooksPath .githooks
scripts/check-local.sh
```

* Claude Code can run these steps for you: ask it "Prepara mi entorno según docs/setup.md"

## First steps with the agent

* "Crea el proyecto 2026-practica" creates a project folder from the template
* Keep every data file inside your project folder in `proyectos/`. Git ignores it there, and only there
* "¿Qué me falta en Define?" compares the project with the checklist
* "Calcula el Cpk de proyectos/2026-practica/datos/espesor.csv con LIE 9.5 y LSE 10.5" runs the statistics script

## Work on an issue

* Pick an issue from the current batch, see [work-batches.md](work-batches.md)
* Ask Claude Code: "Trabaja el issue #N siguiendo CONTRIBUTING.md y abre el PR"
* Review the PR on GitHub, in the Files changed tab, before asking the owner to merge it
