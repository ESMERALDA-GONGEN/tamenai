"""
Unsplash の写真 URL（横長・ライセンス: Unsplash 利用規約に従う）。
AI 生成画像は使わない。

※ ixlib / auto=format は公式が推奨するホットリンク形式。
"""

from __future__ import annotations

import urllib.error
import urllib.request

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def fetch_image_bytes(url: str, *, timeout_sec: float = 25.0) -> bytes | None:
    """外部画像をサーバー側で取得（HTML img より CSP／環境差で安定しやすい）。"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            return resp.read()
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return None


def _u(path_id: str, w: int) -> str:
    """images.unsplash.com 向けの標準クエリ。"""
    return (
        f"https://images.unsplash.com/{path_id}"
        f"?ixlib=rb-4.0.3&auto=format&fit=crop&w={w}&q=85"
    )


# ヒーロー：カフェ・テーブル（画像 ID は実際に 200 が返るものだけ使用）
HERO_IMAGE = _u("photo-1495474472287-4d71bcdd2085", 1600)

# カテゴリ別ムード（記録・レコメンド周り）
CATEGORY_IMAGES: dict[str, str] = {
    "食事": _u("photo-1546069901-ba9599a7e63c", 1200),
    "旅行": _u("photo-1506905925346-21bda4d32df4", 1200),
    "体験": _u("photo-1511671782779-c97d3d27a1d4", 1200),
    "その他": _u("photo-1470071459604-3b5ec3a7fe05", 1200),
    "再投資": _u("photo-1524758631624-e2822e304c36", 1200),
}

PHOTO_ATTRIBUTION = "Photos: Unsplash"
