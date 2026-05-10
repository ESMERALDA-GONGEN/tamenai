"""記念画像生成（サーバー側 Pillow）。ファミリー向けのやわらかい配色。"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont


THEME_BG_TOP = (247, 246, 243)
THEME_BG_BOTTOM = (236, 234, 231)
CARD = (255, 255, 255)
ACCENT = (94, 107, 99)
TEXT_MAIN = (38, 40, 42)
TEXT_SOFT = (110, 112, 115)


def _try_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("meiryo.ttc", "YuGothM.ttc", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_memorial_card(
    *,
    title: str,
    subtitle: str,
    amount_yen: float,
    event_date: date,
    emoji: str,
    output_dir: str | Path,
    basename: str,
) -> str:
    """PNG を書き出し、ファイルパスを返す。"""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{basename}.png"

    w, h = 900, 560
    img = Image.new("RGB", (w, h), THEME_BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        r = int(THEME_BG_TOP[0] + (THEME_BG_BOTTOM[0] - THEME_BG_TOP[0]) * y / h)
        g = int(THEME_BG_TOP[1] + (THEME_BG_BOTTOM[1] - THEME_BG_TOP[1]) * y / h)
        b = int(THEME_BG_TOP[2] + (THEME_BG_BOTTOM[2] - THEME_BG_TOP[2]) * y / h)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    margin = 48
    draw.rounded_rectangle(
        [margin, margin, w - margin, h - margin],
        radius=36,
        fill=CARD,
        outline=ACCENT,
        width=4,
    )

    font_big = _try_font(40)
    font_mid = _try_font(26)
    font_sm = _try_font(22)
    font_xs = _try_font(18)

    def center_text(y: int, text: str, font: ImageFont.ImageFont, fill: tuple[int, int, int]) -> None:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text((w // 2 - tw // 2, y), text, fill=fill, font=font)

    center_text(88, emoji, font_big, ACCENT)
    center_text(175, title[:42], font_mid, TEXT_MAIN)
    if subtitle:
        center_text(228, subtitle[:80], font_sm, TEXT_SOFT)

    amt_txt = f"受取予定 {amount_yen:,.0f} 円"
    center_text(300, amt_txt, font_xs, TEXT_SOFT)

    day_txt = event_date.strftime("%Y年%m月%d日")
    center_text(338, day_txt, font_xs, TEXT_SOFT)

    brand = "『貯めない』利用予定"
    center_text(448, brand, font_sm, ACCENT)

    img.save(path, format="PNG")
    return os.path.abspath(path)
