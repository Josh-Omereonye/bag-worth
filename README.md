# 👜 What's my bag really worth?

Paste a Solana wallet address and see what your tokens are worth in dollars and in your own currency (naira by default, 40+ to choose from), and how deep their markets are. **Read only:** no wallet connection, no signing, no private keys.

Built for the Long Tail Hackathon (CoinGecko API × Superteam), Consumer Apps track.

![Landing page](docs/ui-landing.png)

## Status

| Step | What | State |
|---|---|---|
| 1 | Paste a wallet address (read only) | ✅ Done |
| 2 | Read holdings from Solana RPC (SOL, Token, Token-2022) | ✅ Done, tested live |
| 3 | Price and deepest pool liquidity from CoinGecko | ✅ Code done, live test pending an API key |
| 4 | Local currency rate from CoinGecko (pick from 40+, naira by default) | ✅ Done, tested live |
| 5 | Sell estimate, percentage lost, flags and both totals | ✅ Code done, formula unit-tested; live check pending an API key |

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
- `/simple/price?ids=usd-coin&vs_currencies=ngn,eur,gbp,...` for the value of 1 USDC in every currency the app offers, in one call. Switching currency is then instant. This call falls back to CoinGecko's free public API when no key is set. The currency list is in `currencies.py`.

Results are cached (5 minutes for prices, 10 for the rate). A token with no price shows "Unknown" and is never counted as zero.

## How the sell estimate works

For each token we take its **deepest pool** on CoinGecko, with liquidity `L` in USD, and treat it as a simple 50/50 constant-product pool. The side you would sell into is worth `R = L / 2`. Selling a holding worth `V` on paper gives roughly:

```
estimated proceeds = V * R / (R + V)
```

- This is an **estimate**: one pool, no fees, no routing across pools.
- Concentrated-liquidity pools (Orca Whirlpools, Raydium CLMM, Meteora DLMM) can differ a lot, in either direction.
- SOL and major stablecoins (USDC, USDT, PYUSD) are not estimated. Their paper value is shown, because they trade deeply everywhere.
- No price or no pool means "Unknown". It is never counted as zero or as full value.
- Flags: 🟢 **Easy to sell** under 5% lost, 🟠 **Careful** 5–30%, 🔴 **Hard to exit** over 30%.
- Both totals ("On paper" and "If you sold now") cover the same holdings: those with a price and a pool.

The formula is in `sell_estimate.py` and unit-tested in `tests/test_sell_estimate.py`.

### Accuracy check against real swap quotes

Compared against Jupiter's quoted output (Market order, 14 Dec 2026, ~14:51 UTC). Pool liquidity and price are the figures Jupiter showed on the same page.

| Token | Liquidity | Sold (on paper) | Our estimate | Jupiter quote | Gap |
|---|---|---|---|---|---|
| LEVER | $19.7k | 3,459.84 LEVER (≈ $1.03) | ≈ $1.03 (0.01% lost) | 0.017575533 SOL ≈ $1.01 (−2.15%) | ~2 points, but see note |
| LEVER | $19.8k | 333,500 LEVER (≈ $99.22) | ≈ $98.24 (0.99% lost) | 1.710685336 SOL ≈ $98.30 (−0.92%) | 0.07 points: very close |

**What this shows so far:** at about $100 the estimate is within a tenth of a percentage point of Jupiter's quote. On the ~$1 sale, Jupiter's dollar figures are rounded to the cent ($1.03 vs $1.01), so its −2.15% could really be anywhere from about −1% to −3%. Small sales likely also carry a fixed routing cost that our formula leaves out. Quotes at larger sizes (≈ $1,000 and ≈ $5,000) are still needed to test the price-impact part properly.

## Screenshots

Holdings for a public wallet, read live from Solana. These screenshots were taken without a CoinGecko key, so token prices show as "Unknown". The currency rate is live.

![Results](docs/ui-results.png)

Switch currency at any time, without re-reading the wallet:

![Currency switch](docs/ui-currency.png)

Invalid addresses get a clear message:

![Invalid address](docs/ui-invalid.png)

---

Price and pool data provided by [CoinGecko](https://www.coingecko.com/en/api). Not financial advice.
