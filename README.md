# 👜 What's my bag really worth?

Paste a Solana wallet address and see what your tokens are worth in dollars and naira, and how deep their markets are. **Read only:** no wallet connection, no signing, no private keys.

Built for the Long Tail Hackathon (CoinGecko API × Superteam), Consumer Apps track.

![Landing page](docs/ui-landing.png)

## Status

| Step | What | State |
|---|---|---|
| 1 | Paste a wallet address (read only) | ✅ Done |
| 2 | Read holdings from Solana RPC (SOL, Token, Token-2022) | ✅ Done, tested live |
| 3 | Price and deepest pool liquidity from CoinGecko | ✅ Code done, live test pending an API key |
| 4 | USD → NGN rate from CoinGecko | ✅ Code done |
| 5 | Sell estimate, percentage lost and flags | ⏳ Next |

## Setup (Mac)

```bash
git clone <this repo>
cd bag-worth
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then put your CoinGecko key in .env
streamlit run app.py
```

Open http://localhost:8501, paste a wallet address, or click **Try an example**.

Run the tests with `pytest`.

### Settings (`.env`)

| Variable | What it is |
|---|---|
| `SOLANA_RPC_URL` | Solana RPC endpoint. Defaults to the public mainnet RPC. |
| `COINGECKO_API_KEY` | Your CoinGecko API key. Never commit it: `.env` is in `.gitignore`. |
| `COINGECKO_BASE_URL` | `https://pro-api.coingecko.com/api/v3` for paid plans (default). |

Without a key, the app still lists holdings and marks prices as "Unknown".

## How Solana is used

The app calls Solana JSON-RPC directly (`solana_reader.py`):

- `getBalance` for native SOL
- `getTokenAccountsByOwner` with `jsonParsed` encoding, once for the classic Token program and once for Token-2022

Empty token accounts are skipped, and several accounts for the same mint are added together. Amounts have each mint's decimals applied.

## How CoinGecko API is used

`coingecko_client.py` calls:

- `/onchain/networks/solana/tokens/multi/{addresses}?include=top_pools`, in batches of 50 mints, for each token's USD price, name, symbol and top pools. The **deepest pool** is the top pool with the largest `reserve_in_usd`.
- `/simple/price?ids=usd-coin&vs_currencies=ngn` for the naira rate.

Results are cached (5 minutes for prices, 10 for the rate). A token with no price shows "Unknown" and is never counted as zero.

## Screenshots

Holdings for a public wallet, read live from Solana. These screenshots were taken without a CoinGecko key, so prices show as "Unknown".

![Results](docs/ui-results.png)

Invalid addresses get a clear message:

![Invalid address](docs/ui-invalid.png)

---

Price and pool data provided by [CoinGecko](https://www.coingecko.com/en/api). Not financial advice.
