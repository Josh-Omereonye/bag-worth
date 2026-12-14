"""
app.py: "What's my bag really worth?"

Run it with:
    streamlit run app.py

Paste a Solana wallet address and see every token it holds, with its
CoinGecko price, deepest pool liquidity and value in USD and in the
user's own currency (naira by default).
Read only: no wallet connection, no signing, no private keys.
"""

import os

import streamlit as st
from dotenv import load_dotenv

import coingecko_client as cg
import currencies as fx
import sell_estimate as se
from solana_reader import SOL_MINT, RpcError, is_valid_solana_address, read_wallet

# --- Settings (from .env) --------------------------------------------------

load_dotenv()


def setting(name: str, default: str = "") -> str:
    """Read a setting from .env / environment first, then from Streamlit secrets
    (used when deployed on Streamlit Community Cloud)."""
    value = os.getenv(name)
    if value:
        return value
    try:
        return str(st.secrets.get(name, default))
    except Exception:  # no secrets file at all, e.g. running locally
        return default


RPC_URL = setting("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
CG_API_KEY = setting("COINGECKO_API_KEY")
CG_BASE_URL = setting("COINGECKO_BASE_URL", cg.DEFAULT_BASE_URL)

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
def cached_usd_rates() -> dict:
    """1 USDC in every currency we offer, fetched in one call.
    Switching currency is then instant, with no extra API calls."""
    return cg.get_usd_rates(list(fx.CURRENCIES), CG_API_KEY, CG_BASE_URL)


# --- Small helpers ---------------------------------------------------------

def fmt_money(value, symbol):
    """Show a money amount, or "Unknown" when we don't have one."""
    if value is None:
        return "Unknown"
    if value < 0.01:
        return f"{symbol}{value:.6f}"
    return f"{symbol}{value:,.2f}"


def fmt_compact(value, symbol):
    """Short money format for the summary cards, e.g. ₦20.91B or $1.25M."""
    if value is None:
        return "Unknown"
    for limit, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(value) >= limit:
            return f"{symbol}{value / limit:,.2f}{suffix}"
    return fmt_money(value, symbol)


def short(address: str) -> str:
    """Shorten a long address for display: 7xKX…9fQz"""
    return f"{address[:4]}…{address[-4:]}"


# --- Page setup and styling ------------------------------------------------

st.set_page_config(page_title="What's my bag really worth?", page_icon="👜", layout="wide")

# Styling: deep teal-to-black background, white bold type and a neon lime accent.
LIME = "#8CFF1A"
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;600;800&display=swap');
html, body, [class*="css"], .stApp, .stMarkdown, button, input {font-family: 'Poppins', sans-serif;}
.stApp {background: radial-gradient(ellipse at top left, #08403F 0%, #03201F 40%, #000000 100%);}
section[data-testid="stSidebar"] {background: #031716; border-right: 1px solid #0F3A38;}
header[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 2.5rem; max-width: 1200px;}

.brand {
    display: inline-flex; align-items: center; gap: .45rem; padding: .35rem .9rem;
    border: 2px solid #FFFFFF; border-radius: 12px; color: #FFFFFF;
    font-weight: 600; font-size: 1rem; margin-bottom: 1.4rem;
}
.brand b {color: #8CFF1A; font-size: 1.3rem; line-height: 1;}
.hero-title {font-size: 3.4rem; line-height: 1.08; color: #FFFFFF; margin-bottom: .6rem;}
.hero-title .bold {font-weight: 800;}
.hero-title .light {font-weight: 300;}
.hero-title .lime {font-weight: 800; color: #8CFF1A;}
.hero-sub {color: #B9CFCB; font-size: 1.1rem; margin-bottom: 1.2rem; max-width: 780px;}
.pill {
    display: inline-block; padding: .25rem .8rem; margin: 0 .4rem .4rem 0; border-radius: 999px;
    background: rgba(255,255,255,.06); border: 1px solid #1E4D4A; color: #E6F2EF; font-size: .85rem;
}

/* White pill buttons with slate text, like the "Watch Now" button */
div[data-testid="stFormSubmitButton"] button, button[kind="primary"] {
    background: #FFFFFF !important; color: #3E5C6B !important; border: none !important;
    border-radius: 999px !important; font-weight: 600 !important;
    box-shadow: 0 6px 20px rgba(140,255,26,.15);
}
div[data-testid="stFormSubmitButton"] button:hover, button[kind="primary"]:hover {
    background: #8CFF1A !important; color: #03201F !important;
}
button[kind="tertiary"] p {color: #8CFF1A !important;}

div[data-testid="stForm"] {border: 1px solid #1E4D4A; border-radius: 18px; background: rgba(3,32,31,.7);}
div[data-testid="stTextInput"] input {border-radius: 999px;}

div[data-testid="stMetric"] {
    background: rgba(255,255,255,.04); border: 1px solid #1E4D4A;
    border-radius: 18px; padding: 1rem 1.2rem;
}
div[data-testid="stMetricLabel"] p {color: #B9CFCB;}
div[data-testid="stMetricValue"] {font-size: 1.8rem; font-weight: 800; color: #FFFFFF;}
h2, h3 {color: #FFFFFF !important; font-weight: 800 !important;}

.attrib {color: #B9CFCB; font-size: .9rem; margin-top: .3rem;}
.attrib a {color: #8CFF1A;}
.footer {color: #7FA39E; font-size: .85rem; margin-top: 2rem;}
.footer a {color: #8CFF1A;}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="brand"><b>✱</b> Bag Check</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-title"><span class="bold">What\'s my bag</span><br>'
            '<span class="light">really </span><span class="lime">worth?</span></div>',
            unsafe_allow_html=True)
st.markdown('<div class="hero-sub">Paste any Solana wallet address and see what your tokens '
            'are worth in dollars and your own currency, and what you\'d really get if you sold now.</div>',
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
        "4. **Estimates what you'd get if you sold now** and flags tokens "
        "that are hard to exit.\n"
        "5. **Converts to your currency** (naira by default, 40+ to choose from) "
        "using CoinGecko's live USDC rate."
    )
    st.info("We never ask for a private key or seed phrase. Only a public address.")
    if not CG_API_KEY:
        st.warning("No CoinGecko key found in `.env`, so prices are off. "
                   "Add `COINGECKO_API_KEY` to see values.")

# --- Input form ------------------------------------------------------------

if "address" not in st.session_state:
    st.session_state.address = ""
if "checked" not in st.session_state:
    st.session_state.checked = None  # the wallet whose results are on screen


def use_example():
    """Fill in the example wallet and run the check."""
    st.session_state.address = EXAMPLE_WALLET
    st.session_state.checked = EXAMPLE_WALLET


with st.form("wallet_form"):
    col_in, col_btn = st.columns([5, 1])
    address = col_in.text_input("Solana wallet address", key="address",
                                placeholder="Paste a public address, e.g. 7xKX…",
                                label_visibility="collapsed")
    submitted = col_btn.form_submit_button("Check my bag  →", type="primary",
                                           width="stretch")

col_ex, col_cur = st.columns([3, 2])
col_ex.button("No wallet handy? Try an example", on_click=use_example, type="tertiary")
currency = col_cur.selectbox(
    "Show values in", options=list(fx.CURRENCIES), format_func=fx.label,
    index=list(fx.CURRENCIES).index(fx.DEFAULT_CURRENCY),
)
cur_symbol = fx.symbol(currency)
CUR = currency.upper()

if submitted:
    address = address.strip()
    if not is_valid_solana_address(address):
        st.session_state.checked = None
        st.error("That doesn't look like a Solana wallet address. "
                 "It should be 32–44 characters of letters and numbers (base58).")
        st.stop()
    st.session_state.checked = address

# --- Results ---------------------------------------------------------------

address = st.session_state.checked
if address:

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
    market, rate, price_error = {}, None, None
    try:
        rate = cached_usd_rates().get(currency)
    except cg.CoinGeckoError as exc:
        price_error = str(exc)
    if CG_API_KEY:
        with st.spinner(f"Pricing {len(holdings)} holdings with CoinGecko…"):
            try:
                market = cached_market_data(tuple(h["mint"] for h in holdings))
            except cg.CoinGeckoError as exc:
                price_error = str(exc)
    else:
        price_error = "No CoinGecko API key is set, so token prices are not shown."

    if price_error:
        st.warning(f"Showing holdings without prices. {price_error}")

    def to_local(usd):
        """Convert a USD amount to the chosen currency (None stays None)."""
        return usd * rate if (usd is not None and rate) else None

    rows = []
    for h in holdings:
        info = market.get(h["mint"], {})
        price = info.get("price_usd")
        # No price means we don't know the value. We never count it as zero.
        value_usd = h["amount"] * price if price is not None else None
        is_sol = h["mint"] == SOL_MINT
        # Step 5: what you'd roughly get if you sold now (see sell_estimate.py).
        sell = se.assess(h["mint"], value_usd, info.get("deepest_pool_usd"))
        rows.append({
            "symbol": info.get("symbol") or ("SOL" if is_sol else short(h["mint"])),
            "name": info.get("name") or ("Solana" if is_sol else "Not on CoinGecko"),
            "amount": h["amount"],
            "price_usd": price,
            "value_usd": value_usd,
            "sell_usd": sell["sell_usd"],
            "pct_lost": sell["pct_lost"],
            "flag": sell["flag"],
            "note": sell["note"],
            "pool_usd": info.get("deepest_pool_usd"),
            "pool": info.get("deepest_pool"),
            "mint": h["mint"],
        })

    # Most valuable first; tokens with no price go to the bottom.
    rows.sort(key=lambda r: (r["value_usd"] is None, -(r["value_usd"] or 0)))
    priced = [r for r in rows if r["value_usd"] is not None]

    # Compare like with like: both totals use only holdings with a sell estimate.
    estimated = [r for r in priced if r["sell_usd"] is not None]
    no_pool = len(priced) - len(estimated)
    paper_usd = sum(r["value_usd"] for r in estimated) if estimated else None
    sell_usd = sum(r["sell_usd"] for r in estimated) if estimated else None
    lost_pct = (1 - sell_usd / paper_usd) * 100 if paper_usd else None
    hard = sum(1 for r in estimated if r["flag"] == se.FLAG_HARD)

    st.subheader(f"Wallet {short(address)}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(f"On paper ({CUR})", fmt_compact(to_local(paper_usd), cur_symbol),
              help=f"{fmt_money(to_local(paper_usd), cur_symbol)} · in USD: {fmt_money(paper_usd, '$')}")
    m2.metric(f"Sell now, est. ({CUR})", fmt_compact(to_local(sell_usd), cur_symbol),
              delta=f"-{lost_pct:.1f}%" if lost_pct is not None else None,
              delta_color="inverse" if lost_pct else "off",
              help=f"{fmt_money(to_local(sell_usd), cur_symbol)} · in USD: {fmt_money(sell_usd, '$')}")
    m3.metric("Hard to exit", f"{hard}", help="Holdings that lose over 30% if sold now.")
    m4.metric("Holdings priced", f"{len(priced):,} of {len(rows):,}")

    notes = []
    if rate:
        notes.append(f"Rate used: 1 USDC = {cur_symbol}{rate:,.2f} ({CUR}), from CoinGecko.")
    notes.append("Both totals only include holdings with a price and a pool.")
    if no_pool:
        notes.append(f"{no_pool} priced holding(s) have no pool and are left out.")
    st.caption(" ".join(notes))

    with st.expander("How is \"if you sold now\" worked out?"):
        st.markdown(
            "We take each token's **deepest pool** on CoinGecko, with liquidity **L** in USD, "
            "and treat the market as a constant-product pool whose SOL or USDC side is worth "
            "**R = L / 2**. Selling a holding worth **V** on paper gives roughly:\n\n"
            "> **estimated proceeds = V × R / (R + V) × (1 − 1% fee)**\n\n"
            "We tuned this against real Jupiter quotes for two tokens: for sales from $59 to "
            "$5,000 it landed within 1.3 percentage points. It is still an **estimate**: "
            "real routes, fees and concentrated-liquidity pools (Orca Whirlpools, Raydium CLMM, "
            "Meteora DLMM) vary by token. SOL and major stablecoins trade everywhere, so we "
            "show their paper value instead.\n\n"
            "**Flags:** 🟢 under 5% lost · 🟠 5–30% lost · 🔴 over 30% lost."
        )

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
            f"On paper ({CUR})": fmt_money(to_local(r["value_usd"]), cur_symbol),
            f"Sell now, est. ({CUR})": fmt_money(to_local(r["sell_usd"]), cur_symbol),
            "% lost": f'{r["pct_lost"]:.1f}%' if r["pct_lost"] is not None else "–",
            "Flag": r["flag"],
            "Deepest pool (USD)": fmt_money(r["pool_usd"], "$"),
            "Pool": r["pool"] or "Unknown",
            "Note": r["note"],
            "Explorer": f"https://solscan.io/token/{r['mint']}",
        }
        for r in visible
    ]
    st.dataframe(
        table,
        width="stretch",
        hide_index=True,
        height=min(600, 38 + 35 * max(len(table), 1)),
        column_config={
            "Amount": st.column_config.NumberColumn(format="%.6g"),
            "Explorer": st.column_config.LinkColumn(display_text="View ↗"),
        },
    )
    st.caption("Zero balances are hidden. \"Deepest pool\" is the largest of the top pools "
               "CoinGecko lists for each token. Sell values are estimates, not quotes.")
    # Attribution right next to the data, as CoinGecko's attribution guide asks.
    st.markdown(
        '<div class="attrib">On-chain data provided by '
        '<a href="https://www.geckoterminal.com/?utm_source=bag-worth&utm_medium=referral" '
        'target="_blank">GeckoTerminal</a> · Price data by '
        '<a href="https://www.coingecko.com/?utm_source=bag-worth&utm_medium=referral" '
        'target="_blank">CoinGecko</a></div>',
        unsafe_allow_html=True)

# CoinGecko attribution, required wherever their data is shown.
st.markdown('<div class="footer">Powered by '
            '<a href="https://www.coingecko.com/en/api?utm_source=bag-worth&utm_medium=referral" '
            'target="_blank">CoinGecko API</a> · Wallet data read directly from Solana · '
            'Sell values are estimates · Not financial advice.</div>',
            unsafe_allow_html=True)
