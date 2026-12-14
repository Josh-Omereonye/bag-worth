"""
currencies.py
-------------
The local currencies users can pick from. Every code here is one that
CoinGecko's /simple/price supports as a "vs_currency" (checked 14 Dec 2026
against /simple/supported_vs_currencies).

Each entry: code -> (flag, name, symbol)
"""

DEFAULT_CURRENCY = "ngn"

CURRENCIES = {
    "ngn": ("🇳🇬", "Nigerian naira", "₦"),
    "usd": ("🇺🇸", "US dollar", "$"),
    "eur": ("🇪🇺", "Euro", "€"),
    "gbp": ("🇬🇧", "British pound", "£"),
    "zar": ("🇿🇦", "South African rand", "R"),
    "inr": ("🇮🇳", "Indian rupee", "₹"),
    "pkr": ("🇵🇰", "Pakistani rupee", "₨"),
    "bdt": ("🇧🇩", "Bangladeshi taka", "৳"),
    "lkr": ("🇱🇰", "Sri Lankan rupee", "Rs "),
    "idr": ("🇮🇩", "Indonesian rupiah", "Rp "),
    "php": ("🇵🇭", "Philippine peso", "₱"),
    "vnd": ("🇻🇳", "Vietnamese dong", "₫"),
    "thb": ("🇹🇭", "Thai baht", "฿"),
    "myr": ("🇲🇾", "Malaysian ringgit", "RM "),
    "sgd": ("🇸🇬", "Singapore dollar", "S$"),
    "cny": ("🇨🇳", "Chinese yuan", "¥"),
    "jpy": ("🇯🇵", "Japanese yen", "¥"),
    "krw": ("🇰🇷", "South Korean won", "₩"),
    "hkd": ("🇭🇰", "Hong Kong dollar", "HK$"),
    "twd": ("🇹🇼", "New Taiwan dollar", "NT$"),
    "aud": ("🇦🇺", "Australian dollar", "A$"),
    "nzd": ("🇳🇿", "New Zealand dollar", "NZ$"),
    "cad": ("🇨🇦", "Canadian dollar", "C$"),
    "mxn": ("🇲🇽", "Mexican peso", "MX$"),
    "brl": ("🇧🇷", "Brazilian real", "R$"),
    "ars": ("🇦🇷", "Argentine peso", "AR$"),
    "clp": ("🇨🇱", "Chilean peso", "CLP$"),
    "chf": ("🇨🇭", "Swiss franc", "CHF "),
    "sek": ("🇸🇪", "Swedish krona", "kr "),
    "nok": ("🇳🇴", "Norwegian krone", "kr "),
    "dkk": ("🇩🇰", "Danish krone", "kr "),
    "pln": ("🇵🇱", "Polish zloty", "zł "),
    "czk": ("🇨🇿", "Czech koruna", "Kč "),
    "huf": ("🇭🇺", "Hungarian forint", "Ft "),
    "try": ("🇹🇷", "Turkish lira", "₺"),
    "uah": ("🇺🇦", "Ukrainian hryvnia", "₴"),
    "gel": ("🇬🇪", "Georgian lari", "₾"),
    "ils": ("🇮🇱", "Israeli shekel", "₪"),
    "aed": ("🇦🇪", "UAE dirham", "AED "),
    "sar": ("🇸🇦", "Saudi riyal", "SAR "),
    "kwd": ("🇰🇼", "Kuwaiti dinar", "KD "),
    "bhd": ("🇧🇭", "Bahraini dinar", "BD "),
}


def label(code: str) -> str:
    """Text shown in the dropdown, e.g. '🇳🇬 NGN · Nigerian naira'."""
    flag, name, _ = CURRENCIES[code]
    return f"{flag} {code.upper()} · {name}"


def symbol(code: str) -> str:
    return CURRENCIES[code][2]
