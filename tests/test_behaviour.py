from math import inf, nan, pi

import pytest

from psv_sizing import SizingError, size_fire, size_gas, size_liquid, size_steam
from psv_sizing import equations as eq

GAS = dict(W_kg_h=5000, T_K=350, Z=1.0, M_kg_kmol=29, k=1.4, set_kPag=1000)


@pytest.mark.parametrize("k", [1.05, 1.2, 1.4, 1.67, 1.9])
def test_critical_and_subcritical_meet_at_the_critical_pressure(k):
    gas = (5000, 350, 1.0, 29, k, 1000)
    critical = eq.gas_critical_area_mm2(*gas)
    subcritical = eq.gas_subcritical_area_mm2(*gas, 1000 * eq.critical_pressure_ratio(k))
    # The equations meet exactly in theory; the rounded 17.9 and 0.03948 leave < 0.1 %.
    assert subcritical == pytest.approx(critical, rel=1e-3)


def test_area_does_not_decrease_with_back_pressure():
    areas = [size_gas(**GAS, back_kPag=p).area_mm2 for p in range(0, 1090, 10)]
    assert all(b >= a * (1 - 1e-3) for a, b in zip(areas, areas[1:]))
    assert areas[-1] > 2 * areas[0]


@pytest.mark.parametrize("letter, area", eq.ORIFICE_AREAS_MM2.items())
def test_orifice_boundaries(letter, area):
    letters = [*eq.ORIFICE_AREAS_MM2, None]
    following = letters[letters.index(letter) + 1]
    assert eq.select_orifice(area) == letter
    assert eq.select_orifice(area * (1 - 1e-9)) == letter
    assert eq.select_orifice(area * (1 + 1e-9)) == following


def test_area_above_t_warns_and_selects_nothing():
    result = size_gas(**{**GAS, "W_kg_h": 1e6})
    assert result.orifice is None and result.orifice_area_mm2 is None
    assert any("multiple valves" in w for w in result.warnings)


def test_viscous_liquid_moves_to_the_next_orifice_when_needed():
    inviscid = size_liquid(1500, 1.0, 1000)
    viscous = size_liquid(1500, 1.0, 1000, viscosity_mPa_s=500)
    assert (inviscid.orifice, viscous.orifice) == ("J", "K")
    Re = eq.liquid_reynolds(1500, 1.0, 500, viscous.orifice_area_mm2)
    assert viscous.area_mm2 == pytest.approx(inviscid.area_mm2 / eq.viscosity_correction(Re))


def test_wetted_area_limits():
    full_sphere = eq.horizontal_vessel_wetted_area_m2(3, 3, 3, 0)
    assert full_sphere == pytest.approx(pi * 9)
    full = eq.horizontal_vessel_wetted_area_m2(2, 6, 2, 0)
    assert full == pytest.approx(pi * 4 + pi * 2 * 4)
    with pytest.raises(SizingError, match="does not apply"):
        eq.horizontal_vessel_wetted_area_m2(3, 6, 2, 8)


def test_fire_without_drainage_needs_more_area():
    fire = dict(wetted_area_m2=50, latent_heat_kJ_kg=350, T_K=400, Z=0.9, M_kg_kmol=78, k=1.1,
                set_kPag=1000)
    good, poor = size_fire(**fire), size_fire(**fire, adequate_drainage=False)
    assert poor.area_mm2 / good.area_mm2 == pytest.approx(70_900 / 43_200)


@pytest.mark.parametrize("change", [
    {"W_kg_h": 0}, {"W_kg_h": -1}, {"W_kg_h": nan}, {"W_kg_h": inf}, {"T_K": 0}, {"Z": 0},
    {"M_kg_kmol": 0}, {"k": 1.0}, {"k": 2.1}, {"k": nan}, {"set_kPag": 100}, {"overpressure": 0.05},
    {"overpressure": 0.3}, {"back_kPag": -1}, {"back_kPag": nan}, {"back_kPag": 1100},
    {"Kd": 0}, {"Kd": 1.1}, {"Kc": 1.2}, {"Kb": 0.9},
])
def test_invalid_gas_inputs(change):
    with pytest.raises(SizingError):
        size_gas(**{**GAS, **change})


@pytest.mark.parametrize("call, message", [
    (lambda: size_steam(1000, 21_000), "limited to"),
    (lambda: size_steam(1000, 1000, back_kPag=800), "critical flow"),
    (lambda: size_steam(1000, 1000, KSH=1.1), "KSH"),
    (lambda: size_liquid(10, 1.0, 1000, viscosity_mPa_s=1e5), "Re > 80"),
    (lambda: size_liquid(10, 1.0, 1000, Kw=0.9), "balanced"),
    (lambda: size_liquid(10, 1.0, 1000, back_kPag=1200), "must be below"),
    (lambda: eq.fire_heat_input_W(10, 1.5), "environment_factor"),
    (lambda: eq.fire_heat_input_W(0), "wetted_area"),
    (lambda: eq.horizontal_vessel_wetted_area_m2(3, 2, 1, 0), "one diameter"),
    (lambda: eq.horizontal_vessel_wetted_area_m2(3, 6, 4, 0), "exceed"),
])
def test_out_of_range_errors_say_why(call, message):
    with pytest.raises(SizingError, match=message):
        call()


def test_warnings():
    assert any("built-up" in w for w in size_gas(**GAS, back_kPag=150).warnings)
    assert any("real-gas" in w for w in size_gas(**{**GAS, "Z": 0.6}).warnings)
    assert any("saturated" in w for w in size_steam(1000, 1000).warnings)
