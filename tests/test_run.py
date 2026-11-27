from trials.run import read_report


def test_malformed_report_is_not_a_report(tmp_path) -> None:
    (tmp_path / "migration-report.json").write_text("{not json")
    assert read_report(tmp_path) is None
