# Draft Evaluation Plan

## Problem Grounding

### Target Persona

Undergraduate student team leaders working on collaborative software
engineering projects in teams of four.

### Current Problem

Teams currently coordinate pull-request reviews and task handoffs through
fragmented LINE or Discord messages. Team leaders must manually ask members for
progress, identify stale branches, and reconcile conflicting spreadsheet
records.

### Observable Change

If the proposed tool works:

- Teams will complete task handoffs and PR reviews faster.
- Fewer reminder messages will be required.
- Participants will correctly identify the current task owner and blocker.
- Review blockers will be identified without help from the test facilitator.

## Evaluation Plan

### Success Definition and Human–AI Boundary

The primary success metric is coordination turnaround time: the time from when
a mock pull request is declared ready for review until the team correctly
identifies the reviewer, blocker, and next action.

Each team will first complete a baseline workflow using its current
LINE/Discord and spreadsheet process. The same team will then complete an
equivalent workflow using the prototype. The tasks will contain different but
comparable names and blockers.

The percentage improvement will be calculated as:

`(baseline median time - prototype median time) / baseline median time * 100`

The prototype will be considered successful if the median coordination
turnaround time is at least 30% lower than the baseline.

AI acts only as an assistive summarizer or recommender. Humans retain authority
over reviewer assignment, approval, merge, and all other repository actions.

### Target Users

We will recruit two or three student project teams from department courses.
Each team should contain approximately four members and have previous
experience using GitHub pull requests for a group project.

### Method

1. Give each team a simulated pull-request scenario containing an assigned
   reviewer, a stale branch, and one unresolved blocker.
2. Ask the team to resolve the scenario using its normal communication process.
3. Record completion time, number of reminder messages, incorrect assignments,
   and requests for facilitator help.
4. Give the team an equivalent scenario using the prototype.
5. Record the same measurements.
6. Conduct a five-minute semi-structured interview after both scenarios.
7. Ask each participant to rate the statement “I could clearly identify the
   task owner, blocker, and next action” on a five-point scale.

To reduce practice effects, scenario details will differ between the baseline
and prototype tasks. If more than two teams participate, half will use the
prototype first and half will use the existing process first.

### Minimum Evidence Threshold

We will not claim preliminary success unless:

- At least two teams, with at least eight participants total, complete both
  workflows.
- Every team completes the prototype workflow without facilitator
  intervention.
- Prototype median coordination time is at least 30% lower than baseline
  median time.
- At least six of eight participants rate task context clarity as 4 or 5 out
  of 5.
- No critical failure causes an incorrect merge or loss of task information.

If any threshold is missed, we will report the result as inconclusive or
unsuccessful and document the observed failure rather than changing the
threshold after testing.

## Week 12 Peer Review Adjustment for Phase 3

An outside participant will connect and re-import one real GitHub test repository, then use its cited answer to introduce the project while we record setup blockers, time, facilitator help, and whether the source links support the answer. We will also check whether the answer survives tab changes, whether a wrong paragraph can be reported, and whether missing AI service or connector credentials produce recoverable messages without exposing secrets.

## Phase 3 Evaluation Method: Generated Standardized Tests

This section updates the method for Phase 3. It replaces the timed observation on `/observer` as the main
evaluation; the full procedure is in [docs/TEST_EVALUATION.md](docs/TEST_EVALUATION.md).

- **Material.** For each project (one GitHub repo, its Notion pages and its Discord server), the AI generates one
  standardized test from the data of the sources that are connected now. It uses two question types only: true /
  false statements, and multiple-selection questions ("select all that apply"). Every question cites the documents
  that hold its answer. A team member who knows the project reviews every question against its sources before
  testing. The test has a time limit. It can be exported to other computers so several people take it at once, and
  their results are merged into one data set.
- **"I don't know".** Every question offers "I don't know / could not find it". It is never correct, and its share
  is reported as a metric of its own: how often a participant could not find an answer. Every question also has an
  "I asked someone" tick (a senior or anyone who knows the project); how often each group asks is reported, and the
  score is also reported without the questions people asked about.
- **Design.** Between groups: at least ten newcomers per project who did not work on it, assigned alternately to
  two groups of at least five. Everyone takes the same test once. The tool group uses our tool beside the questions;
  the baseline group uses only the original GitHub, Notion and Discord, and the app is locked while they answer.
- **Primary result.** The difference between the groups' mean scores (tool − baseline), tested with a one-sided
  Mann–Whitney U test. Secondary results: the difference in "I don't know" answers, time, and confident wrong
  answers.
- **Thresholds (fixed before testing).** All must hold:
  - the tool group's mean score at least 20 points higher, significant at p < 0.05;
  - fewer "I don't know" answers in the tool group;
  - no increase in confident wrong answers;
  - no longer median time;
  - at least 80% of generated questions kept without a key change.

  Otherwise the result is reported as inconclusive or negative.
- **Human–AI boundary.** The AI writes candidate questions; humans review and freeze the test. Only participant
  scores count as evidence.
