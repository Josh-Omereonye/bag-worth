"""
app.py: "What's my bag really worth?"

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
from solana_reader import SOL_MINT, RpcError, is_valid_solana_address, read_wallet

# --- Settings (from .env) --------------------------------------------------

load_dotenv()
RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
CG_API_KEY = os.getenv("COINGECKO_API_KEY", "")
CG_BASE_URL = os.getenv("COINGECKO_BASE_URL", cg.DEFAULT_BASE_URL)

# A well-known public wallet people can try without pasting their own.
EXAMPLE_WALLET = "86xCnPeV69n6t3DnyGvkKobf9FdN2H9oiVDdaMpo2MMY"


# --- Cached data fetchers --------------------------------------------------
# st.cache_data remembers results for a while so we don't hammer free APIs.

@st.cache_data(ttl=60, show_spinner=False)
def cached_read_wallet(address: str) -> list:
    return read_wallet(RPC_URL, address)


@st.cache_data(ttl=300, show_spinner=False)
def cached_market_data(mints: tuple) -> dict:
    return cg.get_token_market_data(list(mints), CG_API_KEY, CG_BASE_URL)


@st.cache_data(ttl=600, show_spinner=False)
def cached_ngn_rate() -> float:
    return cg.get_usd_to_ngn(CG_API_KEY, CG_BASE_URL)


# --- Small helpers ---------------------------------------------------------

def fmt_money(value, symbol):
    """Show a money amount, or "Unknown" when we don't have one."""
    if value is None:
        return "Unknown"
    if value < 0.01:
        return f"{symbol}{value:.6f}"
    return f"{symbol}{value:,.2f}"


def short(address: str) -> str:
    """Shorten a long address for display: 7xKX…9fQz"""
    return f"{address[:4]}…{address[-4:]}"


# --- Page setup and styling ------------------------------------------------

st.set_page_config(page_title="What's my bag really worth?", page_icon="👜", layout="wide")

# A little CSS for a gradient title and card-style metrics.
st.markdown("""
<style>
.block-container {padding-top: 2.5rem; max-width: 1200px;}
.hero-title {
    font-size: 2.8rem; font-weight: 800; line-height: 1.1; margin-bottom: .3rem;
    background: linear-gradient(90deg, #9945FF 0%, #14F195 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
.hero-sub {color: #A9A3C7; font-size: 1.1rem; margin-bottom: 1.2rem;}
.pill {
    display: inline-block; padding: .2rem .7rem; margin-right: .4rem; border-radius: 999px;
    background: #1A1530; border: 1px solid #2E2650; color: #C9C3E6; font-size: .85rem;
}
div[data-testid="stMetric"] {
    background: linear-gradient(160deg, #1A1530 0%, #151026 100%);
    border: 1px solid #2E2650; border-radius: 16px; padding: 1rem 1.2rem;
}
div[data-testid="stMetricValue"] {font-size: 1.9rem;}
div[data-testid="stForm"] {border: 1px solid #2E2650; border-radius: 16px; background: #151026;}
.footer {color: #7D769C; font-size: .85rem; margin-top: 2rem;}
.footer a {color: #14F195;}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="hero-title">👜 What\'s my bag really worth?</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-sub">Paste any Solana wallet address and see what your tokens '
            'are worth in dollars and naira, and how deep their markets are.</div>',
            unsafe_allow_html=True)
st.markdown('<span class="pill">🔒 Read only, no wallet connect</span>'
            '<span class="pill">⚡ Live Solana data</span>'
            '<span class="pill">🦎 Prices by CoinGecko</span>', unsafe_allow_html=True)
st.write("")

# --- Sidebar: how it works -------------------------------------------------

with st.sidebar:
    st.header("How it works")
    st.markdown(
        "1. **Reads your wallet** from Solana: SOL, classic SPL tokens and Token-2022.\n"
        "2. **Prices each token** with CoinGecko's on-chain data.\n"
        "3. **Finds the deepest pool** for each token, which shows how easy it is to sell.\n"
        "4. **Converts to naira** using the live USDC → NGN rate."
    )
    st.info("We never ask for a private key or seed phrase. Only a public address.")
    if not CG_API_KEY:
        st.warning("No CoinGecko key found in `.env`, so prices are off. "
                   "Add `COINGECKO_API_KEY` to see values.")

# --- Input form ------------------------------------------------------------

if "address" not in st.session_state:
    st.session_state.address = ""


def use_example():
    """Fill in the example wallet and run the check."""
    st.session_state.address = EXAMPLE_WALLET
    st.session_state.run_example = True


with st.form("wallet_form"):
    col_in, col_btn = st.columns([5, 1])
    address = col_in.text_input("Solana wallet address", key="address",
                                placeholder="Paste a public address, e.g. 7xKX…",
                                label_visibility="collapsed")
    submitted = col_btn.form_submit_button("Check my bag", type="primary",
                                           use_container_width=True)

st.button("No wallet handy? Try an example", on_click=use_example, type="tertiary")
if st.session_state.pop("run_example", False):
    submitted = True
    address = EXAMPLE_WALLET

# --- Results ---------------------------------------------------------------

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

    # Prices are optional: if CoinGecko fails or there's no key, we still
    # show the holdings, just with "Unknown" values.
    market, ngn_rate, price_error = {}, None, None
    if CG_API_KEY:
        with st.spinner(f"Pricing {len(holdings)} holdings with CoinGecko…"):
            try:
                market = cached_market_data(tuple(h["mint"] for h in holdings))
                ngn_rate = cached_ngn_rate()
            except cg.CoinGeckoError as exc:
                price_error = str(exc)
    else:
        price_error = "No CoinGecko API key is set, so prices are not shown."

    if price_error:
        st.warning(f"Showing holdings without prices. {price_error}")

    rows = []
    for h in holdings:
        info = market.get(h["mint"], {})
        price = info.get("price_usd")
        # No price means we don't know the value. We never count it as zero.
        value_usd = h["amount"] * price if price is not None else None
        is_sol = h["mint"] == SOL_MINT
        rows.append({
            "symbol": info.get("symbol") or ("SOL" if is_sol else short(h["mint"])),
            "name": info.get("name") or ("Solana" if is_sol else "Not on CoinGecko"),
            "program": h["program"],
            "amount": h["amount"],
            "price_usd": price,
            "value_usd": value_usd,
            "value_ngn": value_usd * ngn_rate if (value_usd is not None and ngn_rate) else None,
            "pool_usd": info.get("deepest_pool_usd"),
            "pool": info.get("deepest_pool"),
            "mint": h["mint"],
        })

    # Most valuable first; tokens with no price go to the bottom.
    rows.sort(key=lambda r: (r["value_usd"] is None, -(r["value_usd"] or 0)))
    priced = [r for r in rows if r["value_usd"] is not None]
    total_usd = sum(r["value_usd"] for r in priced) if priced else None
    total_ngn = total_usd * ngn_rate if (total_usd is not None and ngn_rate) else None

    st.subheader(f"Wallet {short(address)}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Value on paper (USD)", fmt_money(total_usd, "$"))
    m2.metric("Value on paper (NGN)", fmt_money(total_ngn, "₦"))
    m3.metric("Holdings found", f"{len(rows):,}")
    m4.metric("With a price", f"{len(priced):,}")

    notes = []
    if ngn_rate:
        notes.append(f"Rate used: 1 USDC = ₦{ngn_rate:,.2f}.")
    notes.append("Totals only include holdings CoinGecko could price.")
    st.caption(" ".join(notes))

    # Big wallets are full of airdropped spam, so hide unpriced tokens by default.
    show_all = st.toggle(f"Show tokens with no price ({len(rows) - len(priced):,})",
                         value=not priced)
    visible = rows if show_all else priced

    table = [
        {
            "Token": r["symbol"],
            "Name": r["name"],
            "Amount": r["amount"],
            "Price (USD)": fmt_money(r["price_usd"], "$"),
            "Value (USD)": fmt_money(r["value_usd"], "$"),
            "Value (NGN)": fmt_money(r["value_ngn"], "₦"),
            "Deepest pool (USD)": fmt_money(r["pool_usd"], "$"),
            "Pool": r["pool"] or "Unknown",
            "Program": r["program"],
            "Explorer": f"https://solscan.io/token/{r['mint']}",
        }
        for r in visible
    ]
    st.dataframe(
        table,
        use_container_width=True,
        hide_index=True,
        height=min(600, 38 + 35 * max(len(table), 1)),
        column_config={
            "Amount": st.column_config.NumberColumn(format="%.6g"),
            "Explorer": st.column_config.LinkColumn(display_text="View ↗"),
        },
    )
    st.caption("Zero balances are hidden. \"Deepest pool\" is the largest of the top pools "
               "CoinGecko lists for each token. Sell estimates are coming next.")

# CoinGecko attribution, required wherever their data is shown.
st.markdown('<div class="footer">Price and pool data provided by '
            '<a href="https://www.coingecko.com/en/api" target="_blank">CoinGecko</a>. '
            'Wallet data read directly from Solana. Not financial advice.</div>',
            unsafe_allow_html=True)
