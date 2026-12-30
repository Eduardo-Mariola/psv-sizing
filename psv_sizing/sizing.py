"""Complete sizing cases: each function returns the area, orifice, steps and warnings."""

from dataclasses import dataclass, field

from . import equations as eq
from .equations import SizingError

API520, API521, API526 = "API 520 Part I", "API 521", "API 526"


@dataclass(frozen=True)
class Step:
    description: str
    equation: str
    value: float
    unit: str
    source: str


@dataclass
class SizingResult:
    mode: str
    inputs: list  # (label, value, unit)
    steps: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    area_mm2: float = 0.0
    orifice: str | None = None

    @property
    def orifice_area_mm2(self):
        return eq.ORIFICE_AREAS_MM2.get(self.orifice)

    def _add(self, description, equation, value, unit, source):
        self.steps.append(Step(description, equation, value, unit, source))
        return value

    def _finish(self, area):
        self.area_mm2 = area
        self.orifice = eq.select_orifice(area)
        if self.orifice:
            self._add(f"Effective area of orifice {self.orifice}", "smallest standard area ≥ A",
                      self.orifice_area_mm2, "mm²", API526)
        else:
            self.warnings.append(
                "Required area exceeds the largest standard orifice (T, "
                f"{eq.ORIFICE_AREAS_MM2['T']:.0f} mm²): multiple valves are needed."
            )
        return self


def _pressures(result, set_kPag, overpressure, back_kPag, atmospheric_kPa, balanced):
    P1 = eq.relieving_pressure_kPa(set_kPag, overpressure, atmospheric_kPa)
    if not back_kPag >= 0:
        raise SizingError(f"Back pressure cannot be negative (gauge), got {back_kPag}")
    P2 = back_kPag + atmospheric_kPa
    eq._check_pressures(P1, P2)
    result._add("Relieving pressure (abs)", "P1 = Pset (1 + overpressure) + Patm", P1, "kPa", API520)
    result._add("Back pressure (abs)", "P2 = Pback + Patm", P2, "kPa", API520)
    if not balanced and back_kPag > 0.10 * set_kPag:
        result.warnings.append(
            "Back pressure is above 10 % of the set pressure. If it is built-up back pressure, a "
            "conventional valve is not suitable: use a balanced or pilot-operated valve."
        )
    return P1, P2


def _common_inputs(set_kPag, overpressure, back_kPag, atmospheric_kPa):
    return [
        ("Set pressure", set_kPag, "kPa gauge"),
        ("Allowable overpressure", overpressure * 100, "%"),
        ("Back pressure", back_kPag, "kPa gauge"),
        ("Atmospheric pressure", atmospheric_kPa, "kPa abs"),
    ]


def _check_correction(balanced, value, name):
    if not balanced and value != 1:
        raise SizingError(f"{name} applies to balanced valves only; use 1.0 otherwise")


def size_gas(W_kg_h, T_K, Z, M_kg_kmol, k, set_kPag, overpressure=0.10, back_kPag=0.0, *,
             balanced=False, Kb=1.0, Kd=0.975, Kc=1.0, atmospheric_kPa=eq.ATMOSPHERIC_KPA):
    """Gas or vapour, critical or subcritical.

    Balanced valves use the critical-flow equation with the manufacturer's Kb;
    conventional and pilot-operated ones switch to the F2 equation when subcritical.
    """
    _check_correction(balanced, Kb, "Kb")
    r = SizingResult("Gas or vapour", [
        ("Mass flow", W_kg_h, "kg/h"), ("Relieving temperature", T_K, "K"),
        ("Compressibility factor Z", Z, "-"), ("Molar mass", M_kg_kmol, "kg/kmol"),
        ("Heat capacity ratio k", k, "-"),
        *_common_inputs(set_kPag, overpressure, back_kPag, atmospheric_kPa),
        ("Discharge coefficient Kd", Kd, "-"), ("Rupture disk factor Kc", Kc, "-"),
        *([("Back pressure factor Kb (balanced valve)", Kb, "-")] if balanced else []),
    ])
    P1, P2 = _pressures(r, set_kPag, overpressure, back_kPag, atmospheric_kPa, balanced)
    Pcf = r._add("Critical flow pressure (abs)", "Pcf = P1 (2/(k+1))^(k/(k−1))",
                 P1 * eq.critical_pressure_ratio(k), "kPa", API520)
    if balanced or P2 <= Pcf:
        r._add("Flow coefficient", "C = 0.03948 √(k (2/(k+1))^((k+1)/(k−1)))",
               eq.critical_flow_coefficient(k), "-", API520)
        area = eq.gas_critical_area_mm2(W_kg_h, T_K, Z, M_kg_kmol, k, P1, Kd, Kb, Kc)
        regime = "balanced valve, Kb" if balanced else "critical flow, P2 ≤ Pcf"
        r._add(f"Required area ({regime})", "A = W/(C Kd P1 Kb Kc) √(T Z/M)", area, "mm²", API520)
    else:
        r._add("Subcritical coefficient", "F2 = √(k/(k−1) r^(2/k) (1−r^((k−1)/k))/(1−r)), r = P2/P1",
               eq.subcritical_flow_coefficient(k, P2 / P1), "-", API520)
        area = eq.gas_subcritical_area_mm2(W_kg_h, T_K, Z, M_kg_kmol, k, P1, P2, Kd, Kc)
        r._add("Required area (subcritical flow, P2 > Pcf)",
               "A = 17.9 W/(F2 Kd Kc) √(T Z/(M P1 (P1−P2)))", area, "mm²", API520)
    if not 0.8 <= Z <= 1.1:
        r.warnings.append("Z is outside 0.8 to 1.1: the ideal-gas sizing equations may be "
                          "inaccurate; use a real-gas method.")
    if balanced:
        r.warnings.append("Kb was entered by the user: take it from the valve manufacturer.")
    return r._finish(area)


def size_steam(W_kg_h, set_kPag, overpressure=0.10, back_kPag=0.0, *, KSH=1.0,
               balanced=False, Kb=1.0, Kd=0.975, Kc=1.0, atmospheric_kPa=eq.ATMOSPHERIC_KPA):
    """Steam in critical flow. ``KSH`` is 1 for saturated steam."""
    _check_correction(balanced, Kb, "Kb")
    r = SizingResult("Steam", [
        ("Mass flow", W_kg_h, "kg/h"),
        *_common_inputs(set_kPag, overpressure, back_kPag, atmospheric_kPa),
        ("Superheat factor KSH", KSH, "-"),
        ("Discharge coefficient Kd", Kd, "-"), ("Rupture disk factor Kc", Kc, "-"),
        *([("Back pressure factor Kb (balanced valve)", Kb, "-")] if balanced else []),
    ])
    P1, P2 = _pressures(r, set_kPag, overpressure, back_kPag, atmospheric_kPa, balanced)
    if not balanced and P2 > eq.STEAM_MAX_BACK_PRESSURE_RATIO * P1:
        raise SizingError(
            f"P2/P1 = {P2 / P1:.2f}: the steam equation is for critical flow "
            f"(P2/P1 ≤ {eq.STEAM_MAX_BACK_PRESSURE_RATIO}). Use the gas mode with steam properties."
        )
    r._add("High-pressure correction", "KN = 1 for P1 ≤ 10 339 kPa, else "
           "(0.02764 P1 − 1000)/(0.03324 P1 − 1061)", eq.napier_correction(P1), "-", API520)
    area = eq.steam_area_mm2(W_kg_h, P1, Kd, Kb, Kc, KSH)
    r._add("Required area", "A = 190.5 W/(P1 Kd Kb Kc KN KSH)", area, "mm²", API520)
    if KSH == 1:
        r.warnings.append("KSH = 1 assumes saturated steam. Superheated steam needs KSH < 1, "
                          "from API 520 or the valve manufacturer.")
    if balanced:
        r.warnings.append("Kb was entered by the user: take it from the valve manufacturer.")
    return r._finish(area)


def size_liquid(Q_L_min, G, set_kPag, overpressure=0.10, back_kPag=0.0, *, viscosity_mPa_s=None,
                balanced=False, Kw=1.0, Kd=0.65, Kc=1.0, atmospheric_kPa=eq.ATMOSPHERIC_KPA):
    """Non-flashing liquid, valve with certified liquid capacity.

    With a viscosity, Kv is evaluated at the selected standard orifice and the
    next size is tried until the corrected area fits.
    """
    _check_correction(balanced, Kw, "Kw")
    r = SizingResult("Liquid", [
        ("Volumetric flow", Q_L_min, "L/min"), ("Relative density G", G, "-"),
        *([("Viscosity", viscosity_mPa_s, "mPa·s")] if viscosity_mPa_s is not None else []),
        *_common_inputs(set_kPag, overpressure, back_kPag, atmospheric_kPa),
        ("Discharge coefficient Kd", Kd, "-"), ("Rupture disk factor Kc", Kc, "-"),
        *([("Back pressure factor Kw (balanced valve)", Kw, "-")] if balanced else []),
    ])
    P1, P2 = _pressures(r, set_kPag, overpressure, back_kPag, atmospheric_kPa, balanced)
    area = eq.liquid_area_mm2(Q_L_min, G, P1, P2, Kd, Kw, Kc)
    r._add("Required area without viscosity correction",
           "A0 = 11.78 Q/(Kd Kw Kc) √(G/(P1−P2))", area, "mm²", API520)
    if viscosity_mPa_s is None:
        r.warnings.append("No viscosity given: Kv = 1 (turbulent flow) was assumed.")
    else:
        area0 = area
        trials = [a for a in eq.ORIFICE_AREAS_MM2.values() if a >= area0] or [area0]
        for trial in trials:
            Re = eq.liquid_reynolds(Q_L_min, G, viscosity_mPa_s, trial)
            Kv = eq.viscosity_correction(Re)
            area = area0 / Kv
            if area <= trial:
                break
        r._add("Reynolds number at the trial orifice", "Re = 18 800 Q G/(μ √A)", Re, "-", API520)
        r._add("Viscosity correction", "Kv = (1 + 170/Re)^−0.5", Kv, "-", API520)
        r._add("Required area", "A = A0/Kv", area, "mm²", API520)
    if balanced:
        r.warnings.append("Kw was entered by the user: take it from the valve manufacturer.")
    r.warnings.append("Valid only for liquids that do not flash across the valve.")
    return r._finish(area)


def size_fire(wetted_area_m2, latent_heat_kJ_kg, T_K, Z, M_kg_kmol, k, set_kPag, back_kPag=0.0, *,
              environment_factor=1.0, adequate_drainage=True, vessel=(), **valve):
    """External fire on a vessel containing liquid: relief load, then vapour sizing at 21 %.

    ``vessel`` holds optional (label, value, unit) rows documenting the wetted area.
    """
    Q = eq.fire_heat_input_W(wetted_area_m2, environment_factor, adequate_drainage)
    W = eq.fire_relief_rate_kg_h(Q, latent_heat_kJ_kg)
    r = size_gas(W, T_K, Z, M_kg_kmol, k, set_kPag, eq.FIRE_OVERPRESSURE, back_kPag, **valve)
    r.mode = "External fire, vessel with liquid"
    r.inputs = [
        *vessel, ("Wetted area", wetted_area_m2, "m²"), ("Environment factor F", environment_factor, "-"),
        ("Adequate drainage and firefighting", "yes" if adequate_drainage else "no", ""),
        ("Latent heat at relieving conditions", latent_heat_kJ_kg, "kJ/kg"), *r.inputs[1:],
    ]
    coefficient = eq.FIRE_COEFFICIENT_W[bool(adequate_drainage)] / 1000
    r.steps[:0] = [
        Step("Heat absorbed", f"Q = {coefficient:.1f} F Aw^0.82 (kW, m²)", Q / 1000, "kW", API521),
        Step("Relief load", "W = 3600 Q/L (Q in kW, L in kJ/kg)", W, "kg/h", API521),
    ]
    r.warnings.append("The fire load assumes vapour-only relief of a boiling liquid well below its "
                      "critical point, with the wetted area counted up to "
                      f"{eq.FIRE_HEIGHT_M} m above grade.")
    if environment_factor < 1:
        r.warnings.append("F < 1 takes credit for insulation, which must withstand fire and "
                          "fire-hose streams.")
    return r
