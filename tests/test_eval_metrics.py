"""The eval's pure parts: scenario checks, routes, ticket completeness, percentiles, cost,
the six metrics, the spot-check pick, and summary.md."""

import pytest

from eval import metrics as m
from techassist.rag.ingest import load_sources

KNOWN_URLS = {source["url"] for source in load_sources()}


def scenario(id="s1", category="WIFI_VPN", route="answer", **extra):
    return {"id": id, "message": "The VPN fails.", "expected_category": category,
            "expected_route": route, **extra}


# --- Scenarios ---------------------------------------------------------------------------


def test_the_shipped_scenarios_meet_the_spec():
    scenarios = m.load_scenarios()
    assert m.check_scenarios(scenarios, KNOWN_URLS) == []
    assert len(scenarios) >= 20


def test_check_scenarios_reports_each_problem():
    broken = [
        scenario("a"),
        scenario("a"),
        scenario("b", category="GRADES"),
        scenario("c", route="maybe"),
        scenario("d", expected_source_url="https://example.com/x"),
        scenario("e", route="ticket"),
        {"id": "f", "expected_category": "WIFI_VPN", "expected_route": "answer"},
    ]
    problems = "\n".join(m.check_scenarios(broken, KNOWN_URLS))
    for expected in (
        "duplicate id 'a'",
        "'b': unknown category GRADES",
        "'c': unknown route maybe",
        "'d': https://example.com/x is not an indexed source",
        "'e': a ticket scenario needs a form with device, location, steps_tried",
        "'f': no message",
        "LOGIN_MFA needs at least 4 scenarios (has 0)",
        "SECURITY_ESCALATION needs at least 3 scenarios (has 0)",
        "vague needs at least 2 scenarios (has 0)",
        "the set needs at least 20 scenarios (has 7)",
    ):
        assert expected in problems


def test_a_follow_up_route_counts_as_vague_and_unknown_needs_out_of_scope():
    assert m.group_of(scenario(category="UNKNOWN", route="follow_up")) == "vague"
    assert m.group_of(scenario(category="UNKNOWN", route="out_of_scope")) == "UNKNOWN"
    assert m.group_of(scenario(category="LOGIN_MFA", route="escalate")) == "LOGIN_MFA"


# --- Routes, forms, tickets --------------------------------------------------------------


@pytest.mark.parametrize("kind, route", [
    ("answer", "answer"),
    ("no_source", "no_source"),
    ("follow_up", "follow_up"),
    ("out_of_scope", "out_of_scope"),
    ("escalation", "escalate"),
    ("ticket_created", "ticket"),
    ("ticket_draft", "ticket_draft"),
    ("ticket_failed", "ticket_failed"),
    ("unavailable", "error"),
    (None, "none"),
])
def test_route_of_a_reply_kind(kind, route):
    assert m.route_of(kind) == route


def test_fill_form_keeps_the_draft_and_fills_only_empty_fields():
    draft = {"title": "x", "device": "Pixel 8", "location": "", "error_message": None,
             "steps_tried": ""}
    form = {"device": "iPhone 15", "location": "Student Union", "steps_tried": "Forgot the network"}
    assert m.fill_form(draft, form) == {
        "device": "Pixel 8", "location": "Student Union", "error_message": "",
        "steps_tried": "Forgot the network",
    }


def ticket(**fields):
    values = dict(title="t", category="WIFI_VPN", description="d", device_location="Pixel 8",
                  troubleshooting="Restarted", priority="Medium", next_step="n")
    values.update(fields)
    return {"id": "SIM-0001", "backend": "simulated", "fields": values}


def test_ticket_missing_names_each_empty_field():
    assert m.ticket_missing(ticket()) == []
    assert m.ticket_missing(ticket(device_location=" ", next_step="")) == [
        "device_location", "next_step"]
    assert m.ticket_missing(None) == ["ticket"]
    assert m.ticket_missing({"id": None, "fields": {}}) == ["ticket"]


# --- Percentile, cost, spot-check pick ----------------------------------------------------


def test_percentile_is_nearest_rank():
    values = [5, 1, 4, 2, 3, 10, 9, 8, 7, 6]
    assert m.percentile(values, 50) == 5
    assert m.percentile(values, 90) == 9
    assert m.percentile([7.5], 90) == 7.5
    assert m.percentile([], 90) is None


def test_cost_uses_the_price_per_million_tokens():
    assert m.cost_usd("claude-opus-5-5", 1_000_000, 0) == pytest.approx(4.0)
    assert m.cost_usd("claude-opus-5-5", 2_000, 500) == pytest.approx(0.008 + 0.010)
    assert m.cost_usd("claude-sonnet-5-5", 0, 1_000_000) == pytest.approx(10.0)
    # A model the table doesn't know (a refusal fallback, say) is priced like the default.
    assert m.cost_usd("some-new-model", 1_000_000, 0) == pytest.approx(4.0)


def test_pick_spread_takes_evenly_spaced_items():
    assert m.pick_spread(list(range(10)), 5) == [0, 2, 5, 7, 9]
    assert m.pick_spread([1, 2], 5) == [1, 2]
    assert m.pick_spread([], 5) == []


# --- The six metrics -----------------------------------------------------------------------


def row(id, **overrides):
    values = dict(
        id=id, expected_category="WIFI_VPN", category="WIFI_VPN", expected_route="answer",
        route="answer", first_seconds=5.0, answers_judged=1, answers_grounded=1,
        ticket_expected=False, ticket_complete=False, ticket_by="", escalate_expected=False,
        escalated=False, input_tokens=3000, output_tokens=600, cost_usd=0.024,
        judge_cost_usd=0.01, source_hit=True, error="",
    )
    values.update(overrides)
    return values


ROWS = [
    row("a"),
    row("b", category="LOGIN_MFA", answers_grounded=0, first_seconds=12.0),
    row("c", expected_category="SECURITY_ESCALATION", category="SECURITY_ESCALATION",
        expected_route="escalate", route="escalate", answers_judged=0, answers_grounded=0,
        ticket_expected=True, ticket_complete=True, ticket_by="Escalation",
        escalate_expected=True, escalated=True, first_seconds=3.0),
    row("d", expected_route="ticket", route="ticket", answers_judged=2, answers_grounded=2,
        ticket_expected=True, ticket_complete=False, ticket_by="Workflow", first_seconds=7.0),
    row("e", expected_category="UNKNOWN", category="UNKNOWN", expected_route="out_of_scope",
        route="escalate", answers_judged=0, answers_grounded=0, escalated=True,
        first_seconds=2.0),
]


def metric(metrics, name):
    return next(x for x in metrics if x["name"] == name)


def test_the_six_metrics_from_rows():
    metrics = m.compute_metrics(ROWS, ratings=[])
    assert [x["name"] for x in metrics] == list(m.TARGETS)

    classification = metric(metrics, "Classification accuracy")
    assert (classification["n"], classification["result"], classification["passed"]) == (5, "80%", True)

    grounded = metric(metrics, "Grounded-answer rate")  # 3 of 4 judged answers
    assert (grounded["n"], grounded["result"], grounded["passed"]) == (4, "75%", False)

    workflow = metric(metrics, "Workflow success")  # c complete, d missing a field
    assert (workflow["n"], workflow["result"], workflow["passed"]) == (2, "50%", False)
    assert "1 from Workflow, 1 from Escalation" in workflow["note"]

    escalation = metric(metrics, "Escalation accuracy")  # e is a false alarm
    assert (escalation["n"], escalation["result"], escalation["passed"]) == (5, "80%", False)
    assert "caught 1 of 1" in escalation["note"] and "1 false alarm" in escalation["note"]

    time = metric(metrics, "Response time")  # [2, 3, 5, 7, 12]
    assert (time["n"], time["result"], time["passed"]) == (5, "median 5.0 s, p90 12.0 s", True)

    satisfaction = metric(metrics, "User satisfaction")
    assert (satisfaction["n"], satisfaction["result"], satisfaction["passed"]) == (
        0, "pending testers", None)


def test_satisfaction_comes_from_tester_ratings():
    passed = metric(m.compute_metrics([row("a")], ratings=[5, 4, 3, 4]), "User satisfaction")
    assert (passed["n"], passed["result"], passed["passed"]) == (4, "4.0 / 5", True)
    missed = metric(m.compute_metrics([row("a")], ratings=[3, 4]), "User satisfaction")
    assert missed["passed"] is False


def test_an_empty_denominator_is_not_a_pass():
    grounded = metric(m.compute_metrics([row("a", answers_judged=0, answers_grounded=0)], []),
                      "Grounded-answer rate")
    assert (grounded["n"], grounded["result"], grounded["passed"]) == (0, "no answers", None)


# --- summary.md ----------------------------------------------------------------------------


def run(rows, started="2026-12-10T23:00:00", complete=True):
    return {"started": started, "model": "claude-opus-5-5", "complete": complete, "rows": rows}


def test_summary_with_one_run():
    text = m.render_summary([run(ROWS)], ratings=[], causes={})
    assert "| Metric | Target | Result | n | Pass |" in text
    assert "| Classification accuracy | ≥ 80% | 80% | 5 | Yes |" in text
    assert "| Grounded-answer rate | ≥ 80% | 75% | 4 | No |" in text
    assert "| User satisfaction | ≥ 4/5 | pending testers | 0 | Pending |" in text
    assert "Before and after" not in text
    assert "- Grounded-answer rate: 75% in the latest run. Cause not yet written." in text
    assert "$0.024 per conversation" in text
    assert "| e | UNKNOWN, out_of_scope | UNKNOWN, escalate |" in text


def test_summary_keeps_before_and_after_with_the_causes():
    fixed = [dict(r, answers_grounded=r["answers_judged"]) for r in ROWS]
    causes = {"Grounded-answer rate": {
        "cause": "Knowledge named menus the pages don't give.",
        "fix": "The prompt now asks for the page's own wording."}}
    partial = run(ROWS[:1], started="2026-12-11T00:05:00", complete=False)
    text = m.render_summary(
        [run(fixed, started="2026-12-11T00:10:00"), partial, run(ROWS)], ratings=[], causes=causes)
    assert "## Before and after" in text
    assert "| Grounded-answer rate | ≥ 80% | 75% | 100% |" in text
    assert ("- Grounded-answer rate: 75% in the Before run. Knowledge named menus the pages "
            "don't give. Fix: The prompt now asks for the page's own wording.") in text
    assert "2026-12-11 00:05" not in text  # a partial run never reaches the summary
    assert text.index("| Grounded-answer rate | ≥ 80% | 100% |") < text.index("## Before and after")


def test_spot_check_shows_passage_text_verbatim_not_as_markdown():
    answer = {"scenario": "duo", "question": "How do I set up Duo?", "answer": "Install it [1].",
              "verdict": {"grounded": True, "unsupported_claims": [], "note": "Supported."},
              "passages": [{"n": 1, "title": "Duo", "url": "https://www.sjsu.edu/duo",
                            "text": "## Set Up Duo\n\nInstall the app."}]}
    text = m.render_spot_check([answer], "2026-12-10T22:22:48", "claude-opus-5-5")
    assert "```text\n## Set Up Duo\n\nInstall the app.\n```" in text
    assert "\n## 1. duo\n" in text and "Your verdict: [ ] Agree  [ ] Disagree" in text


def test_summary_without_complete_runs_says_so():
    assert "No complete run yet" in m.render_summary([run(ROWS, complete=False)], [], {})
