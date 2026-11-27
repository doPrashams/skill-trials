"""Turn a Flagsmith results payload into the numbers the decision rules read."""

from __future__ import annotations


def normalise(results: dict, metric_names: list[str]) -> dict:
    payload = results.get("payload") or {}
    metrics = payload.get("metrics") or []
    by_id = {metric.get("metric_id"): metric for metric in metrics}
    ordered = sorted(by_id)
    named = {}
    arms: dict[str, int] = {}
    for index, metric_id in enumerate(ordered):
        name = metric_names[index] if index < len(metric_names) else str(metric_id)
        metric = by_id[metric_id]
        variants = {}
        for variant, stats in (metric.get("variants") or {}).items():
            count = int(stats.get("n") or 0)
            arms[variant] = max(arms.get(variant, 0), count)
            total = float(stats.get("sum") or 0)
            variants[variant] = {
                "identities": count,
                "conversions": int(round(total)),
                "value": (total / count) if count else 0.0,
            }
        inference = metric.get("inference") or {}
        for variant, belief in inference.items():
            if not isinstance(belief, dict):
                continue
            variants.setdefault(variant, {})
            variants[variant].update(
                {
                    "lift": belief.get("lift"),
                    "interval_low": belief.get("ci_low"),
                    "interval_high": belief.get("ci_high"),
                    "chance_to_beat_control": belief.get("chance_to_win"),
                }
            )
        named[name] = variants
    srm = payload.get("srm_p_value")
    return {
        "arms": arms,
        "metrics": named,
        "sample_ratio_mismatch": srm is not None and float(srm) < 0.001,
        "excluded_identities": int(payload.get("excluded_identities") or 0),
    }
