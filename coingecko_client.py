"""
coingecko_client.py
-------------------
Gets prices, pool liquidity and the naira rate from the CoinGecko API.

Endpoints used (checked against docs.coingecko.com on 14 Dec 2026):
  - /onchain/networks/solana/tokens/multi/{addresses}?include=top_pools
        Up to 50 token addresses per call (Analyst plan or above).
        Gives each token's USD price and its top pools with reserve_in_usd.
  - /simple/price?ids=usd-coin&vs_currencies=ngn,eur,...
        The value of 1 USDC in each currency, used as our USD -> local rate.

The API key is read from the environment (.env), never written in code.
"""

import requests

# The Analyst plan uses the "pro" base URL and this header name.
DEFAULT_BASE_URL = "https://pro-api.coingecko.com/api/v3"
KEY_HEADER = "x-cg-pro-api-key"

# CoinGecko's free public API, used only for currency rates when there is no key.
PUBLIC_BASE_URL = "https://api.coingecko.com/api/v3"

# How many token addresses CoinGecko accepts in one "multi" call.
BATCH_SIZE = 50


class CoinGeckoError(Exception):
    """Raised when CoinGecko can't be reached or returns an error."""


def _get(base_url: str, api_key: str, path: str, params: dict = None, timeout: int = 20):
    """Do one GET request to CoinGecko and return the JSON body."""
    headers = {"accept": "application/json"}
    if api_key:  # only send the header if we actually have a key
        headers[KEY_HEADER] = api_key

    try:
        response = requests.get(base_url + path, headers=headers, params=params, timeout=timeout)
    except requests.RequestException as exc:
        raise CoinGeckoError(f"Could not reach CoinGecko ({exc.__class__.__name__}).") from exc

    if response.status_code == 401:
        raise CoinGeckoError("CoinGecko rejected the API key (HTTP 401). Check COINGECKO_API_KEY in .env.")
    if response.status_code == 429:
        raise CoinGeckoError("CoinGecko rate limit hit (HTTP 429). Wait a minute and try again.")
    if response.status_code != 200:
        raise CoinGeckoError(f"CoinGecko answered with HTTP {response.status_code}.")
    return response.json()


def _to_float(value):
    """CoinGecko sends numbers as strings, and sometimes null. Turn them into float or None."""
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def parse_tokens_multi(body: dict) -> dict:
    """
    Turn one /tokens/multi response into a simple dictionary:
        { mint: {"name", "symbol", "price_usd", "deepest_pool_usd", "deepest_pool"} }

    "Deepest pool" = the pool with the biggest reserve_in_usd among the
    top pools CoinGecko returns for that token.
    """
    # First, index every pool in "included" by its id so we can look them up.
    pools = {}
    for item in body.get("included", []):
        if item.get("type") == "pool":
            attrs = item.get("attributes", {})
            pools[item["id"]] = {
                "address": attrs.get("address"),
                "name": attrs.get("name"),
                "reserve_usd": _to_float(attrs.get("reserve_in_usd")),
            }

    results = {}
    for token in body.get("data", []):
        attrs = token.get("attributes", {})
        mint = attrs.get("address")

        # Find this token's deepest pool among its top pools.
        top_pool_refs = token.get("relationships", {}).get("top_pools", {}).get("data", [])
        best = None
        for ref in top_pool_refs:
            pool = pools.get(ref["id"])
            if pool and pool["reserve_usd"] is not None:
                if best is None or pool["reserve_usd"] > best["reserve_usd"]:
                    best = pool

        results[mint] = {
            "name": attrs.get("name"),
            "symbol": attrs.get("symbol"),
            "price_usd": _to_float(attrs.get("price_usd")),
            "deepest_pool_usd": best["reserve_usd"] if best else None,
            "deepest_pool": best["name"] if best else None,
        }
    return results


def get_token_market_data(mints: list, api_key: str, base_url: str = DEFAULT_BASE_URL) -> dict:
    """
    Get price and deepest-pool liquidity for a list of Solana mints.
    Sends them in batches of 50. Mints CoinGecko doesn't know are simply missing
    from the result, and the app shows them as "Unknown".
    """
    results = {}
    for start in range(0, len(mints), BATCH_SIZE):
        batch = mints[start:start + BATCH_SIZE]
        path = "/onchain/networks/solana/tokens/multi/" + ",".join(batch)
        body = _get(base_url, api_key, path, params={"include": "top_pools"})
        results.update(parse_tokens_multi(body))
    return results


def get_usd_rates(currencies: list, api_key: str, base_url: str = DEFAULT_BASE_URL) -> dict:
    """
    Return how much 1 USDC is worth in each currency, e.g. {"ngn": 1377.9, "eur": 0.92}.
    We use USDC as our "1 US dollar" because the token prices are in USD.

    This endpoint also works on CoinGecko's free public API, so if there is
    no API key we use that instead (rate-limited, but fine for one call).
    """
    if not api_key:
        base_url = PUBLIC_BASE_URL
    body = _get(base_url, api_key, "/simple/price",
                params={"ids": "usd-coin", "vs_currencies": ",".join(currencies)})
    rates = body.get("usd-coin", {})
    if not rates:
        raise CoinGeckoError("CoinGecko didn't return any currency rates for USDC.")
    return {code: float(rate) for code, rate in rates.items()}
