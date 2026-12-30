"""Independent implementation of the same API 520 equations (fluids, by Caleb Bell)."""

from itertools import product

import pytest
from fluids import safety_valve as fl

from psv_sizing import equations as eq
from psv_sizing import size_gas, size_steam

SAME = 1e-9  # same equations and constants, so only round-off is accepted


@pytest.mark.parametrize("k, M, back", list(product(
    [1.05, 1.2, 1.4, 1.67], [2.016, 28.96, 120], [0, 300, 700, 950])))
def test_gas_both_regimes(k, M, back):
    ours = size_gas(5000, 350, 0.95, M, k, 1000, back_kPag=back)
    P1, P2 = 1100 + 101.325, back + 101.325
    theirs = fl.API520_A_g(5000 / 3600, 350, 0.95, M, k, P1 * 1e3, P2 * 1e3) * 1e6
    assert ours.area_mm2 == pytest.approx(theirs, rel=SAME)


@pytest.mark.parametrize("set_kPag, T_K", [(500, 500), (4000, 700), (12_000, 750), (18_000, 850)])
def test_steam_with_superheat(set_kPag, T_K):
    P1 = (1.1 * set_kPag + 101.325) * 1e3
    KSH = fl.API520_SH(T_K, P1)
    ours = size_steam(20_000, set_kPag, KSH=KSH)
    theirs = fl.API520_A_steam(20_000 / 3600, T_K, P1) * 1e6
    assert ours.area_mm2 == pytest.approx(theirs, rel=SAME)


@pytest.mark.parametrize("Kw, Kv", [(1.0, 1.0), (0.9, 0.95)])
def test_liquid(Kw, Kv):
    ours = eq.liquid_area_mm2(1000, 0.9, 1500, 200, Kw=Kw, Kv=Kv)
    # fluids derives G from its own water density, so pass the matching mass flow
    rho = 0.9 * fl.rho0
    theirs = fl.API520_A_l(rho * 1 / 60, rho, 1500e3, 200e3, 0.1, Kw=Kw, Kv=Kv) * 1e6
    assert ours == pytest.approx(theirs, rel=1e-4)  # fluids: 11.7793, API 520: 11.78


@pytest.mark.parametrize("Re", [100, 4525, 1e6])
def test_viscosity_correction(Re):
    assert eq.viscosity_correction(Re) == pytest.approx(fl.API520_Kv(Re), rel=SAME)


def test_orifice_table():
    assert list(eq.ORIFICE_AREAS_MM2) == fl.API526_letters
    assert list(eq.ORIFICE_AREAS_MM2.values()) == pytest.approx([a * 1e6 for a in fl.API526_A])
