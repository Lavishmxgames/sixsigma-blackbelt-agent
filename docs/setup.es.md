English: [setup.md](setup.md)

# Instalación

## Herramientas

* Git y Python 3.11 o mayor
* En Ubuntu o Debian, también `sudo apt install python3-venv`
* VS Code con la extensión Claude Code, o Claude Code en la terminal, con sesión iniciada en una cuenta de Claude

## Clonar e instalar

```bash
git clone https://github.com/Lavishmxgames/sixsigma-blackbelt-agent.git
cd sixsigma-blackbelt-agent
python3 -m venv .venv
.venv/bin/pip install -r herramientas/requirements.txt
git config core.hooksPath .githooks
scripts/check-local.sh
```

* Claude Code puede hacer estos pasos por ti: pídele "Prepara mi entorno según docs/setup.es.md"

## Primeros pasos con el agente

* "Crea el proyecto 2026-practica" crea la carpeta de un proyecto a partir de la plantilla
* Guarda todos los archivos de datos dentro de la carpeta de tu proyecto en `proyectos/`. Git los ignora ahí, y solo ahí
* "¿Qué me falta en Define?" compara el proyecto con el checklist
* "Calcula el Cpk de proyectos/2026-practica/datos/espesor.csv con LIE 9.5 y LSE 10.5" corre el script de estadística

## Trabajar un issue

* Elige un issue de la tanda actual, ver [work-batches.es.md](work-batches.es.md)
* Pídele a Claude Code: "Trabaja el issue #N siguiendo CONTRIBUTING.es.md y abre el PR"
* Revisa el PR en GitHub, en la pestaña Files changed, antes de pedirle al dueño que lo fusione
