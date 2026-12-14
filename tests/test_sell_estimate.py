"""Unit tests for the sell-estimate formula."""

import pytest

import sell_estimate as se


def test_formula_matches_hand_calculation():
    # L = 2,000 -> R = 1,000. Selling V = 1,000: 1000 * 1000 / 2000 = 500.
    assert se.estimate_proceeds(1000, 2000) == pytest.approx(500)


def test_tiny_position_in_deep_pool_loses_almost_nothing():
    proceeds = se.estimate_proceeds(100, 10_000_000)
    assert se.percent_lost(100, proceeds) == pytest.approx(0.002, rel=1e-2)


def test_proceeds_never_exceed_paper_value():
    for v, l in [(1, 1), (50, 1e6), (1e6, 50), (123.4, 5678.9)]:
        assert 0 <= se.estimate_proceeds(v, l) < v


def test_percent_lost_equals_v_over_r_plus_v():
    # Loss fraction is V / (R + V). V=1000, R=4000 -> 20%.
    proceeds = se.estimate_proceeds(1000, 8000)
    assert se.percent_lost(1000, proceeds) == pytest.approx(20.0)


def test_flags_at_thresholds():
    assert se.flag_for(4.99) == se.FLAG_EASY
    assert se.flag_for(5.0) == se.FLAG_CAREFUL
    assert se.flag_for(30.0) == se.FLAG_CAREFUL
    assert se.flag_for(30.01) == se.FLAG_HARD


def test_zero_or_empty_inputs():
    assert se.estimate_proceeds(0, 1000) == 0
    assert se.estimate_proceeds(100, 0) == 0


def test_assess_major_unknown_and_normal():
    major = se.assess(se.SOL_MINT, 500.0, 1e9)
    assert major["flag"] == se.FLAG_MAJOR and major["sell_usd"] == 500.0

    assert se.assess("X", None, 1000)["sell_usd"] is None          # no price
    assert se.assess("X", 100.0, None)["flag"] == se.FLAG_UNKNOWN   # no pool

    normal = se.assess("X", 1000.0, 8000.0)
    assert normal["pct_lost"] == pytest.approx(20.0)
    assert normal["flag"] == se.FLAG_CAREFUL
