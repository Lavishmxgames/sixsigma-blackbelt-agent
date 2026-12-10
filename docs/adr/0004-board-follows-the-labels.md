# 0004 The board follows the labels

Español: [0004-board-follows-the-labels.es.md](0004-board-follows-the-labels.es.md)

* Status: accepted
* Date: 2026-12-09

## Context

* There are many open issues, several batches and three work lanes, and no single view of them
* Batches live in the label `tanda:`, see [work-batches.md](../work-batches.md)
* A GitHub Project has its own fields, so the same fact could live in two places

## Options

* Make the board the source of truth and drop the labels: one place, but the Policy workflow, the queries and the agents all read labels
* Keep the labels as the source of truth and fill the board from them: two places, but one rule and a script that rebuilds the board
* Do not use a board: nothing to maintain, but no single view

## Decision

* The labels stay the source of truth. The board is a view that a script fills from them
* The script is `scripts/setup-project.py` and it can run again at any time
* The board is private. Views and workflows are set by hand, because the GitHub CLI cannot do it

## Consequences

* A change of batch is a change of label, and the next run of the script updates the board
* A new batch needs its option in the field Tanda, set by hand
* We would reverse this if the labels stop being read by the workflows and the agents
