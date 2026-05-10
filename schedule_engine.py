"""Generate income event dates and amounts for 株式 / 債券."""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from typing import List, Optional, Tuple

# 単純日割り: 半年を182日とみなす
HALF_YEAR_DAYS = 182


def _safe_date(year: int, month: int, day: int) -> Optional[date]:
    try:
        last = monthrange(year, month)[1]
        if day > last:
            return date(year, month, last)
        return date(year, month, day)
    except ValueError:
        return None


def iter_yearly_payment_dates(
    year_from: int,
    year_to: int,
    month_1: int,
    day_1: int,
    month_2: Optional[int],
    day_2: Optional[int],
) -> List[date]:
    out: List[date] = []
    for y in range(year_from, year_to + 1):
        d1 = _safe_date(y, month_1, day_1)
        if d1:
            out.append(d1)
        if month_2 is not None and day_2 is not None:
            d2 = _safe_date(y, month_2, day_2)
            if d2:
                out.append(d2)
    return sorted(set(out))


def stock_payment_amounts(
    shares: float,
    dividend_per_share_annual: float,
    has_second_payment: bool,
) -> Tuple[float, float]:
    annual = float(shares) * float(dividend_per_share_annual)
    if has_second_payment:
        half = annual / 2.0
        return half, half
    return annual, 0.0


def generate_stock_schedule(
    *,
    shares: float,
    dividend_per_share_annual: float,
    payment_month_1: int,
    payment_day_1: int,
    payment_month_2: Optional[int],
    payment_day_2: Optional[int],
    year_from: int,
    year_to: int,
) -> List[Tuple[date, float]]:
    has_second = payment_month_2 is not None and payment_day_2 is not None
    amt_first, amt_second = stock_payment_amounts(
        shares, dividend_per_share_annual, has_second
    )
    dates = iter_yearly_payment_dates(
        year_from,
        year_to,
        payment_month_1,
        payment_day_1,
        payment_month_2,
        payment_day_2,
    )
    result: List[Tuple[date, float]] = []
    for d in dates:
        if has_second:
            y_ds = iter_yearly_payment_dates(
                d.year,
                d.year,
                payment_month_1,
                payment_day_1,
                payment_month_2,
                payment_day_2,
            )
            d_low = min(y_ds) if y_ds else d
            amt = amt_first if d == d_low else amt_second
        else:
            amt = amt_first
        result.append((d, round(amt, 2)))
    return result


def generate_bond_schedule(
    *,
    face_value: float,
    coupon_rate_pct: float,
    purchase_date: date,
    maturity_date: date,
    payment_month_1: int,
    payment_day_1: int,
    payment_month_2: Optional[int],
    payment_day_2: Optional[int],
) -> List[Tuple[date, float]]:
    if maturity_date < purchase_date:
        return []

    rate = float(coupon_rate_pct) / 100.0
    half_coupon = float(face_value) * rate / 2.0

    y0 = purchase_date.year
    y1 = maturity_date.year
    coupon_dates = iter_yearly_payment_dates(
        y0 - 1, y1 + 1, payment_month_1, payment_day_1, payment_month_2, payment_day_2
    )
    in_range = [d for d in coupon_dates if purchase_date <= d <= maturity_date]
    sorted_cd = sorted(set(in_range))

    result: List[Tuple[date, float]] = []
    boundary = purchase_date

    for cd in sorted_cd:
        period_end = cd
        if period_end <= boundary:
            continue
        days = (period_end - boundary).days
        if days <= 0:
            continue
        amt = half_coupon * (days / float(HALF_YEAR_DAYS))
        result.append((cd, round(amt, 2)))
        boundary = cd

    if boundary < maturity_date:
        days = (maturity_date - boundary).days
        if days > 0:
            amt = half_coupon * (days / float(HALF_YEAR_DAYS))
            result.append((maturity_date, round(amt, 2)))

    return result


def default_generation_year_range(today: date) -> Tuple[int, int]:
    """数年先まで生成（株式・再生成用）。"""
    return today.year, today.year + 5
