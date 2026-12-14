"""
solana_reader.py
----------------
Reads what a Solana wallet holds, using plain JSON-RPC calls over HTTP.

Read only: we never ask for a private key, never sign anything,
and never connect a wallet. All we need is the public address.

What we read:
  1. Native SOL balance            -> RPC method "getBalance"
  2. SPL tokens (classic program)  -> RPC method "getTokenAccountsByOwner"
  3. Token-2022 tokens             -> same method, different program id
"""

import requests

# --- Constants -------------------------------------------------------------

# The two token programs on Solana. Every token account belongs to one of them.
TOKEN_PROGRAM_ID = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM_ID = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"

# SOL has no mint account, but this "wrapped SOL" mint is the usual stand-in id.
SOL_MINT = "So11111111111111111111111111111111111111112"

# 1 SOL = 1,000,000,000 lamports
LAMPORTS_PER_SOL = 1_000_000_000

# The characters allowed in a base58 string (no 0, O, I or l).
BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


class RpcError(Exception):
    """Raised when the Solana RPC can't be reached or returns an error."""


# --- Address check ---------------------------------------------------------

def is_valid_solana_address(address: str) -> bool:
    """
    Return True if `address` looks like a real Solana public key.

    A Solana address is 32 bytes written in base58. We decode it ourselves
    (no extra library needed) and check that we get exactly 32 bytes.
    """
    if not address or not (32 <= len(address) <= 44):
        return False

    # Turn the base58 text into one big number...
    number = 0
    for char in address:
        index = BASE58_ALPHABET.find(char)
        if index == -1:          # a character that isn't allowed in base58
            return False
        number = number * 58 + index

    # ...then count how many bytes that number takes up.
    # Each leading "1" in base58 stands for a leading zero byte.
    leading_zeros = len(address) - len(address.lstrip("1"))
    byte_length = leading_zeros + (number.bit_length() + 7) // 8
    return byte_length == 32


# --- RPC helper ------------------------------------------------------------

def rpc_call(rpc_url: str, method: str, params: list, timeout: int = 20):
    """
    Send one JSON-RPC request to Solana and return its "result" part.
    Raises RpcError with a readable message if anything goes wrong.
    """
    payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    try:
        response = requests.post(rpc_url, json=payload, timeout=timeout)
    except requests.RequestException as exc:
        raise RpcError(f"Could not reach the Solana RPC ({exc.__class__.__name__}).") from exc

    if response.status_code == 429:
        raise RpcError("The Solana RPC is rate-limiting us (HTTP 429). Wait a moment and try again.")
    if response.status_code != 200:
        raise RpcError(f"The Solana RPC answered with HTTP {response.status_code}.")

    try:
        data = response.json()
    except ValueError as exc:
        raise RpcError("The Solana RPC sent back something that isn't JSON.") from exc

    if "error" in data:
        message = data["error"].get("message", "unknown error")
        raise RpcError(f"Solana RPC error: {message}")

    return data["result"]


# --- Reading balances ------------------------------------------------------

def get_sol_balance(rpc_url: str, owner: str) -> float:
    """Return the wallet's native SOL balance, in SOL (not lamports)."""
    result = rpc_call(rpc_url, "getBalance", [owner])
    return result["value"] / LAMPORTS_PER_SOL


def get_token_accounts(rpc_url: str, owner: str, program_id: str) -> list:
    """
    Return a list of token holdings for one token program.

    We ask for "jsonParsed" encoding so the RPC decodes each account for us
    and gives the mint, raw amount, decimals and UI amount directly.
    """
    params = [
        owner,
        {"programId": program_id},
        {"encoding": "jsonParsed"},
    ]
    result = rpc_call(rpc_url, "getTokenAccountsByOwner", params)

    holdings = []
    for account in result["value"]:
        info = account["account"]["data"]["parsed"]["info"]
        amount = info["tokenAmount"]
        holdings.append({
            "mint": info["mint"],
            "raw_amount": int(amount["amount"]),
            "decimals": amount["decimals"],
            # uiAmountString is exact; uiAmount can be null for huge numbers.
            "amount": float(amount["uiAmountString"]),
            "token_account": account["pubkey"],
        })
    return holdings


def read_wallet(rpc_url: str, owner: str) -> list:
    """
    Read everything the wallet holds and return one list of rows:
        {"mint", "program", "amount", "decimals", "accounts"}

    - Zero balances are skipped.
    - If a wallet has several accounts for the same mint, they are added up.
    - SOL comes first, then tokens sorted by mint.
    """
    rows = []

    sol = get_sol_balance(rpc_url, owner)
    if sol > 0:
        rows.append({"mint": SOL_MINT, "program": "Native SOL",
                     "amount": sol, "decimals": 9, "accounts": 1})

    for program_id, label in [(TOKEN_PROGRAM_ID, "Token"),
                              (TOKEN_2022_PROGRAM_ID, "Token-2022")]:
        totals = {}  # mint -> combined row
        for h in get_token_accounts(rpc_url, owner, program_id):
            if h["raw_amount"] == 0:
                continue  # skip empty token accounts
            row = totals.setdefault(h["mint"], {
                "mint": h["mint"], "program": label, "raw_amount": 0,
                "decimals": h["decimals"], "accounts": 0,
            })
            row["raw_amount"] += h["raw_amount"]
            row["accounts"] += 1

        for row in sorted(totals.values(), key=lambda r: r["mint"]):
            # Convert the summed raw amount to a human amount using decimals.
            row["amount"] = row.pop("raw_amount") / (10 ** row["decimals"])
            rows.append(row)

    return rows
