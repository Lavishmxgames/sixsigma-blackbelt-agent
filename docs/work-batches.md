Español: [work-batches.es.md](work-batches.es.md)

# Work in batches

* We finish issues in batches, called tandas, and not all at once
* Membership of a batch lives in the label `tanda: NAME` of each issue, so one query lists it: `gh issue list --label "tanda: arranque"`

## The batches

* `tanda: arranque`: what the Green Belt needs to start, setup, guides and the owner's decisions
* `tanda: estadistica`: the statistical tools the checklists ask for and the script does not have yet
* `tanda: aprendizaje`: the example project and templates to learn with
* `tanda: robustez`: make the statistics script harder to misuse, so it never hides ignored data or answers with a wrong verdict
* `tanda: dependencias`: dependency bumps and small clean ups that agents can finish alone
* `tanda: backlog`: ideas that wait for the owner's approval. Nothing here starts without it
* The batch wins over the priority: an issue with `priority: high` in `tanda: backlog` waits for its approval

## Order and exit criteria

| Order | Batch | Exit criteria |
|---|---|---|
| 1 | `tanda: arranque` | Carmen has a working setup and her first PR merged, and the checklists are adapted to the organization (#11) |
| 2 | `tanda: aprendizaje` | The example project exists and the tollgate catches its planted mistakes (#19). Round 2: the final report, pilot and RACI templates and the glossary (#61 to #64) |
| 3 | `tanda: estadistica` | Every tool the checklists ask for has a tested command in the script. Round 2: non-parametric tests, proportions, variances, correlation, logistic regression and gage bias (#65 to #70) |
| 3 | `tanda: robustez` | The script reports what it ignored and gives no verdict when no test ran: #57, #45, #40, #44, #56, #58 and #47 |
| Weekly | `tanda: dependencias` | Dependabot PRs are handled in one weekly slot. Major versions get their own review |
| Last | `tanda: backlog` | Starts only with the owner's approval |

* The agent lane may take work from the next batch when the current one only waits for people
* The agent lane runs `tanda: robustez` first, in this order: #57, #45 and #40, because the new tools should read data the safe way, then #44 and #56
* Next comes round 2 of `tanda: estadistica`: #65, #66, #67, #68, then #69 and #70
* `tanda: dependencias` (#39) and the CI issue #34 fit between them when a slot is free
* Decisions that wait for the owner: #60 and #11

## Lanes

* Carmen: the issues assigned to her. They are her learning path, so agents do not take them
  * Route 1, done: #8, #10, #9, #15, #20
  * Route 2, in this order: #58 (a small test, to warm up), #61, #62, #63, #64 and then #47
* Owner: one task at a time, taken from the issues with `status: needs owner`
* Agents: at most 3 issues in flight, and at most 2 pull requests waiting for the reviewer at once
  * An issue is in the agent lane only when it has no `status: needs owner` and is not assigned to Carmen
  * Each issue flows through `principal-dev`, `principal-qa` and `reviewer-qa-security`, see [agents-and-review.md](agents-and-review.md)

## Definition of ready

* An issue is ready only when all of this is true:
  * it has the labels `type:`, `area:`, `phase:` and `priority:`, and a milestone
  * it has acceptance criteria, with a test for new statistical behavior
  * its blocker is named in one line: none, an owner decision, or waits for an issue
  * its size is S (under half a day, one pull request), M (one to two days) or L. An L issue is split before it is ready

## New issues

* A new issue is labeled within one working day and placed in a batch
* Without a blocker line it is not ready, and it stays in `tanda: backlog`

## The board

* A private GitHub Project shows the open issues and pull requests with the fields Tanda, Carril and Tamaño
* The labels rule: the board is filled from them, see [project-board.md](project-board.md)
