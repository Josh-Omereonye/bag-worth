"""Unit tests for the sell-estimate formula."""

import pytest

import sell_estimate as se


def test_formula_matches_hand_calculation():
    # L = 2,000 -> R = 1,000. Selling V = 1,000: 1000 * 1000 / 2000 = 500, minus 1% fee.
    assert se.estimate_proceeds(1000, 2000) == pytest.approx(500 * 0.99)


def test_tiny_position_in_deep_pool_only_pays_the_fee():
    proceeds = se.estimate_proceeds(100, 10_000_000)
    assert se.percent_lost(100, proceeds) == pytest.approx(1.0, abs=0.01)


@pytest.mark.parametrize("paper, jupiter", [
    (99.22, 98.30),      # 333,500 LEVER
    (996.74, 944.78),    # 3,350,000 LEVER
    (4998.62, 3973.09),  # 16,800,000 LEVER
])
def test_close_to_real_jupiter_quotes_for_lever(paper, jupiter):
    """Real quotes from jup.ag on 14 Dec 2026. Jupiter showed $19.8k liquidity
    (one side of the pool), so the two-sided GeckoTerminal figure is about $39.6k."""
    ours = se.estimate_proceeds(paper, 39_600)
    our_loss = se.percent_lost(paper, ours)
    their_loss = se.percent_lost(paper, jupiter)
    assert abs(our_loss - their_loss) < 0.75


@pytest.mark.parametrize("paper, jupiter", [
    (59.09, 57.26),       # 1,500,000 HALF
    (590.97, 529.09),     # 15,000,000 HALF
    (2954.89, 1975.82),   # 75,000,000 HALF
])
def test_close_to_real_jupiter_quotes_for_half(paper, jupiter):
    """Real quotes from jup.ag on 14 Dec 2026 around 22:14 UTC. GeckoTerminal
    showed the one HALF/SOL PumpSwap pool at $11,632 (Jupiter: $5.37k)."""
    ours = se.estimate_proceeds(paper, 11_632)
    our_loss = se.percent_lost(paper, ours)
    their_loss = se.percent_lost(paper, jupiter)
    assert abs(our_loss - their_loss) < 1.3


def test_half_big_sale_is_flagged_hard_to_exit_like_jupiter():
    # Jupiter quoted a 33.1% loss; the old R = L method said 20.6% ("Careful").
    result = se.assess("HALF", 2954.89, 11_632)
    assert result["flag"] == se.FLAG_HARD


def test_proceeds_never_exceed_paper_value():
    for v, l in [(1, 1), (50, 1e6), (1e6, 50), (123.4, 5678.9)]:
        assert 0 <= se.estimate_proceeds(v, l) < v


def test_bigger_sales_lose_more():
    losses = [se.percent_lost(v, se.estimate_proceeds(v, 20_000)) for v in (10, 100, 1000, 10_000)]
    assert losses == sorted(losses)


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

    normal = se.assess("X", 1000.0, 8000.0)  # R=4000: 20% impact, then 1% fee
    assert normal["pct_lost"] == pytest.approx(100 - 80 * 0.99)
    assert normal["flag"] == se.FLAG_CAREFUL
