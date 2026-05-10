"""記録1件・年間サマリー用のカード画像（Pillow・保存時は Unsplash 写真を埋め込み）。"""

from __future__ import annotations

import io
from typing import Any, Dict, List, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont, ImageOps

from memorial_image import ACCENT, CARD, TEXT_MAIN, TEXT_SOFT

from ui.photos import CATEGORY_IMAGES, HERO_IMAGE, fetch_image_bytes

W_CARD = 920
BANNER_H_LOG = 132
H_LOG_CARD = 710
BANNER_H_YEAR = 108


def _try_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("meiryo.ttc", "YuGothM.ttc", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _palette_for_record(used_category: str) -> Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]:
    """背景グラデとアクセントバー色（カテゴリでわずかにトーンを変えるだけ）。"""
    cat = used_category or "その他"
    if cat == "再投資":
        return (248, 247, 244), (236, 234, 231), (94, 107, 99)
    if cat == "食事":
        return (255, 252, 248), (252, 246, 242), (165, 118, 105)
    if cat == "旅行":
        return (245, 249, 247), (236, 242, 240), (82, 118, 112)
    if cat == "体験":
        return (250, 246, 252), (242, 236, 246), (118, 98, 130)
    return (247, 247, 245), (240, 239, 236), (105, 105, 103)


def _gradient_bg_dual(
    img: Image.Image,
    draw: ImageDraw.ImageDraw,
    top_rgb: Tuple[int, int, int],
    bottom_rgb: Tuple[int, int, int],
) -> None:
    w, h = img.size
    for y in range(h):
        r = int(top_rgb[0] + (bottom_rgb[0] - top_rgb[0]) * y / h)
        g = int(top_rgb[1] + (bottom_rgb[1] - top_rgb[1]) * y / h)
        b = int(top_rgb[2] + (bottom_rgb[2] - top_rgb[2]) * y / h)
        draw.line([(0, y), (w, y)], fill=(r, g, b))


def _wrap_lines(text: str, font: ImageFont.ImageFont, max_px: int, draw: ImageDraw.ImageDraw) -> List[str]:
    if not text.strip():
        return []
    lines: List[str] = []
    for para in text.replace("\r\n", "\n").split("\n"):
        cur = ""
        for ch in para:
            trial = cur + ch
            bbox = draw.textbbox((0, 0), trial, font=font)
            if bbox[2] - bbox[0] <= max_px or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
    return lines[:14]


def _paste_photo_cover(
    dest: Image.Image,
    box: Tuple[int, int, int, int],
    url: str,
) -> bool:
    """横長ボックスに cover で貼り付け（取得失敗時は False）。"""
    raw = fetch_image_bytes(url)
    if not raw:
        return False
    try:
        src = Image.open(io.BytesIO(raw)).convert("RGB")
    except OSError:
        return False
    x0, y0, x1, y1 = box
    tw, th = x1 - x0, y1 - y0
    if tw <= 0 or th <= 0:
        return False
    fitted = ImageOps.fit(src, (tw, th), method=Image.Resampling.LANCZOS)
    dest.paste(fitted, (x0, y0))
    return True


def render_spending_log_card_png_bytes(
    *,
    payment_date: str,
    title: str,
    incoming_day_yen: int,
    spent_yen: int,
    note: str,
    used_category: str,
    seed: int,
) -> bytes:
    """記録1枚分。上部にカテゴリに対応する写真（Unsplash）を埋め込む。"""
    _ = seed  # API 互換のため残す
    top_c, bot_c, accent = _palette_for_record(used_category)

    img = Image.new("RGBA", (W_CARD, H_LOG_CARD), (255, 255, 255, 255))
    draw = ImageDraw.Draw(img)
    _gradient_bg_dual(img, draw, top_c, bot_c)

    m = 36
    inset = 14
    outline_soft = (228, 226, 223)
    draw.rounded_rectangle(
        [m, m, W_CARD - m, H_LOG_CARD - m],
        radius=22,
        fill=CARD,
        outline=outline_soft,
        width=1,
    )

    ix0, iy0 = m + inset, m + inset
    ix1 = W_CARD - m - inset
    iy1 = iy0 + BANNER_H_LOG
    photo_url = CATEGORY_IMAGES.get(used_category or "") or CATEGORY_IMAGES["その他"]
    had_photo = _paste_photo_cover(img, (ix0, iy0, ix1, iy1), photo_url)

    banner_bottom = iy1
    draw.line([(ix0, banner_bottom), (ix1, banner_bottom)], fill=(236, 234, 231), width=1)

    font_title = _try_font(26)
    font_body = _try_font(20)
    font_sm = _try_font(16)
    font_xs = _try_font(14)
    font_xx = _try_font(11)

    tx = m + 22
    ty = banner_bottom + 10
    if had_photo:
        draw.text((tx, ty), "Photo: Unsplash", fill=TEXT_SOFT, font=font_xx)
        ty += 18

    bar_x = m + 22
    bar_top = ty + 6
    bar_bottom = H_LOG_CARD - m - 28
    draw.rectangle([bar_x, bar_top, bar_x + 4, bar_bottom], fill=accent)

    tx = bar_x + 22
    ty = bar_top + 4

    draw.text((tx, ty), "記録", fill=accent, font=font_sm)
    ty += 30
    draw.text((tx, ty), f"カテゴリ　{used_category or '—'}", fill=TEXT_SOFT, font=font_xs)
    ty += 26
    draw.text((tx, ty), f"入金日　{payment_date}", fill=TEXT_SOFT, font=font_xs)
    ty += 28
    draw.text(
        (tx, ty),
        f"その日の入金（記録時点）　{incoming_day_yen:,} 円",
        fill=TEXT_SOFT,
        font=font_xs,
    )
    ty += 28
    draw.text((tx, ty), f"この記録で使った金額　{spent_yen:,} 円", fill=TEXT_MAIN, font=font_body)
    ty += 42
    t = (title or "（無題）")[:44]
    draw.text((tx, ty), t, fill=TEXT_MAIN, font=font_title)
    ty += 40

    note_lines = _wrap_lines(note or "", font_sm, W_CARD - tx - m - 20, draw)
    for line in note_lines[:7]:
        draw.text((tx, ty), line, fill=TEXT_SOFT, font=font_sm)
        ty += 24

    foot = "※入金額は保存時の内訳スナップショットに基づきます。"
    draw.text((tx, min(ty + 10, bar_bottom - 40)), foot, fill=TEXT_SOFT, font=_try_font(12))

    brand = "『貯めない』"
    font_brand = font_xs
    bbox = draw.textbbox((0, 0), brand, font=font_brand)
    draw.text(
        (tx, H_LOG_CARD - m - 26 - (bbox[3] - bbox[1])),
        brand,
        fill=accent,
        font=font_brand,
    )

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def incoming_total_from_breakdown(sb: Any) -> int:
    """source_breakdown JSON から、その日の入金合計（記録時点）を算出。"""
    if isinstance(sb, str):
        try:
            import json

            sb = json.loads(sb)
        except Exception:
            return 0
    if not isinstance(sb, list):
        return 0
    return int(round(sum(float(x.get("planned_amount") or 0) for x in sb)))


def logged_at_date_only(logged_at: Any) -> str:
    """記録日時を日付だけ（YYYY-MM-DD）に。"""
    if logged_at is None:
        return ""
    s = str(logged_at).strip()
    return s[:10] if len(s) >= 10 else s


def yearly_incoming_total_from_logs(logs: Sequence[Dict[str, Any]]) -> int:
    """年内記録から、入金日ごとの入金額を重複なく足した合計（同日複数記録は大きいスナップショットを採用）。"""
    by_pd: Dict[str, int] = {}
    for row in logs:
        pd = str(row.get("payment_date") or "")[:10]
        if not pd:
            continue
        inc = incoming_total_from_breakdown(row.get("source_breakdown"))
        by_pd[pd] = max(by_pd.get(pd, 0), inc)
    return sum(by_pd.values())


def yearly_spent_total_from_logs(logs: Sequence[Dict[str, Any]]) -> int:
    """その年内の記録の「使った金額」の単純合計。"""
    return int(
        round(sum(float(r.get("used_amount") or 0) for r in logs))
    )


def render_yearly_summary_card_png_bytes(
    *,
    year: int,
    summary: Dict[str, Any],
    logs: Sequence[Dict[str, Any]],
    seed: int,
) -> bytes:
    """年間サマリー。ヘッダの幾何装飾は使わず、区切り線とタイポのみ。"""
    _ = seed
    inc_year = yearly_incoming_total_from_logs(logs)
    spent_year = yearly_spent_total_from_logs(logs)
    line_h = 26
    summary_h = 140 + (len(summary.get("by_category") or []) + 2) * line_h
    est_body = 80 + len(logs) * 88
    body_h = min(max(400, est_body), 2600)
    header_extra = BANNER_H_YEAR + 40
    H = min(3600, header_extra + 220 + summary_h + body_h + 100)
    W = 920

    top_c, bot_c = (245, 244, 242), (236, 234, 230)
    accent = ACCENT

    img = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    draw = ImageDraw.Draw(img)
    _gradient_bg_dual(img, draw, top_c, bot_c)

    m = 38
    soft_outline = (228, 226, 223)
    draw.rounded_rectangle([m, m, W - m, H - m], radius=28, fill=CARD, outline=soft_outline, width=1)

    ix0, iy0 = m + 14, m + 14
    ix1 = W - m - 14
    iy1 = iy0 + BANNER_H_YEAR
    had_year_photo = _paste_photo_cover(img, (ix0, iy0, ix1, iy1), HERO_IMAGE)
    draw.line([(ix0, iy1), (ix1, iy1)], fill=(236, 234, 231), width=1)

    font_h = _try_font(28)
    font_m = _try_font(19)
    font_s = _try_font(16)
    font_xs = _try_font(14)
    font_xx = _try_font(11)

    y = iy1 + 12
    if had_year_photo:
        draw.text((m + 34, y), "Photo: Unsplash", fill=TEXT_SOFT, font=font_xx)
        y += 16

    draw.text((m + 34, y), f"{year}年の使い道", fill=TEXT_MAIN, font=font_h)
    y += 40
    draw.line([(m + 34, y), (W - m - 34, y)], fill=(236, 234, 231), width=1)
    y += 22
    draw.text((m + 34, y), "（入金日がこの年の記録のみ）", fill=TEXT_SOFT, font=font_xs)
    y += 36
    for ln in _wrap_lines(
        f"入金の見込み（重複なし） … {inc_year:,} 円",
        font_s,
        W - 2 * m - 60,
        draw,
    )[:2]:
        draw.text((m + 34, y), ln, fill=TEXT_MAIN, font=font_s)
        y += 26
    for ln in _wrap_lines(
        f"記録に残した額の合計 … {spent_year:,} 円",
        font_s,
        W - 2 * m - 60,
        draw,
    )[:2]:
        draw.text((m + 34, y), ln, fill=TEXT_MAIN, font=font_s)
        y += 26
    y += 14

    draw.text((m + 34, y), "カテゴリ別", fill=accent, font=font_m)
    y += 30
    for row in summary.get("by_category") or []:
        cat = row.get("used_category")
        amt = float(row.get("sum_used_amount") or 0)
        draw.text((m + 50, y), f"{cat} … {int(round(amt)):,} 円", fill=TEXT_MAIN, font=font_s)
        y += line_h

    y += 20
    draw.text((m + 34, y), "いつ・何に使ったか", fill=accent, font=font_m)
    y += 32

    wrap_w = W - 2 * m - 88
    max_y = H - m - 48
    truncated = False
    for row in logs:
        rec_d = logged_at_date_only(row.get("logged_at"))
        pd = str(row.get("payment_date") or "")[:10]
        tit = (row.get("used_title") or "（無題）")[:22]
        spent = int(float(row.get("used_amount") or 0))
        inc = incoming_total_from_breakdown(row.get("source_breakdown"))
        cat = row.get("used_category")
        line = (
            f"記録日 {rec_d} ／ 入金日 {pd} ／ {tit} ／ "
            f"入金 {inc:,}円 ・ 使った {spent:,}円 ／ {cat}"
        )
        for ln in _wrap_lines(line, font_xs, wrap_w, draw):
            if y > max_y:
                truncated = True
                break
            draw.text((m + 50, y), ln, fill=TEXT_MAIN, font=font_xs)
            y += line_h - 2
        if truncated:
            break
        y += 10
    if truncated:
        draw.text(
            (m + 50, min(y, max_y)),
            "…（続きはアプリの記録一覧で）",
            fill=TEXT_SOFT,
            font=font_xs,
        )

    draw.text((m + 34, H - m - 34), "『貯めない』", fill=accent, font=font_m)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()
