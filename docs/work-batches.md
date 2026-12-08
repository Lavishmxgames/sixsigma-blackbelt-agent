Español: [work-batches.es.md](work-batches.es.md)

# Work in batches

* We finish issues in batches, called tandas, and not all at once
* Membership of a batch lives in the label `tanda: NAME` of each issue, so one query lists it: `gh issue list --label "tanda: arranque"`

## The batches

* `tanda: arranque`: what the Green Belt needs to start, setup, guides and the owner's decisions
* `tanda: estadistica`: the statistical tools the checklists ask for and the script does not have yet
* `tanda: aprendizaje`: the example project and templates to learn with
* `tanda: dependencias`: dependency bumps and small clean ups that agents can finish alone
* `tanda: backlog`: ideas that wait for the owner's approval. Nothing here starts without it
* The batch wins over the priority: an issue with `priority: high` in `tanda: backlog` waits for its approval

## Work in progress

* Agents: at most 3 issues in flight, and at most 2 pull requests waiting for the reviewer at once
* Owner: one task at a time, taken from the issues with `status: needs owner`
* An issue is in the agent lane only when it has no `status: needs owner`

## Definition of ready

* An issue is ready only when all of this is true:
  * it has the labels `type:`, `area:`, `phase:` and `priority:`, and a milestone
  * it has acceptance criteria, with a test for new statistical behavior
  * its blocker is named in one line: none, an owner decision, or waits for an issue
  * its size is S (under half a day, one pull request), M (one to two days) or L. An L issue is split before it is ready

## New issues

* A new issue is labeled within one working day and placed in a batch
* Without a blocker line it is not ready, and it stays in `tanda: backlog`
