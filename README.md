# What's my bag really worth?

Paste a Solana wallet address and see what it holds. **Read only:** no wallet connection, no signing, no private keys.

> Status: steps 1–2 of the minimum version (wallet holdings). CoinGecko prices, sell estimates and naira totals come next.

## Setup (Mac)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # optional: change SOLANA_RPC_URL
streamlit run app.py
```

Run the tests with `pytest`.

## How Solana is used

The app calls Solana JSON-RPC directly:

- `getBalance` for native SOL
- `getTokenAccountsByOwner` (jsonParsed) for both the classic Token program and Token-2022

Empty token accounts are skipped, and several accounts for the same mint are added together. Amounts are shown with each mint's decimals applied.

## How CoinGecko API is used

Coming in the next step.
