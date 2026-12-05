"""実データで最適化を回す"""
from __future__ import annotations
import sys, io
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from config import DATES, HALVES, CAMPUSES, NEEDED
from parser import load_roster, parse_form_csv, validate
from optimizer import solve_all

HERE = Path(__file__).parent
ROSTER_DIR = HERE / "入力データ"
WISH_PATH = ROSTER_DIR / "2026 冬期講習 チューターシフト希望表（回答） - フォームの回答 1.csv"

rosters = {c: load_roster(str(ROSTER_DIR / f"{c}名簿.csv"), c) for c in CAMPUSES}
wishes = parse_form_csv(str(WISH_PATH))

print("=== 提出状況 ===")
for c in CAMPUSES:
    print(f"{c}: 提出 {len(wishes[c])} / 名簿 {len(rosters[c])}")
    w = validate(rosters[c], wishes[c])
    if w:
        for line in w[:5]:
            print("  ", line)
        if len(w) > 5:
            print(f"  ...（他 {len(w)-5} 件）")

print("\n=== 最適化実行中 (60秒) ===")
results = solve_all(rosters, wishes, time_limit=60.0)

for c in CAMPUSES:
    r = results[c]
    print(f"\n===== {c} =====  status: {r.status}")
    if not r.assignments:
        continue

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

    if r.workload:
        maxv = max(r.workload.values())
        minv = min(r.workload.values())
        avg = sum(r.workload.values()) / len(r.workload)
        print(f"\n稼働コマ数: max={maxv}, min={minv}, avg={avg:.2f}")
        wl = sorted(r.workload.items(), key=lambda kv: -kv[1])
        print("  全員:", ", ".join(f"{n}({v})" for n, v in wl))

    tutors_by_name = {t.name: t for t in rosters[c]}
    for h in HALVES:
        day_exp = [sum(tutors_by_name[n].exp for n in r.assignments.get((d, h), [])) for d in DATES]
        print(f"経験値合計({h}): max={max(day_exp)}, min={min(day_exp)}, diff={max(day_exp)-min(day_exp)}")

    if r.composition_violations:
        print(f"\n⚠ 構成条件違反 {len(r.composition_violations)}件:")
        for d, h, lbl, cnt in r.composition_violations:
            print(f"  {d} {h} | {lbl}: {cnt}")

    if r.priority_misses:
        print(f"\n満たせなかった◎:")
        for n, d, h in r.priority_misses:
            print(f"  {n} → {d} {h}")
