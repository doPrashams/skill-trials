"""Flagsmith contract observed from the local instance and the installed SDK.

Values below were read from http://localhost:8000/api/v1/swagger.json,
`flagsmith api --help`, and flagsmith 6.7.0 (`inspect` on Flagsmith and Flag).
"""

from __future__ import annotations

# `flagsmith api --help`: -X sets the method; --input reads a JSON body.
API_METHOD_FLAG = "-X"
API_INPUT_FLAG = "--input"

# POST .../experiments/{experiment_id}/complete/
END_EXPERIMENT_PATH_TEMPLATE = (
    "api/v1/environments/{environment_api_key}/experiments/{experiment_id}/complete/"
)
# POST body required by ExperimentRolloutDecision on this instance.
ROLLOUT_DECISIONS = ("control", "variant", "disable")

# ExpectedDirectionEnum
EXPECTED_DIRECTIONS = ("increase", "decrease", "not_increase", "not_decrease")

# AggregationEnum and DirectionEnum on Metric
AGGREGATIONS = ("count", "sum", "mean", "occurrence")
METRIC_DIRECTIONS = ("up", "down", "informational")

# ExperimentRollout.feature_state_value -> FeatureValue, type enum includes string.
FEATURE_STATE_VALUE_SHAPE = {"type": "string", "value": "<control value>"}

# ExperimentVariantResult required fields from this image's schema.
RESULTS_VARIANT_FIELDS = ("variant", "evaluations", "conversions", "conversion_rate")

# Flag dataclass fields used to choose a skill version.
FLAG_ATTRIBUTES = ("enabled", "value", "variant", "experiment")

# Short-lived scripts send events immediately via EventProcessorConfig, then flush_events().
SDK_FLUSH_METHOD = "flush_events"
SDK_EVENT_BUFFER = "EventProcessorConfig(max_buffer_items=1)"
