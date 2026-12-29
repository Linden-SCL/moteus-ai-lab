"""Closed-form response of a unit-gain, second-order low-pass model."""
import math


def simulate_step(target_deg: float, natural_hz: float, damping: float):
    omega = 2 * math.pi * natural_hz

    def position(t_ms):
        x = omega * t_ms / 1000
        if damping < 1:
            k = math.sqrt(1 - damping * damping)
            residual = math.exp(-damping * x) * (
                math.cos(k * x) + damping / k * math.sin(k * x))
        elif damping == 1:
            residual = (1 + x) * math.exp(-x)
        else:
            k = math.sqrt(damping * damping - 1)
            slow, fast = damping - k, damping + k
            residual = (fast * math.exp(-slow * x) - slow * math.exp(-fast * x)) / (2 * k)
        return target_deg * (1 - residual)

    times = list(range(1001))
    return times, [position(t) for t in times]
