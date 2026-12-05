"""
試運転: 合成データで全パイプライン（パース → 最適化 → 結果表示）を回す

実行:
  python test_run.py
"""
from __future__ import annotations

import csv
import random
import sys
import io
from pathlib import Path

# Windows の cp932 コンソールでも絵文字・特殊文字を出せるように
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from config import DATES, HALVES, CAMPUSES, NEEDED, front_time, BACK_TIME
from parser import load_roster, parse_form_csv
from optimizer import solve_all


random.seed(42)   # 再現性のため固定
HERE = Path(__file__).parent
ROSTER_DIR = HERE / "入力データ"


def make_grid_col(date: str, half: str, campus: str) -> str:
    """Form が出す列名を模倣"""
    if half == "前半":
        return f"{date} [前半 {front_time(date, campus)}]"
    return f"{date} [後半 16:00〜]"


def gen_wish_csv(outpath: Path):
    """各名簿の全員が回答する合成CSVを作る"""
    rosters = {c: load_roster(str(ROSTER_DIR / f"{c}名簿.csv"), c) for c in CAMPUSES}

    # 列構造
    cols = ["タイムスタンプ", "校舎を選択してください"]
    for camp in CAMPUSES:
        cols.append(f"氏名（{camp}）")
        for d in DATES:
            for h in HALVES:
                cols.append(make_grid_col(d, h, camp))
        cols.append(f"◎優先希望（{camp}）")

    rows = []
    priority_choices_by_campus = {}
    for camp in CAMPUSES:
        priority_choices_by_campus[camp] = [
            "使わない",
            f"12/24(木) 前半 {front_time('12/24(木)', camp)}",
            f"12/24(木) 後半 16:00〜",
            f"12/25(金) 前半 {front_time('12/25(金)', camp)}",
            f"12/25(金) 後半 16:00〜",
        ]

    for camp in CAMPUSES:
        for t in rosters[camp]:
            row = {c: "" for c in cols}
            row["タイムスタンプ"] = "2026/12/02 10:00:00"
            row["校舎を選択してください"] = camp
            row[f"氏名（{camp}）"] = t.name

            # 希望: 70%が〇、30%が✖
            for d in DATES:
                for h in HALVES:
                    colname = make_grid_col(d, h, camp)
                    # 1年生は前半に希望出せない想定でも、出したデータでも制約で弾く
                    row[colname] = "〇" if random.random() < 0.7 else "✖"

            # 20%の確率で◎を付ける
            if random.random() < 0.20:
                row[f"◎優先希望（{camp}）"] = random.choice(
                    priority_choices_by_campus[camp][1:]
                )
            else:
                row[f"◎優先希望（{camp}）"] = "使わない"
            rows.append(row)

    with outpath.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def main():
    synth_path = HERE / "_test_wishes.csv"
    gen_wish_csv(synth_path)
    print(f"[1] 合成希望CSVを生成: {synth_path}")

    rosters = {c: load_roster(str(ROSTER_DIR / f"{c}名簿.csv"), c) for c in CAMPUSES}
    for c in CAMPUSES:
        print(f"    {c} 名簿 {len(rosters[c])}名")

    wishes = parse_form_csv(str(synth_path))
    for c in CAMPUSES:
        print(f"[2] {c} 回答パース: {len(wishes[c])}件")
        if wishes[c]:
            w0 = wishes[c][0]
            o = sum(1 for v in w0.marks.values() if v == "〇")
            x = sum(1 for v in w0.marks.values() if v == "✖")
            print(f"    サンプル {w0.tutor_name}: 〇{o} ✖{x} 優先={w0.priority}")

    print("\n[3] 最適化実行中...")
    results = solve_all(rosters, wishes, time_limit=30.0)

    for c in CAMPUSES:
        r = results[c]
        print(f"\n===== {c} =====  status: {r.status}")

        print(f"{'日付':<12} {'前半':<40} {'後半'}")
        for d in DATES:
            fr = r.assignments.get((d, "前半"), [])
            ba = r.assignments.get((d, "後半"), [])
            fs = "、".join(fr)
            if (d, "前半") in r.unfilled:
                fs += f" ⚠不足{r.unfilled[d, '前半']}"
            bs = "、".join(ba)
            if (d, "後半") in r.unfilled:
                bs += f" ⚠不足{r.unfilled[d, '後半']}"
            print(f"{d:<12} {fs:<40} {bs}")

        # 稼働数
        wl = sorted(r.workload.items(), key=lambda kv: -kv[1])
        maxv = max(r.workload.values()) if r.workload else 0
        minv = min(r.workload.values()) if r.workload else 0
        avg = sum(r.workload.values()) / max(1, len(r.workload))
        print(f"\n稼働コマ数: max={maxv}, min={minv}, avg={avg:.1f}")
        print("  上位5名: " + ", ".join(f"{n}({v})" for n, v in wl[:5]))
        print("  下位5名: " + ", ".join(f"{n}({v})" for n, v in wl[-5:] if v == minv or v <= minv + 1))

        # 経験値バランス
        tutors_by_name = {t.name: t for t in rosters[c]}
        for h in HALVES:
            day_exp = []
            for d in DATES:
                e = sum(tutors_by_name[n].exp for n in r.assignments.get((d, h), []))
                day_exp.append(e)
            if day_exp:
                print(f"経験値合計({h}): max={max(day_exp)}, min={min(day_exp)}, diff={max(day_exp)-min(day_exp)}")

        if r.composition_violations:
            print(f"\n⚠ 構成条件違反 {len(r.composition_violations)}件:")
            for d, h, lbl, cnt in r.composition_violations:
                print(f"  {d} {h} | {lbl}: {cnt}")

        if r.priority_misses:
            print(f"\n満たせなかった◎ {len(r.priority_misses)}件:")
            for n, d, h in r.priority_misses:
                print(f"  {n} → {d} {h}")


if __name__ == "__main__":
    main()
