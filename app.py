"""
app.py: "What's my bag really worth?"  (steps 1-4 of the minimum version)

Run it with:
    streamlit run app.py

Paste a Solana wallet address and see every token it holds, with its
CoinGecko price, deepest pool liquidity and value in USD and naira.
Read only: no wallet connection, no signing, no private keys.
"""

import os

import streamlit as st
from dotenv import load_dotenv

import coingecko_client as cg
from solana_reader import RpcError, is_valid_solana_address, read_wallet

# Load settings from .env (if present). Falls back to the public RPC.
load_dotenv()
RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
CG_API_KEY = os.getenv("COINGECKO_API_KEY", "")
CG_BASE_URL = os.getenv("COINGECKO_BASE_URL", cg.DEFAULT_BASE_URL)


@st.cache_data(ttl=60, show_spinner=False)
def cached_read_wallet(address: str) -> list:
    """Same as read_wallet, but remembers the answer for 60 seconds
    so clicking around doesn't hammer the free RPC."""
    return read_wallet(RPC_URL, address)


@st.cache_data(ttl=300, show_spinner=False)
def cached_market_data(mints: tuple) -> dict:
    """Prices and pool liquidity, remembered for 5 minutes."""
    return cg.get_token_market_data(list(mints), CG_API_KEY, CG_BASE_URL)


@st.cache_data(ttl=600, show_spinner=False)
def cached_ngn_rate() -> float:
    """USD -> NGN rate (via USDC), remembered for 10 minutes."""
    return cg.get_usd_to_ngn(CG_API_KEY, CG_BASE_URL)


def fmt_money(value, symbol):
    """Show a money amount, or "Unknown" when we don't have one."""
    if value is None:
        return "Unknown"
    if value < 0.01:
        return f"{symbol}{value:.6f}"
    return f"{symbol}{value:,.2f}"


# --- Page ------------------------------------------------------------------

st.set_page_config(page_title="What's my bag really worth?", page_icon="👜")
st.title("👜 What's my bag really worth?")
st.caption("Paste a Solana wallet address. Read only: we never connect to or sign with your wallet.")

with st.form("wallet_form"):
    address = st.text_input("Solana wallet address",
                            placeholder="e.g. 7xKX...  (public address only)")
    submitted = st.form_submit_button("Read holdings")

if submitted:
    address = address.strip()

    if not is_valid_solana_address(address):
        st.error("That doesn't look like a Solana wallet address. "
                 "It should be 32–44 characters of letters and numbers (base58).")
        st.stop()

    with st.spinner("Reading the wallet from Solana…"):
        try:
            holdings = cached_read_wallet(address)
        except RpcError as exc:
            st.error(f"Couldn't read the wallet. {exc}")
            st.stop()

    if not holdings:
        st.info("This wallet has no SOL and no tokens with a balance above zero.")
        st.stop()

    token_count = sum(1 for h in holdings if h["program"] != "Native SOL")

    # --- Step 3 and 4: prices, pool liquidity and the naira rate ---------
    with st.spinner(f"Getting prices for {len(holdings)} holdings from CoinGecko…"):
        try:
            market = cached_market_data(tuple(h["mint"] for h in holdings))
            ngn_rate = cached_ngn_rate()
        except cg.CoinGeckoError as exc:
            st.error(f"Couldn't get prices. {exc}")
            st.stop()

    rows = []
    for h in holdings:
        info = market.get(h["mint"], {})
        price = info.get("price_usd")
        # No price means we don't know the value. We never count it as zero.
        value_usd = h["amount"] * price if price is not None else None
        rows.append({
            "symbol": info.get("symbol") or "?",
            "name": info.get("name") or "Not on CoinGecko",
            "amount": h["amount"],
            "price_usd": price,
            "value_usd": value_usd,
            "value_ngn": value_usd * ngn_rate if value_usd is not None else None,
            "pool_usd": info.get("deepest_pool_usd"),
            "pool": info.get("deepest_pool"),
            "mint": h["mint"],
        })

    # Most valuable first; tokens with no price go to the bottom.
    rows.sort(key=lambda r: (r["value_usd"] is None, -(r["value_usd"] or 0)))

    priced = [r for r in rows if r["value_usd"] is not None]
    total_usd = sum(r["value_usd"] for r in priced)

    col1, col2, col3 = st.columns(3)
    col1.metric("Value on paper (USD)", fmt_money(total_usd, "$"))
    col2.metric("Value on paper (NGN)", fmt_money(total_usd * ngn_rate, "₦"))
    col3.metric("Holdings with no price", f"{len(rows) - len(priced)} of {len(rows)}")
    st.caption(f"Found {token_count} token(s) with a balance, plus SOL. "
               f"Rate used: 1 USDC = ₦{ngn_rate:,.2f}. "
               "Totals only include holdings CoinGecko could price.")

    table = [
        {
            "Token": f'{r["symbol"]} ({r["name"]})',
            "Amount": r["amount"],
            "Price (USD)": fmt_money(r["price_usd"], "$"),
            "Value (USD)": fmt_money(r["value_usd"], "$"),
            "Value (NGN)": fmt_money(r["value_ngn"], "₦"),
            "Deepest pool liquidity (USD)": fmt_money(r["pool_usd"], "$"),
            "Deepest pool": r["pool"] or "Unknown",
            "Mint": r["mint"],
        }
        for r in rows
    ]
    st.dataframe(
        table,
        use_container_width=True,
        hide_index=True,
        column_config={"Amount": st.column_config.NumberColumn(format="%.6g")},
    )
    st.caption("Zero balances are hidden. \"Deepest pool\" is the largest of the top pools "
               "CoinGecko lists for each token. Sell estimates come in the next step.")

# CoinGecko attribution, required wherever their data is shown.
st.markdown("---")
st.markdown("Price and pool data provided by [CoinGecko](https://www.coingecko.com/en/api).")
