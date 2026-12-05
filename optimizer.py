"""
冬期講習シフト最適化（OR-Tools CP-SAT）

実装済みの制約:
  1. ✖の日には入れない（ハード）
  2. 前半は 2年目以上のみ（ハード）
  3. 同日に前半+後半の両方は入れない（ハード）
  4. 校舎ごと・コマごとに必要人数（ソフト、足りなければペナルティ）
  5. 前半: 文1・理1、後半: 理≥2・文≥1（擬似ハード）
  6. 後半: 2年目以上 ≥2名、うちベテラン（3年目以上） ≥1名（擬似ハード）
  7. ◎優先希望はできる限り満たす（ソフト）
  8. 〇が少ない人（<=2個）は全部満たす（ソフト・強め）
  9. 稼働コマ数の平準化（max - min を最小化）
 10. 各日の合計経験値の平準化（前半・後半それぞれで max - min を最小化）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from ortools.sat.python import cp_model

from config import (
    DATES, HALVES, NEEDED, WEIGHTS,
    FRONT_MIN_YEAR, FRONT_STREAM_EXACT, BACK_STREAM_MIN,
    BACK_EXPERIENCED_MIN_YEAR, BACK_EXPERIENCED_MIN,
    VETERAN_MIN_YEAR, BACK_VETERAN_MIN,
    SMALL_WISH_THRESHOLD,
)
from parser import Tutor, Wishes


@dataclass
class ShiftResult:
    """最適化結果: {(日付, 前半/後半): [tutor_name, ...]}"""
    campus: str
    assignments: dict = field(default_factory=dict)
    workload: dict = field(default_factory=dict)       # {tutor_name: コマ数}
    unfilled: dict = field(default_factory=dict)       # {(日付, 前半/後半): 不足数}
    priority_misses: list = field(default_factory=list)  # 満たせなかった◎
    composition_violations: list = field(default_factory=list)  # [(日付, 前半/後半, 内容, 不足数)]
    status: str = ""


def solve_campus(
    campus: str,
    tutors: list[Tutor],
    wishes: list[Wishes],
    time_limit: float = 30.0,
    locked: dict[tuple[str, str], list[str]] | None = None,
) -> ShiftResult:
    """校舎ごとに独立して最適化

    locked: {(日付, 前半/後半): [確定済みメンバー名, ...]}
      指定された人は必ずそのスロットに入る。他の枠は自由に最適化。
    """
    wish_by_name = {w.tutor_name: w for w in wishes}
    T = [t for t in tutors if t.campus == campus]
    slots = [(d, h) for d in DATES for h in HALVES]
    locked = locked or {}

    model = cp_model.CpModel()

    # 決定変数 x[t, d, h] ∈ {0, 1}: t が (d, h) に入るか
    x = {}
    for t in T:
        for (d, h) in slots:
            x[t.name, d, h] = model.NewBoolVar(f"x_{t.name}_{d}_{h}")

    # --- 制約 0: 確定済みメンバーの固定（各枠単位で「この人は必ず入る」） ---
    for (d, h), names in locked.items():
        for name in names:
            if (name, d, h) in x:
                model.Add(x[name, d, h] == 1)

    # --- 制約 1: ✖は不可 ---
    for t in T:
        w = wish_by_name.get(t.name)
        for (d, h) in slots:
            available = w is not None and w.marks.get((d, h)) == "〇"
            if not available:
                model.Add(x[t.name, d, h] == 0)

    # --- 制約 1b: 前半は 2年目以上のみ（ハード制約）---
    for t in T:
        if t.year < FRONT_MIN_YEAR:
            for d in DATES:
                model.Add(x[t.name, d, "前半"] == 0)

    # --- 制約 1c: 同日に前半+後半の両方は不可（ハード制約）---
    for t in T:
        for d in DATES:
            model.Add(x[t.name, d, "前半"] + x[t.name, d, "後半"] <= 1)

    # --- 制約 2: 必要人数（ペナルティ変数で緩和可能に）---
    unfill = {}  # 不足人数を表す変数
    overfill = {}
    for (d, h) in slots:
        need = NEEDED[(campus, h)]
        assigned_sum = sum(x[t.name, d, h] for t in T)
        unfill[d, h] = model.NewIntVar(0, need, f"unfill_{d}_{h}")
        overfill[d, h] = model.NewIntVar(0, len(T), f"over_{d}_{h}")
        # assigned + unfill - overfill == need
        model.Add(assigned_sum + unfill[d, h] - overfill[d, h] == need)

    # --- 制約 2b: 構成条件（擬似ハード）---
    # 前半: 文=1, 理=1（ちょうど）
    # 後半: 理≥2, 文≥1, 2年目以上≥2, ベテラン≥1
    # ペナルティ重みが他を圧倒するため、解が存在する限り必ず守られる。
    # 違反が残った場合は composition_violations にスロット別で記録
    stream_miss_vars = []
    composition_slack = {}  # {(d, half, label): slack_var} 診断用
    for d in DATES:
        for stream, need in FRONT_STREAM_EXACT.items():
            s = sum(x[t.name, d, "前半"] for t in T if t.stream == stream)
            short = model.NewIntVar(0, need, f"frontshort_{stream}_{d}")
            over  = model.NewIntVar(0, len(T), f"frontover_{stream}_{d}")
            model.Add(s + short - over == need)
            stream_miss_vars += [short, over]
            composition_slack[(d, "前半", f"{stream}不足")] = short
            composition_slack[(d, "前半", f"{stream}超過")] = over
        for stream, need in BACK_STREAM_MIN.items():
            s = sum(x[t.name, d, "後半"] for t in T if t.stream == stream)
            short = model.NewIntVar(0, need, f"backshort_{stream}_{d}")
            model.Add(s + short >= need)
            stream_miss_vars.append(short)
            composition_slack[(d, "後半", f"{stream}不足")] = short

        # 後半 2年目以上 ≥ BACK_EXPERIENCED_MIN
        exp_sum = sum(x[t.name, d, "後半"] for t in T if t.year >= BACK_EXPERIENCED_MIN_YEAR)
        exp_short = model.NewIntVar(0, BACK_EXPERIENCED_MIN, f"backexpshort_{d}")
        model.Add(exp_sum + exp_short >= BACK_EXPERIENCED_MIN)
        stream_miss_vars.append(exp_short)
        composition_slack[(d, "後半", "2年目以上不足")] = exp_short

        # 後半 ベテラン（3年目以上） ≥ BACK_VETERAN_MIN
        vet_sum = sum(x[t.name, d, "後半"] for t in T if t.year >= VETERAN_MIN_YEAR)
        vet_short = model.NewIntVar(0, BACK_VETERAN_MIN, f"backvetshort_{d}")
        model.Add(vet_sum + vet_short >= BACK_VETERAN_MIN)
        stream_miss_vars.append(vet_short)
        composition_slack[(d, "後半", "ベテラン不足")] = vet_short

    # --- 制約 3: ◎優先はできるだけ満たす ---
    priority_miss_vars = []
    tutor_names = {t.name for t in T}
    for w in wishes:
        if w.priority is None:
            continue
        pd_date, pd_half = w.priority
        if (pd_date, pd_half) not in slots:
            continue
        if w.tutor_name not in tutor_names:
            continue
        miss = model.NewBoolVar(f"miss_{w.tutor_name}")
        model.Add(x[w.tutor_name, pd_date, pd_half] + miss == 1)
        priority_miss_vars.append((w.tutor_name, pd_date, pd_half, miss))

    # --- 「〇が少ない人」の希望は全部入れる（ソフト、重み大）---
    # 〇の総数が SMALL_WISH_THRESHOLD 以下の人は、できる限り全スロット割当。
    # 同日前後半NGなどで実現不可能な分はペナルティとして諦める。
    small_wish_miss_vars = []
    for t in T:
        w = wish_by_name.get(t.name)
        if w is None:
            continue
        o_slots = [(d, h) for (d, h), m in w.marks.items() if m == "〇" and (d, h) in slots]
        if 0 < len(o_slots) <= SMALL_WISH_THRESHOLD:
            assigned = sum(x[t.name, d, h] for (d, h) in o_slots)
            short = model.NewIntVar(0, len(o_slots), f"swmiss_{t.name}")
            model.Add(assigned + short >= len(o_slots))
            small_wish_miss_vars.append(short)

    # --- 平準化: 各人の総稼働コマ数の max - min を最小化 ---
    workload = {t.name: sum(x[t.name, d, h] for (d, h) in slots) for t in T}
    max_wl = model.NewIntVar(0, len(slots), "max_wl")
    min_wl = model.NewIntVar(0, len(slots), "min_wl")
    for t in T:
        model.Add(workload[t.name] <= max_wl)
        model.Add(workload[t.name] >= min_wl)
    wl_diff = model.NewIntVar(0, len(slots), "wl_diff")
    model.Add(wl_diff == max_wl - min_wl)

    # --- 経験値バランス: 各日の合計経験値の max - min を最小化 ---
    # 前半・後半それぞれ独立に（必要人数が違うため直接比較しない）
    exp_diffs = []
    MAX_EXP_SUM = sum(t.exp for t in T) + 1
    for h in HALVES:
        day_exp = [sum(t.exp * x[t.name, d, h] for t in T) for d in DATES]
        max_e = model.NewIntVar(0, MAX_EXP_SUM, f"max_exp_{h}")
        min_e = model.NewIntVar(0, MAX_EXP_SUM, f"min_exp_{h}")
        for s in day_exp:
            model.Add(s <= max_e)
            model.Add(s >= min_e)
        diff = model.NewIntVar(0, MAX_EXP_SUM, f"exp_diff_{h}")
        model.Add(diff == max_e - min_e)
        exp_diffs.append(diff)

    # --- 目的関数 ---
    objective = (
        WEIGHTS["unfilled"]      * sum(unfill[d, h] for (d, h) in slots)
        + WEIGHTS["unfilled"]    * sum(overfill[d, h] for (d, h) in slots)
        + WEIGHTS["small_wish_miss"] * sum(small_wish_miss_vars)
        + WEIGHTS["priority_miss"] * sum(m for *_, m in priority_miss_vars)
        + WEIGHTS["stream_miss"] * sum(stream_miss_vars)
        + WEIGHTS["workload_diff"] * wl_diff
        + WEIGHTS["exp_diff"]    * sum(exp_diffs)
    )
    model.Minimize(objective)

    # --- 解く ---
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    status = solver.Solve(model)

    status_name = {
        cp_model.OPTIMAL: "最適解",
        cp_model.FEASIBLE: "実行可能解",
        cp_model.INFEASIBLE: "解なし",
        cp_model.UNKNOWN: "不明（時間切れ）",
    }.get(status, "ERROR")

    result = ShiftResult(campus=campus, status=status_name)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return result

    for (d, h) in slots:
        assigned = [t.name for t in T if solver.Value(x[t.name, d, h]) == 1]
        result.assignments[(d, h)] = assigned
        u = solver.Value(unfill[d, h])
        if u > 0:
            result.unfilled[(d, h)] = u

    for t in T:
        result.workload[t.name] = sum(
            solver.Value(x[t.name, d, h]) for (d, h) in slots
        )

    for name, d, h, miss in priority_miss_vars:
        if solver.Value(miss) == 1:
            result.priority_misses.append((name, d, h))

    for (d, h, label), slack in composition_slack.items():
        v = solver.Value(slack)
        if v > 0:
            result.composition_violations.append((d, h, label, v))

    return result


def solve_all(
    rosters: dict[str, list[Tutor]],
    wishes_by_campus: dict[str, list[Wishes]],
    time_limit: float = 30.0,
) -> dict[str, ShiftResult]:
    """全校舎を独立に最適化して結果を返す（互換用 / 単独校舎の時は solve_campus を直接呼ぶ）"""
    out = {}
    for campus, tutors in rosters.items():
        out[campus] = solve_campus(
            campus, tutors, wishes_by_campus.get(campus, []), time_limit
        )
    return out
