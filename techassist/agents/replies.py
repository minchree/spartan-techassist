"""Fixed replies and the IT Service Desk contact, shared by every agent.

The contact facts below come from the indexed IT Service Desk page
(data/raw/it-services-support-it-service-desk.txt); tests/test_graph.py checks they are still
there, so TechAssist never states a number or rule that its sources don't.
"""

SERVICE_DESK = {
    "title": "IT Service Desk Help",
    "url": "https://www.sjsu.edu/it/services/support/it-service-desk/index.php",
    "phone": "(408) 924-1530",
}
DESK_LINK = f"[IT Service Desk]({SERVICE_DESK['url']})"

AREAS = (
    "signing in with SJSUOne and Duo, connecting to eduroam Wi-Fi or the SJSU VPN, and "
    "getting into Canvas or licensed software like Adobe"
)

OUT_OF_SCOPE = (
    "That's outside what I can help with. TechAssist covers three areas: " + AREAS + ". "
    f"For anything else, the {DESK_LINK} can point you to the right office "
    f"(phone {SERVICE_DESK['phone']})."
)

NO_SOURCE = (
    "No official SJSU page I can search confirms an answer to this, so I won't guess. "
    "You can create a ticket so IT staff can look at it, or contact the "
    f"{DESK_LINK} at {SERVICE_DESK['phone']}."
)

TRY_AGAIN = (
    "Let's try once more. Tell me one more detail: the exact error text you see, or the "
    "device you're using (for example, a Windows laptop or an iPhone)."
)

TICKET_DRAFT = (
    "Here's the ticket I'd file for IT staff. Check it, fill in anything missing, then press "
    "Submit ticket. Nothing is sent until you do."
)

TICKET_FAILED = (
    "Ticket not created. The ticket tool didn't confirm it, so there is no ticket number. "
    f"Contact the {DESK_LINK} instead: call {SERVICE_DESK['phone']}, or use their chat or video "
    "appointments. Your draft is kept, so you can also press Submit ticket to try again."
)

RESOLVED = "Glad that fixed it. How did TechAssist do? You can rate this conversation below."


def unavailable(reason: str) -> str:
    return (
        f"{reason} In the meantime, the {DESK_LINK} can help: {SERVICE_DESK['phone']}."
    )


MISSING_INDEX = unavailable(
    "The SJSU knowledge base isn't built on this computer yet (run "
    "`python -m techassist.rag.ingest build`)."
)
