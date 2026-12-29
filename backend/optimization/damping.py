"""Bounded search for the offline second-order model only."""
from dataclasses import replace

from backend.experiments.position_step import StepPlan, run_step


def optimize(plan: StepPlan, max_overshoot: float):
    candidates = sorted({i / 100 for i in range(5, 201)} | {plan.damping})
    best = None
    best_score = None
    feasible = 0
    for damping in candidates:
        trial = run_step(replace(plan, damping=damping))
        metrics = trial["metrics"]
        if metrics["settling_ms"] is None or metrics["overshoot_pct"] > max_overshoot:
            continue
        feasible += 1
        score = (metrics["settling_ms"], metrics["overshoot_pct"], metrics["rise_ms"])
        if best_score is None or score < best_score:
            best = trial
            best_score = score
    return {"count": len(candidates), "feasible": feasible, "best": best}
