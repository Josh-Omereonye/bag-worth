# 👜 What's my bag really worth?

Paste a Solana wallet address and see what your tokens are worth in dollars and in your own currency (naira by default, 40+ to choose from), and how deep their markets are. **Read only:** no wallet connection, no signing, no private keys.

Built for the Long Tail Hackathon (CoinGecko API × Superteam), Consumer Apps track. All code was written during the build window (first commit 14 Dec 2026).

**▶ Live app: https://bag-worth-ybnmfyiaunibsbhdgvyh8e.streamlit.app/**  
Click **Try an example** to check a public wallet without pasting your own.

![Results](docs/ui-results.png)

### Why this, not just a currency-converted balance?

A normal wallet view multiplies each holding by its current price and converts the total. That is **paper value**. This app models the gap between paper value and what you'd actually get if you tried to sell:

- It uses each token's pool depth to estimate slippage, so you see a **sell now** value next to the paper value.
- It flags which tokens are easy to sell and which are hard to exit.
- It separates real liquidity from dust and spam tokens that inflate a wallet's apparent value but can't really be sold.

A wallet full of airdropped tokens can look like $50,000 in a standard view and be worth $40 for real.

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

## Deploy (Streamlit Community Cloud, free)

1. Sign in at [share.streamlit.io](https://share.streamlit.io) with the GitHub account that owns this repo.
2. Click **Create app**, choose this repo, branch `main`, main file `app.py`.
3. Under **Advanced settings → Secrets**, paste the lines from `.streamlit/secrets.toml.example` with your real CoinGecko key. The key stays in Streamlit's secret store and never touches the repo.
4. Click **Deploy**.

### Settings (`.env`)

| Variable | What it is |
|---|---|
| `SOLANA_RPC_URL` | Solana RPC endpoint. Defaults to the public mainnet RPC. |
| `COINGECKO_API_KEY` | Your CoinGecko API key. Never commit it: `.env` is in `.gitignore`. |
| `COINGECKO_BASE_URL` | `https://pro-api.coingecko.com/api/v3` for paid plans (default). |

Without a key, the app still lists holdings and marks prices as "Unknown". For a public deployment, a free-tier RPC URL (for example from Helius) is more reliable than the public mainnet RPC, which rate-limits shared IPs.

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

Because one `tokens/multi` call returns prices *and* top pools for up to 50 tokens, the app gets pool liquidity for every holding at no extra cost. This replaces the brief's original plan of separate pool lookups for only the top 15 holdings.

Attribution is shown right under the results table ("On-chain data provided by GeckoTerminal · Price data by CoinGecko") and in the page footer, following CoinGecko's attribution guide.

## How the sell estimate works

For each token we take its **deepest pool** on CoinGecko, with liquidity `L` in USD, and treat the market as a constant-product pool whose other side is worth `R = L`. Selling a holding worth `V` on paper gives roughly:

```
estimated proceeds = V * R / (R + V) * (1 - 0.004)
```

- `0.004` is a 0.4% allowance for pool and routing fees.
- This is an **estimate**. Real routes, fees and concentrated-liquidity pools (Orca Whirlpools, Raydium CLMM, Meteora DLMM) vary by token.
- SOL and major stablecoins (USDC, USDT, PYUSD) are not estimated. Their paper value is shown, because they trade deeply everywhere.
- No price or no pool means "Unknown". It is never counted as zero or as full value.
- Flags: 🟢 **Easy to sell** under 5% lost, 🟠 **Careful** 5–30%, 🔴 **Hard to exit** over 30%.
- Both totals ("On paper" and "Sell now") cover the same holdings: those with a price and a pool.

The formula is in `sell_estimate.py` and unit-tested in `tests/test_sell_estimate.py`, including a test against the real quotes below.

### Accuracy check against real Jupiter quotes

We started with the brief's method, a 50/50 pool with `R = L / 2` and no fees. Then we compared it with Jupiter's quoted output for selling **LEVER** (Market order, jup.ag, 14 Dec 2026 around 14:51–14:55 UTC). The liquidity was $19.7k–$19.8k and the price about $0.000297, both as shown on the same Jupiter page.

| Sold | On paper | Jupiter quote | First method (`R = L/2`, no fee) | Current method (`R = L`, 0.4% fee) |
|---|---|---|---|---|
| 3,459.84 LEVER | $1.03 | 0.017575533 SOL ≈ $1.01 (−1.9%*) | $1.03 (−0.01%) | $1.03 (−0.41%) |
| 333,500 LEVER | $99.22 | 1.710685336 SOL ≈ $98.30 (−0.93%) | $98.24 (−0.99%) | $98.33 (−0.90%) |
| 3,350,000 LEVER | $996.74 | 16.43850122 SOL ≈ $944.78 (−5.21%) | $905.57 (−9.15%) | $945.17 (−5.17%) |
| 16,800,000 LEVER | $4,998.62 | 69.078883176 SOL ≈ $3,973.09 (−20.52%) | $3,321.54 (−33.55%) | $3,975.09 (−20.48%) |

\* Jupiter rounds dollar values to the cent, so the loss on a $1 sale can't be measured precisely.

**What we learned:**

- The first method was far too pessimistic for bigger sales. At $5,000 it predicted a 33.6% loss when the real quote was 20.5%, which would have wrongly flagged a "Careful" token as "Hard to exit". Jupiter splits a sale across pools and routes, so the market behaves about twice as deep as a single 50/50 pool.
- With `R = L` and a 0.4% fee, the three measurable quotes are within 0.1 percentage points.
- **Limits of this check:** it covers one token, one day and one moment. Jupiter's liquidity figure may also differ from the CoinGecko deepest-pool figure the app uses. Tokens whose liquidity sits mostly in concentrated pools may behave differently. The method is a rough guide, not a quote.
- **On-chain exit only, not cash in hand.** The "Sell now" figure models on-chain slippage and pool fees only. It doesn't include the cost of cashing out to fiat such as naira: P2P spreads, exchange and withdrawal fees, and the off-ramp's own rate versus the USD price. For many users, for example in Nigeria where tokens often have to go through P2P or another exchange before they become naira, that is a real extra haircut on top of what the app shows. This is a known limit by design: the app estimates on-chain exit value, not real-world off-ramp proceeds.

## Screenshots

All taken from the live app with real data on 14 Dec 2026. The example wallet is a well-known public wallet full of airdropped tokens. Its huge paper value collapses to a tiny sell-now value, which is exactly what the app is built to show.

![Landing page](docs/ui-landing.png)

![Per-token table with flags and the method explained](docs/ui-table.png)

![Switching to British pounds](docs/ui-currency.png)

## Security

- **Read only.** The app only takes a public address, never a private key or seed phrase, and never connects or signs.
- **No secrets in the repo.** The CoinGecko key lives in `.env` locally or in Streamlit Cloud's secret store. `.env` and `.streamlit/secrets.toml` are in `.gitignore`, and the git history was scanned for keys.
- **Input checked.** Addresses are decoded as base58 and must be exactly 32 bytes before any request is made.
- **No untrusted HTML.** Token names and symbols come from third parties, so they are only shown inside the data table, never as HTML. Every `unsafe_allow_html` block in the app is fixed text.
- **Dependencies** checked with `pip-audit`: no known vulnerabilities (14 Dec 2026).

---

On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com). Price data by [CoinGecko](https://www.coingecko.com). Not financial advice.
