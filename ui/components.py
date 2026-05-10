"""Streamlit 向けレイアウト（写真はバイト取得→st.image で表示）。"""

from __future__ import annotations

import streamlit as st

from .photos import CATEGORY_IMAGES, HERO_IMAGE, PHOTO_ATTRIBUTION, fetch_image_bytes


def hero_section(*, title: str, kicker: str, lead: str) -> None:
    """トップのヒーロー（横長写真 + タイポグラフィ）。写真は中央カラムで幅を抑える。"""
    data = fetch_image_bytes(HERO_IMAGE)
    _, mid, _ = st.columns([2.0, 5.0, 2.0])
    with mid:
        if data:
            st.image(data, use_container_width=True)
        else:
            st.caption(
                "写真を読み込めませんでした（ネットワークやファイアウォールを確認してください）。"
            )

    st.markdown(
        f"""
<div class="tn-hero-copy">
    <p class="tn-kicker">{kicker}</p>
    <h1 class="tn-display">{title}</h1>
    <p class="tn-lead">{lead}</p>
    <p class="tn-photo-credit">{PHOTO_ATTRIBUTION}</p>
</div>
        """,
        unsafe_allow_html=True,
    )


def section_title(text: str, *, subtle: str | None = None) -> None:
    """セクション見出し（強弱つき）。"""
    sub = f'<p class="tn-section-sub">{subtle}</p>' if subtle else ""
    st.markdown(
        f'<div class="tn-section-head"><h2 class="tn-section-title">{text}</h2>{sub}</div>',
        unsafe_allow_html=True,
    )


def prose_caption(text: str) -> None:
    st.markdown(f'<p class="tn-prose">{text}</p>', unsafe_allow_html=True)


def category_mood_banner(category: str) -> None:
    """選択カテゴリに合わせた横長ムード画像（ヒーより一回り狭く）。"""
    url = CATEGORY_IMAGES.get(category) or CATEGORY_IMAGES["その他"]
    data = fetch_image_bytes(url)
    _, mid, _ = st.columns([2.5, 4.5, 2.5])
    with mid:
        if data:
            st.image(data, use_container_width=True)
        else:
            st.caption("このカテゴリの写真を表示できませんでした（通信環境を確認してください）。")
