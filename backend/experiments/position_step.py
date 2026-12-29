from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import math
from uuid import uuid4

from backend.analysis.step import measure
from simulation.step import simulate_step


@dataclass(frozen=True)
class StepPlan:
    target_deg: float = 10
    natural_hz: float = 5
    damping: float = 0.5

    def __post_init__(self):
        limits = {"target_deg": (1, 90), "natural_hz": (1, 30), "damping": (0.05, 2)}
        for key, value in asdict(self).items():
            low, high = limits[key]
            if type(value) not in (float, int) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f"{key} 超出离线模型的范围 [{low}, {high}]")


def run_step(plan: StepPlan):
    times, samples = simulate_step(**asdict(plan))
    return {
        "id": uuid4().hex,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": "demo",
        "model": "second_order_v1",
        "parameters": asdict(plan),
        "metrics": measure(times, samples, plan.target_deg),
        "time_ms": times,
        "position_deg": samples,
    }
