"""Tests for solana_reader.py. Run with:  pytest"""

import solana_reader as sr


def test_valid_addresses():
    assert sr.is_valid_solana_address(sr.TOKEN_PROGRAM_ID)
    assert sr.is_valid_solana_address(sr.SOL_MINT)
    assert sr.is_valid_solana_address("11111111111111111111111111111111")  # system program


def test_invalid_addresses():
    assert not sr.is_valid_solana_address("")
    assert not sr.is_valid_solana_address("hello")
    assert not sr.is_valid_solana_address("0x52908400098527886E0F7030069857D2E4169EE7")  # Ethereum
    assert not sr.is_valid_solana_address(sr.TOKEN_PROGRAM_ID[:-1] + "0")  # 0 isn't base58


def _fake_account(mint, raw, decimals):
    """Build one fake jsonParsed token account, shaped like the real RPC reply."""
    return {
        "pubkey": "acct",
        "account": {"data": {"parsed": {"info": {
            "mint": mint,
            "tokenAmount": {"amount": str(raw), "decimals": decimals,
                            "uiAmountString": str(raw / 10 ** decimals)},
        }}}},
    }


def test_read_wallet_skips_zero_and_merges(monkeypatch):
    # Pretend RPC: 2.5 SOL, mint A in two accounts, mint B empty, one Token-2022 mint.
    def fake_rpc(url, method, params, timeout=20):
        if method == "getBalance":
            return {"value": 2_500_000_000}
        if params[1]["programId"] == sr.TOKEN_PROGRAM_ID:
            return {"value": [_fake_account("A", 1_000_000, 6),
                              _fake_account("A", 500_000, 6),
                              _fake_account("B", 0, 6)]}
        return {"value": [_fake_account("C", 42, 0)]}

    monkeypatch.setattr(sr, "rpc_call", fake_rpc)
    rows = sr.read_wallet("http://fake", "owner")

    assert [r["mint"] for r in rows] == [sr.SOL_MINT, "A", "C"]
    assert rows[0]["amount"] == 2.5
    assert rows[1]["amount"] == 1.5 and rows[1]["accounts"] == 2
    assert rows[2]["program"] == "Token-2022"
