from typing import Dict, List


# カテゴリは絵文字よりタイポ・写真で表現する（金融っぽい記号は使わない）
CATEGORY_ICONS: dict[str, str] = {}


def pick_suggestions(amount: float, master_rows: List[Dict]) -> Dict[str, List[Dict]]:
    """カテゴリ別レコメンド。マスタは食事・旅行・体験のみ。「その他」「再投資」は常に空。"""
    result = {"食事": [], "旅行": [], "体験": [], "その他": [], "再投資": []}
    sorted_rows = sorted(master_rows, key=lambda row: row["price_max"])

    for row in sorted_rows:
        category = row.get("category")
        if category not in result or category == "その他":
            continue

        min_price = float(row.get("price_min", 0))
        max_price = float(row.get("price_max", 0))
        if min_price <= amount <= max_price:
            result[category].append(row)

    for category in ("食事", "旅行", "体験"):
        if len(result[category]) < 3:
            for row in sorted_rows:
                if row.get("category") != category:
                    continue
                max_price = float(row.get("price_max", 0))
                if max_price <= amount and row not in result[category]:
                    result[category].append(row)
                if len(result[category]) >= 3:
                    break
        result[category] = result[category][:3]

    return result
