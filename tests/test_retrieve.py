"""Tests for retrieval: scoring, the category filter, its fallback, and result order.

The collection tests embed a handful of short passages with the real default ONNX model
(all-MiniLM-L6-v2), so they need the model on disk; the first run downloads it.
"""

import uuid

import pytest

from techassist.rag.retrieve import (
    Passage,
    category_where,
    create_collection,
    open_client,
    retrieve,
    score_from_distance,
)

DOCS = [
    (
        "duo",
        "LOGIN_MFA",
        "Duo push notifications not arriving: open Duo Mobile, pull to refresh, or use a "
        "passcode from the app. Check your phone has data or Wi-Fi.",
    ),
    (
        "vpn",
        "WIFI_VPN",
        "To use the SJSU VPN from off campus, download the VPN client, pick your group, and "
        "sign in with your SJSU ID and password.",
    ),
    (
        "eduroam",
        "WIFI_VPN",
        "Connect to eduroam Wi-Fi on Windows: choose eduroam, click Connect, then enter your "
        "SJSU email address and password.",
    ),
    (
        "adobe",
        "CANVAS_SOFTWARE",
        "Adobe Creative Cloud is free for enrolled SJSU students. Request access with the "
        "Adobe CC access form, then sign in with the enterprise account.",
    ),
    (
        "desk",
        "GENERAL",
        "The IT Service Desk helps students by phone, email, chat, or in person at the "
        "Student Union.",
    ),
]


def make_collection(tmp_path, docs=DOCS):
    client = open_client(tmp_path / "chroma")
    collection = create_collection(client, f"test-{uuid.uuid4().hex[:8]}")
    collection.add(
        ids=[d[0] for d in docs],
        documents=[d[2] for d in docs],
        metadatas=[
            {"title": d[0].title(), "url": f"https://www.sjsu.edu/{d[0]}", "category": d[1],
             "chunk_id": d[0]}
            for d in docs
        ],
    )
    return collection


@pytest.fixture(scope="module")
def collection(tmp_path_factory):
    return make_collection(tmp_path_factory.mktemp("retrieve"))


# --- pure parts ---------------------------------------------------------------------


@pytest.mark.parametrize(("distance", "score"), [(0.0, 1.0), (0.25, 0.75), (1.0, 0.0)])
def test_score_is_one_minus_cosine_distance(distance, score):
    assert score_from_distance(distance) == pytest.approx(score)


@pytest.mark.parametrize("category", ["LOGIN_MFA", "WIFI_VPN", "CANVAS_SOFTWARE"])
def test_in_scope_filter_includes_general(category):
    assert category_where(category) == {"category": {"$in": [category, "GENERAL"]}}


@pytest.mark.parametrize("category", [None, "", "UNKNOWN", "SECURITY_ESCALATION"])
def test_no_filter_outside_the_three_areas(category):
    assert category_where(category) is None


# --- against a small collection -------------------------------------------------------


def test_returns_passages_best_first(collection):
    passages = retrieve("Duo is not sending me a push", k=3, collection=collection)
    assert len(passages) == 3
    assert all(isinstance(p, Passage) for p in passages)
    assert passages[0].chunk_id == "duo"
    scores = [p.score for p in passages]
    assert scores == sorted(scores, reverse=True)
    assert all(-1.0 <= s <= 1.0 for s in scores)


def test_passage_carries_its_source(collection):
    top = retrieve("Adobe access form", k=1, collection=collection)[0]
    assert top.title == "Adobe"
    assert top.url == "https://www.sjsu.edu/adobe"
    assert top.category == "CANVAS_SOFTWARE"
    assert "Creative Cloud" in top.text


def test_category_filter_keeps_category_and_general(collection):
    passages = retrieve("How do I get online?", category="WIFI_VPN", k=5, collection=collection)
    assert {p.category for p in passages} <= {"WIFI_VPN", "GENERAL"}
    assert {p.chunk_id for p in passages} == {"vpn", "eduroam", "desk"}


def test_empty_filter_falls_back_to_everything(tmp_path):
    no_canvas_or_general = [d for d in DOCS if d[1] in ("LOGIN_MFA", "WIFI_VPN")]
    collection = make_collection(tmp_path, no_canvas_or_general)
    passages = retrieve("Adobe says I don't have access", category="CANVAS_SOFTWARE", k=2,
                        collection=collection)
    assert len(passages) == 2


def test_k_larger_than_the_collection_is_fine(collection):
    assert len(retrieve("help", k=50, collection=collection)) == len(DOCS)
