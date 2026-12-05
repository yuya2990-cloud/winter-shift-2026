"""
Google Form 回答 CSV パーサー

入力: Google Form 回答スプシから「ファイル→ダウンロード→CSV」したもの
出力: 構造化された希望データ（校舎別）

Form の列構造（grid の仕様で列名は以下の形）:
  タイムスタンプ
  校舎を選択してください
  氏名（柏）
  12/24(木) [前半 10:00〜]     ← 柏の値 or 空
  12/24(木) [後半 16:00〜]
  ...（14日×2）
  ◎優先希望（柏）
  氏名（津田沼）
  12/24(木) [前半 10:00〜]     ← 津田沼の値 or 空
  ...
"""
from __future__ import annotations

import pandas as pd
import re
from dataclasses import dataclass, field

from config import DATES, HALVES, MARK_O, MARK_X, CAMPUSES


@dataclass
class Tutor:
    name: str
    campus: str
    year: int
    stream: str   # "文系" or "理系"
    exp: int


@dataclass
class Wishes:
    """1人分の希望。{(日付, 前半/後半): 〇 or ✖}"""
    tutor_name: str
    campus: str
    marks: dict = field(default_factory=dict)        # {(date, half): "〇"/"✖"}
    priority: tuple | None = None                     # (date, half) or None


def load_roster(path: str, campus: str) -> list[Tutor]:
    """名簿CSV（氏名,年次,文理,経験値）を読んで Tutor のリストを返す。"""
    df = pd.read_csv(path).dropna(subset=["氏名"])
    df["氏名"] = df["氏名"].str.strip().str.replace("　", " ", regex=False)
    tutors = []
    for _, row in df.iterrows():
        tutors.append(Tutor(
            name=row["氏名"],
            campus=campus,
            year=int(row["年次"]),
            stream=row["文理"],
            exp=int(row["経験値"]),
        ))
    return tutors


# カラム名から (日付, 前半/後半) を抜くための正規表現
# 例: "12/24(木) [前半 10:00〜]" → date="12/24(木)", half="前半"
_COL_RE = re.compile(r"^(?P<date>\d{1,2}/\d{1,2}\([月火水木金土日]\))\s*\[(?P<half>前半|後半)")


def _match_grid_col(colname: str) -> tuple[str, str] | None:
    m = _COL_RE.match(colname.strip())
    if not m:
        return None
    return m["date"], m["half"]


def _normalize_mark(v) -> str | None:
    if pd.isna(v):
        return None
    s = str(v).strip()
    if s in {"〇", "○", "o", "O"}:
        return MARK_O
    if s in {"✖", "×", "x", "X", "✕"}:
        return MARK_X
    return None


def _parse_priority(v) -> tuple[str, str] | None:
    """◎プルダウンの値から (日付, 前半/後半) を抜く。「使わない」なら None。"""
    if pd.isna(v):
        return None
    s = str(v).strip()
    if "使わない" in s or s == "":
        return None
    # 例: "12/24(木) 前半 10:00〜"
    m = re.match(r"(?P<date>\d{1,2}/\d{1,2}\([月火水木金土日]\))\s*(?P<half>前半|後半)", s)
    if not m:
        return None
    return m["date"], m["half"]


def parse_form_csv(path: str) -> dict[str, list[Wishes]]:
    """
    Form 回答 CSV を校舎別の希望リストに整形。

    戻り値: {"柏": [Wishes, ...], "津田沼": [Wishes, ...]}
    """
    df = pd.read_csv(path)

    # 校舎列と名前列、◎列を特定
    campus_col = next(c for c in df.columns if "校舎" in c)
    name_cols = {}        # {campus: colname}
    priority_cols = {}    # {campus: colname}
    for c in df.columns:
        for camp in CAMPUSES:
            if "氏名" in c and f"（{camp}）" in c:
                name_cols[camp] = c
            if "優先希望" in c and f"（{camp}）" in c:
                priority_cols[camp] = c

    # 各グリッド列を (campus を跨いで同名) 順番で柏→津田沼と仮定
    # Form は 柏セクション→津田沼セクション の順で項目を並べているため
    # 「氏名（柏）」の次〜「◎優先希望（柏）」までが柏、
    # 「氏名（津田沼）」の次〜「◎優先希望（津田沼）」までが津田沼
    cols = list(df.columns)

    def _grid_cols_between(start_col: str, end_col: str) -> list[tuple[str, str, str]]:
        """start_col と end_col の間のグリッド列を (colname, date, half) で返す"""
        i0 = cols.index(start_col)
        i1 = cols.index(end_col)
        out = []
        for c in cols[i0 + 1 : i1]:
            parsed = _match_grid_col(c)
            if parsed:
                date, half = parsed
                out.append((c, date, half))
        return out

    result: dict[str, list[Wishes]] = {camp: [] for camp in CAMPUSES}

    for camp in CAMPUSES:
        name_col = name_cols.get(camp)
        prio_col = priority_cols.get(camp)
        if name_col is None or prio_col is None:
            continue
        grid_cols = _grid_cols_between(name_col, prio_col)

        for _, row in df.iterrows():
            name = row.get(name_col)
            if pd.isna(name) or str(name).strip() == "":
                continue
            w = Wishes(tutor_name=str(name).strip(), campus=camp)
            for colname, date, half in grid_cols:
                mark = _normalize_mark(row.get(colname))
                if mark is not None:
                    w.marks[(date, half)] = mark
            w.priority = _parse_priority(row.get(prio_col))
            result[camp].append(w)

    return result


def validate(roster: list[Tutor], wishes: list[Wishes]) -> list[str]:
    """名簿と希望の整合性チェック。未提出者と名簿にない人を警告として返す。"""
    warnings = []
    roster_names = {t.name for t in roster}
    submitted = {w.tutor_name for w in wishes}

    missing = roster_names - submitted
    unknown = submitted - roster_names

    if missing:
        warnings.append(f"未提出 ({len(missing)}名): {', '.join(sorted(missing))}")
    if unknown:
        warnings.append(f"名簿にない回答者: {', '.join(sorted(unknown))}")

    # 希望の完全記入チェック
    expected_slots = len(DATES) * len(HALVES)
    for w in wishes:
        if len(w.marks) < expected_slots:
            missing_slots = expected_slots - len(w.marks)
            warnings.append(f"{w.tutor_name}（{w.campus}）: {missing_slots} コマ未記入")

    return warnings
