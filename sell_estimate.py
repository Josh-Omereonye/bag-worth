"""
sell_estimate.py
----------------
A rough "what would I actually get if I sold now?" estimate.

Method (from the project brief):
  - L = the token's deepest pool liquidity in USD (both sides of the pool).
  - Assume a simple 50/50 constant-product pool (x * y = k), so the other
    side of the pool is worth R = L / 2.
  - Selling a position worth V (on paper) into that pool gives roughly:

        estimated proceeds = V * R / (R + V)

Limits, shown in the app and README too:
  - One pool, no fees, no routing across several pools.
  - Concentrated-liquidity pools (Orca Whirlpools, Raydium CLMM, Meteora DLMM)
    can behave very differently, better or worse.
  - So every result is an ESTIMATE.
"""

from solana_reader import SOL_MINT

# SOL and big stablecoins have very deep markets spread over many venues,
# so a one-pool estimate would be misleading. We show their paper value only.
MAJOR_ASSETS = {
    SOL_MINT: "SOL",
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC",
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": "USDT",
    "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo": "PYUSD",
}

# Flag thresholds (percentage of paper value lost when selling).
EASY_BELOW = 5.0     # under 5% lost   -> "Easy to sell"
CAREFUL_UP_TO = 30.0  # 5% to 30% lost -> "Careful", above -> "Hard to exit"

FLAG_EASY = "🟢 Easy to sell"
FLAG_CAREFUL = "🟠 Careful"
FLAG_HARD = "🔴 Hard to exit"
FLAG_MAJOR = "⚪ Major asset"
FLAG_UNKNOWN = "❔ Unknown"


def estimate_proceeds(paper_value_usd: float, pool_liquidity_usd: float) -> float:
    """Estimated USD you'd receive selling `paper_value_usd` into the pool."""
    if paper_value_usd <= 0:
        return 0.0
    if pool_liquidity_usd <= 0:
        return 0.0  # an empty pool can't pay anything
    other_side = pool_liquidity_usd / 2  # R
    return paper_value_usd * other_side / (other_side + paper_value_usd)


def percent_lost(paper_value_usd: float, proceeds_usd: float) -> float:
    """How much of the paper value disappears when selling, in percent."""
    if paper_value_usd <= 0:
        return 0.0
    return (1 - proceeds_usd / paper_value_usd) * 100


def flag_for(pct_lost: float) -> str:
    if pct_lost < EASY_BELOW:
        return FLAG_EASY
    if pct_lost <= CAREFUL_UP_TO:
        return FLAG_CAREFUL
    return FLAG_HARD


def assess(mint: str, paper_value_usd, pool_liquidity_usd) -> dict:
    """
    Work out the sell estimate for one holding. Returns:
        {"sell_usd", "pct_lost", "flag", "note"}
    Any value we can't know is None. We never pretend an unknown is zero.
    """
    if mint in MAJOR_ASSETS:
        return {"sell_usd": paper_value_usd, "pct_lost": None, "flag": FLAG_MAJOR,
                "note": "Deep markets everywhere; paper value shown."}
    if paper_value_usd is None:
        return {"sell_usd": None, "pct_lost": None, "flag": FLAG_UNKNOWN,
                "note": "No price on CoinGecko."}
    if pool_liquidity_usd is None:
        return {"sell_usd": None, "pct_lost": None, "flag": FLAG_UNKNOWN,
                "note": "No pool found."}

    proceeds = estimate_proceeds(paper_value_usd, pool_liquidity_usd)
    lost = percent_lost(paper_value_usd, proceeds)
    return {"sell_usd": proceeds, "pct_lost": lost, "flag": flag_for(lost), "note": ""}
