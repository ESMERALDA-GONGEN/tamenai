"""資産ごとの投資額・年間配当・利金の表示用（将来は時価に差し替え可能）。"""

from __future__ import annotations

from typing import Any, Dict, Optional


def investment_amount_yen(asset: Dict[str, Any]) -> Optional[float]:
    """当初の投資額。株式は stock_investment_yen、債券は額面。"""
    at = asset.get("asset_type")
    if at == "株式":
        v = asset.get("stock_investment_yen")
        if v is None:
            return None
        return float(v)
    if at == "債券":
        return float(asset.get("bond_face_value") or 0)
    return None


def annual_cashflow_yen(asset: Dict[str, Any]) -> float:
    """年間の配当・クーポン相当（概算）。株式=株数×年間1株配当、債券=額面×クーポン率。"""
    at = asset.get("asset_type")
    if at == "株式":
        sh = float(asset.get("stock_shares") or 0)
        dps = float(asset.get("stock_dividend_per_share_annual") or 0)
        return sh * dps
    if at == "債券":
        face = float(asset.get("bond_face_value") or 0)
        c = float(asset.get("bond_coupon_rate_pct") or 0)
        return face * c / 100.0
    return 0.0


def format_investment_cell(asset: Dict[str, Any]) -> str:
    v = investment_amount_yen(asset)
    if v is None:
        return "—"
    currency = str(asset.get("currency") or "JPY")
    if currency == "USD":
        return f"USD {v:,.2f}"
    return f"{int(round(v)):,}円"


def format_annual_cell(asset: Dict[str, Any]) -> str:
    v = annual_cashflow_yen(asset)
    currency = str(asset.get("currency") or "JPY")
    if currency == "USD":
        return f"USD {v:,.2f}"
    return f"{int(round(v)):,}円"
