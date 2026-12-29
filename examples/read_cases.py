"""Walk through three different questions with published CSVs and no external packages."""
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODES = "ABCDE"


def select(file, case):
    with (ROOT / file).open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["id"] == case]
    if not rows:
        raise KeyError(f"Missing {case} in {file}")
    return rows


def driving(row):
    """Larger of two tip factors for straight-ahead initiation."""
    return max(math.hypot(float(row[tip + "I"]), float(row[tip + "II"])) for tip in "RL")


def reward_example():
    key = "44_66_16"
    rows = select("reward/data/n96.csv", key)
    turns = select("reward/report/kink.csv", key)
    pred = select("reward/report/predictions.csv", key)
    action = int(next(r for r in pred if r["method"] == "exact")["chosen"])
    print(f"\n1. Hole selection · {key} · held-out example · predicted {CODES[action]}")
    print("Code   removed   straight S     MTS S     straight reward")
    straight, mts = [], []
    if len(rows) != 5 or len(turns) != 5:
        raise ValueError("Expected five choices")
    for j, (r, t) in enumerate(zip(rows, turns)):
        s = driving(rows[0]) / driving(r)
        m = float(t["MTS_S"])
        u = j / 4 if s >= .95 else -1.
        if (j != int(r["action"]) or j != int(t["action"])
                or not math.isclose(s, float(r["retention"]), rel_tol=1e-9)
                or not math.isclose(s, float(t["straight_S"]), rel_tol=1e-9)
                or u != float(r["reward"])):
            raise ValueError(f"Inconsistent response for {key}, action {j}")
        if s >= .95:
            straight.append(j)
        if m >= .95:
            mts.append(j)
        print(f" {CODES[j]}      {5*j:2d}%        {s:8.4%}     {m:8.4%}    {u:6.2f}")
    print(f"Best at 95% retention: straight {CODES[max(straight)]}, MTS {CODES[max(mts)]}")
    if (action, max(straight), max(mts)) != (2, 4, 2):
        raise ValueError("Published action or reference changed")


def gate_example():
    key = "B-8-95"
    folder = "adaptive/report/blind/straight"
    fine = {int(r["action"]): r for r in select(f"{folder}/queried96.csv", key)}
    band = next(r for r in select(f"{folder}/bands.csv", key) if r["action"] == "3")
    result = select("adaptive/report/eval/straight/cases.csv", key)[0]
    print(f"\n2. Selective refinement · {key} · 15% removal")
    s = driving(fine[0]) / driving(fine[3])
    print(f"N32 {float(band['S32']):.9%}   corrected {float(band['center']):.9%}   N96 {s:.9%}")
    print(f"Calls to N96: {len(fine)} (including the baseline). Final choice: "
          f"{5*int(result['agent_choice'])}% removal.")
    if not (float(band["S32"]) > .95 > s and band["request96"] == "1"
            and result["agent_choice"] == result["ref_choice"] == "2" and set(fine) == {0, 3}):
        raise ValueError("Adaptive decision changed")


def growth_example():
    key = "Z-732903-0004A"
    agent = select("growth/report/blind/agent/steps.csv", key)
    reference = select("growth/report/truth/reference/steps.csv", key)
    if len(agent) != 16 or len(reference) != 16:
        raise ValueError("Incomplete path")
    print(f"\n3. Zigzag path · {key} · independent trajectories")
    print("Step    heading     length (mm)    risk (um)    H    tip gap (um)")
    gaps, calls = [], []
    for i, (a, b) in enumerate(zip(agent, reference), 1):
        if not (int(a["step"]) == int(b["step"]) == i
                and int(a["cycles"]) == int(b["cycles"]) == i * 20000):
            raise ValueError("Wrong time match")
        gap = math.hypot(*(float(a[k]) - float(b[k]) for k in ("x_mm", "y_mm")))
        gaps.append(gap)
        if int(a["H"]):
            calls.append(i)
        print(f"{i:4d} {float(a['angle_deg']):10.4f} {float(a['step_mm']):14.6f} "
              f"{1000*float(a['score_mm']):11.4f}    {a['H']} {1000*gap:13.4f}")
    print(f"Refined at {calls}. H reduction: {1-len(calls)/16:.2%}. "
          f"Max gap: {max(gaps)*1000:.3f} um.")
    stated = select("growth/report/eval/agent/paths.csv", key)[0]
    if calls != [4, 6] or not math.isclose(max(gaps), float(stated["max_mm"]), abs_tol=1e-10):
        raise ValueError("Unexpected trajectory or calls")


if __name__ == "__main__":
    reward_example()
    gate_example()
    growth_example()
