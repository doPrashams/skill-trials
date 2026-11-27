from trials.stats import diff_interval


def test_published_example() -> None:
    low, high = diff_interval(48, 80, 56, 70)
    assert abs(low - 0.0524) < 0.001
    assert abs(high - 0.3339) < 0.001


def test_zero_control_conversions_stays_positive() -> None:
    low, _high = diff_interval(0, 115, 84, 85)
    assert low > 0
