"""Tests for choosing RETRIEVAL_MIN_SCORE from in-scope and off-topic score samples."""

import pytest

from eval.calibrate_threshold import load_questions, pick_threshold


def errors(cutoff, in_scores, off_scores):
    return sum(s < cutoff for s in in_scores) + sum(s >= cutoff for s in off_scores)


def test_separated_groups_get_the_midpoint():
    assert pick_threshold([0.6, 0.7, 0.8], [0.1, 0.2, 0.3]) == pytest.approx(0.45)


def test_cutoff_separates_cleanly_when_it_can():
    in_scores, off_scores = [0.52, 0.61, 0.74, 0.58], [0.21, 0.33, 0.40, 0.29]
    cutoff = pick_threshold(in_scores, off_scores)
    assert errors(cutoff, in_scores, off_scores) == 0
    assert max(off_scores) < cutoff <= min(in_scores)


def test_overlap_minimises_mistakes_then_prefers_the_wider_margin():
    # Cutting at 0.40 or 0.575 both misfile one question; 0.40 sits 0.10 from the
    # nearest score, 0.575 only 0.025, so 0.40 is the safer choice.
    assert pick_threshold([0.5, 0.6, 0.7], [0.2, 0.3, 0.55]) == pytest.approx(0.40)


def test_needs_both_groups():
    with pytest.raises(ValueError):
        pick_threshold([], [0.2])
    with pytest.raises(ValueError):
        pick_threshold([0.6], [])


def test_question_file_meets_the_brief():
    questions = load_questions()
    assert len(questions["in_scope"]) >= 10
    assert len(questions["off_topic"]) >= 10
    assert all(q["category"] in ("LOGIN_MFA", "WIFI_VPN", "CANVAS_SOFTWARE")
               for q in questions["in_scope"])
