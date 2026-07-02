"""User identity via personal bottle link (?bottle=uuid) or DEFAULT_USER_ID override."""

from __future__ import annotations

import os
import uuid
from typing import Optional

import streamlit as st

BOTTLE_PARAM = "bottle"
SESSION_KEY = "bottle_user_id"


def _is_valid_bottle_id(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False


def create_bottle_user_id() -> str:
    return str(uuid.uuid4())


def build_bottle_url(user_id: str) -> str:
    base = os.getenv("APP_BASE_URL", "").strip().rstrip("/")
    suffix = f"?{BOTTLE_PARAM}={user_id}"
    if base:
        return f"{base}{suffix}"
    return suffix


def clear_bottle_session() -> None:
    st.session_state.pop(SESSION_KEY, None)
    if BOTTLE_PARAM in st.query_params:
        del st.query_params[BOTTLE_PARAM]


def get_current_user_id() -> Optional[str]:
    """Return active user_id, or None until a bottle link is established."""
    override = os.getenv("DEFAULT_USER_ID", "").strip()
    if override:
        return override

    qp = st.query_params.get(BOTTLE_PARAM)
    if qp:
        bottle_id = qp[0] if isinstance(qp, list) else str(qp)
        if _is_valid_bottle_id(bottle_id):
            st.session_state[SESSION_KEY] = bottle_id
            return bottle_id

    session_id = st.session_state.get(SESSION_KEY)
    if session_id and _is_valid_bottle_id(str(session_id)):
        return str(session_id)

    return None


def render_bottle_gate() -> None:
    st.markdown('<p class="tn-kicker">Welcome</p>', unsafe_allow_html=True)
    st.markdown('<p class="tn-display">あなた専用の瓶</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="tn-lead">'
        "配当・利金を人生に使うための、あなただけのスペースです。"
        "PCでもスマホでも、同じURLを開けば同じデータが見られます。"
        "</p>",
        unsafe_allow_html=True,
    )
    st.caption("ログインやパスワードは不要です。専用URLがそのまま鍵になります。")

    if st.button("自分の瓶を作る", type="primary", use_container_width=True):
        new_id = create_bottle_user_id()
        st.session_state[SESSION_KEY] = new_id
        st.query_params[BOTTLE_PARAM] = new_id
        st.rerun()


def render_bottle_sidebar(user_id: str) -> None:
    with st.sidebar.expander("あなたの瓶", expanded=False):
        st.caption("このURLをブックマークしてください（PC・スマホ共通）")
        st.code(build_bottle_url(user_id), language=None)
        st.caption(f"user_id: {user_id[:8]}…")
        if st.button("別の瓶に切り替える", use_container_width=True):
            clear_bottle_session()
            st.rerun()
