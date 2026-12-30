"""Published worked examples, used by the tests and by scripts/update_readme.py.

Tolerance: 0.3 %. The published areas are rounded to 3 or 4 figures (up to
0.2 % for 255 mm2), the coefficient C is rounded to three figures in the
handbooks (up to 0.15 %), and Crosby uses 190.4 where API 520 uses 190.5 for
steam (0.05 %).
"""

from dataclasses import dataclass

from psv_sizing import size_fire, size_gas, size_liquid, size_steam
from psv_sizing.equations import horizontal_vessel_wetted_area_m2

FT, PSI, LB, BTU_LB, IN2 = 0.3048, 6.894757, 0.45359237, 2.326, 645.16
TOLERANCE = 0.003

CROSBY = "Crosby handbook (1997)"
FLUIDS = "API 520 Part I, as quoted in the `fluids` documentation"
FLUIDFLOW = "API RP 520 (2000), as quoted by FluidFlow"

# Crosby's liquid equation folds the discharge coefficient into its constant:
# A = 15.9 Q sqrt(G/dP), against 11.78 Q/Kd sqrt(G/dP) in API 520.
CROSBY_LIQUID_KD = 11.78 / 15.9


@dataclass(frozen=True)
class Case:
    name: str
    source: str
    published_mm2: float
    orifice: str | None  # as published; None when the source picks a non-API size
    result: object


def _fire():
    area = horizontal_vessel_wetted_area_m2(15 * FT, 30 * FT, 12.25 * FT, 15 * FT)
    return size_fire(area, 172 * BTU_LB, 560 / 1.8, 1.0, 78.11, 1.12, 200 * PSI)


CASES = [
    Case("Gas, critical: natural gas", f"{CROSBY}, p. 6-3, ex. 1", 255, "G",
         size_gas(2675, 323, 1.0, 19.0, 1.27, 1450, atmospheric_kPa=101)),
    Case("Gas, critical: hydrocarbon vapour", f"{FLUIDFLOW}, ex. 3.6.2.2", 3179, "P",
         size_gas(53_500 * LB, 348, 0.84, 65, 1.09, 75 * PSI, atmospheric_kPa=14.7 * PSI)),
    Case("Gas, critical: hydrocarbon vapour", f"{FLUIDS}, ex. 1 [1]", 3699, None,
         size_gas(24_270, 348, 0.90, 51, 1.11, 517)),
    Case("Gas, subcritical: hydrocarbon vapour", f"{FLUIDS}, ex. 2 [1]", 4248, None,
         size_gas(24_270, 348, 0.90, 51, 1.11, 517, back_kPag=532 - 101.325)),
    Case("Steam, saturated", f"{CROSBY}, p. 6-6, ex. 1", 1054, "K",
         size_steam(9750, 1550, atmospheric_kPa=101)),
    Case("Steam, superheated", f"{CROSBY}, p. 6-6, ex. 2", 2751, "N",
         size_steam(49_200, 3670, KSH=0.844, atmospheric_kPa=101)),
    Case("Steam, saturated above 10.3 MPa", f"{CROSBY}, p. 6-6, ex. 3", 322, "G",
         size_steam(39_900, 18_960, atmospheric_kPa=101)),
    Case("Liquid, balanced valve", f"{CROSBY}, p. 6-7, ex. 1 [2]", 412, "H",
         size_liquid(475, 1.23, 690, back_kPag=207, balanced=True, Kw=0.866,
                     Kd=CROSBY_LIQUID_KD)),
    Case("Liquid, conventional valve", f"{CROSBY}, p. 6-7, ex. 2 [2]", 160.8, None,
         size_liquid(380, 0.96, 1450, back_kPag=240, Kd=CROSBY_LIQUID_KD)),
    Case("Liquid, no viscosity correction", f"{FLUIDS}, ex. 5", 3066, "P",
         size_liquid(6814, 0.9, 1724, back_kPag=0.2 * 1724, balanced=True, Kw=0.97)),
    Case("Liquid, viscous", f"{FLUIDS}, ex. 5", 3122, None,
         size_liquid(6814, 0.9, 1724, back_kPag=0.2 * 1724, balanced=True, Kw=0.97,
                     viscosity_mPa_s=388)),
    Case("External fire: benzene vessel", f"{CROSBY}, p. 7-22, ex. 1", 1.051 * IN2, None, _fire()),
]

# Not a validation of the F2 equation: Crosby corrects a conventional valve with
# one Kb curve for every gas (0.76 at P2/P1 = 85.3 %), while F2 depends on k.
# For k = 1.27 the ideal-gas value is 0.747, hence the larger required area.
METHOD_DIFFERENCE = Case(
    "Gas, subcritical: natural gas", f"{CROSBY}, p. 6-4, ex. 2", 335, "H",
    size_gas(2675, 323, 1.0, 19.0, 1.27, 1450, back_kPag=1345, atmospheric_kPa=101))
