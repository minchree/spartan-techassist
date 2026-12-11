"""Tests for the pure parts of ingest: slugs, chunking and redirect detection."""

import re

import pytest

from techassist.rag.ingest import (
    SERVICE_DESK_URL,
    chunk_records,
    chunk_text,
    is_generic_redirect,
    slugify,
)

PARAGRAPH = (
    "Duo Mobile is the app SJSU uses for multi-factor authentication. "
    "Install it from your phone's app store before you start enrollment. "
    "You will scan a QR code shown on the enrollment page."
)


def words(text: str) -> list[str]:
    return re.findall(r"\w+", text)


# --- slugify ---------------------------------------------------------------


def test_slug_is_stable_and_filesystem_safe():
    url = "https://www.sjsu.edu/it/security/multi-factor/duo-setup.php"
    assert slugify(url) == slugify(url)
    assert re.fullmatch(r"[a-z0-9-]+", slugify(url))


def test_slug_tells_pages_apart():
    a = slugify("https://www.sjsu.edu/it/services/network/vpn.php")
    b = slugify("https://www.sjsu.edu/it/services/network/wifi-access.php")
    assert a != b


def test_slug_handles_index_pages_and_pdfs():
    assert slugify("https://www.sjsu.edu/adobe/creative-cloud/access/index.php") == (
        "adobe-creative-cloud-access"
    )
    assert slugify("https://www.sjsu.edu/it/docs/connectivity/wifi_windows.pdf") == (
        "it-docs-connectivity-wifi-windows-pdf"
    )


# --- chunk_text --------------------------------------------------------------


def test_empty_text_gives_no_chunks():
    assert chunk_text("") == []
    assert chunk_text("   \n\n  ") == []


def test_short_text_is_one_chunk():
    assert chunk_text(PARAGRAPH) == [PARAGRAPH]


def test_chunks_stay_near_the_size_limit():
    text = "\n\n".join([PARAGRAPH] * 30)
    chunks = chunk_text(text, size=800, overlap=150)
    assert len(chunks) > 1
    # Overlap is added in front of a chunk, so allow for it.
    assert all(len(c) <= 800 + 150 for c in chunks)


def test_consecutive_chunks_overlap():
    text = "\n\n".join(f"Paragraph {i}. {PARAGRAPH}" for i in range(20))
    chunks = chunk_text(text, size=800, overlap=150)
    for before, after in zip(chunks, chunks[1:]):
        tail = before[-60:]
        assert tail.split()[-1] in after[:200], "next chunk should repeat the end of the last one"


def test_no_words_are_lost():
    text = "\n\n".join(f"Step {i}: {PARAGRAPH}" for i in range(25))
    joined = " ".join(chunk_text(text, size=800, overlap=150))
    assert set(words(text)) <= set(words(joined))


def test_a_heading_starts_a_new_chunk():
    text = f"{PARAGRAPH}\n\n{PARAGRAPH}\n\n## Bringing Duo to a new phone\n\n{PARAGRAPH}"
    chunks = chunk_text(text, size=800, overlap=150)
    # A section starts clean: no overlap carried in from the section before it.
    assert any(c.startswith("## Bringing Duo to a new phone") for c in chunks)
    assert "Bringing Duo to a new phone" not in chunks[0]


def test_one_huge_paragraph_is_split_on_sentences():
    text = " ".join([PARAGRAPH] * 20)  # no blank lines at all
    chunks = chunk_text(text, size=800, overlap=150)
    assert len(chunks) > 1
    assert all(len(c) <= 950 for c in chunks)


def test_chunking_is_deterministic():
    text = "\n\n".join(f"Paragraph {i}. {PARAGRAPH}" for i in range(15))
    assert chunk_text(text) == chunk_text(text)


# --- chunk_records -------------------------------------------------------------


def test_chunk_records_carry_metadata_and_fixed_ids():
    source = {
        "title": "Setting up Duo Mobile MFA",
        "final_url": "https://www.sjsu.edu/it/security/multi-factor/duo-setup.php",
        "category": "LOGIN_MFA",
        "slug": "it-security-multi-factor-duo-setup",
    }
    text = "\n\n".join([PARAGRAPH] * 12)
    records = chunk_records(source, text)
    assert len(records) > 1
    assert records[0]["id"] == "it-security-multi-factor-duo-setup-000"
    assert records[1]["id"] == "it-security-multi-factor-duo-setup-001"
    meta = records[0]["metadata"]
    assert meta == {
        "title": "Setting up Duo Mobile MFA",
        "url": "https://www.sjsu.edu/it/security/multi-factor/duo-setup.php",
        "category": "LOGIN_MFA",
        "chunk_id": "it-security-multi-factor-duo-setup-000",
    }


# --- is_generic_redirect --------------------------------------------------------


@pytest.mark.parametrize(
    ("requested", "final", "expected"),
    [
        (
            "https://www.sjsu.edu/it/services/network/vpn.php",
            "https://www.sjsu.edu/it/services/network/vpn.php",
            False,
        ),
        ("https://www.sjsu.edu/it/services/network/old-page.php", SERVICE_DESK_URL, True),
        (
            "https://www.sjsu.edu/it/services/network/old-page.php",
            SERVICE_DESK_URL.replace("index.php", ""),
            True,
        ),
        (SERVICE_DESK_URL, SERVICE_DESK_URL, False),
    ],
)
def test_generic_redirect_detection(requested, final, expected):
    assert is_generic_redirect(requested, final) is expected
