Español: [project-board.es.md](project-board.es.md)

# The project board

* One private GitHub Project shows every open issue and pull request in one place
* It is a view of the work. It does not replace the labels, the milestones or the batches
* Decision: [ADR 0004](adr/0004-board-follows-the-labels.md)

## Fields

| Field | Values | Where it comes from |
|---|---|---|
| Status | Todo, In Progress, Done | GitHub sets it. Pull requests start In Progress |
| Tanda | one per label `tanda: NAME` | The label `tanda:` of the issue |
| Carril | Carmen, Dueño, Agentes | Carmen if the issue is assigned to her, Dueño if it has `status: needs owner`, Agentes otherwise |
| Tamaño | XS, S, M, L | The line `Size:` of the issue |
| Milestone | `Phase N: Name` | The milestone of the issue |

* The label rules. If the label and the field differ, fix the label and run the script again
* The lanes are explained in [work-batches.md](work-batches.md)

## Milestones

* They are named `Phase N: Name`, for example `Phase 2: Statistics toolkit`
* `scripts/setup-github.sh` creates them

## Create or update the board

* Install the GitHub CLI and give it access to projects once: `gh auth refresh -s project`
* Run `python3 scripts/setup-project.py`
* It creates the board and the fields if they are missing, links the board to the repository and adds every open issue and pull request
* It can be run again at any time. It takes a few minutes, because it makes a few calls per item
* A new batch needs its option in the field Tanda. The script says so. Add it in the board settings

## Manual steps

* The GitHub CLI cannot create views or turn on workflows. Do this once in the browser:
  * Views: a table grouped by Milestone, a board by Status, and a table filtered by `Carril:Dueño`
  * Settings, Workflows, Auto-add to project: so new issues and pull requests enter the board
  * Settings, Manage access: to let the Green Belt see the board

## Rules for agents

* Every new issue gets its `tanda:` label, and the board field follows it
* Do not move cards by hand to settle a batch. Change the label
* After a batch of new issues, run `python3 scripts/setup-project.py` if auto-add is not on
* Never put company data in the board: titles and fields follow the same rule as issues
