"""
app.py: "What's my bag really worth?"  (steps 1-2 of the minimum version)

Run it with:
    streamlit run app.py

Paste a Solana wallet address and see every token it holds.
Read only: no wallet connection, no signing, no private keys.
"""

import os

import streamlit as st
from dotenv import load_dotenv

from solana_reader import RpcError, is_valid_solana_address, read_wallet

# Load settings from .env (if present). Falls back to the public RPC.
load_dotenv()
RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")


@st.cache_data(ttl=60, show_spinner=False)
def cached_read_wallet(address: str) -> list:
    """Same as read_wallet, but remembers the answer for 60 seconds
    so clicking around doesn't hammer the free RPC."""
    return read_wallet(RPC_URL, address)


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
    st.success(f"Found {token_count} token(s) with a balance, plus SOL.")

    # Build simple rows for the table.
    table = [
        {
            "Mint": h["mint"],
            "Program": h["program"],
            "Amount": h["amount"],
            "Decimals": h["decimals"],
        }
        for h in holdings
    ]
    st.dataframe(
        table,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Amount": st.column_config.NumberColumn(format="%.6g"),
        },
    )
    st.caption("Zero balances are hidden. Prices and sell estimates come in the next step.")
