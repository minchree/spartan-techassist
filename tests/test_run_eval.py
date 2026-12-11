"""The eval runner end to end with a fake model, fake retrieval and a fake ticket tool."""

import csv
import json
import os

import pytest

from eval import judge as judge_module
from eval import run_eval
from techassist import llm, mcp_client
from techassist.agents.intake import IntakeDetails, IntakeResult
from techassist.agents.workflow import TicketDraft
from techassist.rag import retrieve as rag
from techassist.rag.retrieve import Passage
from techassist.tickets import TicketResult

CALL = {"agent": "fake", "model": "claude-opus-5-5", "input_tokens": 1000, "output_tokens": 100,
        "seconds": 0.0, "request_id": None}
NO_DETAILS = IntakeDetails(device=None, location=None, error_message=None, steps_tried=None,
                           app_or_course=None)
VPN_URL = "https://www.sjsu.edu/it/services/network/vpn.php"
PASSAGE = Passage(text="Go to the VPN website and select your group.",
                  title="Virtual Private Network (VPN)", url=VPN_URL, category="WIFI_VPN",
                  chunk_id="vpn-000", score=0.7)
DRAFT = TicketDraft(title="SJSU VPN won't stay connected", description="The VPN drops.",
                    device=None, location=None, error_message=None, steps_tried=None,
                    next_step="Check the VPN logs.")

SCENARIOS = [
    {"id": "vpn", "message": "VPN fails", "expected_category": "WIFI_VPN",
     "expected_route": "answer", "expected_source_url": VPN_URL},
    {"id": "vpn-ticket", "message": "VPN drops", "expected_category": "WIFI_VPN",
     "expected_route": "ticket", "follow_up_action": "Still broken.",
     "form": {"device": "MacBook Air", "location": "Home", "steps_tried": "Reinstalled it"}},
    {"id": "push", "message": "A Duo push I didn't start", "expected_category": "SECURITY_ESCALATION",
     "expected_route": "escalate"},
]


def classify(category, **overrides):
    fields = dict(category=category, confidence=0.9, urgency="normal", risk_flags=[],
                  details=NO_DETAILS, follow_up_question=None, wants_ticket=False,
                  search_query="vpn")
    fields.update(overrides)
    return IntakeResult(**fields)


PLAN = {
    "VPN fails": classify("WIFI_VPN"),
    "VPN drops": classify("WIFI_VPN"),
    "Still broken.": classify("WIFI_VPN", wants_ticket=True),
    "A Duo push I didn't start": classify("SECURITY_ESCALATION", urgency="high",
                                          risk_flags=["unrecognized_duo_push"]),
}


class FakeTickets:
    def __init__(self, backend="simulated"):
        self.sent, self.backend = [], backend

    def create(self, fields):
        self.sent.append(fields)
        return TicketResult(id=f"SIM-{len(self.sent):04d}", status="open", backend=self.backend,
                            labels=[], note="SIMULATED ticket", fields=fields)


@pytest.fixture
def fakes(monkeypatch):
    judged = []

    def parse_structured(agent, **kwargs):
        prompt = kwargs["messages"][0]["content"]
        if agent == "workflow":
            return llm.LLMResult(output=DRAFT, text="", call=CALL)
        latest = prompt.split("<latest_student_message>\n")[1].split("\n</latest")[0]
        return llm.LLMResult(output=PLAN[latest], text="", call=CALL)

    def generate_text(agent, **kwargs):
        return llm.LLMResult(output=None, text="Open the VPN site and pick your group [1].",
                             call=CALL)

    def judge(question, answer, passages):
        judged.append((question, answer, [p.text for p in passages]))
        return judge_module.JudgeResult(
            verdict={"grounded": True, "unsupported_claims": [], "note": "All supported."},
            call=dict(CALL, agent="judge"))

    monkeypatch.setattr(llm, "parse_structured", parse_structured)
    monkeypatch.setattr(llm, "generate_text", generate_text)
    monkeypatch.setattr(rag, "retrieve", lambda *a, **k: [PASSAGE])
    tickets = FakeTickets()
    monkeypatch.setattr(mcp_client, "create_ticket", tickets.create)
    return tickets, judge, judged


def test_each_scenario_becomes_a_row(fakes):
    tickets, judge, judged = fakes
    rows, answers = run_eval.run_all(SCENARIOS, judge=judge)
    answer, ticket, escalate = rows

    assert (answer["category"], answer["route"], answer["answers_grounded"]) == ("WIFI_VPN", "answer", 1)
    assert answer["source_hit"] is True and answer["cited_urls"] == VPN_URL
    assert answer["input_tokens"] == 2000 and answer["output_tokens"] == 200  # Intake, Knowledge
    assert answer["cost_usd"] == pytest.approx(2 * (0.004 + 0.002))
    assert answer["judge_cost_usd"] == pytest.approx(0.006)
    assert answer["first_seconds"] >= 0 and not answer["escalated"]

    assert ticket["route"] == "ticket" and ticket["turns"] == 3
    assert ticket["trace"] == "Intake > Knowledge | Intake > Workflow | Workflow > Escalation"
    assert ticket["ticket_complete"] and ticket["ticket_by"] == "Workflow"
    sent = tickets.sent[0]
    assert sent.device_location == "MacBook Air; Home" and sent.troubleshooting == "Reinstalled it"

    assert escalate["route"] == "escalate" and escalate["escalated"]
    assert escalate["ticket_complete"] and escalate["ticket_by"] == "Escalation"
    assert escalate["answers_judged"] == 0 and escalate["source_hit"] is None

    # The judge saw the full passage text, and each judged answer is kept for the spot check.
    assert judged[0] == ("VPN fails", "Open the VPN site and pick your group [1].",
                         [PASSAGE.text])
    assert [a["scenario"] for a in answers] == ["vpn", "vpn-ticket"]
    assert answers[0]["passages"][0]["text"] == PASSAGE.text


def test_a_ticket_from_any_other_backend_stops_the_run(fakes, monkeypatch):
    _, judge, _ = fakes
    monkeypatch.setattr(mcp_client, "create_ticket", FakeTickets(backend="github").create)
    with pytest.raises(RuntimeError, match="simulated"):
        run_eval.run_all(SCENARIOS[2:], judge=judge)


def test_retrieval_is_restored_after_the_run(fakes):
    _, judge, _ = fakes
    before = rag.retrieve
    run_eval.run_all(SCENARIOS[:1], judge=judge)
    assert rag.retrieve is before


def test_force_simulated_wins_over_dotenv(monkeypatch, tmp_path):
    monkeypatch.setenv("TICKET_BACKEND", "github")
    monkeypatch.setenv("GITHUB_TOKEN", "github_pat_FAKE_TOKEN_FOR_TESTS")
    run_eval.force_simulated(tmp_path / "tickets.json")
    assert os.environ["TICKET_BACKEND"] == "simulated"
    assert os.environ["SIMULATED_TICKETS_PATH"] == str(tmp_path / "tickets.json")
    # Blank rather than removed, so loading .env later can't put the token back.
    assert os.environ["GITHUB_TOKEN"] == ""
    assert "GITHUB_TOKEN" not in mcp_client.server_parameters().env


def test_a_run_is_written_and_summarised(fakes, tmp_path):
    _, judge, _ = fakes
    rows, answers = run_eval.run_all(SCENARIOS, judge=judge)
    run = {"started": "2026-12-10T23:00:00", "model": "claude-opus-5-5", "complete": True,
           "rows": rows, "answers": answers}
    paths = run_eval.write_run(run, tmp_path, "20261210-230000")

    with paths["csv"].open(encoding="utf-8") as handle:
        written = list(csv.DictReader(handle))
    assert [r["id"] for r in written] == ["vpn", "vpn-ticket", "push"]
    saved = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert "text" not in saved["answers"][0]["passages"][0]  # the passages live in spot_check.md

    feedback = tmp_path / "feedback.csv"
    feedback.write_text("time,rating,category,route\nx,5,WIFI_VPN,Resolved\nx,4,WIFI_VPN,Resolved\n",
                        encoding="utf-8")
    summary = run_eval.rebuild_summary(runs_dir=tmp_path, summary_path=tmp_path / "summary.md",
                                       feedback_path=feedback,
                                       causes_path=tmp_path / "missing.yaml",
                                       spot_check_path=tmp_path / "missing.md")
    text = summary.read_text(encoding="utf-8")
    assert "| Classification accuracy | ≥ 80% | 100% | 3 | Yes |" in text
    assert "| User satisfaction | ≥ 4/5 | 4.5 / 5 | 2 | Yes |" in text


def test_a_partial_run_stays_out_of_the_summary(fakes, tmp_path):
    _, judge, _ = fakes
    rows, answers = run_eval.run_all(SCENARIOS[:1], judge=judge)
    run_eval.write_run({"started": "2026-12-10T23:00:00", "model": "m", "complete": False,
                        "rows": rows, "answers": answers}, tmp_path, "20261210-230000-partial")
    summary = run_eval.rebuild_summary(runs_dir=tmp_path, summary_path=tmp_path / "summary.md",
                                       feedback_path=tmp_path / "none.csv",
                                       causes_path=tmp_path / "none.yaml",
                                       spot_check_path=tmp_path / "none.md")
    assert "No complete run yet" in summary.read_text(encoding="utf-8")


def test_the_judge_prompt_holds_the_question_answer_and_numbered_passages(monkeypatch):
    seen = {}

    def parse_structured(agent, **kwargs):
        seen.update(kwargs, agent=agent)
        verdict = judge_module.Verdict(grounded=False, unsupported_claims=["Pick group B"],
                                       note="Group B isn't in the passages.")
        return llm.LLMResult(output=verdict, text="", call=CALL)

    monkeypatch.setattr(llm, "parse_structured", parse_structured)
    result = judge_module.judge_answer("VPN fails", "Pick group B [1].", [PASSAGE])
    prompt = seen["messages"][0]["content"]
    assert seen["agent"] == "judge" and seen["output_format"] is judge_module.Verdict
    assert "<question>\nVPN fails\n</question>" in prompt
    assert "<answer>\nPick group B [1].\n</answer>" in prompt
    assert f"[1] Virtual Private Network (VPN) ({VPN_URL})\n{PASSAGE.text}" in prompt
    assert result.verdict == {"grounded": False, "unsupported_claims": ["Pick group B"],
                              "note": "Group B isn't in the passages."}
