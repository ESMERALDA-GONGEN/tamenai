"""グローバル CSS（ミニマル・余白・単色アクセント）。"""

from __future__ import annotations

import streamlit as st

# アクセントは 1 色のみ（灰みグリーン）。金融の赤緑・派手なブルーは使わない。
TN_CSS = """
<style>
:root {
  --tn-accent: #5E6B63;
  --tn-accent-soft: rgba(94, 107, 99, 0.14);
  --tn-bg: #F5F4F1;
  --tn-surface: #FFFFFF;
  --tn-text: #1C1C1C;
  --tn-muted: #6B6B6B;
  --tn-line: rgba(28, 28, 28, 0.08);
  --tn-shadow: 0 10px 40px rgba(15, 23, 42, 0.06);
  --tn-radius-lg: 22px;
  --tn-radius-md: 14px;
}

/* アプリ全体の下地 */
div[data-testid="stAppViewContainer"] > .main {
  background-color: var(--tn-bg) !important;
}
section[data-testid="stSidebar"] {
  background-color: var(--tn-surface) !important;
  border-right: 1px solid var(--tn-line) !important;
}
section[data-testid="stSidebar"] .block-container {
  padding-top: 2rem !important;
}

.block-container {
  padding-top: 2rem !important;
  padding-bottom: 4rem !important;
  max-width: 920px !important;
}

/* ヘッダを薄く */
header[data-testid="stHeader"] {
  background: transparent !important;
}

/* Streamlit 標準感を抑える */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}

/* タイポ */
h1, h2, h3 {
  font-weight: 600 !important;
  letter-spacing: -0.02em !important;
  color: var(--tn-text) !important;
}
.tn-display {
  font-weight: 600;
  letter-spacing: -0.03em;
  font-size: clamp(1.75rem, 5vw, 2.35rem);
  margin: 0 0 0.35rem 0;
  color: var(--tn-text);
}
.tn-kicker {
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.22em;
  color: var(--tn-muted);
  margin: 0 0 0.75rem 0;
}
.tn-lead {
  font-size: 1.02rem;
  line-height: 1.65;
  color: var(--tn-muted);
  margin: 0 0 0.5rem 0;
  max-width: 36rem;
}
.tn-photo-credit {
  font-size: 0.68rem;
  color: #9a9a9a;
  margin: 0.75rem 0 0 0;
}

/* ヒーロー・ムード写真（st.image）：画面幅に収め、高さも抑える */
.tn-hero-copy {
  margin-top: 1.15rem;
}
section[data-testid="stAppViewContainer"] main [data-testid="stImage"] img {
  border-radius: var(--tn-radius-lg) !important;
  box-shadow: var(--tn-shadow);
  width: 100% !important;
  max-height: min(200px, 28vh) !important;
  object-fit: cover !important;
}
section[data-testid="stAppViewContainer"] main [data-testid="stImage"] {
  max-width: 100%;
}

/* セクション見出し */
.tn-section-head {
  margin: 2.25rem 0 1rem 0;
}
.tn-section-title {
  font-size: 1.15rem !important;
  font-weight: 600 !important;
  margin: 0 !important;
  color: var(--tn-text) !important;
}
.tn-section-sub {
  font-size: 0.88rem;
  color: var(--tn-muted);
  margin: 0.4rem 0 0 0;
  line-height: 1.55;
}
.tn-prose {
  font-size: 0.88rem;
  color: var(--tn-muted);
  line-height: 1.65;
  margin: 0 0 1rem 0;
}

/* カード風コンテナ（border 付き vertical block） */
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--tn-surface) !important;
  border: 1px solid var(--tn-line) !important;
  border-radius: var(--tn-radius-lg) !important;
  box-shadow: var(--tn-shadow) !important;
  padding: 0.5rem 0.75rem 1rem 0.75rem !important;
}

/* メトリクス */
div[data-testid="stMetric"] {
  background: var(--tn-surface) !important;
  border: 1px solid var(--tn-line) !important;
  border-radius: var(--tn-radius-md) !important;
  padding: 1rem 1.1rem !important;
  box-shadow: none !important;
}
div[data-testid="stMetric"] label {
  color: var(--tn-muted) !important;
  font-size: 0.78rem !important;
  font-weight: 500 !important;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
  color: var(--tn-text) !important;
  font-weight: 600 !important;
}

/* Expander */
div[data-testid="stExpander"] {
  background: var(--tn-surface) !important;
  border-radius: var(--tn-radius-md) !important;
  border: 1px solid var(--tn-line) !important;
  box-shadow: none !important;
}

/* ボタン：小さめ・角丸 */
.stButton > button {
  border-radius: 999px !important;
  font-size: 0.82rem !important;
  font-weight: 500 !important;
  padding: 0.35rem 0.95rem !important;
  border: 1px solid var(--tn-line) !important;
  background: var(--tn-surface) !important;
  color: var(--tn-text) !important;
}
.stButton > button[kind="primary"] {
  background: var(--tn-accent) !important;
  color: #fafafa !important;
  border-color: var(--tn-accent) !important;
}

/* フォーム入力の密度を下げる */
div[data-testid="stTextInput"] input,
div[data-testid="stNumberInput"] input,
div[data-testid="stTextArea"] textarea {
  border-radius: 12px !important;
  border-color: var(--tn-line) !important;
}

/* サイドバー・ラジオ */
div[data-testid="stSidebar"] .stRadio label {
  font-size: 0.95rem !important;
}

/* データフレームを業務感から弱める */
[data-testid="stDataFrame"] {
  border-radius: var(--tn-radius-md) !important;
  overflow: hidden;
}
[data-testid="stDataFrame"] > div {
  border: 1px solid var(--tn-line) !important;
  border-radius: var(--tn-radius-md) !important;
}

/* アラートを柔らかく */
div[data-baseweb="notification"] {
  border-radius: var(--tn-radius-md) !important;
}

/* カレンダー日セルのキャプション */
div[data-testid="column"] .stCaption {
  font-size: 0.68rem !important;
}
</style>
"""


def inject_global_styles() -> None:
    st.markdown(TN_CSS, unsafe_allow_html=True)
