"""Retrieval eval: the hit@k metric, and the real index against eval/retrieval_cases.yaml."""

import pytest

from eval.retrieval_eval import evaluate, hit_at_k, load_cases
from techassist.rag.ingest import build_index, load_sources
from techassist.rag.retrieve import open_client

A, B, C, D = (f"https://www.sjsu.edu/{x}" for x in "abcd")


@pytest.mark.parametrize(
    ("urls", "expected", "k", "hit"),
    [
        ([A, B, C], [A], 1, True),
        ([B, A, C], [A], 1, False),
        ([B, A, C], [A], 3, True),
        ([B, C, D], [A], 3, False),
        ([B, C, A], [A, D], 3, True),  # any acceptable page counts
        ([], [A], 3, False),
        ([B, B, A], [A], 2, False),  # two chunks of the same page still use up two places
    ],
)
def test_hit_at_k(urls, expected, k, hit):
    assert hit_at_k(urls, expected, k) is hit


def test_cases_file_meets_the_brief():
    cases = load_cases()
    assert len(cases) >= 15
    known = {s["final_url"] for s in load_sources()}
    for case in cases:
        assert case["question"].strip()
        assert case["expected"], case["question"]
        assert set(case["expected"]) <= known, case["question"]
    for category in ("LOGIN_MFA", "WIFI_VPN", "CANVAS_SOFTWARE"):
        assert sum(c.get("category") == category for c in cases) >= 4


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    path = tmp_path_factory.mktemp("eval-index")
    build_index(load_sources(), path, "eval-index")
    return open_client(path).get_collection("eval-index")


def test_hit_at_3_meets_target(index):
    report = evaluate(load_cases(), collection=index)
    assert report["hit@3"] >= 0.80, report["misses"]
