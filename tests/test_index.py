"""The real knowledge base: built from the committed data/raw files, offline.

Checks that every source lands in the index and that a rebuild from scratch gives the
same index (same IDs, text, metadata, and the same answers to the same questions).
"""

import pytest

from techassist.rag.ingest import build_index, ensure_index, load_sources
from techassist.rag.retrieve import create_collection, open_client, retrieve

QUESTIONS = [
    "Duo is not sending me a code",
    "How do I connect to eduroam on Windows?",
    "Adobe says I don't have access",
    "Where is the IT Service Desk?",
]


@pytest.fixture(scope="module")
def two_builds(tmp_path_factory):
    sources = load_sources()
    builds = []
    for name in ("first", "second"):
        path = tmp_path_factory.mktemp(name)
        counts = build_index(sources, path, "kb-test")
        collection = open_client(path).get_collection("kb-test")
        builds.append((counts, collection))
    return sources, builds


def test_sources_meet_the_brief(two_builds):
    sources, _ = two_builds
    ok = [s for s in sources if s.get("status") == "ok"]
    assert 5 <= len(ok) <= 10
    for category in ("LOGIN_MFA", "WIFI_VPN", "CANVAS_SOFTWARE"):
        assert sum(s["category"] == category for s in ok) >= 2, category
    for source in ok:
        assert source["final_url"].startswith(("https://www.sjsu.edu/", "https://blogs.sjsu.edu/"))
        assert source["fetched"] and source["title"]


def test_every_source_has_chunks(two_builds):
    sources, [(counts, collection), _] = two_builds
    for source in sources:
        assert counts.get(source["slug"], 0) > 0, source["url"]
    stored = collection.get(include=["metadatas"])
    assert {m["url"] for m in stored["metadatas"]} == {s["final_url"] for s in sources}


def test_rebuild_is_identical(two_builds):
    _, [(counts_a, a), (counts_b, b)] = two_builds
    assert counts_a == counts_b
    got_a = a.get(include=["documents", "metadatas"])
    got_b = b.get(include=["documents", "metadatas"])
    order_a = sorted(range(len(got_a["ids"])), key=lambda i: got_a["ids"][i])
    order_b = sorted(range(len(got_b["ids"])), key=lambda i: got_b["ids"][i])
    for key in ("ids", "documents", "metadatas"):
        assert [got_a[key][i] for i in order_a] == [got_b[key][i] for i in order_b]
    for question in QUESTIONS:
        ra = retrieve(question, k=4, collection=a)
        rb = retrieve(question, k=4, collection=b)
        assert [p.chunk_id for p in ra] == [p.chunk_id for p in rb]
        assert [p.score for p in ra] == pytest.approx([p.score for p in rb], abs=1e-6)


# --- First start on a fresh server (Streamlit Community Cloud) ----------------------------


@pytest.fixture(scope="module")
def one_source():
    return [s for s in load_sources() if s.get("status") == "ok"][:1]


def test_first_start_builds_a_missing_index_once(tmp_path, one_source):
    counts = ensure_index(tmp_path, "kb-first", one_source)
    assert counts and sum(counts.values()) > 0
    assert ensure_index(tmp_path, "kb-first", one_source) is None  # already there: left alone
    assert open_client(tmp_path).get_collection("kb-first").count() == sum(counts.values())


def test_first_start_fills_an_empty_collection(tmp_path, one_source):
    create_collection(open_client(tmp_path), "kb-first")
    counts = ensure_index(tmp_path, "kb-first", one_source)
    assert counts and sum(counts.values()) > 0
