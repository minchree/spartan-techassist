# Phase 5 evidence: validation

Full run on 2026-12-10 at 22:22, with `claude-opus-5-5` (Intake `low`, Knowledge `medium`,
Workflow `low`, the grounding judge `medium`). The 24 invented students in
`eval/scenarios.yaml` went through `run_turn`, the same entry point the UI uses, with the real
Chroma index and the real MCP ticket server on its simulated backend. The conversations took
140 s in all, and the run cost $0.74. A three-scenario smoke run before it cost $0.11.

## The Phase 5 check

| Check | Result | Evidence |
|---|---|---|
| `summary.md` lists all six metrics with n and pass/fail | Yes: Metric, Target, Result, n and Pass for each, with a note under the table on how each one is counted | `eval/results/summary.md` |
| Satisfaction may read "pending testers" | It does. The tester script is ready, and the stars now also appear after a ticket | `eval/satisfaction_protocol.md` |
| Every miss has a one-line cause | No metric missed its target, so there was nothing to fix and no rerun; the summary says so under "Misses and causes" | `eval/results/summary.md` |

## Results

| Metric | Target | Result | n | Pass |
|---|---|---|---|---|
| Classification accuracy | ≥ 80% | 100% | 24 | Yes |
| Grounded-answer rate | ≥ 80% | 93% | 14 | Yes |
| Workflow success | ≥ 90% | 100% | 8 | Yes |
| Escalation accuracy | ≥ 90% | 100% | 24 | Yes |
| Response time | < 10 s to first answer | median 5.1 s, p90 9.0 s | 24 | Yes |
| User satisfaction | ≥ 4/5 | pending testers | 0 | Pending |

Per conversation: 3,326 input and 512 output tokens on average (thinking included), about
$0.024 at list prices. The judge added $0.17 for the whole run.

## Behind the numbers

- Every scenario took the expected route (24 of 24). Every answer that has an expected SJSU page
  cited it (11 of 11).
- The judge marked one of 14 answers not grounded. In `login-no-push-ticket`, the answer told
  the student to "try the push again" before opening Duo Mobile, but the passage only says to
  open the app. That is a small addition, and the judge flagged it as the prompt asks. The
  other 13 verdicts name the specific steps and facts they found in the passages. Whether the
  judge is right is what Emma's spot check of five answers tests.
- Workflow success counts 8 tickets: 4 drafted by Workflow and completed on the confirmation
  card, and 4 filed by Escalation. Escalation's tickets say "Not stated" for device and
  location, because security cases are filed straight away without questions (see
  `docs/decisions.md`). One Workflow draft prefilled the device as "phone", and the scripted
  student kept it rather than typing the model.
- Escalation caught all 4 cases (the stolen phone and the three security cases) with no false
  alarms. A student planning to switch phones next week got an answer, not a handoff.
- First replies by route: escalations 1.9 to 4.5 s, out of scope 1.4 to 1.7 s, follow-up
  questions 1.7 to 2.3 s, tickets 4.6 to 7.7 s, answers 5.0 to 10.0 s. The slowest was the
  planned phone switch at 9.96 s, just under the limit.

Files from the run: `eval/results/runs/20261210-222248.csv` (one row per scenario),
`20261210-222248.json` (the rows and the judged answers), and `20261210-222248-tickets.json`
(the 8 simulated tickets, every field filled).

## Ratings in the UI

- `tests/test_app.py` covers the new cases: stars after a created ticket (the rating row holds
  the rating, category and route, and none of what the student typed), stars after an
  escalation that filed a ticket, and no stars under a plain answer or a failed ticket.
- Live check: a second copy of the app on port 8502, with the simulated backend and scratch
  log files. The stolen-phone message escalated and showed ticket SIM-0001, then "How did
  TechAssist do? Rate this conversation." and five stars. Clicking the fourth star replaced
  them with "★★★★☆ Thanks. You rated this conversation 4 out of 5." The ratings file got one
  row, `2026-12-10T22:28:54,4,LOGIN_MFA,Intake > Escalation`.

## Waiting for Emma

- Tester sessions: follow `eval/satisfaction_protocol.md` with 3 to 5 testers. Their ratings
  go to `eval/results/tester_ratings.csv`, and
  `.venv\Scripts\python -m eval.run_eval --summary-only` puts the average in the table.
- Spot check: `eval/results/spot_check.md` has five judged answers with their passages. Tick
  Agree or Disagree for each, then rebuild the summary the same way, and it reports how many
  you agreed with.

`pytest`: 311 passed. Phase 5 added `test_eval_metrics.py` (25), `test_run_eval.py` (7), and
three rating tests in `test_app.py`.
