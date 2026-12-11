"""Streamlit UI for Spartan TechAssist: the student-facing chat that shows every agent's work.

Phase 1 shell. The responder is an echo stub that proves the UI works end to end; Phase 3
replaces it with the LangGraph pipeline (Intake -> Knowledge, then Workflow and Escalation).
Run: .venv\\Scripts\\python -m streamlit run app.py
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from techassist.config import load_settings

ROOT = Path(__file__).resolve().parent
MARK_SVG = (ROOT / "assets" / "mark.svg").read_text(encoding="utf-8")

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


def respond(question: str) -> dict:
    """Phase 1 stub: echo the question so the chat loop can be tested without a model."""
    return {
        "role": "assistant",
        "content": f"(UI shell, no agents yet) You asked: {question}",
        "route_trace": ["Echo stub"],
    }


def queue_question(text: str) -> None:
    # Button callbacks run before the script reruns, so the question is handled in the
    # same pass as a typed one.
    st.session_state.pending = text


def new_conversation() -> None:
    st.session_state.messages = []
    st.session_state.pop("pending", None)


# App-screen type: a 28px title (not landing-page size) and small grey sidebar labels that
# still clear 4.5:1 contrast. Everything else comes from .streamlit/config.toml.
STYLE = """<style>
h1 { font-size: 1.75rem !important; font-weight: 700 !important; letter-spacing: -0.01em; }
.ta-label { font-size: 13px; color: #5f6368; margin: 14px 0 2px; }
.ta-value { font-size: 14px; color: #111111; }
</style>"""


def sidebar_item(label: str, value: str) -> None:
    st.markdown(
        f'<div class="ta-label">{label}</div><div class="ta-value">{value}</div>',
        unsafe_allow_html=True,
    )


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
        sidebar_item("Agent trace", " → ".join(last["route_trace"]) if last else "No request yet")
        sidebar_item("MCP tools found", "Not connected yet (arrives in Phase 4)")
        sidebar_item(
            "Ticket backend", "GitHub" if settings.ticket_backend == "github" else "Simulated"
        )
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
    settings = load_settings()

    # Read the input first so this turn is in the history before the sidebar draws its trace.
    # st.bottom pins the notice and the input to the window's foot wherever it is called.
    with st.bottom:
        st.markdown(f":material/lock: {PRIVACY_NOTICE}")
        typed = st.chat_input("Describe your problem…", key="chat-input")

    question = st.session_state.pop("pending", None) or typed
    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        st.session_state.messages.append(respond(question))

    st.markdown(STYLE, unsafe_allow_html=True)
    render_sidebar(settings)

    st.title(TITLE)
    st.markdown(DESCRIPTION)

    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        st.markdown(WELCOME)
        if not st.session_state.messages:
            # A wrapping row, so each example shows its whole question at any width.
            with st.container(horizontal=True):
                for category, text in EXAMPLES.items():
                    st.button(
                        text,
                        key=f"example-{category}",
                        on_click=queue_question,
                        args=(text,),
                        wrap=True,
                    )

    for message in st.session_state.messages:
        with st.chat_message(message["role"], avatar=AVATARS[message["role"]]):
            st.markdown(message["content"])


main()
