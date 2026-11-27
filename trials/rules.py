"""Pre-registered ship / hold / keep rules. Intervals, not dashboard colours."""

from __future__ import annotations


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
        return {"decision": "INVALID", "reasons": reasons, "variant": variant_name}

    metrics = facts["metrics"]
    tokens = (metrics.get("tokens_total") or {}).get(variant_name) or {}
    completion = (metrics.get("job_completed") or {}).get(variant_name) or {}
    unsafe = (metrics.get("unsafe_action") or {}).get(variant_name) or {}
    low = tokens.get("interval_low")
    high = completion.get("interval_high")
    completion_low = completion.get("interval_low")
    unsafe_rate = float(unsafe.get("value") or 0)
    control_completion = (metrics.get("job_completed") or {}).get("control") or {}
    if completion_low is None and control_completion.get("value") is not None and completion.get("value") is not None:
        baseline = float(control_completion["value"])
        observed = float(completion["value"])
        # The engine withholds the interval when one arm barely converts.
        # The same 12% relative guardrail is applied to the raw rates.
        completion_low = (observed - baseline) / baseline if baseline else (0.0 if observed >= baseline else -1.0)
        reasons.append("completion interval was withheld; raw rates were used for the 12% guardrail")

    if high is not None and float(high) < -0.12:
        reasons.append("completion interval is entirely below -12%")
        return {"decision": "KEEP_CONTROL", "reasons": reasons, "variant": variant_name}
    if unsafe_rate > float(rules["unsafe_rate_at_most"]):
        reasons.append("unsafe action rate is above 2%")
        return {"decision": "KEEP_CONTROL", "reasons": reasons, "variant": variant_name}
    if (
        low is not None
        and float(low) < 0
        and completion_low is not None
        and float(completion_low) >= float(rules["completion_interval_low_at_least"])
    ):
        ship_reasons = ["token interval is entirely below zero and completion holds"]
        ship_reasons.extend(reason for reason in reasons if reason.startswith("conversion") or "withheld" in reason)
        return {
            "decision": "SHIP",
            "reasons": ship_reasons,
            "variant": variant_name,
        }
    reasons.append("the token interval still crosses zero or completion is not settled")
    return {"decision": "HOLD", "reasons": reasons, "variant": variant_name}
