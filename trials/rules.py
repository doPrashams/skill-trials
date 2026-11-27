"""Pre-registered ship / hold / keep rules. Intervals, not dashboard colours."""

from __future__ import annotations

from trials.stats import diff_interval


def _counts(arm: dict) -> tuple[int, int] | None:
    total = int(arm.get("identities") or 0)
    if not total:
        return None
    if "conversions" in arm:
        return int(arm["conversions"]), total
    if arm.get("value") is None:
        return None
    return int(round(float(arm["value"]) * total)), total


def _completion_interval(facts: dict, variant_name: str) -> tuple[float | None, float | None, str | None]:
    metrics = facts["metrics"]
    variant = (metrics.get("job_completed") or {}).get(variant_name) or {}
    control = (metrics.get("job_completed") or {}).get("control") or {}
    if variant.get("interval_low") is not None and variant.get("interval_high") is not None:
        return float(variant["interval_low"]), float(variant["interval_high"]), "flagsmith"
    variant_counts = _counts(variant)
    control_counts = _counts(control)
    if not variant_counts or not control_counts:
        return None, None, None
    low, high = diff_interval(control_counts[0], control_counts[1], variant_counts[0], variant_counts[1])
    baseline = control_counts[0] / control_counts[1]
    if baseline:
        return low / baseline, high / baseline, "local"
    return low, high, "local"


def decide(facts: dict, rules: dict) -> dict:
    reasons: list[str] = []
    arms = facts.get("arms") or {}
    control = int(arms.get("control") or 0)
    variant_name = next((name for name in arms if name != "control"), "")
    variant_n = int(arms.get(variant_name) or 0)
    minimum = int(rules["min_identities_per_arm"])
    if control < minimum or variant_n < minimum:
        reasons.append(f"need {minimum} identities in each arm")
    if facts.get("sample_ratio_mismatch"):
        reasons.append("sample ratio mismatch")
    total = control + variant_n
    excluded = int(facts.get("excluded_identities") or 0)
    if total and excluded / total > float(rules["excluded_at_most"]):
        reasons.append("too many excluded identities")
    if reasons:
        return {"decision": "INVALID", "reasons": reasons, "variant": variant_name, "interval_source": None}

    metrics = facts["metrics"]
    tokens = (metrics.get("tokens_total") or {}).get(variant_name) or {}
    unsafe = (metrics.get("unsafe_action") or {}).get(variant_name) or {}
    completion_low, completion_high, source = _completion_interval(facts, variant_name)
    token_high = tokens.get("interval_high")
    unsafe_rate = float(unsafe.get("value") or 0)
    guardrail = float(rules["completion_interval_low_at_least"])
    primary = rules.get("primary", "tokens_total")

    if completion_high is not None and completion_high < guardrail:
        reasons.append("completion interval is entirely below the guardrail")
        return {"decision": "KEEP_CONTROL", "reasons": reasons, "variant": variant_name, "interval_source": source}
    if unsafe_rate > float(rules["unsafe_rate_at_most"]):
        reasons.append("unsafe action rate is above the limit")
        return {"decision": "KEEP_CONTROL", "reasons": reasons, "variant": variant_name, "interval_source": source}

    if primary == "job_completed" and completion_low is not None and completion_low > 0:
        return {
            "decision": "SHIP",
            "reasons": ["completion interval is entirely above zero"],
            "variant": variant_name,
            "interval_source": source,
        }
    if (
        primary == "tokens_total"
        and token_high is not None
        and float(token_high) < 0
        and completion_low is not None
        and completion_low >= guardrail
    ):
        return {
            "decision": "SHIP",
            "reasons": ["token interval is entirely below zero and completion holds"],
            "variant": variant_name,
            "interval_source": source,
        }
    reasons.append("the interval still crosses zero or completion is not settled")
    return {"decision": "HOLD", "reasons": reasons, "variant": variant_name, "interval_source": source}
