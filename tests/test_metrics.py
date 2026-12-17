"""The metric arithmetic, against hand-computed values."""

from __future__ import annotations

import pytest

from ghtriage.core import metrics

PAIRS = [("bug", "bug"), ("bug", "bug"), ("bug", "feature"), ("docs", "docs")]


def test_accuracy():
    assert metrics.accuracy(PAIRS) == pytest.approx(0.75)
    assert metrics.accuracy([]) == 0.0


def test_per_class():
    stats = metrics.per_class(PAIRS)
    assert stats["bug"]["precision"] == pytest.approx(2 / 3)
    assert stats["bug"]["recall"] == pytest.approx(1.0)
    assert stats["feature"]["recall"] == pytest.approx(0.0)
    assert stats["feature"]["support"] == 1


def test_macro_f1_averages_over_supported_classes():
    # bug 0.8, feature 0.0, docs 1.0
    assert metrics.macro_f1(PAIRS) == pytest.approx((0.8 + 0.0 + 1.0) / 3)


def test_macro_f1_punishes_ignoring_a_class():
    lazy = [("bug", "bug")] * 8 + [("bug", "docs")] * 2
    assert metrics.macro_f1(lazy) < metrics.accuracy(lazy)


def test_ece_is_zero_when_calibrated():
    triples = [("a", "a", 0.9)] * 9 + [("a", "b", 0.9)]
    assert metrics.ece(triples) == pytest.approx(0.0)


def test_ece_catches_overconfidence():
    triples = [("a", "a", 0.9)] * 5 + [("a", "b", 0.9)] * 5
    assert metrics.ece(triples) == pytest.approx(0.4)


@pytest.mark.parametrize("pairs,expected", [
    ([(0.5, True), (0.5, False)], 0.25),   # always shrugging
    ([(1.0, True), (0.0, False)], 0.0),    # perfect
    ([(0.0, True), (1.0, False)], 1.0),    # perfectly wrong
])
def test_brier(pairs, expected):
    assert metrics.brier(pairs) == pytest.approx(expected)


def test_selective_trades_coverage_for_accuracy():
    triples = [("a", "a", 0.9), ("a", "b", 0.3), ("a", "a", 0.6)]
    rows = {round(r["gate"], 2): r for r in metrics.selective(triples)}
    assert rows[0.0]["coverage"] == pytest.approx(1.0)
    assert rows[0.5]["coverage"] == pytest.approx(2 / 3)
    assert rows[0.5]["accuracy"] == pytest.approx(1.0)


def test_latency_percentiles():
    latency = metrics.Latency.of([10, 20, 30, 40, 1000])
    assert (latency.p50, latency.max) == (30, 1000)
    assert metrics.Latency.of([]).p50 == 0.0
