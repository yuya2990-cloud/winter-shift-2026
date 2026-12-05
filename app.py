"""
2026 冬期講習 シフト最適化 Streamlit アプリ

- 校舎を1つ選んで、名簿+希望CSVを1本ずつアップロード
- 最適化実行後、各スロットを「確定」チェックで固定し、再最適化可能
- 各人の稼働コマ数を下部に表示

実行:
  streamlit run app.py
"""
from __future__ import annotations

import io
import pandas as pd
import streamlit as st

from config import DATES, HALVES, CAMPUSES, front_time, BACK_TIME, NEEDED, FRONT_MIN_YEAR
from parser import load_roster, parse_form_csv, validate
from optimizer import solve_campus


st.set_page_config(
    page_title="2026 冬期講習 シフト最適化",
    page_icon="❄️",
    layout="wide",
)

# ========== グローバルスタイル ==========
st.markdown(
    """
<style>
/* 全体フォント */
html, body, [class*="css"] {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Hiragino Sans",
                 "Yu Gothic UI", Meiryo, sans-serif;
}

/* メイン領域のパディング */
.main .block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1400px;
}

/* ページタイトル */
h1 {
    color: #0F172A;
    font-weight: 700;
    letter-spacing: -0.02em;
    border-bottom: 2px solid #E5E7EB;
    padding-bottom: 0.5rem;
    margin-bottom: 1.5rem;
}

/* 中見出し */
h3 {
    color: #1E40AF;
    font-weight: 600;
    margin-top: 1.5rem;
}

/* サイドバー */
section[data-testid="stSidebar"] {
    background: #F8FAFC;
    border-right: 1px solid #E5E7EB;
}

/* サイドバー見出し */
section[data-testid="stSidebar"] h2 {
    color: #334155;
    font-size: 0.95rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 1.5rem;
}

/* ボタン */
.stButton > button {
    border-radius: 8px;
    font-weight: 500;
    transition: all 0.15s ease;
}
.stButton > button[kind="primary"] {
    background: #2563EB;
    border: none;
    box-shadow: 0 1px 2px rgba(0,0,0,0.05);
}
.stButton > button[kind="primary"]:hover {
    background: #1D4ED8;
    transform: translateY(-1px);
    box-shadow: 0 4px 10px rgba(37, 99, 235, 0.25);
}

/* ファイルアップローダー */
section[data-testid="stFileUploader"] {
    background: #FFFFFF;
    border: 1px dashed #CBD5E1;
    border-radius: 8px;
    padding: 0.5rem;
}

/* シフトグリッド：セレクトボックス */
div[data-testid="stSelectbox"] {
    margin-bottom: 0.2rem;
}
div[data-testid="stSelectbox"] > div > div {
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 6px;
    min-height: 32px;
}

/* シフトグリッド：チェックボックス */
div[data-testid="stCheckbox"] {
    display: flex;
    justify-content: center;
}

/* シフトグリッドの列間隔を詰める */
[data-testid="stColumn"] [data-testid="stVerticalBlock"] {
    gap: 0.25rem;
}

/* グリッドヘッダ */
.grid-header {
    background: #EEF2FF;
    color: #1E40AF;
    font-weight: 600;
    text-align: center;
    padding: 0.4rem 0;
    border-radius: 6px;
    font-size: 0.85rem;
}

/* 日付セル */
.date-cell {
    background: #F8FAFC;
    padding: 0.4rem 0.5rem;
    border-radius: 6px;
    border-left: 3px solid #2563EB;
}
.date-cell .date { font-weight: 600; color: #0F172A; }
.date-cell .time { font-size: 0.7rem; color: #64748B; display: block; margin-top: 2px; }

/* メトリクス */
[data-testid="stMetric"] {
    background: #F8FAFC;
    padding: 0.75rem 1rem;
    border-radius: 8px;
    border: 1px solid #E5E7EB;
}

/* アラート枠の角を整える */
div[data-baseweb="notification"] {
    border-radius: 8px;
}

/* 展開可能セクション */
details summary {
    font-weight: 500;
    color: #334155;
}

/* エキスパンダ内のデータテーブル */
.stDataFrame {
    border-radius: 8px;
    overflow: hidden;
    border: 1px solid #E5E7EB;
}

</style>
    """,
    unsafe_allow_html=True,
)


# ========== ログイン ==========
def _check_password() -> bool:
    if st.session_state.get("authed"):
        return True
    try:
        expected = st.secrets["auth"]["password"]
    except Exception:
        expected = "winter2026"
    pw = st.text_input("パスワード", type="password")
    if st.button("ログイン"):
        if pw == expected:
            st.session_state["authed"] = True
            st.rerun()
        else:
            st.error("パスワードが違います")
    return False


if not _check_password():
    st.stop()


# ========== メイン ==========
st.title("2026 冬期講習 シフト最適化")

with st.sidebar:
    st.header("校舎選択")
    # 校舎を変えたら結果をリセット
    campus = st.radio("最適化する校舎", CAMPUSES, key="campus_select")
    if st.session_state.get("last_campus") != campus:
        for k in ["result", "roster", "wishes", "locked"]:
            st.session_state.pop(k, None)
        st.session_state["last_campus"] = campus

    st.header("入力ファイル")
    roster_file = st.file_uploader(f"{campus}名簿 CSV", type=["csv"])
    wish_file = st.file_uploader("希望表（Form回答 CSV）", type=["csv"])
    run_btn = st.button("最適化実行", type="primary", use_container_width=True)

TIME_LIMIT = 60.0  # 秒


# ========== 日程・必要人数の確認 ==========
with st.expander("日程・必要人数（config.py 編集で変更可）"):
    rows = []
    for d in DATES:
        rows.append({
            "日付": d,
            f"前半（{NEEDED[(campus,'前半')]}名）": front_time(d, campus),
            f"後半（{NEEDED[(campus,'後半')]}名）": BACK_TIME,
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


# ========== 保存用ヘルパー ==========
def _save_upload(up, name):
    path = f"_tmp_{name}"
    with open(path, "wb") as f:
        f.write(up.getbuffer())
    return path


# ========== 最適化実行 ==========
def _run_optimization(locked: dict | None = None):
    if not (roster_file and wish_file):
        st.error("名簿CSV と 希望CSV の両方をアップロードしてください")
        return

    rpath = _save_upload(roster_file, f"{campus}_roster.csv")
    wpath = _save_upload(wish_file, "wishes.csv")

    with st.spinner("パース中..."):
        roster = load_roster(rpath, campus)
        wishes_all = parse_form_csv(wpath)
        wishes = wishes_all.get(campus, [])
        st.session_state["roster"] = roster
        st.session_state["wishes"] = wishes

    with st.spinner("最適化中..."):
        result = solve_campus(campus, roster, wishes, time_limit=TIME_LIMIT, locked=locked)
        st.session_state["result"] = result
        if locked is None:
            st.session_state["locked"] = {}


if run_btn:
    _run_optimization(locked=st.session_state.get("locked", {}) or None)


# ========== 結果表示 ==========
result = st.session_state.get("result")
if result is None:
    st.info("サイドバーで校舎を選び、2つのCSVをアップロードして「最適化実行」を押してください")
    st.stop()

roster = st.session_state["roster"]
wishes = st.session_state["wishes"]
locked_state: dict = st.session_state.get("locked", {})

st.subheader(f"【{campus}】 {result.status}")

# --- 警告 ---
warns = validate(roster, wishes)
if warns:
    with st.expander(f"⚠️ 提出・記入の警告 ({len(warns)}件)"):
        for w in warns:
            st.write("- " + w)

if result.composition_violations:
    st.error("⚠️ 構成条件が満たせないスロットがあります（希望者不足の可能性）")
    vdf = pd.DataFrame(result.composition_violations,
                       columns=["日付", "コマ", "内容", "不足数"])
    st.dataframe(vdf, use_container_width=True, hide_index=True)

if result.priority_misses:
    st.warning("満たせなかった◎優先: " + ", ".join(
        f"{n}({d} {h})" for n, d, h in result.priority_misses
    ))

# --- シフト表（グリッド）---
st.markdown("### シフト表")
st.caption("各セルは「〇を付けた人」から選択可。チェックを入れると、そのセルを固定して再最適化できます")

n_front = NEEDED[(campus, "前半")]
n_back  = NEEDED[(campus, "後半")]

# 希望マップ
wish_by_name = {w.tutor_name: w for w in wishes}
roster_by_name = {t.name: t for t in roster}

def _available_people(d: str, h: str) -> list[str]:
    """(d, h) に〇をつけた人の一覧（前半は2年目以上に限定）"""
    out = []
    for t in roster:
        w = wish_by_name.get(t.name)
        if not w or w.marks.get((d, h)) != "〇":
            continue
        if h == "前半" and t.year < FRONT_MIN_YEAR:
            continue
        out.append(t.name)
    return sorted(out)

NONE_LABEL = "―（未定）"
col_ratios = [0.8] + [1.0] * (n_front + n_back)
headers = ["日付"] + [f"前半{i+1}" for i in range(n_front)] + [f"後半{i+1}" for i in range(n_back)]

# ヘッダー行
hdr_cols = st.columns(col_ratios, gap="small")
for c, label in zip(hdr_cols, headers):
    c.markdown(f"<div class='grid-header'>{label}</div>", unsafe_allow_html=True)

# データ行
for d in DATES:
    row_cols = st.columns(col_ratios, gap="small")
    row_cols[0].markdown(
        f"<div class='date-cell'><span class='date'>{d}</span>"
        f"<span class='time'>前半 {front_time(d, campus)}<br/>後半 {BACK_TIME}</span></div>",
        unsafe_allow_html=True,
    )

    col_i = 1
    for h, needed in [("前半", n_front), ("後半", n_back)]:
        current = result.assignments.get((d, h), [])
        options = [NONE_LABEL] + _available_people(d, h)

        for idx in range(needed):
            cell_key = f"cell|{d}|{h}|{idx}"
            lock_key = f"lock|{d}|{h}|{idx}"

            default = current[idx] if idx < len(current) else NONE_LABEL
            if default not in options:
                default = NONE_LABEL

            if cell_key not in st.session_state:
                st.session_state[cell_key] = default
            if lock_key not in st.session_state:
                st.session_state[lock_key] = False

            # 選択中の人の文理で色分け
            selected_now = st.session_state.get(cell_key, default)
            selected_tutor = roster_by_name.get(selected_now) if selected_now != NONE_LABEL else None
            stream_color = None
            if selected_tutor:
                stream_color = "#DC2626" if selected_tutor.stream == "文系" else "#2563EB"

            with row_cols[col_i]:
                st.selectbox(
                    " ", options, key=cell_key, label_visibility="collapsed",
                )
                if stream_color:
                    st.markdown(
                        f"<div style='height:4px; background:{stream_color}; "
                        f"border-radius:2px; margin-top:-12px; margin-bottom:6px;'></div>",
                        unsafe_allow_html=True,
                    )
                st.checkbox("🔒", key=lock_key, label_visibility="collapsed")
            col_i += 1

# --- ボタン ---
col1, col2, col3 = st.columns([1, 1, 2])
with col1:
    if st.button("固定を適用して再最適化", type="primary", use_container_width=True):
        new_locked: dict = {}
        cells_to_clear = []
        for d in DATES:
            for h, needed in [("前半", n_front), ("後半", n_back)]:
                for idx in range(needed):
                    cell_key = f"cell|{d}|{h}|{idx}"
                    lock_key = f"lock|{d}|{h}|{idx}"
                    if st.session_state.get(lock_key):
                        person = st.session_state.get(cell_key)
                        if person and person != NONE_LABEL:
                            new_locked.setdefault((d, h), []).append(person)
                    else:
                        cells_to_clear.append(cell_key)
        st.session_state["locked"] = new_locked
        _run_optimization(locked=new_locked)
        for k in cells_to_clear:
            st.session_state.pop(k, None)
        st.rerun()

with col2:
    if st.button("固定をすべて解除", use_container_width=True):
        st.session_state["locked"] = {}
        # 全セル・全ロックをクリア
        for k in list(st.session_state.keys()):
            if isinstance(k, str) and (k.startswith("cell|") or k.startswith("lock|")):
                st.session_state.pop(k, None)
        _run_optimization(locked=None)
        st.rerun()

with col3:
    locked_cnt = sum(
        1 for k, v in st.session_state.items()
        if isinstance(k, str) and k.startswith("lock|") and v
    )
    total_cells = len(DATES) * (n_front + n_back)
    st.caption(f"現在の固定枠数: {locked_cnt} / {total_cells}")

# --- CSV ダウンロード ---
export = []
for d in DATES:
    row = {"日付": d}
    for h in HALVES:
        names = result.assignments.get((d, h), [])
        row[h] = "、".join(names)
    export.append(row)
export_df = pd.DataFrame(export)
buf = io.StringIO()
export_df.to_csv(buf, index=False, encoding="utf-8-sig")
st.download_button(
    f"{campus} シフト表 CSV をダウンロード",
    buf.getvalue(),
    file_name=f"shift_{campus}.csv",
    mime="text/csv",
)

# --- シフト数 ---
st.markdown("### 各人のシフト数")
wl_rows = []
for name, cnt in sorted(result.workload.items(), key=lambda kv: (-kv[1], kv[0])):
    t = roster_by_name.get(name)
    wl_rows.append({
        "氏名": name,
        "年次": t.year if t else "",
        "文理": t.stream if t else "",
        "シフト数": cnt,
    })
wl_df = pd.DataFrame(wl_rows)
st.dataframe(wl_df, use_container_width=True, hide_index=True)

if result.workload:
    vals = list(result.workload.values())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("最大シフト数", max(vals))
    c2.metric("最小シフト数", min(vals))
    c3.metric("平均", f"{sum(vals)/len(vals):.2f}")
    c4.metric("合計シフト数", sum(vals))
