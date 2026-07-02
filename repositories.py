from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence

from supabase import Client

from fx_rates import jpy_rate_for_currency
from schedule_engine import (
    default_generation_year_range,
    generate_bond_schedule,
    generate_stock_schedule,
)

ASSET_TYPES_UI = ["株式", "債券"]
USE_CATEGORIES = ["食事", "旅行", "体験", "その他", "再投資"]


def _event_amount_local(row: Dict[str, Any]) -> float:
    return float(row.get("planned_amount_local") or row.get("planned_amount") or 0)


def _apply_latest_jpy_amounts(client: Client, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rate_cache: Dict[str, float] = {}
    for row in rows:
        currency = str(row.get("currency") or "JPY").upper()
        if currency not in rate_cache:
            rate_cache[currency] = jpy_rate_for_currency(client, currency)
        rate = rate_cache[currency]
        local_amount = _event_amount_local(row)
        row["currency"] = currency
        row["planned_amount_local"] = local_amount
        row["fx_rate_jpy"] = rate
        row["planned_amount"] = round(local_amount * rate, 2)
    return rows


def create_asset(client: Client, user_id: str, payload: Dict[str, Any]) -> Dict:
    row = {"user_id": user_id, **payload}
    return client.table("assets").insert(row).execute().data[0]


def get_asset(client: Client, user_id: str, asset_id: str) -> Optional[Dict]:
    res = (
        client.table("assets")
        .select("*")
        .eq("user_id", user_id)
        .eq("id", asset_id)
        .limit(1)
        .execute()
    )
    data = res.data or []
    return data[0] if data else None


def update_asset(
    client: Client, user_id: str, asset_id: str, payload: Dict[str, Any]
) -> None:
    client.table("assets").update(payload).eq("user_id", user_id).eq(
        "id", asset_id
    ).execute()


def delete_asset(client: Client, user_id: str, asset_id: str) -> None:
    client.table("assets").delete().eq("user_id", user_id).eq("id", asset_id).execute()


def list_assets(client: Client, user_id: str) -> List[Dict]:
    response = (
        client.table("assets")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at")
        .execute()
    )
    return response.data or []


def list_next_income_events_for_asset(
    client: Client,
    user_id: str,
    asset_id: str,
    from_date: date,
    limit: int,
) -> List[Dict[str, Any]]:
    """指定銘柄の、ある日以降で近い順の入金予定を最大 ``limit`` 件。"""
    if limit <= 0:
        return []
    res = (
        client.table("income_events")
        .select("id,scheduled_date,planned_amount,planned_amount_local,currency,fx_rate_jpy")
        .eq("user_id", user_id)
        .eq("asset_id", asset_id)
        .gte("scheduled_date", from_date.isoformat())
        .order("scheduled_date")
        .limit(limit)
        .execute()
    )
    return _apply_latest_jpy_amounts(client, res.data or [])


def delete_events_for_asset(client: Client, user_id: str, asset_id: str) -> None:
    client.table("income_events").delete().eq("user_id", user_id).eq(
        "asset_id", asset_id
    ).execute()


def _insert_events(
    client: Client,
    user_id: str,
    asset_id: str,
    schedule: List[tuple],
    *,
    currency: str,
    fx_rate_jpy: float,
) -> None:
    if not schedule:
        return
    rows = [
        {
            "user_id": user_id,
            "asset_id": asset_id,
            "scheduled_date": str(d),
            "planned_amount": round(float(amt) * float(fx_rate_jpy), 2),
            "planned_amount_local": float(amt),
            "currency": currency,
            "fx_rate_jpy": float(fx_rate_jpy),
            "memo": "",
        }
        for d, amt in schedule
    ]
    client.table("income_events").insert(rows).execute()


def regenerate_income_events(client: Client, user_id: str, asset_id: str) -> Optional[str]:
    asset = get_asset(client, user_id, asset_id)
    if not asset:
        return "資産が見つかりません。"

    delete_events_for_asset(client, user_id, asset_id)

    today = date.today()
    y_from, y_to = default_generation_year_range(today)
    currency = str(asset.get("currency") or "JPY").upper()
    fx_rate = jpy_rate_for_currency(client, currency)

    if asset["asset_type"] == "株式":
        try:
            sh = float(asset.get("stock_shares") or 0)
            dps = float(asset.get("stock_dividend_per_share_annual") or 0)
            m1 = int(asset.get("payment_month_1") or 0)
            d1 = int(asset.get("payment_day_1") or 0)
            m2 = asset.get("payment_month_2")
            d2 = asset.get("payment_day_2")
        except (TypeError, ValueError):
            return "株式の数値が不正です。"
        if sh <= 0 or dps < 0 or m1 < 1 or d1 < 1:
            return "株式: 株数・1株あたり年間配当・1回目の入金月日を確認してください。"
        sched = generate_stock_schedule(
            shares=sh,
            dividend_per_share_annual=dps,
            payment_month_1=m1,
            payment_day_1=d1,
            payment_month_2=int(m2) if m2 is not None else None,
            payment_day_2=int(d2) if d2 is not None else None,
            year_from=y_from,
            year_to=y_to,
        )
        _insert_events(
            client,
            user_id,
            asset_id,
            sched,
            currency=currency,
            fx_rate_jpy=fx_rate,
        )
        return None

    if asset["asset_type"] == "債券":
        try:
            face = float(asset.get("bond_face_value") or 0)
            coupon = float(asset.get("bond_coupon_rate_pct") or 0)
            pd = asset.get("bond_purchase_date")
            md = asset.get("bond_maturity_date")
            m1 = int(asset.get("payment_month_1") or 0)
            d1 = int(asset.get("payment_day_1") or 0)
            m2 = asset.get("payment_month_2")
            d2 = asset.get("payment_day_2")
        except (TypeError, ValueError):
            return "債券の数値が不正です。"
        if face <= 0 or coupon < 0 or not pd or not md:
            return "債券: 額面・クーポン年率・購入日・満期日を確認してください。"
        if m1 < 1 or d1 < 1:
            return "債券: 1回目の入金月日を確認してください。"
        purchase = date.fromisoformat(str(pd))
        maturity = date.fromisoformat(str(md))
        if m2 is None or d2 is None:
            return "債券: 2回目の入金月日も入力してください（利払い年2回のため）。"
        sched = generate_bond_schedule(
            face_value=face,
            coupon_rate_pct=coupon,
            purchase_date=purchase,
            maturity_date=maturity,
            payment_month_1=m1,
            payment_day_1=d1,
            payment_month_2=int(m2),
            payment_day_2=int(d2),
        )
        _insert_events(
            client,
            user_id,
            asset_id,
            sched,
            currency=currency,
            fx_rate_jpy=fx_rate,
        )
        return None

    return "対応していない資産種類です。"


def list_upcoming_events(client: Client, user_id: str) -> List[Dict]:
    today = date.today().isoformat()
    response = (
        client.table("income_events")
        .select("id,scheduled_date,planned_amount,planned_amount_local,currency,fx_rate_jpy,memo,asset:assets(name,asset_type,currency)")
        .eq("user_id", user_id)
        .gte("scheduled_date", today)
        .order("scheduled_date")
        .execute()
    )
    return _apply_latest_jpy_amounts(client, response.data or [])


def list_upcoming_events_horizon(
    client: Client, user_id: str, *, days: int = 365
) -> List[Dict]:
    """今日から指定日数先までの入金予定（一覧・左パネル用）。"""
    today = date.today()
    end = today + timedelta(days=days)
    response = (
        client.table("income_events")
        .select("id,scheduled_date,planned_amount,planned_amount_local,currency,fx_rate_jpy,memo,asset:assets(name,asset_type,currency)")
        .eq("user_id", user_id)
        .gte("scheduled_date", str(today))
        .lte("scheduled_date", str(end))
        .order("scheduled_date")
        .execute()
    )
    return _apply_latest_jpy_amounts(client, response.data or [])


def list_events_between(
    client: Client, user_id: str, start: date, end: date
) -> List[Dict]:
    response = (
        client.table("income_events")
        .select(
            "id,scheduled_date,planned_amount,planned_amount_local,currency,fx_rate_jpy,memo,asset_id,asset:assets(name,asset_type,currency)"
        )
        .eq("user_id", user_id)
        .gte("scheduled_date", str(start))
        .lte("scheduled_date", str(end))
        .order("scheduled_date")
        .execute()
    )
    return _apply_latest_jpy_amounts(client, response.data or [])


def get_event(client: Client, user_id: str, event_id: str) -> Optional[Dict]:
    response = (
        client.table("income_events")
        .select(
            "id,scheduled_date,planned_amount,planned_amount_local,currency,fx_rate_jpy,memo,asset_id,asset:assets(name,asset_type,currency)"
        )
        .eq("user_id", user_id)
        .eq("id", event_id)
        .limit(1)
        .execute()
    )
    data = _apply_latest_jpy_amounts(client, response.data or [])
    return data[0] if data else None


def build_source_breakdown_from_events(events: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """その日の入金予定から、記録用の内訳スナップショットを作る。"""
    out: List[Dict[str, Any]] = []
    for ev in events:
        ast = ev.get("asset") or {}
        currency = str(ev.get("currency") or ast.get("currency") or "JPY").upper()
        local_amount = _event_amount_local(ev)
        fx_rate = float(ev.get("fx_rate_jpy") or 1)
        jpy_amount = float(ev.get("planned_amount") or 0)
        out.append(
            {
                "income_event_id": str(ev["id"]),
                "asset_name": ast.get("name") or "",
                "planned_amount": jpy_amount,
                "planned_amount_jpy": jpy_amount,
                "planned_amount_local": local_amount,
                "currency": currency,
                "fx_rate_jpy": fx_rate,
            }
        )
    return out


def list_income_events_on_date(
    client: Client, user_id: str, payment_date: date
) -> List[Dict]:
    ds = payment_date.isoformat()
    response = (
        client.table("income_events")
        .select("id,scheduled_date,planned_amount,planned_amount_local,currency,fx_rate_jpy,asset:assets(name,asset_type,currency)")
        .eq("user_id", user_id)
        .eq("scheduled_date", ds)
        .execute()
    )
    rows = _apply_latest_jpy_amounts(client, response.data or [])
    rows.sort(key=lambda e: ((e.get("asset") or {}).get("name") or ""))
    return rows


def list_log_ids_for_payment_date(
    client: Client, user_id: str, payment_date: date
) -> List[str]:
    """同一入金日の記録ID一覧（1入金日1記録のチェック用）。"""
    response = (
        client.table("spending_logs")
        .select("id")
        .eq("user_id", user_id)
        .eq("payment_date", payment_date.isoformat())
        .execute()
    )
    rows = response.data or []
    return [str(r["id"]) for r in rows]


def payment_date_has_other_log(
    client: Client,
    user_id: str,
    payment_date: date,
    exclude_log_id: Optional[str],
) -> bool:
    """exclude 以外で同じ入金日に記録があるか（更新時の重複防止）。"""
    ids = list_log_ids_for_payment_date(client, user_id, payment_date)
    if exclude_log_id:
        ex = str(exclude_log_id)
        ids = [i for i in ids if i != ex]
    return len(ids) > 0


def create_spending_log(
    client: Client,
    user_id: str,
    payment_date: date,
    source_breakdown: List[Dict[str, Any]],
    used_category: str,
    used_title: str,
    used_amount: float,
    note: str,
) -> None:
    payload: Dict[str, Any] = {
        "user_id": user_id,
        "payment_date": payment_date.isoformat(),
        "source_breakdown": source_breakdown,
        "used_category": used_category,
        "used_title": used_title,
        "used_amount": float(used_amount),
        "note": note,
    }
    client.table("spending_logs").insert(payload).execute()


def get_spending_log(
    client: Client, user_id: str, log_id: str
) -> Optional[Dict]:
    response = (
        client.table("spending_logs")
        .select("*")
        .eq("user_id", user_id)
        .eq("id", log_id)
        .limit(1)
        .execute()
    )
    data = response.data or []
    return data[0] if data else None


def update_spending_log(
    client: Client,
    user_id: str,
    log_id: str,
    payment_date: date,
    source_breakdown: List[Dict[str, Any]],
    used_category: str,
    used_title: str,
    used_amount: float,
    note: str,
) -> None:
    client.table("spending_logs").update(
        {
            "payment_date": payment_date.isoformat(),
            "source_breakdown": source_breakdown,
            "used_category": used_category,
            "used_title": used_title,
            "used_amount": float(used_amount),
            "note": note,
            "income_event_id": None,
        }
    ).eq("user_id", user_id).eq("id", log_id).execute()


def delete_spending_log(client: Client, user_id: str, log_id: str) -> None:
    client.table("spending_logs").delete().eq("user_id", user_id).eq("id", log_id).execute()


def get_payment_dates_with_logs(client: Client, user_id: str) -> set:
    response = (
        client.table("spending_logs")
        .select("payment_date")
        .eq("user_id", user_id)
        .execute()
    )
    rows = response.data or []
    return {str(r["payment_date"])[:10] for r in rows if r.get("payment_date")}


def list_all_spending_logs_for_display(client: Client, user_id: str, limit: int = 500) -> List[Dict]:
    response = (
        client.table("spending_logs")
        .select(
            "id,logged_at,payment_date,source_breakdown,used_category,"
            "used_title,used_amount,note"
        )
        .eq("user_id", user_id)
        .order("payment_date", desc=True)
        .order("logged_at", desc=True)
        .limit(limit)
        .execute()
    )
    return response.data or []


def list_suggestion_master(client: Client) -> List[Dict]:
    response = (
        client.table("suggestion_master")
        .select("id,category,price_min,price_max,title,description,icon_key")
        .order("price_max")
        .execute()
    )
    return response.data or []


def replace_usage_plan(
    client: Client,
    user_id: str,
    income_event_id: str,
    suggestion_master_id: Optional[str],
    title: str,
    note: str,
    icon_key: str,
) -> Dict:
    client.table("usage_plans").delete().eq("user_id", user_id).eq(
        "income_event_id", income_event_id
    ).execute()
    payload = {
        "user_id": user_id,
        "income_event_id": income_event_id,
        "suggestion_master_id": suggestion_master_id,
        "title": title,
        "note": note,
        "icon_key": icon_key,
    }
    return client.table("usage_plans").insert(payload).execute().data[0]


def update_usage_plan_image(client: Client, user_id: str, plan_id: str, image_path: str) -> None:
    client.table("usage_plans").update({"image_path": image_path}).eq(
        "user_id", user_id
    ).eq("id", plan_id).execute()


def update_usage_plan_content(
    client: Client, user_id: str, plan_id: str, title: str, note: str
) -> None:
    client.table("usage_plans").update({"title": title, "note": note}).eq(
        "user_id", user_id
    ).eq("id", plan_id).execute()


def get_usage_plan_for_event(client: Client, user_id: str, event_id: str) -> Optional[Dict]:
    res = (
        client.table("usage_plans")
        .select("*")
        .eq("user_id", user_id)
        .eq("income_event_id", event_id)
        .limit(1)
        .execute()
    )
    data = res.data or []
    return data[0] if data else None


def get_yearly_summary(client: Client, user_id: str, year: int) -> Dict[str, List[Dict]]:
    """入金日 payment_date の年で集計（表示年＝いつ入金があったかの年）。"""
    logs = (
        client.table("spending_logs")
        .select("used_category,used_amount,payment_date")
        .eq("user_id", user_id)
        .gte("payment_date", f"{year}-01-01")
        .lte("payment_date", f"{year}-12-31")
        .execute()
        .data
        or []
    )

    by_category_map: Dict[str, float] = {}

    for row in logs:
        amount = float(row.get("used_amount", 0) or 0)
        category = row.get("used_category", "未分類")
        by_category_map[category] = by_category_map.get(category, 0.0) + amount

    by_category = [
        {"used_category": key, "sum_used_amount": value}
        for key, value in by_category_map.items()
    ]

    return {"by_category": by_category}


def list_spending_logs_in_year(client: Client, user_id: str, year: int) -> List[Dict]:
    """入金日 payment_date がその暦年に入る行（get_yearly_summary と同じ年の切り方）。"""
    rows = (
        client.table("spending_logs")
        .select(
            "logged_at,payment_date,source_breakdown,used_title,used_amount,note,used_category"
        )
        .eq("user_id", user_id)
        .gte("payment_date", f"{year}-01-01")
        .lte("payment_date", f"{year}-12-31")
        .order("payment_date", desc=False)
        .execute()
        .data
        or []
    )
    return list(rows)
