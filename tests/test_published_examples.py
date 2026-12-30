import pytest
from cases import CASES, METHOD_DIFFERENCE, TOLERANCE

from psv_sizing import equations as eq


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c.name} / {c.source}")
def test_published_area(case):
    assert case.result.area_mm2 == pytest.approx(case.published_mm2, rel=TOLERANCE)
    if case.orifice:
        assert case.result.orifice == case.orifice


def test_fire_example_intermediate_values():
    # Crosby p. 7-22 and 7-23: 901 ft2, 5 560 000 Btu/h, 32 330 lb/h
    result = CASES[-1].result
    assert result.inputs[0][1] / 0.3048**2 == pytest.approx(901, abs=0.5)
    assert result.steps[0].value * 3412.14 == pytest.approx(5_560_000, rel=1e-3)
    assert result.steps[1].value / 0.45359237 == pytest.approx(32_330, rel=1e-3)


def test_difference_from_crosby_kb_is_explained_by_k():
    """Replacing the ideal-gas Kb by Crosby's 0.76 must recover the published area."""
    result = METHOD_DIFFERENCE.result
    critical = eq.gas_critical_area_mm2(2675, 323, 1.0, 19.0, 1.27, 1696)
    assert critical / 0.76 == pytest.approx(METHOD_DIFFERENCE.published_mm2, rel=TOLERANCE)
    assert critical / result.area_mm2 == pytest.approx(0.747, abs=0.001)
    assert result.orifice == METHOD_DIFFERENCE.orifice
