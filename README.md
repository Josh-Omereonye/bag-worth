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

For each token we take its **deepest pool** on CoinGecko, with liquidity `L` in USD, and treat the market as a constant-product pool whose SOL or USDC side is worth `R = L / 2` (CoinGecko's `L` counts both sides of the pool). Selling a holding worth `V` on paper gives roughly:

```
estimated proceeds = V * R / (R + V) * (1 - 0.01)
```

- `0.01` is a 1% allowance for pool and routing fees. Small pump.fun tokens pay more than big ones.
- This is an **estimate**. Real routes, fees and concentrated-liquidity pools (Orca Whirlpools, Raydium CLMM, Meteora DLMM) vary by token.
- SOL and major stablecoins (USDC, USDT, PYUSD) are not estimated. Their paper value is shown, because they trade deeply everywhere.
- No price or no pool means "Unknown". It is never counted as zero or as full value.
- Flags: 🟢 **Easy to sell** under 5% lost, 🟠 **Careful** 5–30%, 🔴 **Hard to exit** over 30%.
- Both totals ("On paper" and "Sell now") cover the same holdings: those with a price and a pool.

The formula is in `sell_estimate.py` and unit-tested in `tests/test_sell_estimate.py`, including tests against the real quotes below.

### Accuracy check against real Jupiter quotes

We compared the formula with Jupiter's quoted output (Market order, jup.ag, 14 Dec 2026) for two small pump.fun tokens. Each trades in a single PumpSwap pool against SOL, so Jupiter has no other route to spread a sale over.

**Liquidity is measured two ways.** The app uses CoinGecko/GeckoTerminal's `reserve_in_usd`, which counts *both* sides of the pool. Jupiter's "Liquidity" number is about half of that, roughly one side. For HALF at the time of the quotes, GeckoTerminal showed **$11,632** and Jupiter **$5.37k**. For LEVER right now it is $30,994 vs $15,962. Our first calibration (LEVER only) used Jupiter's number as `L` and settled on `R = L`. Applied to CoinGecko's two-sided figure, that made every pool look twice as deep as it is. The HALF test exposed this.

**HALF** (Half and Half, `7rBnpL5RwqKp1HFMwwMQHQsdmyeKrJVLzaYGqSNypump`), quotes 22:13–22:14 UTC, price about $0.0000394, GeckoTerminal `L` = $11,632:

| Sold | On paper | Jupiter quote | Old method (`R = L`, 0.4% fee) | Current method (`R = L/2`, 1% fee) |
|---|---|---|---|---|
| 20,226.88 HALF* | $0.76 | 0.013346206 SOL ≈ $0.75 (−1.12%) | $0.76 (−0.41%) | $0.76 (−1.01%) |
| 1,500,000 HALF | $59.09 | 1.017342188 SOL ≈ $57.26 (−3.07%) | $58.56 (−0.90%) | $57.91 (−2.00%) |
| 15,000,000 HALF | $590.97 | 9.399257198 SOL ≈ $529.09 (−10.48%) | $560.15 (−5.22%) | $531.10 (−10.13%) |
| 75,000,000 HALF | $2,954.89 | 35.118821942 SOL ≈ $1,975.82 (−33.14%) | $2,346.89 (−20.58%) 🟠 | $1,939.80 (−34.35%) 🔴 |

\* Quoted 8 minutes earlier at a price of about $0.0000377.

**LEVER** (`52a6B3qpwGN9daQBTu8kvbXQVgThuiGMJE1mmCEgpump`), quotes 14:51–14:55 UTC, price about $0.000297. Jupiter showed $19.7k–$19.8k liquidity, so we take the two-sided `L` as about **$39,600**. That is an estimate: we didn't record GeckoTerminal's figure at the time.

| Sold | On paper | Jupiter quote | Old method (`R = L`, 0.4% fee) | Current method (`R = L/2`, 1% fee) |
|---|---|---|---|---|
| 3,459.84 LEVER | $1.03 | 0.017575533 SOL ≈ $1.01 (−1.9%†) | $1.03 (−0.40%) | $1.02 (−1.01%) |
| 333,500 LEVER | $99.22 | 1.710685336 SOL ≈ $98.30 (−0.93%) | $98.58 (−0.65%) | $97.74 (−1.49%) |
| 3,350,000 LEVER | $996.74 | 16.43850122 SOL ≈ $944.78 (−5.21%) | $968.38 (−2.85%) | $939.48 (−5.74%) |
| 16,800,000 LEVER | $4,998.62 | 69.078883176 SOL ≈ $3,973.09 (−20.52%) | $4,420.62 (−11.56%) | $3,951.15 (−20.96%) |

† Jupiter rounds dollar values to the cent, so the loss on a $1 sale can't be measured precisely.

**What we learned:**

- With CoinGecko's two-sided liquidity, the right depth is `R = L / 2`, the SOL side of the pool. That is the textbook constant-product model the brief started from.
- The old `R = L` setting was far too optimistic. It put HALF's 75M sale at a 20.6% loss ("Careful") when Jupiter quoted 33.1% ("Hard to exit").
- The fee differs by token: LEVER fits best near 0.4%, HALF near 2%. Part of HALF's gap is that Jupiter's dollar price for HALF sat about 1–2% above the pool's own price. A 1% fee is the compromise. All six sales of $59 and up land within 1.3 percentage points of Jupiter, and both tokens get the same flag Jupiter's loss would give.
- **Limits of this check:** two tokens, one day, both single pump.fun pools. Tokens with several pools or concentrated-liquidity pools (Orca Whirlpools, Raydium CLMM, Meteora DLMM) may behave differently. The method is a rough guide, not a quote.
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
