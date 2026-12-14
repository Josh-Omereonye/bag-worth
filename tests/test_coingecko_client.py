"""Tests for coingecko_client.py using a small hand-made response (test fixture, not real data)."""

import coingecko_client as cg

FIXTURE = {
    "data": [
        {"attributes": {"address": "MINT_A", "name": "Token A", "symbol": "A", "price_usd": "2.5"},
         "relationships": {"top_pools": {"data": [{"id": "solana_P1", "type": "pool"},
                                                  {"id": "solana_P2", "type": "pool"}]}}},
        {"attributes": {"address": "MINT_B", "name": "Token B", "symbol": "B", "price_usd": None},
         "relationships": {"top_pools": {"data": []}}},
    ],
    "included": [
        {"id": "solana_P1", "type": "pool", "attributes": {"name": "A / SOL", "reserve_in_usd": "1000.5"}},
        {"id": "solana_P2", "type": "pool", "attributes": {"name": "A / USDC", "reserve_in_usd": "50000"}},
    ],
}


def test_parse_picks_deepest_pool():
    out = cg.parse_tokens_multi(FIXTURE)
    assert out["MINT_A"]["price_usd"] == 2.5
    assert out["MINT_A"]["deepest_pool_usd"] == 50000.0
    assert out["MINT_A"]["deepest_pool"] == "A / USDC"


def test_parse_missing_price_and_pools_is_none_not_zero():
    out = cg.parse_tokens_multi(FIXTURE)
    assert out["MINT_B"]["price_usd"] is None
    assert out["MINT_B"]["deepest_pool_usd"] is None


def test_batches_of_50(monkeypatch):
    calls = []
    monkeypatch.setattr(cg, "_get", lambda base, key, path, params=None: calls.append(path) or {})
    cg.get_token_market_data([f"M{i}" for i in range(120)], "key")
    assert len(calls) == 3


def test_rates_use_public_api_without_key(monkeypatch):
    seen = {}
    def fake_get(base, key, path, params=None):
        seen["base"] = base
        return {"usd-coin": {"ngn": 1500, "eur": 0.9}}
    monkeypatch.setattr(cg, "_get", fake_get)
    rates = cg.get_usd_rates(["ngn", "eur"], "")
    assert rates == {"ngn": 1500.0, "eur": 0.9}
    assert seen["base"] == cg.PUBLIC_BASE_URL
