from datetime import date

import pytest
from cases import CASES

from psv_sizing import size_gas
from psv_sizing.formatting import DISCLAIMER, format_input, format_number
from psv_sizing.report import report_html


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_report_contains_the_whole_calculation(case):
    html = report_html(case.result, "PSV-101", date(2026, 1, 31))
    assert "PSV-101" in html and "2026-01-31" in html and DISCLAIMER in html
    for label, value, _ in case.result.inputs:
        assert label in html and format_input(value) in html
    for step in case.result.steps:
        assert step.equation in html and format_number(step.value) in html
    for warning in case.result.warnings:
        assert warning.replace("<", "&lt;") in html


def test_tag_is_escaped():
    result = size_gas(2675, 323, 1.0, 19.0, 1.27, 1450)
    assert "<script>" not in report_html(result, "<script>alert(1)</script>")
