#!/bin/sh
# Creates labels and milestones. Safe to rerun.
# The GitHub default labels (bug, enhancement and so on) are not used. Delete them by hand, this script does not.
# Dependabot pull requests get type: chore and area: infra, see .github/dependabot.yml
REPO="Lavishmxgames/sixsigma-blackbelt-agent"

label() { gh label create "$1" --color "$2" --description "$3" --repo "$REPO" --force; }

label "type: feature" "1d76db" "New functionality"
label "type: bug" "d73a4a" "Something is broken or gives a wrong result"
label "type: chore" "8b949e" "Maintenance and tooling"
label "type: docs" "0e8a9a" "Documentation"
label "type: security" "8e1519" "Security related"
label "good first issue" "7057ff" "Good first task for a new contributor"
label "area: agent" "a371f7" "CLAUDE.md, agent role and skills"
label "area: stats" "3fb8af" "Statistics script and its tests"
label "area: knowledge" "ff9f1c" "Checklists, rubric and guides in conocimiento/"
label "area: templates" "fdba74" "Templates and example projects"
label "area: infra" "6e7781" "CI, repository and tooling"
label "area: docs" "79c0ff" "Documentation and ADRs"
label "area: notion" "e879f9" "Notion integration"
label "priority: high" "d93f0b" "Do first"
label "priority: medium" "fbca04" "Normal"
label "priority: low" "2da44e" "When possible"
label "phase: 0" "dbeafe" "Definition"
label "phase: 1" "bfdbfe" "Green Belt onboarding"
label "phase: 2" "93c5fd" "Statistics toolkit"
label "phase: 3" "60a5fa" "Learning material"
label "phase: 4" "3b82f6" "Integrations"
label "status: needs review" "fef08a" "Waiting for a review"
label "status: blocked" "24292f" "Cannot move until something else is done"
label "status: needs owner" "c2e0c6" "Waits for the owner: a decision, an account or an approval"
label "tanda: arranque" "7057ff" "Batch: what the Green Belt needs to start"
label "tanda: estadistica" "7057ff" "Batch: missing statistical tools"
label "tanda: aprendizaje" "7057ff" "Batch: example project and templates"
label "tanda: dependencias" "7057ff" "Batch: dependency bumps and small clean ups"
label "tanda: robustez" "7057ff" "Batch: make the statistics script harder to misuse"
label "tanda: backlog" "7057ff" "Batch: ideas that wait for approval"
label "risk: company data" "7a1f5c" "Touches confidential project data, needs an independent security review"

milestone() { gh api "repos/$REPO/milestones" -f title="$1" -f description="$2" >/dev/null 2>&1 || true; }

milestone "Phase 0: Definition" "Repository, CI, conventions and agent base"
milestone "Phase 1: Green Belt onboarding" "Setup, guides and the owner's decisions"
milestone "Phase 2: Statistics toolkit" "Statistical tools the checklists ask for"
milestone "Phase 3: Learning material" "Example project and templates"
milestone "Phase 4: Integrations" "Notion and other tools"
