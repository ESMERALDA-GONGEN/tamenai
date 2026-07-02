import html
import json
import os
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import streamlit as st
from dotenv import load_dotenv

# pandas は環境によって DLL がアプリ制御でブロックされやすいため使わない

# ローカルの .env を先に読み、Streamlit secrets より優先（st.secrets に古い例 URL が残っていると上書きされていた）
_APP_DIR = Path(__file__).resolve().parent
load_dotenv(_APP_DIR / ".env", override=True, encoding="utf-8-sig")

# Streamlit Community Cloud の Secrets を os.environ に載せる（.env が無い環境向けのみ補完）
try:
    for _k in ("SUPABASE_URL", "SUPABASE_KEY", "DEFAULT_USER_ID"):
        if _k in st.secrets and not (os.environ.get(_k) or "").strip():
            os.environ[_k] = str(st.secrets[_k])
except Exception:
    pass

from asset_metrics import format_investment_cell
from auth import get_current_user_id, render_bottle_gate, render_bottle_sidebar
from record_cards import (
    incoming_total_from_breakdown,
    logged_at_date_only,
    render_spending_log_card_png_bytes,
    render_yearly_summary_card_png_bytes,
    yearly_incoming_total_from_logs,
    yearly_spent_total_from_logs,
)
from repositories import (
    ASSET_TYPES_UI,
    USE_CATEGORIES,
    build_source_breakdown_from_events,
    create_asset,
    create_spending_log,
    delete_asset,
    delete_spending_log,
    get_asset,
    get_spending_log,
    get_yearly_summary,
    list_spending_logs_in_year,
    list_all_spending_logs_for_display,
    list_assets,
    list_next_income_events_for_asset,
    list_income_events_on_date,
    list_suggestion_master,
    list_log_ids_for_payment_date,
    list_upcoming_events_horizon,
    payment_date_has_other_log,
    regenerate_income_events,
    update_asset,
    update_spending_log,
)
from suggestions import pick_suggestions
from supabase_client import get_supabase_client
from ui.components import (
    category_mood_banner,
    hero_section,
    prose_caption,
    section_title,
)
from ui.experience_copy import experience_hint_for_amount
from ui.photos import CATEGORY_IMAGES
from ui.theme import inject_global_styles

CURRENCIES_UI = ["JPY", "USD"]


def _parse_asset_date(val) -> Optional[date]:
    if val is None:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def _bond_maturity_display(asset: dict) -> str:
    if (asset.get("asset_type") or "") != "債券":
        return "—"
    d = _parse_asset_date(asset.get("bond_maturity_date"))
    return d.isoformat() if d else "—"


def _format_breakdown_cell(sb: Any) -> str:
    if sb is None:
        return ""
    if isinstance(sb, str):
        try:
            sb = json.loads(sb)
        except (json.JSONDecodeError, TypeError):
            return sb
    if not isinstance(sb, list):
        return ""
    parts = []
    for item in sb:
        name = item.get("asset_name") or "?"
        amt = float(item.get("planned_amount") or 0)
        currency = str(item.get("currency") or "JPY")
        local = float(item.get("planned_amount_local") or amt)
        fx = float(item.get("fx_rate_jpy") or 1)
        if currency == "USD":
            parts.append(f"{name} {int(amt):,}円（USD {local:,.2f} × {fx:,.2f}）")
        else:
            parts.append(f"{name} {int(amt):,}円")
    return " / ".join(parts)


def _event_amount_caption(ev: dict) -> str:
    amt = int(float(ev.get("planned_amount") or 0))
    currency = str(ev.get("currency") or "JPY")
    if currency == "USD":
        local = float(ev.get("planned_amount_local") or 0)
        fx = float(ev.get("fx_rate_jpy") or 0)
        return f"{amt:,}円（USD {local:,.2f} × {fx:,.2f}）"
    return f"{amt:,}円"


def _asset_name_with_type(asset: dict | None) -> str:
    if not asset:
        return ""
    name = asset.get("name") or ""
    asset_type = asset.get("asset_type") or ""
    return f"{name}（{asset_type}）" if asset_type else name


def _spending_logs_table_rows(rows: list) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for r in rows:
        inc = incoming_total_from_breakdown(r.get("source_breakdown"))
        spent = int(float(r.get("used_amount") or 0))
        out.append(
            {
                "記録日": logged_at_date_only(r.get("logged_at")),
                "入金日": r.get("payment_date"),
                "その日の入金合計": inc,
                "この記録で使った額": spent,
                "入金の内訳": _format_breakdown_cell(r.get("source_breakdown")),
                "カテゴリ": r.get("used_category"),
                "タイトル": r.get("used_title"),
                "メモ": r.get("note"),
            }
        )
    return out


def _markdown_table(rows: list[dict], columns: list[tuple[str, str]]) -> str:
    def cell(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float):
            value = int(value) if value.is_integer() else round(value, 2)
        return str(value).replace("|", "\\|").replace("\n", " ")

    header = "| " + " | ".join(label for label, _ in columns) + " |"
    sep = "| " + " | ".join("---" for _ in columns) + " |"
    body = [
        "| " + " | ".join(cell(row.get(key)) for _, key in columns) + " |"
        for row in rows
    ]
    return "\n".join([header, sep, *body])


def _render_decided_plan_banner(ds: str, row: dict, *, incoming_total: float) -> None:
    category = str(row.get("used_category") or "その他")
    title = str(row.get("used_title") or "（無題）")
    amount = int(float(row.get("used_amount") or 0))
    incoming = int(float(incoming_total or 0))
    image_url = CATEGORY_IMAGES.get(category) or CATEGORY_IMAGES["その他"]
    st.markdown(
        f"""
<div class="tn-decided-banner" style="background-image: linear-gradient(90deg, rgba(20, 24, 22, 0.70), rgba(20, 24, 22, 0.18)), url('{html.escape(image_url)}');">
  <div class="tn-decided-date">{html.escape(ds)}</div>
  <div class="tn-decided-title">{html.escape(title)}</div>
  <div class="tn-decided-meta">{html.escape(category)} / {amount:,}円</div>
  <div class="tn-decided-meta">配当利金合計: {incoming:,}円</div>
</div>
        """,
        unsafe_allow_html=True,
    )


def _render_decided_inline_edit(row: dict) -> None:
    rid = str(row["id"])
    payment_day = _parse_asset_date(row.get("payment_date"))
    if payment_day is None:
        st.error("入金日を読み込めません。")
        return

    category = str(row.get("used_category") or USE_CATEGORIES[0])
    category_index = USE_CATEGORIES.index(category) if category in USE_CATEGORIES else 0
    with st.form(f"inline_decided_edit_{rid}"):
        edited_category = st.selectbox(
            "カテゴリ",
            USE_CATEGORIES,
            index=category_index,
            key=f"inline_cat_{rid}",
        )
        edited_title = st.text_input(
            "タイトル",
            value=row.get("used_title") or "",
            key=f"inline_title_{rid}",
        )
        edited_amount = st.number_input(
            "金額（円）",
            min_value=0,
            step=1,
            value=int(float(row.get("used_amount") or 0)),
            format="%d",
            key=f"inline_amount_{rid}",
        )
        edited_note = st.text_area(
            "メモ",
            value=row.get("note") or "",
            key=f"inline_note_{rid}",
        )
        save = st.form_submit_button("保存")
        if save:
            day_events = list_income_events_on_date(client, user_id, payment_day)
            if day_events:
                breakdown = build_source_breakdown_from_events(day_events)
            else:
                existing_breakdown = row.get("source_breakdown") or []
                if isinstance(existing_breakdown, str):
                    try:
                        existing_breakdown = json.loads(existing_breakdown)
                    except (json.JSONDecodeError, TypeError):
                        existing_breakdown = []
                breakdown = existing_breakdown if isinstance(existing_breakdown, list) else []
            update_spending_log(
                client,
                user_id,
                rid,
                payment_day,
                breakdown,
                edited_category,
                edited_title,
                float(edited_amount),
                edited_note,
            )
            st.session_state.inline_edit_log_id = None
            st.success("更新しました。")
            st.rerun()

    if st.button("編集を閉じる", key=f"inline_cancel_{rid}"):
        st.session_state.inline_edit_log_id = None
        st.rerun()


def _render_payment_day_detail(ds: str) -> None:
    pay_dt = date.fromisoformat(ds)
    day_events = list_income_events_on_date(client, user_id, pay_dt)
    day_total = sum(float(e["planned_amount"]) for e in day_events)

    with st.container(border=True):
        st.markdown(f"**{ds}**")
        st.caption(f"この日の入金の見込み　**{day_total:,.0f}円**")
        prose_caption(experience_hint_for_amount(day_total))
        if day_events:
            st.caption("内訳（保存時の根拠）")
            for ev in day_events:
                an = _asset_name_with_type(ev.get("asset"))
                st.caption(f"{an}　{_event_amount_caption(ev)}")

    master_rows = list_suggestion_master(client)
    suggestions = pick_suggestions(day_total, master_rows)

    st.caption("カテゴリ")
    u_cols = st.columns(len(USE_CATEGORIES))
    for i, uc in enumerate(USE_CATEGORIES):
        with u_cols[i]:
            if st.button(
                uc,
                key=f"pick_cat_{ds}_{uc}",
                use_container_width=True,
                type="primary" if st.session_state.sel_category == uc else "secondary",
            ):
                st.session_state.sel_category = uc
                st.rerun()

    sel_cat = st.session_state.sel_category
    category_mood_banner(sel_cat)
    st.markdown(f"**{sel_cat}** のひとこと候補（**{day_total:,.0f}円** 付近）")
    cat_rows = suggestions.get(sel_cat, [])
    if sel_cat == "その他":
        st.caption("タイトル・メモに自由に書いてください。")
    elif sel_cat == "再投資":
        st.caption("タイトル・メモで内容を書いてください。")
    elif not cat_rows:
        st.caption("候補はありません。自由にどうぞ。")
    else:
        for row in cat_rows:
            st.write(f"**{row.get('title','')}**")
            if row.get("description"):
                st.caption(row["description"])

    st.markdown("")
    st.caption("使い道の記録")
    with st.form(f"usage_log_form_{ds}"):
        used_title = st.text_input("タイトル")
        used_amount = st.number_input(
            "金額（円）",
            min_value=0,
            step=1,
            value=0,
            format="%d",
        )
        note = st.text_area("メモ")
        submitted = st.form_submit_button("記録を保存")
        if submitted:
            if not day_events:
                st.error("この日に入金予定がありません。")
            elif list_log_ids_for_payment_date(client, user_id, pay_dt):
                st.error("この入金日は記録済みです。一覧から編集するか、別の入金日を選んでください。")
            else:
                breakdown = build_source_breakdown_from_events(day_events)
                create_spending_log(
                    client,
                    user_id,
                    pay_dt,
                    breakdown,
                    st.session_state.sel_category,
                    used_title,
                    float(used_amount),
                    note,
                )
                st.success("保存しました。")
                st.rerun()


st.set_page_config(
    page_title="貯めない",
    page_icon="✿",
    layout="wide",
    initial_sidebar_state="collapsed",
)
inject_global_styles()

try:
    client = get_supabase_client()
except Exception as exc:
    st.error(f"Supabase接続エラー: {exc}")
    st.stop()

user_id = get_current_user_id()
if not user_id:
    render_bottle_gate()
    st.stop()

menu_pages = ["トップ", "資産情報", "登録・編集"]
menu_default = st.session_state.pop("main_menu_page", "トップ")
page = st.sidebar.radio(
    "メニュー",
    menu_pages,
    index=menu_pages.index(menu_default) if menu_default in menu_pages else 0,
)
st.sidebar.markdown("---")
render_bottle_sidebar(user_id)

if page == "トップ":

    today = date.today()
    horizon_end = today + timedelta(days=365)
    if "selected_payment_date" not in st.session_state:
        st.session_state.selected_payment_date = None
    if "sel_category" not in st.session_state:
        st.session_state.sel_category = USE_CATEGORIES[0]
    if "editing_log_id" not in st.session_state:
        st.session_state.editing_log_id = None
    if "edit_synced_for" not in st.session_state:
        st.session_state.edit_synced_for = None
    if "inline_edit_log_id" not in st.session_state:
        st.session_state.inline_edit_log_id = None
    if "summary_year" not in st.session_state:
        st.session_state.summary_year = date.today().year

    events = list_upcoming_events_horizon(client, user_id, days=365)
    log_rows = list_all_spending_logs_for_display(client, user_id)
    past_log_rows = []
    for row in log_rows:
        payment_day = _parse_asset_date(row.get("payment_date"))
        if payment_day and payment_day < today:
            past_log_rows.append(row)
    logs_by_payment_date = {
        str(r.get("payment_date"))[:10]: r for r in log_rows if r.get("payment_date")
    }
    date_keys = sorted({str(e["scheduled_date"])[:10] for e in events})
    if date_keys:
        sel = st.session_state.selected_payment_date
        if sel and sel not in date_keys:
            st.session_state.selected_payment_date = None
    else:
        st.session_state.selected_payment_date = None

    hero_section(
        title="『貯めない』",
        kicker="TAMEINAI",
        lead="配当や利金を、暮らしの予定に変える手帖。",
    )

    with st.container(border=True):
        section_title(
            "次に使う日",
            subtle=f"{horizon_end.isoformat()} まで",
        )
        if not events:
            prose_caption("予定はまだありません。「登録・編集」から銘柄を追加すると、ここに並び始めます。")
        else:
            by_pay_date: dict[str, list] = defaultdict(list)
            for ev in events:
                by_pay_date[str(ev["scheduled_date"])].append(ev)

            for ds in sorted(by_pay_date.keys()):
                evs = sorted(
                    by_pay_date[ds],
                    key=lambda e: (e.get("asset") or {}).get("name") or "",
                )
                total = sum(float(e["planned_amount"]) for e in evs)
                decided_log = logs_by_payment_date.get(ds)
                if decided_log:
                    _render_decided_plan_banner(ds, decided_log, incoming_total=total)
                    decided_id = str(decided_log["id"])
                    _, edit_col = st.columns([4, 1])
                    with edit_col:
                        if st.button(
                            "編集",
                            key=f"inline_edit_open_{decided_id}",
                            use_container_width=True,
                        ):
                            st.session_state.inline_edit_log_id = decided_id
                            st.rerun()
                    if st.session_state.inline_edit_log_id == decided_id:
                        _render_decided_inline_edit(decided_log)
                else:
                    label_row = f"{ds}　合計 {int(total):,}円（使い道を入力する）"
                    is_sel = st.session_state.selected_payment_date == ds
                    if st.button(
                        label_row,
                        key=f"daterow_{ds}",
                        use_container_width=True,
                        type="primary" if is_sel else "secondary",
                    ):
                        st.session_state.selected_payment_date = None if is_sel else ds
                        st.session_state.inline_edit_log_id = None
                        st.rerun()
                    for ev in evs:
                        an = _asset_name_with_type(ev.get("asset"))
                        st.caption(f"・{an} … {_event_amount_caption(ev)}")
                    if is_sel and not st.session_state.editing_log_id:
                        _render_payment_day_detail(ds)
                st.markdown("")

    st.markdown("---")
    section_title(
        "これまでの記録",
        subtle="今日より前のものだけ。",
    )
    edit_id = st.session_state.editing_log_id
    if edit_id:
        elog = get_spending_log(client, user_id, edit_id)
        if not elog:
            st.session_state.editing_log_id = None
            st.session_state.edit_synced_for = None
            st.rerun()
        else:
            if st.session_state.edit_synced_for != edit_id:
                st.session_state.sel_category = elog["used_category"]
                st.session_state.edit_synced_for = edit_id

            st.caption("この記録を編集中です")
            if st.button("編集をやめる"):
                st.session_state.editing_log_id = None
                st.session_state.edit_synced_for = None
                st.rerun()

            epd = st.date_input(
                "入金日",
                value=date.fromisoformat(str(elog["payment_date"])[:10]),
                key=f"edit_pd_{edit_id}",
            )
            evs_e = list_income_events_on_date(client, user_id, epd)
            bd_e = build_source_breakdown_from_events(evs_e)
            st.caption("この日の入金内訳（保存時に記録へ保存されます）")
            if not evs_e:
                st.warning(
                    "この日には入金予定がありません。日付を変えるか、登録・編集で予定を確認してください。"
                )
            else:
                for line in bd_e:
                    currency = str(line.get("currency") or "JPY")
                    amount_jpy = int(float(line.get("planned_amount") or 0))
                    if currency == "USD":
                        local = float(line.get("planned_amount_local") or 0)
                        fx = float(line.get("fx_rate_jpy") or 0)
                        st.caption(
                            f"・{line['asset_name']} … {amount_jpy:,}円（USD {local:,.2f} × {fx:,.2f}）"
                        )
                    else:
                        st.caption(f"・{line['asset_name']} … {amount_jpy:,}円")

            total_edit = (
                sum(float(e["planned_amount"]) for e in evs_e) if evs_e else 0.0
            )
            if evs_e:
                prose_caption(experience_hint_for_amount(total_edit))
            master_edit = list_suggestion_master(client)
            sugg_edit = pick_suggestions(total_edit, master_edit)

            st.caption("カテゴリ")
            ec_cols = st.columns(len(USE_CATEGORIES))
            for i, uc in enumerate(USE_CATEGORIES):
                with ec_cols[i]:
                    if st.button(
                        uc,
                        key=f"edit_pick_cat_{uc}_{edit_id}",
                        use_container_width=True,
                        type="primary"
                        if st.session_state.sel_category == uc
                        else "secondary",
                    ):
                        st.session_state.sel_category = uc
                        st.rerun()

            sel_ce = st.session_state.sel_category
            category_mood_banner(sel_ce)
            st.markdown(f"**{sel_ce}** のひとこと候補（**{total_edit:,.0f}円** 付近）")
            rows_ce = sugg_edit.get(sel_ce, [])
            if sel_ce == "その他":
                st.caption("タイトル・メモに自由に書いてください。")
            elif sel_ce == "再投資":
                st.caption("タイトル・メモで内容を書いてください。")
            elif not rows_ce:
                st.caption("候補はありません。")
            else:
                for row in rows_ce:
                    st.write(f"**{row.get('title','')}**")
                    if row.get("description"):
                        st.caption(row["description"])

            with st.form(f"edit_log_form_{edit_id}"):
                used_title_e = st.text_input(
                    "タイトル", value=elog.get("used_title") or ""
                )
                used_amount_e = st.number_input(
                    "金額（円）",
                    min_value=0,
                    step=1,
                    value=int(float(elog.get("used_amount") or 0)),
                    format="%d",
                )
                note_e = st.text_area("メモ", value=elog.get("note") or "")
                save_e = st.form_submit_button("更新して保存")
                if save_e:
                    if not evs_e:
                        st.error("入金予定がない日には保存できません。")
                    elif payment_date_has_other_log(
                        client, user_id, epd, str(edit_id)
                    ):
                        st.error(
                            "その入金日には別の記録があります。入金日を変えるか、"
                            "一覧から別の行を編集してください。"
                        )
                    else:
                        update_spending_log(
                            client,
                            user_id,
                            edit_id,
                            epd,
                            bd_e,
                            st.session_state.sel_category,
                            used_title_e,
                            float(used_amount_e),
                            note_e,
                        )
                        st.session_state.editing_log_id = None
                        st.session_state.edit_synced_for = None
                        st.success("更新しました。")
                        st.rerun()

    if past_log_rows:
        for row in past_log_rows:
            rid = row["id"]
            pd_str = str(row.get("payment_date") or "")[:10]
            title_s = row.get("used_title") or "（無題）"
            amt_s = int(float(row.get("used_amount") or 0))
            incoming_day = incoming_total_from_breakdown(row.get("source_breakdown"))
            with st.container(border=True):
                line1 = f"**{pd_str}**　{title_s}　·　{row.get('used_category')}"
                c_main, c_img = st.columns([3, 1])
                with c_main:
                    st.markdown(line1)
                    st.caption(
                        f"その日の入金（記録時点） {incoming_day:,}円　／　使った額 {amt_s:,}円"
                    )
                    br = _format_breakdown_cell(row.get("source_breakdown"))
                    if br:
                        st.caption(br)
                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button(
                            "編集", key=f"log_edit_{rid}", use_container_width=True
                        ):
                            st.session_state.editing_log_id = rid
                            st.rerun()
                    with b2:
                        if st.button(
                            "削除", key=f"log_del_{rid}", use_container_width=True
                        ):
                            delete_spending_log(client, user_id, rid)
                            if st.session_state.editing_log_id == rid:
                                st.session_state.editing_log_id = None
                                st.session_state.edit_synced_for = None
                            st.success("削除しました。")
                            st.rerun()
                with c_img:
                    note_s = str(row.get("note") or "")
                    png = render_spending_log_card_png_bytes(
                        payment_date=pd_str,
                        title=str(row.get("used_title") or ""),
                        incoming_day_yen=incoming_day,
                        spent_yen=amt_s,
                        note=note_s,
                        used_category=str(row.get("used_category") or ""),
                        seed=sum(ord(c) for c in str(rid)) % (2**31),
                    )
                    st.download_button(
                        "画像を保存",
                        data=png,
                        file_name=f"tameinai_log_{str(rid)[:8]}.png",
                        mime="image/png",
                        key=f"dl_log_{rid}",
                        use_container_width=True,
                    )
                st.markdown("")

        with st.expander("まとめて表で見る", expanded=False):
            st.markdown(
                _markdown_table(
                    _spending_logs_table_rows(past_log_rows),
                    [
                        ("記録日", "記録日"),
                        ("入金日", "入金日"),
                        ("入金合計", "その日の入金合計"),
                        ("使った額", "この記録で使った額"),
                        ("カテゴリ", "カテゴリ"),
                        ("タイトル", "タイトル"),
                    ],
                )
            )
    else:
        st.caption("まだありません。")

    st.markdown("---")
    with st.expander("年間の振り返り", expanded=True):
        sy = st.number_input(
            "集計する年",
            min_value=2000,
            max_value=2100,
            value=int(st.session_state.summary_year),
            step=1,
            key="top_summary_year_input",
        )
        st.session_state.summary_year = sy
        yint = int(sy)
        summary_top = get_yearly_summary(client, user_id, yint)
        logs_in_year_top = list_spending_logs_in_year(client, user_id, yint)
        incoming_year_total = yearly_incoming_total_from_logs(logs_in_year_top)
        spent_year_total = yearly_spent_total_from_logs(logs_in_year_top)
        m_in, m_sp = st.columns(2)
        with m_in:
            st.metric(
                "その年に入ったお金（目安）",
                f"{incoming_year_total:,}円",
                help="同一の入金日は一度だけ数えます（昔のデータで重複がある場合は内訳の大きい方）。",
            )
        with m_sp:
            st.metric(
                "記録に残した額の合計",
                f"{spent_year_total:,}円",
                help="入金日がその年にあたる記録だけを足しています。",
            )
        y_seed_top = (yint * 10007) % (2**31)
        year_png_top = render_yearly_summary_card_png_bytes(
            year=yint, summary=summary_top, logs=logs_in_year_top, seed=y_seed_top
        )
        st.image(year_png_top, use_container_width=True)
        st.caption("カテゴリ別")
        if summary_top["by_category"]:
            category_rows = [
                {
                    "カテゴリ": row.get("used_category"),
                    "合計": f"{int(float(row.get('sum_used_amount') or 0)):,}円",
                }
                for row in summary_top["by_category"]
            ]
            st.markdown(
                _markdown_table(category_rows, [("カテゴリ", "カテゴリ"), ("合計", "合計")])
            )
        else:
            st.caption("データなし")


elif page == "資産情報":
    hero_section(
        title="『貯めない』",
        kicker="ライフスタイル",
        lead="配当や利金の予定を眺めて、使い道を想像するための場所です。"
        "資産額を追うより、次の休日や食卓を思い浮かべることを大切にしています。",
    )
    section_title(
        "資産情報",
        subtle="銘柄ごとの参照情報と、次に近い入金予定です。",
    )
    assets_page = list_assets(client, user_id)
    if assets_page:
        for a in sorted(
            assets_page, key=lambda x: (x.get("asset_type") or "", x.get("name") or "")
        ):
            with st.container(border=True):
                n1, n2 = st.columns((5, 4))
                with n1:
                    st.markdown(f"**{a.get('name')}**")
                    st.caption(a.get("asset_type"))
                with n2:
                    st.caption(f"当初の投資額（参考） {format_investment_cell(a)}")
                    if (a.get("asset_type") or "") == "債券":
                        st.caption(f"満期 {_bond_maturity_display(a)}")
                aid = str(a.get("id") or "")
                if aid:
                    st.caption("入金見込み（近い2回）")
                    upcoming = list_next_income_events_for_asset(
                        client, user_id, aid, date.today(), 2
                    )
                    if upcoming:
                        for ev in upcoming:
                            ds_ev = str(ev.get("scheduled_date") or "")[:10]
                            st.caption(f"・{ds_ev}　{_event_amount_caption(ev)}")
                    else:
                        st.caption("直近の入金予定はありません。「登録・編集」で予定を生成してください。")
    else:
        prose_caption("まだ銘柄がありません。")

    st.markdown("---")
    if st.button("登録・編集ページへ", use_container_width=True):
        st.session_state.main_menu_page = "登録・編集"
        st.rerun()


elif page == "登録・編集":
    section_title(
        "登録・編集",
        subtle="銘柄と入金のリズムを、静かに整えます。数字はあくまで目安です。",
    )
    if "reg_selected_asset_id" not in st.session_state:
        st.session_state.reg_selected_asset_id = None

    reg_tab_new, reg_tab_edit = st.tabs(["新規", "編集"])

    with reg_tab_new:
        st.caption("銘柄の種類を選ぶと、入力項目が切り替わります。")
        asset_type = st.selectbox("種類", ASSET_TYPES_UI, key="reg_new_asset_type")
        currency = st.selectbox("通貨", CURRENCIES_UI, key="new_currency")

        with st.form("asset_form_new"):
            name = st.text_input("資産名")
            memo = st.text_area("メモ")

            st.markdown("##### 入金予定日（毎年繰り返し）※月・日")
            pm1 = st.number_input("1回目の月", min_value=1, max_value=12, value=3)
            pd1 = st.number_input("1回目の日", min_value=1, max_value=31, value=31)
            use_second = st.checkbox("2回目も入力する", value=True)
            pm2 = st.number_input("2回目の月", min_value=1, max_value=12, value=9)
            pd2 = st.number_input("2回目の日", min_value=1, max_value=31, value=30)

            stock_shares = 0.0
            dps = 0.0
            stock_inv = 0
            face = 0.0
            coupon = 0.0
            bpurchase: Optional[date] = None
            bmaturity: Optional[date] = None

            if asset_type == "株式":
                st.markdown("##### 株式の入力")
                unit = "円" if currency == "JPY" else "USD"
                stock_shares = st.number_input(
                    "株数",
                    min_value=0.0,
                    step=1.0,
                    value=100.0,
                    key="new_stock_shares",
                )
                dps = st.number_input(
                    f"1株あたり年間配当（{unit}）",
                    min_value=0.0,
                    step=1.0,
                    value=0.0,
                    key="new_dps",
                )
                stock_inv = st.number_input(
                    f"投資額（当初・{unit}）",
                    min_value=0,
                    step=10000,
                    value=0,
                    format="%d",
                    key="new_stock_inv",
                )
            elif asset_type == "債券":
                st.markdown("##### 債券の入力")
                unit = "円" if currency == "JPY" else "USD"
                face = st.number_input(
                    f"額面（{unit}）",
                    min_value=0.0,
                    step=10000.0,
                    value=1000000.0,
                    key="new_face",
                )
                coupon = st.number_input(
                    "クーポン年率（%）",
                    min_value=0.0,
                    step=0.01,
                    value=0.0,
                    key="new_coupon",
                )
                bpurchase = st.date_input("購入日", value=date.today(), key="new_bp")
                bmaturity = st.date_input("満期日", value=date.today(), key="new_bm")

            submitted = st.form_submit_button("資産を保存し配当予定を生成")

            if submitted:
                if not name.strip():
                    st.warning("資産名は必須です。")
                elif asset_type == "債券" and not use_second:
                    st.error(
                        "債券は年2回の利払いのため、「2回目も入力する」にチェックし、2回目の月日を入力してください。"
                    )
                else:
                    payload: dict = {
                        "name": name.strip(),
                        "asset_type": asset_type,
                        "currency": currency,
                        "memo": memo,
                        "payment_month_1": int(pm1),
                        "payment_day_1": int(pd1),
                        "payment_month_2": int(pm2) if use_second else None,
                        "payment_day_2": int(pd2) if use_second else None,
                        "stock_shares": float(stock_shares) if asset_type == "株式" else None,
                        "stock_dividend_per_share_annual": float(dps)
                        if asset_type == "株式"
                        else None,
                        "stock_investment_yen": float(stock_inv)
                        if asset_type == "株式"
                        else None,
                        "bond_face_value": float(face) if asset_type == "債券" else None,
                        "bond_coupon_rate_pct": float(coupon)
                        if asset_type == "債券"
                        else None,
                        "bond_purchase_date": str(bpurchase)
                        if asset_type == "債券" and bpurchase
                        else None,
                        "bond_maturity_date": str(bmaturity)
                        if asset_type == "債券" and bmaturity
                        else None,
                    }
                    row = create_asset(client, user_id, payload)
                    err = regenerate_income_events(client, user_id, row["id"])
                    if err:
                        st.error(err)
                    else:
                        st.success("資産を保存し、配当・利金予定を生成しました。")

    with reg_tab_edit:
        assets = list_assets(client, user_id)
        if not assets:
            st.info("資産がありません。")
        else:
            st.markdown("##### 編集する資産")
            sorted_assets = sorted(
                assets, key=lambda x: (x.get("asset_type") or "", x.get("name") or "")
            )
            for ax in sorted_assets:
                is_selected = st.session_state.reg_selected_asset_id == ax["id"]
                with st.container(border=True):
                    main_col, action_col = st.columns([4, 1])
                    with main_col:
                        st.markdown(f"**{ax.get('name') or '（無題）'}**")
                        st.caption(ax.get("asset_type") or "")
                    with action_col:
                        if st.button(
                            "選択中" if is_selected else "編集",
                            key=f"reg_pick_{ax['id']}",
                            use_container_width=True,
                            type="primary" if is_selected else "secondary",
                        ):
                            st.session_state.reg_selected_asset_id = ax["id"]
                            st.rerun()

            ids_ok = {str(a["id"]) for a in assets}
            sel = st.session_state.reg_selected_asset_id
            if sel and str(sel) not in ids_ok:
                st.session_state.reg_selected_asset_id = None
                sel = None

            if not sel:
                st.caption("編集する資産を選んでください。")
            else:
                aid = sel
                a = get_asset(client, user_id, aid)
                if not a:
                    st.error("資産を読み込めません。")
                else:
                    if st.button("一覧へ戻る", key="reg_back_list"):
                        st.session_state.reg_selected_asset_id = None
                        st.rerun()

                    st.caption(
                        "保存すると **この資産に紐づく入金予定はすべて再計算で置き換わります**（完全削除は関連データも消えます）。"
                    )

                    atype = a.get("asset_type") or "株式"
                    use_second_edit = (
                        a.get("payment_month_2") is not None
                        and a.get("payment_day_2") is not None
                    )

                    atype_idx = (
                        ASSET_TYPES_UI.index(atype) if atype in ASSET_TYPES_UI else 0
                    )
                    atype_e = st.selectbox(
                        "種類",
                        ASSET_TYPES_UI,
                        index=atype_idx,
                        key=f"reg_edit_atype_{aid}",
                    )
                    cur = str(a.get("currency") or "JPY")
                    cur_idx = CURRENCIES_UI.index(cur) if cur in CURRENCIES_UI else 0
                    currency_e = st.selectbox(
                        "通貨",
                        CURRENCIES_UI,
                        index=cur_idx,
                        key=f"edit_currency_{aid}",
                    )

                    with st.form("asset_form_edit"):
                        name_e = st.text_input("資産名", value=a.get("name") or "")
                        memo_e = st.text_area("メモ", value=a.get("memo") or "")

                        st.markdown("##### 入金予定日（毎年繰り返し）")
                        pm1_e = st.number_input(
                            "1回目の月",
                            min_value=1,
                            max_value=12,
                            value=int(a.get("payment_month_1") or 3),
                            key="epm1",
                        )
                        pd1_e = st.number_input(
                            "1回目の日",
                            min_value=1,
                            max_value=31,
                            value=int(a.get("payment_day_1") or 31),
                            key="epd1",
                        )
                        use_second_e = st.checkbox(
                            "2回目も入力する",
                            value=use_second_edit,
                            key="euse2",
                        )
                        pm2_e = st.number_input(
                            "2回目の月",
                            min_value=1,
                            max_value=12,
                            value=int(a.get("payment_month_2") or 9),
                            key="epm2",
                        )
                        pd2_e = st.number_input(
                            "2回目の日",
                            min_value=1,
                            max_value=31,
                            value=int(a.get("payment_day_2") or 30),
                            key="epd2",
                        )

                        sh_e = float(a.get("stock_shares") or 0)
                        dps_e = float(a.get("stock_dividend_per_share_annual") or 0)
                        stock_inv_e = int(float(a.get("stock_investment_yen") or 0))
                        face_e = float(a.get("bond_face_value") or 0)
                        coupon_e = float(a.get("bond_coupon_rate_pct") or 0)
                        bp_e = _parse_asset_date(a.get("bond_purchase_date"))
                        bm_e = _parse_asset_date(a.get("bond_maturity_date"))

                        if atype_e == "株式":
                            st.markdown("##### 株式の入力")
                            unit_e = "円" if currency_e == "JPY" else "USD"
                            sh_e = st.number_input(
                                "株数",
                                min_value=0.0,
                                step=1.0,
                                value=sh_e,
                                key=f"edit_sh_{aid}",
                            )
                            dps_e = st.number_input(
                                f"1株あたり年間配当（{unit_e}）",
                                min_value=0.0,
                                step=1.0,
                                value=dps_e,
                                key=f"edit_dps_{aid}",
                            )
                            stock_inv_e = st.number_input(
                                f"投資額（当初・{unit_e}）",
                                min_value=0,
                                step=10000,
                                value=stock_inv_e,
                                format="%d",
                                key=f"edit_stock_inv_{aid}",
                            )
                        elif atype_e == "債券":
                            st.markdown("##### 債券の入力")
                            unit_e = "円" if currency_e == "JPY" else "USD"
                            face_e = st.number_input(
                                f"額面（{unit_e}）",
                                min_value=0.0,
                                step=10000.0,
                                value=face_e,
                                key=f"edit_face_{aid}",
                            )
                            coupon_e = st.number_input(
                                "クーポン年率（%）",
                                min_value=0.0,
                                step=0.01,
                                value=coupon_e,
                                key=f"edit_coupon_{aid}",
                            )
                            bp_e = st.date_input(
                                "購入日",
                                value=bp_e or date.today(),
                                key=f"edit_bp_{aid}",
                            )
                            bm_e = st.date_input(
                                "満期日",
                                value=bm_e or date.today(),
                                key=f"edit_bm_{aid}",
                            )

                        upd = st.form_submit_button("更新して予定を再生成")
                        if upd:
                            if not name_e.strip():
                                st.warning("資産名は必須です。")
                            elif atype_e == "債券" and not use_second_e:
                                st.error(
                                    "債券は年2回の利払いのため、2回目の月日も入力してください。"
                                )
                            else:
                                payload_e = {
                                    "name": name_e.strip(),
                                    "asset_type": atype_e,
                                    "currency": currency_e,
                                    "memo": memo_e,
                                    "payment_month_1": int(pm1_e),
                                    "payment_day_1": int(pd1_e),
                                    "payment_month_2": int(pm2_e) if use_second_e else None,
                                    "payment_day_2": int(pd2_e) if use_second_e else None,
                                    "stock_shares": float(sh_e) if atype_e == "株式" else None,
                                    "stock_dividend_per_share_annual": float(dps_e)
                                    if atype_e == "株式"
                                    else None,
                                    "stock_investment_yen": float(stock_inv_e)
                                    if atype_e == "株式"
                                    else None,
                                    "bond_face_value": float(face_e)
                                    if atype_e == "債券"
                                    else None,
                                    "bond_coupon_rate_pct": float(coupon_e)
                                    if atype_e == "債券"
                                    else None,
                                    "bond_purchase_date": str(bp_e)
                                    if atype_e == "債券" and bp_e
                                    else None,
                                    "bond_maturity_date": str(bm_e)
                                    if atype_e == "債券" and bm_e
                                    else None,
                                }
                                update_asset(client, user_id, aid, payload_e)
                                err = regenerate_income_events(client, user_id, aid)
                                if err:
                                    st.error(err)
                                else:
                                    st.success("更新し、入金予定を再生成しました。")

                    confirm = st.checkbox(
                        "削除すると、この資産の入金予定・利用予定・記録もすべて失われます（取り消し不可）",
                        key=f"del_confirm_{aid}",
                    )
                    if st.button("この資産を完全削除", type="primary", key=f"del_btn_{aid}"):
                        if not confirm:
                            st.warning("上のチェックを入れてから削除してください。")
                        else:
                            delete_asset(client, user_id, aid)
                            st.session_state.reg_selected_asset_id = None
                            st.success("削除しました。")
                            st.session_state.selected_payment_date = None
                            st.rerun()

