"""Intervals used when Flagsmith withholds one."""

from __future__ import annotations

import math

Z = 1.959963984540054


def _wilson(successes: int, total: int) -> tuple[float, float, float]:
    if total <= 0:
        return 0.0, 0.0, 0.0
    proportion = successes / total
    denom = 1 + Z * Z / total
    centre = (proportion + Z * Z / (2 * total)) / denom
    margin = Z * math.sqrt(proportion * (1 - proportion) / total + Z * Z / (4 * total * total)) / denom
    return proportion, max(0.0, centre - margin), min(1.0, centre + margin)


def diff_interval(
    control_successes: int,
    control_total: int,
    variant_successes: int,
    variant_total: int,
) -> tuple[float, float]:
    """Newcombe hybrid score 95% interval for variant rate minus control rate."""
    control, control_low, control_high = _wilson(control_successes, control_total)
    variant, variant_low, variant_high = _wilson(variant_successes, variant_total)
    low = (variant - control) - math.sqrt((variant - variant_low) ** 2 + (control_high - control) ** 2)
    high = (variant - control) + math.sqrt((variant_high - variant) ** 2 + (control - control_low) ** 2)
    return low, high
