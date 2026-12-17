English: [setup.md](setup.md)

# Instalación

## Herramientas

* Git y Python 3.11 o mayor
* En Ubuntu o Debian, también `sudo apt install python3-venv`
* En Windows, Git for Windows (incluye Git Bash) y, de forma opcional, GitHub CLI
* VS Code con la extensión Claude Code, o Claude Code en la terminal, con sesión iniciada en una cuenta de Claude

## Iniciar sesión en GitHub

El repositorio es público, así que clonarlo no pide invitación. Para subir una rama debes ser colaborador o colaboradora: acepta la invitación e inicia sesión, de una de estas formas:

* GitHub CLI: corre `gh auth login` y elige GitHub.com, HTTPS y el navegador
* Git Credential Manager, incluido en Git for Windows: abre el navegador la primera vez que clonas

## Clonar e instalar

### Linux y macOS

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

* Si no se encuentra `py`, instala Python con `winget install --id Python.Python.3.12 -e --source winget` y abre una terminal nueva
* El último comando corre las pruebas y la revisión de documentos en Git Bash. Ajusta la ruta si Git está en otra carpeta
* No hace falta activar el entorno virtual

### Ambos sistemas

* Claude Code puede hacer estos pasos por ti: pídele "Prepara mi entorno según docs/setup.es.md"

## Correr las pruebas

* `scripts/check-local.sh` revisa los pares de documentos y corre todos los archivos de prueba en paralelo con `scripts/run_tests_parallel.py`
* El corredor usa solo la biblioteca estándar: un proceso `unittest discover -s tests -p ARCHIVO` por archivo, tantos como núcleos. Falla si algún archivo falla o no corre ninguna prueba
* Con 8 núcleos, la suite bajó de unos 11 minutos a unos 3 minutos
* CI corre el mismo `python scripts/run_tests_parallel.py`. Las pruebas que necesitan aislamiento siguen lanzando `python -I herramientas/sixsigma_stats.py`
* Para un solo archivo: `.venv/bin/python scripts/run_tests_parallel.py -p "test_mood.py"`. Con `-j N` cambias el número de procesos

## Después de actualizar el repositorio

* Vuelve a correr la línea `pip install -r` de tu sistema: los mínimos de `herramientas/requirements.txt` pueden subir

## Errores comunes

* `Authentication failed`: inicia sesión otra vez con `gh auth login` y luego corre `gh auth setup-git`
* `Repository not found` o un error de permisos al subir una rama: acepta la invitación y revisa con `gh auth status` que usas la cuenta invitada. Clonar no pide invitación, subir sí
* `Permission denied (publickey)`: estás usando la dirección SSH. Clona con la dirección HTTPS de arriba, o corre `git remote set-url origin https://github.com/Lavishmxgames/sixsigma-blackbelt-agent.git`

## Primeros pasos con el agente

* "Crea el proyecto 2026-practica" crea la carpeta de un proyecto a partir de la plantilla
* Guarda todos los archivos de datos dentro de la carpeta de tu proyecto en `proyectos/`. Git ignora todo lo que está en la carpeta de un proyecto real. Fuera de esa carpeta ignora los archivos de Excel, CSV y Minitab, pero no los demás
* Antes de darle datos reales al agente, lee "Datos de los proyectos" en [SECURITY.es.md](../SECURITY.es.md)
* "¿Qué me falta en Define?" compara el proyecto con el checklist
* "Calcula el Cpk de proyectos/2026-practica/datos/espesor.csv con LIE 9.5 y LSE 10.5" corre el script de estadística

## Trabajar un issue

* Lee primero la guía corta: [vibecoding.es.md](vibecoding.es.md)
* Elige un issue de la tanda actual, ver [work-batches.es.md](work-batches.es.md)
* Pídele a Claude Code: "Trabaja el issue #N siguiendo CONTRIBUTING.es.md y abre el PR"
* Revisa el PR en GitHub, en la pestaña Files changed, antes de pedirle al dueño que lo fusione
