def measure(times_ms: list[int], position: list[float], target: float) -> dict:
    """Positive step from zero. Report observed crossings on the sample grid."""
    if target <= 0 or not times_ms or len(times_ms) != len(position):
        raise ValueError("Invalid step series")
    normalized = [value / target for value in position]

    def first_crossing(level):
        return next((t for t, v in zip(times_ms, normalized) if v >= level), None)

    low, high = first_crossing(0.1), first_crossing(0.9)
    last_outside = max((i for i, v in enumerate(normalized)
                        if abs(v - 1) > 0.02 + 1e-12), default=-1)
    settled = None
    if last_outside + 1 < len(times_ms):
        candidate = times_ms[last_outside + 1]
        if times_ms[-1] - candidate >= 100:
            settled = candidate

    return {
        "overshoot_pct": round(max(0.0, max(normalized) - 1) * 100, 3),
        "rise_ms": high - low if high is not None else None,
        "settling_ms": settled,
        "end_error_deg": round(target - position[-1], 6),
    }
