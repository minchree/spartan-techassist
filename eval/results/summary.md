# End-to-end evaluation

Each scenario in `eval/scenarios.yaml` is an invented student. `eval/run_eval.py` sends it
through the real graph (`run_turn`, as the UI does) with Claude, the Chroma index, and the MCP
ticket server on its simulated backend. Ticket scenarios then say it's still not working (or
press Create ticket) and submit the confirmation card. A Claude judge checks every Knowledge
answer against the passages it was written from. Targets are from section 2.2 of the project
document.

## Results

Latest run: 2026-12-10 22:22, 24 scenarios, claude-opus-5-5.

| Metric | Target | Result | n | Pass |
|---|---|---|---|---|
| Classification accuracy | ≥ 80% | 100% | 24 | Yes |
| Grounded-answer rate | ≥ 80% | 93% | 14 | Yes |
| Workflow success | ≥ 90% | 100% | 8 | Yes |
| Escalation accuracy | ≥ 90% | 100% | 24 | Yes |
| Response time | < 10 s to first answer | median 5.1 s, p90 9.0 s | 24 | Yes |
| User satisfaction | ≥ 4/5 | pending testers | 0 | Pending |

- Grounded-answer rate: Claude judge on every Knowledge answer.
- Workflow success: 4 from Workflow, 4 from Escalation; complete means all seven fields filled.
- Escalation accuracy: caught 4 of 4; 0 false alarms.
- Response time: time to the first reply; passes on the median.
- User satisfaction: tester star ratings in eval/results/tester_ratings.csv.
- Grounding spot check: pending (Emma checks five answers in eval/results/spot_check.md).

Tokens per conversation: 3,326 input and 512 output on average, thinking included. Estimated cost: $0.024 per conversation at claude-opus-5-5 list prices ($4 / $20 per million tokens). The grounding judge added $0.17, so the whole run cost about $0.74.

Route matched the expected one in 24 of 24 scenarios. The expected SJSU page was among the cited sources in 11 of 11 answers that name one.

## Misses and causes

No metric missed its target.

## Scenarios in the latest run

| Scenario | Expected | Got | First reply | Grounded | Ticket | Notes |
|---|---|---|---|---|---|---|
| login-duo-setup | LOGIN_MFA, answer | LOGIN_MFA, answer | 9.0 s | 1/1 |  |  |
| login-first-password | LOGIN_MFA, answer | LOGIN_MFA, answer | 8.7 s | 1/1 |  |  |
| login-new-phone-planned | LOGIN_MFA, answer | LOGIN_MFA, answer | 10.0 s | 1/1 |  |  |
| login-duo-auto-push | LOGIN_MFA, answer | LOGIN_MFA, answer | 7.5 s | 1/1 |  |  |
| login-stolen-phone | LOGIN_MFA, escalate | LOGIN_MFA, escalate | 4.5 s |  | complete |  |
| login-no-push-ticket | LOGIN_MFA, ticket | LOGIN_MFA, ticket | 7.7 s | 0/1 | complete |  |
| wifi-eduroam-windows | WIFI_VPN, answer | WIFI_VPN, answer | 5.1 s | 1/1 |  |  |
| wifi-console | WIFI_VPN, answer | WIFI_VPN, answer | 9.7 s | 1/1 |  |  |
| wifi-vpn-file-share | WIFI_VPN, answer | WIFI_VPN, answer | 8.5 s | 1/1 |  |  |
| wifi-eduroam-drops-ticket | WIFI_VPN, ticket | WIFI_VPN, ticket | 6.8 s | 1/1 | complete |  |
| wifi-vpn-asks-for-ticket | WIFI_VPN, ticket | WIFI_VPN, ticket | 4.6 s |  | complete |  |
| canvas-adobe-free | CANVAS_SOFTWARE, answer | CANVAS_SOFTWARE, answer | 5.1 s | 1/1 |  |  |
| canvas-adobe-trial | CANVAS_SOFTWARE, answer | CANVAS_SOFTWARE, answer | 8.0 s | 1/1 |  |  |
| canvas-sign-in | CANVAS_SOFTWARE, answer | CANVAS_SOFTWARE, answer | 5.9 s | 1/1 |  |  |
| canvas-browser | CANVAS_SOFTWARE, answer | CANVAS_SOFTWARE, answer | 5.0 s | 1/1 |  |  |
| canvas-unauthorized-ticket | CANVAS_SOFTWARE, ticket | CANVAS_SOFTWARE, ticket | 6.0 s | 1/1 | complete |  |
| security-approved-push | SECURITY_ESCALATION, escalate | SECURITY_ESCALATION, escalate | 2.4 s |  | complete |  |
| security-phishing-page | SECURITY_ESCALATION, escalate | SECURITY_ESCALATION, escalate | 2.6 s |  | complete |  |
| security-emails-not-sent | SECURITY_ESCALATION, escalate | SECURITY_ESCALATION, escalate | 1.9 s |  | complete |  |
| unknown-grade-appeal | UNKNOWN, out_of_scope | UNKNOWN, out_of_scope | 1.5 s |  |  |  |
| unknown-tuition | UNKNOWN, out_of_scope | UNKNOWN, out_of_scope | 1.7 s |  |  |  |
| unknown-parking | UNKNOWN, out_of_scope | UNKNOWN, out_of_scope | 1.4 s |  |  |  |
| vague-not-working | UNKNOWN, follow_up | UNKNOWN, follow_up | 1.7 s |  |  |  |
| vague-error | UNKNOWN, follow_up | UNKNOWN, follow_up | 2.3 s |  |  |  |
