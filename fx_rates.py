"""USD/JPY exchange rate lookup with Supabase fallback."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import date
from typing import Any, Optional

from supabase import Client

RATE_API_URL = "https://open.er-api.com/v6/latest/USD"
_TODAY_RATE_CACHE: dict[str, float] = {}


def _fetch_usd_jpy_from_api(timeout_sec: float = 8.0) -> tuple[float, Optional[date]]:
    req = urllib.request.Request(
        RATE_API_URL,
        headers={"User-Agent": "tameinai/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))

    result = str(data.get("result") or "").lower()
    rates = data.get("rates") or {}
    rate = rates.get("JPY")
    if result != "success" or rate is None:
        raise RuntimeError("USD/JPY レートを取得できませんでした。")

    as_of = None
    date_text = data.get("time_last_update_utc")
    if date_text:
        try:
            # Example: "Sat, 16 May 2026 00:00:01 +0000"
            from email.utils import parsedate_to_datetime

            as_of = parsedate_to_datetime(str(date_text)).date()
        except (TypeError, ValueError, OSError):
            as_of = None

    return float(rate), as_of


def _save_rate(
    client: Client,
    *,
    base_currency: str,
    quote_currency: str,
    rate: float,
    as_of: Optional[date],
) -> None:
    client.table("fx_rates").insert(
        {
            "base_currency": base_currency,
            "quote_currency": quote_currency,
            "rate": float(rate),
            "as_of": as_of.isoformat() if as_of else None,
        }
    ).execute()


def _latest_saved_rate(
    client: Client, *, base_currency: str, quote_currency: str
) -> Optional[float]:
    res = (
        client.table("fx_rates")
        .select("rate")
        .eq("base_currency", base_currency)
        .eq("quote_currency", quote_currency)
        .order("fetched_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = res.data or []
    if not rows:
        return None
    return float(rows[0]["rate"])


def latest_usd_jpy(client: Client) -> float:
    """Return latest USD/JPY. Falls back to the most recently saved value."""
    cache_key = date.today().isoformat()
    if cache_key in _TODAY_RATE_CACHE:
        return _TODAY_RATE_CACHE[cache_key]
    try:
        rate, as_of = _fetch_usd_jpy_from_api()
        try:
            _save_rate(
                client,
                base_currency="USD",
                quote_currency="JPY",
                rate=rate,
                as_of=as_of,
            )
        except Exception:
            # RLS などでキャッシュ保存できない環境でも、取得できた最新レートは使う。
            pass
        _TODAY_RATE_CACHE[cache_key] = rate
        return rate
    except (urllib.error.URLError, OSError, TimeoutError, ValueError, RuntimeError):
        try:
            saved = _latest_saved_rate(
                client, base_currency="USD", quote_currency="JPY"
            )
        except Exception:
            saved = None
        if saved is not None:
            _TODAY_RATE_CACHE[cache_key] = saved
            return saved
        raise RuntimeError(
            "USD/JPY レートを取得できませんでした。ネットワークを確認して再試行してください。"
        )


def jpy_rate_for_currency(client: Client, currency: str) -> float:
    cur = (currency or "JPY").upper()
    if cur == "JPY":
        return 1.0
    if cur == "USD":
        return latest_usd_jpy(client)
    raise RuntimeError(f"未対応の通貨です: {currency}")
