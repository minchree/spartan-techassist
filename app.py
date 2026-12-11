"""Streamlit UI for Spartan TechAssist: the student-facing chat that shows every agent's work.

Every typed message runs the LangGraph pipeline through `run_turn` (techassist/graph.py):
Intake redacts and classifies, then Knowledge answers from official SJSU pages, or the graph
asks one follow-up question, declines politely, or hands off to a person. The buttons under
an answer go straight to the node they name. Create ticket shows a draft to check and complete;
Submit ticket files it through the MCP ticket server and shows the ticket card. The sidebar
shows the route the last request took (current node in SJSU blue) and the MCP tools found.
Run: .venv\\Scripts\\python -m streamlit run app.py
"""

from __future__ import annotations

import html
import logging
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

from techassist import mcp_client, ratings
from techassist.agents import replies
from techassist.config import load_settings
from techassist.privacy import redact
from techassist.rag import ingest
from techassist.rag import retrieve as rag
from techassist.state import CATEGORY_LABELS
from techassist.tickets import EDIT_LABELS, FIELD_LABELS, REQUIRED_EDITS
from techassist.turnlog import log_turn

ROOT = Path(__file__).resolve().parent
MARK_SVG = (ROOT / "assets" / "mark.svg").read_text(encoding="utf-8")
log = logging.getLogger("techassist")

TITLE = "Spartan TechAssist"
DESCRIPTION = (
    "First-line help with SJSU login and Duo, Wi-Fi and VPN, and Canvas and software. "
    "Answers come from official SJSU IT pages."
)
PRIVACY_NOTICE = (
    "Don't type passwords, Duo codes, or your SJSU ID. "
    "TechAssist removes anything that looks like one before it is used."
)
WELCOME = (
    "Hi, I can help with three kinds of problems: signing in with SJSUOne and Duo, "
    "connecting to eduroam Wi-Fi or the SJSU VPN, and getting into Canvas or licensed "
    "software like Adobe. Describe what's happening, or start with an example."
)
# One example per in-scope category; the key doubles as the button key suffix.
EXAMPLES = {
    "LOGIN_MFA": "Duo is not sending me a code.",
    "WIFI_VPN": "I can't connect to the SJSU VPN off campus.",
    "CANVAS_SOFTWARE": "Adobe says I don't have access.",
}
AVATARS = {"user": ":material/person:", "assistant": ":material/support_agent:"}

ACTION_LABELS = {
    "fixed": "That fixed it",
    "try_again": "Try again",
    "create_ticket": "Create ticket",
    "submit_ticket": "Submit ticket",
}
# The buttons under the latest reply of each kind; the first one is the primary action.
ACTION_ROWS = {
    "answer": ("fixed", "try_again", "create_ticket"),
    "no_source": ("create_ticket", "try_again"),
    "ticket_failed": ("submit_ticket",),  # the draft is kept, so this retries it
}
# Replies that carry a category badge (a follow-up question has no settled category yet).
BADGED = ("answer", "no_source", "out_of_scope", "escalation", "ticket_draft",
          "ticket_created", "ticket_failed")
PLACEHOLDERS = {
    "device": "For example, Windows 11 laptop",
    "location": "For example, off campus on home Wi-Fi",
    "error_message": "Copy the exact text, if there is one",
    "steps_tried": "What you already tried",
}
CANCELLED = "Okay, I didn't send it, so no ticket was created. Ask another question any time."
REDACTED_AS = {"password": "a password", "Duo code": "a Duo code", "SJSU ID": "an SJSU ID"}


@st.cache_resource(show_spinner=False)  # main() shows its own message
def get_graph():
    """One compiled graph per server process; each browser session is its own thread.

    Opening the index and loading the embedding model take about two seconds, so the first
    page load does it here instead of the first student's question. A new server (Streamlit
    Community Cloud) has no data/chroma, so that first load also builds the index from the
    committed page text in data/raw.

    The graph is imported here, not at the top: loading the Anthropic SDK and LangGraph takes
    about ten seconds, and at the top of the script it left the first page blank that long.
    """
    from techassist.graph import build_graph

    graph = build_graph()
    settings = load_settings()
    try:
        built = ingest.ensure_index(settings.chroma_path, settings.chroma_collection)
        if built:
            log.warning("Built the knowledge base: %d chunks", sum(built.values()))
        rag.retrieve("warm up", k=1)
    except Exception:  # Knowledge explains a missing index when it is asked
        log.warning("Knowledge base not ready")
    return graph


# --- Session ---------------------------------------------------------------------------


def queue_question(text: str) -> None:
    # Button callbacks run before the script reruns, so the question is handled in the
    # same pass as a typed one.
    st.session_state.pending = {"message": text}


def queue_action(action: str) -> None:
    st.session_state.pending = {"action": action}


def cancel_draft(index: int) -> None:
    messages = st.session_state.messages
    draft = messages[index]
    draft["cancelled"] = True
    messages.append({"role": "user", "content": "Cancel", "action": "cancel"})
    messages.append({"role": "assistant", "content": CANCELLED, "kind": "ticket_cancelled",
                     "category": draft.get("category"), "route_trace": draft.get("route_trace", []),
                     "sources": []})


def check_status(index: int) -> None:
    """Check status: ask the MCP get_ticket_status tool, outside the graph (read-only)."""
    message = st.session_state.messages[index]
    ticket = message["ticket"]
    try:
        found = mcp_client.ticket_status(ticket["id"])
    except mcp_client.TicketError as error:
        message["status_note"] = f"Couldn't check the status: {error}"
        return
    ticket["status"] = found.status
    message["status_note"] = f"Status checked at {datetime.now():%H:%M}: {found.status}."


def ticket_tools() -> tuple[list[str], str | None]:
    """The tools the MCP server listed, or why it isn't running.

    mcp_client keeps one server per process (and restarts it if it stopped), so this is
    cheap on every rerun; st.cache_resource would also cache a failure.
    """
    try:
        return mcp_client.tool_names(), None
    except mcp_client.TicketError as error:
        return [], str(error)


def new_conversation() -> None:
    st.session_state.messages = []
    st.session_state.thread_id = uuid.uuid4().hex
    st.session_state.pop("pending", None)


def save_rating(index: int) -> None:
    choice = st.session_state.get(f"rating-{index}")
    if choice is None:
        return
    message = st.session_state.messages[index]
    message["rated"] = choice + 1  # st.feedback("stars") returns 0-4
    try:
        ratings.record_rating(load_settings(), message["rated"], message.get("category"),
                              message.get("route_trace", []))
    except (OSError, ratings.RatingsError) as error:  # neither message holds a secret
        log.warning("Could not save the rating: %s", error)


def run_request(message: str | None, action: str | None, settings,
                edits: dict | None = None) -> dict:
    """Run one turn through the graph and turn the result into a chat message."""
    from techassist.graph import run_turn  # already loaded by get_graph()

    try:
        turn = run_turn(get_graph(), st.session_state.thread_id, message=message, action=action,
                        ticket_edits=edits)
    except Exception:  # never show a stack trace to a student
        log.exception("TechAssist turn failed")
        text = replies.unavailable("Something went wrong on TechAssist's side.")
        return {"role": "assistant", "content": text, "kind": "unavailable",
                "route_trace": ["Unavailable"], "sources": []}
    state = turn.state
    try:
        log_turn(settings.latency_log_path, state, turn.seconds)
    except OSError:
        log.warning("Could not write the latency log")
    reply = state.get("reply") or {}
    return {
        "role": "assistant",
        "content": reply.get("text", ""),
        "kind": reply.get("kind", ""),
        "category": state.get("category"),
        "confidence": state.get("confidence"),
        "risk_flags": state.get("risk_flags") or [],
        "sources": state.get("sources") or [],
        "top_score": state.get("top_score"),
        "route_trace": state.get("route_trace") or [],
        "seconds": turn.seconds,
        "model_calls": len(state.get("llm_calls") or []),
        "ticket_draft": state.get("ticket_draft"),
        "ticket": state.get("ticket"),
        "ticket_error": state.get("ticket_error"),
        "handoff_summary": state.get("handoff_summary"),
    }


# --- Rendering ---------------------------------------------------------------------------

# App-screen type: a 28px title, small grey sidebar labels that still clear 4.5:1 contrast,
# and the wireframe's trace chips, sources card and score bar. SJSU blue (#0055a2) marks
# grounding data only: source links, the match bar, and the current node in the trace.
STYLE = """<style>
h1 { font-size: 1.75rem !important; font-weight: 700 !important; letter-spacing: -0.01em; }
.ta-label { font-size: 13px; color: #5f6368; margin: 14px 0 2px; }
.ta-value { font-size: 14px; color: #111111; }
.ta-trace { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; font-size: 12px; margin-top: 4px; }
.ta-node { padding: 3px 7px; border: 1px solid #e5e7eb; border-radius: 4px; background: #ffffff; color: #111111; }
.ta-node.now { border-color: #0055a2; color: #0055a2; font-weight: 500; }
.ta-arrow { color: #5f6368; }
.ta-card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 12px 14px; background: #ffffff; font-size: 13px; margin: 4px 0 8px; }
.ta-head { font-size: 14px; font-weight: 600; margin-bottom: 6px; display: flex; gap: 8px; align-items: center; }
.ta-chip { font-size: 11px; font-weight: 400; padding: 2px 6px; border-radius: 4px; background: #f3f4f6; color: #3c4043; }
.ta-src { display: grid; grid-template-columns: 1fr 160px; gap: 14px; padding: 8px 0; border-top: 1px solid #efefef; }
.ta-head + .ta-src { border-top: 0; }
.ta-src a { color: #0055a2; text-decoration: none; font-weight: 500; }
.ta-src a:hover { text-decoration: underline; }
.ta-cite { color: #5f6368; }
.ta-url { font-size: 11.5px; color: #5f6368; overflow-wrap: anywhere; }
.ta-snip { font-size: 12.5px; color: #3c4043; margin-top: 2px; line-height: 1.45; }
.ta-score { font-size: 11.5px; color: #5f6368; }
.ta-bar { position: relative; height: 8px; background: #f3f4f6; border-radius: 4px; margin: 5px 0 3px; }
.ta-bar span { position: absolute; left: 0; top: 0; bottom: 0; background: #0055a2; border-radius: 4px; }
.ta-bar i { position: absolute; top: -3px; bottom: -3px; width: 2px; background: #111111; }
.ta-also { font-size: 12px; color: #5f6368; padding-top: 8px; border-top: 1px solid #efefef; }
.ta-head a { color: #0055a2; text-decoration: none; }
.ta-head a:hover { text-decoration: underline; }
.ta-fields { width: 100%; border-collapse: collapse; font-size: 13px; }
.ta-fields td { padding: 5px 12px 5px 0; border-top: 1px solid #efefef; vertical-align: top; color: #111111; }
.ta-fields td:first-child { color: #5f6368; width: 190px; }
.ta-fields tr:first-child td { border-top: 0; }
.ta-value.lines div + div { margin-top: 2px; }
@media (max-width: 640px) { .ta-src { grid-template-columns: 1fr; gap: 4px; } .ta-fields td:first-child { width: 120px; } }
</style>"""


def sidebar_item(label: str, value: str) -> None:
    st.markdown(
        f'<div class="ta-label">{html.escape(label)}</div>'
        f'<div class="ta-value">{html.escape(value)}</div>',
        unsafe_allow_html=True,
    )


def trace_html(trace: list[str]) -> str:
    if not trace:
        return '<div class="ta-value">No request yet</div>'
    nodes = [
        f'<span class="ta-node{" now" if i == len(trace) - 1 else ""}">{html.escape(step)}</span>'
        for i, step in enumerate(trace)
    ]
    return '<div class="ta-trace">' + '<span class="ta-arrow">→</span>'.join(nodes) + "</div>"


def _link(source: dict) -> str:
    title = html.escape(source["title"])
    url = source["url"]
    if not url.startswith("https://"):  # only ever link to the indexed https pages
        return title
    return f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">{title}</a>'


def group_by_page(sources: list[dict]) -> list[dict]:
    """One entry per page, in retrieval order, carrying every passage number from that page.

    Sources arrive best-first, so each page keeps the score and snippet of its best passage.
    """
    pages: dict[str, dict] = {}
    for source in sources:
        if source["url"] in pages:
            pages[source["url"]]["numbers"].append(source["n"])
        else:
            pages[source["url"]] = {**source, "numbers": [source["n"]]}
    return list(pages.values())


def _cites(page: dict) -> str:
    return " ".join(f"[{n}]" for n in page["numbers"])


def source_html(source: dict, cutoff: float) -> str:
    short_url = source["url"].split("://", 1)[-1].removeprefix("www.")
    score = source.get("score")
    meter = ""
    if score is not None:
        meter = (
            f'<div><div class="ta-score">Match {score:.2f}</div>'
            f'<div class="ta-bar"><span style="width:{max(0.0, min(score, 1.0)) * 100:.0f}%"></span>'
            f'<i style="left:{cutoff * 100:.0f}%"></i></div>'
            f'<div class="ta-score">Cutoff {cutoff:.2f}</div></div>'
        )
    return (
        f'<div class="ta-src"><div><span class="ta-cite">{_cites(source)}</span> {_link(source)}'
        f'<div class="ta-url">{html.escape(short_url)}</div>'
        f'<div class="ta-snip">{html.escape(source["snippet"])}</div></div>{meter}</div>'
    )


def sources_html(sources: list[dict], cutoff: float) -> str:
    """The sources card: each cited page in full, other pages the search found on one line."""
    cited = [s for s in sources if s.get("cited")]
    shown = group_by_page(cited or sources)
    shown_urls = {page["url"] for page in shown}
    others = group_by_page([s for s in sources if s["url"] not in shown_urls])
    pages = len(shown)
    head = (
        f'<div class="ta-card"><div class="ta-head">Sources <span class="ta-chip">{pages} '
        f'official SJSU page{"" if pages == 1 else "s"}</span></div>'
    )
    body = "".join(source_html(s, cutoff) for s in shown)
    tail = ""
    if others:
        listed = " · ".join(
            f'{_cites(s)} {_link(s)}' + (f' ({s["score"]:.2f})' if s.get("score") is not None else "")
            for s in others
        )
        tail = f'<div class="ta-also">Also found, not cited: {listed}</div>'
    return head + body + tail + "</div>"


def redaction_notice(kinds: list[str], where: str = "your message") -> str:
    items = [REDACTED_AS.get(k, k) for k in kinds]
    joined = items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]
    return f"I removed {joined} from {where} before using it."


def fields_html(rows: list[tuple[str, str]]) -> str:
    cells = "".join(
        f"<tr><td>{html.escape(label)}</td><td>{html.escape(value)}</td></tr>"
        for label, value in rows
    )
    return f'<table class="ta-fields">{cells}</table>'


def ticket_card_html(ticket: dict) -> str:
    """The ticket card: ID (linked to the GitHub issue), status and backend chips, then the
    seven fields. Only ever built from a ticket the MCP tool returned."""
    shown = html.escape(ticket["display_id"])
    url = ticket.get("url") or ""
    if url.startswith("https://"):
        shown = f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">{shown}</a>'
    backend = "GitHub" if ticket["backend"] == "github" else "SIMULATED"
    fields = ticket["fields"]
    rows = [(label, str(fields[key])) for key, label in FIELD_LABELS.items()]
    return (
        f'<div class="ta-card"><div class="ta-head">Ticket {shown} created'
        f'<span class="ta-chip">{html.escape(ticket["status"].capitalize())}</span>'
        f'<span class="ta-chip">{backend}</span></div>{fields_html(rows)}</div>'
    )


def render_user(message: dict) -> None:
    with st.chat_message("user", avatar=AVATARS["user"]):
        st.markdown(message["content"])
        if message.get("redactions"):
            where = "your ticket" if message.get("action") == "submit_ticket" else "your message"
            st.caption(f":material/visibility_off: {redaction_notice(message['redactions'], where)}")


def render_actions(index: int, message: dict) -> None:
    actions = ACTION_ROWS.get(message.get("kind", ""))
    if not actions:
        return
    with st.container(horizontal=True):
        for position, action in enumerate(actions):
            st.button(
                ACTION_LABELS[action],
                key=f"{action}-{index}",
                type="primary" if position == 0 else "secondary",
                on_click=queue_action,
                args=(action,),
            )


def render_rating(index: int, message: dict, ask: bool = False) -> None:
    """1-5 stars after a resolved answer or a created ticket, saved without message text.

    `ask` adds a line asking for the rating, for replies that don't ask for it themselves."""
    rated = message.get("rated")
    if rated:
        # Once rated, a fixed record replaces the widget: one rating per message.
        # (Disabling st.feedback instead clears its stars in Streamlit 1.68.)
        stars = "★" * rated + "☆" * (5 - rated)
        st.caption(f"{stars}  Thanks. You rated this conversation {rated} out of 5.")
        return
    if ask:
        st.caption("How did TechAssist do? Rate this conversation.")
    st.feedback("stars", key=f"rating-{index}", on_change=save_rating, args=(index,))


@st.fragment
def render_draft(index: int, message: dict) -> None:
    """The confirmation card: the drafted fields to check, and four the student completes.

    Submit stays disabled while a required field is empty. The fields commit 250 ms after
    typing stops (live=True), and this fragment reruns alone, so the button follows the
    typing without redrawing the chat. Workflow checks the fields again on submit.
    """
    draft = message["ticket_draft"]
    with st.container(border=True):
        st.markdown("**Check your ticket before it's sent**")
        rows = [("Title", draft["title"]), ("Issue category", draft["category"]),
                ("Student description", draft["description"]), ("Priority", draft["priority"]),
                ("Recommended next step", draft["next_step"])]
        st.markdown(fields_html(rows), unsafe_allow_html=True)
        values = {}
        # One row of columns per pair, so Tab moves across a row before going down.
        for pair in (("device", "location"), ("error_message", "steps_tried")):
            for column, key in zip(st.columns(2), pair):
                values[key] = column.text_input(
                    EDIT_LABELS[key], value=draft.get(key) or "", key=f"draft-{index}-{key}",
                    placeholder=PLACEHOLDERS[key], live=True,
                ) or ""
        missing = [key for key in REQUIRED_EDITS if not values[key].strip()]
        if missing:
            names = [EDIT_LABELS[k] for k in missing]
            joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
            st.caption(f"Fill in {joined} to submit.")
        with st.container(horizontal=True):
            submit = st.button("Submit ticket", type="primary", key=f"submit-{index}",
                               disabled=bool(missing))
            cancel = st.button("Cancel", key=f"cancel-{index}")
    # Both buttons change the whole conversation, so they rerun the app, not just this card.
    if submit and not missing:
        st.session_state.pending = {"action": "submit_ticket", "edits": values}
        st.rerun()
    if cancel:
        cancel_draft(index)
        st.rerun()


def render_status(index: int, message: dict) -> None:
    st.button("Check status", key=f"status-{index}", type="tertiary",
              icon=":material/refresh:", on_click=check_status, args=(index,))
    if message.get("status_note"):
        st.caption(message["status_note"])


def render_assistant(index: int, message: dict, cutoff: float, latest: bool) -> None:
    kind = message.get("kind")
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        category = message.get("category")
        if kind in BADGED and category in CATEGORY_LABELS:
            st.badge(CATEGORY_LABELS[category], color="gray")
        if kind == "ticket_created" and message.get("ticket"):
            st.markdown(ticket_card_html(message["ticket"]), unsafe_allow_html=True)
        if kind == "ticket_failed":
            with st.container(border=True):
                st.markdown(message["content"])
                st.caption(f"Reason: {message.get('ticket_error') or 'unknown'}")
        else:
            st.markdown(message["content"])
        if message.get("sources"):
            st.markdown(sources_html(message["sources"], cutoff), unsafe_allow_html=True)
        if kind == "escalation":
            if message.get("ticket"):
                st.markdown(ticket_card_html(message["ticket"]), unsafe_allow_html=True)
            elif message.get("ticket_error"):
                st.caption(f"Ticket not created. Reason: {message['ticket_error']}")
        if kind in ("ticket_created", "escalation") and message.get("ticket"):
            render_status(index, message)
        if kind == "ticket_draft" and latest and message.get("ticket_draft"):
            render_draft(index, message)
        if latest:
            render_actions(index, message)
        if kind == "resolved":
            render_rating(index, message)  # the reply itself asks for the rating
        elif kind in ("ticket_created", "escalation") and message.get("ticket"):
            render_rating(index, message, ask=True)


def render_sidebar(settings) -> None:
    with st.sidebar:
        st.markdown(
            f"""<div style="display:flex;gap:10px;align-items:center;margin-bottom:4px">
            <div style="width:32px;height:32px;flex:none">{MARK_SVG}</div>
            <div><div style="font-weight:600;font-size:15px;line-height:1.2">{TITLE}</div>
            <div style="font-size:13px;color:#5f6368">SJSU IT help · class prototype</div></div></div>""",
            unsafe_allow_html=True,
        )
        for problem in settings.problems():
            st.warning(problem, icon=":material/key:")

        last = next(
            (m for m in reversed(st.session_state.messages) if m["role"] == "assistant"), None
        )
        st.markdown(
            '<div class="ta-label">Agent trace</div>'
            + trace_html(last["route_trace"] if last else []),
            unsafe_allow_html=True,
        )
        if last and last.get("category") in CATEGORY_LABELS:
            category = last["category"]
            confidence = last.get("confidence")
            sidebar_item(
                "Category",
                f"{CATEGORY_LABELS[category]} ({category})"
                + (f", confidence {confidence:.2f}" if confidence is not None else ""),
            )
            top = last.get("top_score")
            cutoff = f"cutoff {settings.retrieval_min_score:.2f}"
            sidebar_item("Best match", f"{top:.2f}, {cutoff}" if top is not None
                         else f"No search this turn, {cutoff}")
            flags = [f.replace("_", " ") for f in last.get("risk_flags") or []]
            sidebar_item("Risk flags", ", ".join(flags) or "None")
        if last and last.get("seconds") is not None:
            calls = last.get("model_calls", 0)
            sidebar_item("Time to answer",
                         f"{last['seconds']:.1f} s, {calls} model call{'' if calls == 1 else 's'}")
        if last and last.get("handoff_summary"):
            summary = "".join(f"<div>{html.escape(line)}</div>"
                              for line in last["handoff_summary"].splitlines())
            st.markdown('<div class="ta-label">Handoff for IT staff</div>'
                        f'<div class="ta-value lines">{summary}</div>', unsafe_allow_html=True)
        tools, problem = ticket_tools()
        listed = "".join(f"<div>{html.escape(name)}</div>" for name in tools)
        st.markdown('<div class="ta-label">MCP tools found</div>'
                    f'<div class="ta-value lines">{listed or "None"}</div>', unsafe_allow_html=True)
        if problem:
            st.caption(problem)
        backend = "Simulated"
        if settings.ticket_backend == "github":
            backend = f"GitHub ({settings.github_tickets_repo or 'repo not set'})"
        sidebar_item("Ticket backend", backend)
        sidebar_item("Model", settings.anthropic_model)

        st.space("medium")
        st.button(
            "New conversation",
            key="new-conversation",
            on_click=new_conversation,
            icon=":material/refresh:",
            width="stretch",
        )


def main() -> None:
    st.set_page_config(page_title=TITLE, page_icon=":material/support_agent:")
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("thread_id", uuid.uuid4().hex)
    settings = load_settings()
    # Instant once cached. The first load after a server starts imports the graph, and on a new
    # server it also builds the knowledge base, so say so (st.spinner waits half a second).
    with st.spinner("Getting TechAssist ready. On a new server this takes about a minute.",
                    show_time=True):
        get_graph()

    # st.bottom pins the notice and the input to the window's foot wherever it is called.
    with st.bottom:
        st.markdown(f":material/lock: {PRIVACY_NOTICE}")
        typed = st.chat_input("Describe your problem…", key="chat-input")
    pending = st.session_state.pop("pending", None) or ({"message": typed} if typed else None)

    st.markdown(STYLE, unsafe_allow_html=True)
    render_sidebar(settings)

    st.title(TITLE)
    st.markdown(DESCRIPTION)

    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        st.markdown(WELCOME)
        if not st.session_state.messages and not pending:
            # A wrapping row, so each example shows its whole question at any width.
            with st.container(horizontal=True):
                for category, text in EXAMPLES.items():
                    st.button(text, key=f"example-{category}", on_click=queue_question,
                              args=(text,), wrap=True)

    messages = st.session_state.messages
    for index, message in enumerate(messages):
        if message["role"] == "user":
            render_user(message)
        else:
            latest = index == len(messages) - 1 and not pending
            render_assistant(index, message, settings.retrieval_min_score, latest)

    if not pending:
        return
    # Show the student's message (already cleaned) while the graph works, then rerun so the
    # sidebar and the action row reflect the new turn. The raw text is never stored.
    message, action, edits = pending.get("message"), pending.get("action"), pending.get("edits")
    if message is not None:
        cleaned = redact(message)
        user = {"role": "user", "content": cleaned.text, "redactions": cleaned.kinds}
    else:
        kinds = []
        for value in (edits or {}).values():
            kinds += [k for k in redact(value).kinds if k not in kinds]
        user = {"role": "user", "content": ACTION_LABELS.get(action, action), "action": action,
                "redactions": kinds}
    render_user(user)
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        with st.spinner("Working on it…", show_time=True):
            reply = run_request(message, action, settings, edits)
    st.session_state.messages = messages + [user, reply]
    st.rerun()


main()
