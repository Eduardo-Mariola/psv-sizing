"""Sizing equations as pure functions.

Every argument and return value carries its unit in the name. Pressures are
absolute unless the name says gauge. Constants are the SI ones of the cited
standard, so results are directly comparable with published examples.

References
----------
API 520  API Standard 520 Part I, Sizing and Selection (equations and SI
         constants cross-checked against the documentation of the ``fluids``
         library and against TP-V300).
API 521  API Standard 521 / ISO 23251, external fire on wetted vessels.
API 526  API Standard 526, effective orifice areas.
TP-V300  Pentair (now Emerson), Pressure Relief Valve Engineering Handbook,
         Technical Publication TP-V300, 2012, chapter 6 (metric units).
Crosby   Crosby Pressure Relief Valve Engineering Handbook, TP-V300, 1997,
         chapters 6 and 7.
"""

from math import acos, degrees, isfinite, pi, sqrt

ATMOSPHERIC_KPA = 101.325
MIN_SET_PRESSURE_KPAG = 103.4  # 15 psig, lower limit of API 520 Part I
MIN_OVERPRESSURE = 0.10
FIRE_OVERPRESSURE = 0.21
STEAM_KN_THRESHOLD_KPA = 10339.0
STEAM_MAX_PRESSURE_KPA = 22057.0
# Critical pressure ratio for k = 1.3 (superheated steam). Saturated steam is
# higher, so this is the conservative limit for the Napier equation.
STEAM_MAX_BACK_PRESSURE_RATIO = 0.546
FIRE_HEIGHT_M = 7.62  # 25 ft
KV_MIN_REYNOLDS = 80.0
FIRE_COEFFICIENT_W = {True: 43_200.0, False: 70_900.0}

ORIFICE_AREAS_IN2 = {  # API 526 effective areas
    "D": 0.110, "E": 0.196, "F": 0.307, "G": 0.503, "H": 0.785,
    "J": 1.287, "K": 1.838, "L": 2.853, "M": 3.60, "N": 4.34,
    "P": 6.38, "Q": 11.05, "R": 16.0, "T": 26.0,
}
ORIFICE_AREAS_MM2 = {k: a * 25.4**2 for k, a in ORIFICE_AREAS_IN2.items()}


class SizingError(ValueError):
    """An input is invalid or outside the validity range of the method."""


def _positive(**values):
    for name, value in values.items():
        if not isfinite(value) or value <= 0:
            raise SizingError(f"{name} must be a positive number, got {value}")


def _factor(**values):
    for name, value in values.items():
        if not 0 < value <= 1:
            raise SizingError(f"{name} must be in the range (0, 1], got {value}")


def _check_k(k):
    if not 1.001 <= k <= 2.0:
        raise SizingError(f"k must be between 1.001 and 2.0, got {k}")


def _check_pressures(P1_kPa, P2_kPa):
    _positive(P1_kPa=P1_kPa, P2_kPa=P2_kPa)
    if P2_kPa >= P1_kPa:
        raise SizingError(
            f"Back pressure ({P2_kPa:.1f} kPa abs) must be below the relieving "
            f"pressure ({P1_kPa:.1f} kPa abs)"
        )


def relieving_pressure_kPa(set_pressure_kPag, overpressure, atmospheric_kPa=ATMOSPHERIC_KPA):
    """P1 = Pset (1 + overpressure) + Patm. Inlet loss is neglected. [TP-V300, p. 6.5]"""
    _positive(set_pressure_kPag=set_pressure_kPag, atmospheric_kPa=atmospheric_kPa)
    if set_pressure_kPag < MIN_SET_PRESSURE_KPAG:
        raise SizingError(
            f"Set pressure must be at least {MIN_SET_PRESSURE_KPAG} kPa gauge (15 psig), "
            f"the lower limit of API 520 Part I; got {set_pressure_kPag}"
        )
    if not MIN_OVERPRESSURE <= overpressure <= FIRE_OVERPRESSURE:
        raise SizingError(f"overpressure must be between 0.10 and 0.21, got {overpressure}")
    return set_pressure_kPag * (1 + overpressure) + atmospheric_kPa


def critical_pressure_ratio(k):
    """Pcf/P1 = (2/(k+1))^(k/(k-1)), ideal gas. [API 520]"""
    _check_k(k)
    return (2 / (k + 1)) ** (k / (k - 1))


def critical_flow_coefficient(k):
    """C = 0.03948 sqrt(k (2/(k+1))^((k+1)/(k-1))), SI. [API 520]"""
    _check_k(k)
    return 0.03948 * sqrt(k * (2 / (k + 1)) ** ((k + 1) / (k - 1)))


def subcritical_flow_coefficient(k, r):
    """F2 for a pressure ratio r = P2/P1. [API 520]"""
    _check_k(k)
    if not 0 < r < 1:
        raise SizingError(f"Pressure ratio must be between 0 and 1, got {r}")
    return sqrt(k / (k - 1) * r ** (2 / k) * (1 - r ** ((k - 1) / k)) / (1 - r))


def gas_critical_area_mm2(W_kg_h, T_K, Z, M_kg_kmol, k, P1_kPa, Kd=0.975, Kb=1.0, Kc=1.0):
    """A = W/(C Kd P1 Kb Kc) sqrt(T Z/M). [API 520; TP-V300, p. 6.4]"""
    _positive(W_kg_h=W_kg_h, T_K=T_K, Z=Z, M_kg_kmol=M_kg_kmol, P1_kPa=P1_kPa)
    _factor(Kd=Kd, Kb=Kb, Kc=Kc)
    C = critical_flow_coefficient(k)
    return W_kg_h / (C * Kd * P1_kPa * Kb * Kc) * sqrt(T_K * Z / M_kg_kmol)


def gas_subcritical_area_mm2(W_kg_h, T_K, Z, M_kg_kmol, k, P1_kPa, P2_kPa, Kd=0.975, Kc=1.0):
    """A = 17.9 W/(F2 Kd Kc) sqrt(T Z/(M P1 (P1 - P2))). [API 520]

    For conventional and pilot-operated valves only.
    """
    _positive(W_kg_h=W_kg_h, T_K=T_K, Z=Z, M_kg_kmol=M_kg_kmol)
    _check_pressures(P1_kPa, P2_kPa)
    _factor(Kd=Kd, Kc=Kc)
    F2 = subcritical_flow_coefficient(k, P2_kPa / P1_kPa)
    return (17.9 * W_kg_h / (F2 * Kd * Kc)
            * sqrt(T_K * Z / (M_kg_kmol * P1_kPa * (P1_kPa - P2_kPa))))


def napier_correction(P1_kPa):
    """KN = 1 up to 10 339 kPa, else (0.02764 P1 - 1000)/(0.03324 P1 - 1061). [API 520]"""
    _positive(P1_kPa=P1_kPa)
    if P1_kPa > STEAM_MAX_PRESSURE_KPA:
        raise SizingError(
            f"The steam equation is limited to {STEAM_MAX_PRESSURE_KPA:.0f} kPa abs, got {P1_kPa:.0f}"
        )
    if P1_kPa <= STEAM_KN_THRESHOLD_KPA:
        return 1.0
    return (0.02764 * P1_kPa - 1000) / (0.03324 * P1_kPa - 1061)


def steam_area_mm2(W_kg_h, P1_kPa, Kd=0.975, Kb=1.0, Kc=1.0, KSH=1.0):
    """A = 190.5 W/(P1 Kd Kb Kc KN KSH), critical flow. [API 520, Napier equation]"""
    _positive(W_kg_h=W_kg_h)
    _factor(Kd=Kd, Kb=Kb, Kc=Kc, KSH=KSH)
    return 190.5 * W_kg_h / (P1_kPa * Kd * Kb * Kc * napier_correction(P1_kPa) * KSH)


def liquid_area_mm2(Q_L_min, G, P1_kPa, P2_kPa, Kd=0.65, Kw=1.0, Kc=1.0, Kv=1.0):
    """A = 11.78 Q/(Kd Kw Kc Kv) sqrt(G/(P1 - P2)). [API 520]"""
    _positive(Q_L_min=Q_L_min, G=G)
    _check_pressures(P1_kPa, P2_kPa)
    _factor(Kd=Kd, Kw=Kw, Kc=Kc, Kv=Kv)
    return 11.78 * Q_L_min / (Kd * Kw * Kc * Kv) * sqrt(G / (P1_kPa - P2_kPa))


def liquid_reynolds(Q_L_min, G, viscosity_mPa_s, area_mm2):
    """Re = 18 800 Q G/(mu sqrt(A)). [API 520]"""
    _positive(Q_L_min=Q_L_min, G=G, viscosity_mPa_s=viscosity_mPa_s, area_mm2=area_mm2)
    return 18_800 * Q_L_min * G / (viscosity_mPa_s * sqrt(area_mm2))


def viscosity_correction(reynolds):
    """Kv = (1 + 170/Re)^-0.5 for Re > 80. [API 520, 10th ed.]"""
    if not reynolds > KV_MIN_REYNOLDS:
        raise SizingError(f"The viscosity correction needs Re > 80, got {reynolds:.0f}")
    return (1 + 170 / reynolds) ** -0.5


def horizontal_vessel_wetted_area_m2(diameter_m, length_m, liquid_depth_m, elevation_m):
    """Wetted area of a horizontal cylinder with hemispherical ends. [Crosby, p. 7-22]

    ``length_m`` is end to end. Only the surface up to 7.62 m above grade
    counts, with the vessel bottom at ``elevation_m``.
    """
    _positive(diameter_m=diameter_m, length_m=length_m, liquid_depth_m=liquid_depth_m)
    if elevation_m < 0:
        raise SizingError(f"elevation_m cannot be negative, got {elevation_m}")
    if length_m < diameter_m:
        raise SizingError("End-to-end length must be at least one diameter (hemispherical ends)")
    if liquid_depth_m > diameter_m:
        raise SizingError("Liquid depth cannot exceed the vessel diameter")
    E = min(liquid_depth_m, FIRE_HEIGHT_M - elevation_m)
    if E <= 0:
        raise SizingError(
            f"No wetted surface below {FIRE_HEIGHT_M} m above grade: "
            "the wetted-vessel fire method does not apply"
        )
    B = degrees(acos(1 - 2 * E / diameter_m))
    return pi * diameter_m * (E + (length_m - diameter_m) * B / 180)


def fire_heat_input_W(wetted_area_m2, environment_factor=1.0, adequate_drainage=True):
    """Q = 43 200 F A^0.82, or 70 900 without adequate drainage and firefighting.
    [API 521; TP-V300, p. 6.14]"""
    _positive(wetted_area_m2=wetted_area_m2)
    _factor(environment_factor=environment_factor)
    return FIRE_COEFFICIENT_W[bool(adequate_drainage)] * environment_factor * wetted_area_m2**0.82


def fire_relief_rate_kg_h(heat_input_W, latent_heat_kJ_kg):
    """W = 3600 Q/L, all heat goes to vaporisation. [API 521; TP-V300, p. 6.14]"""
    _positive(heat_input_W=heat_input_W, latent_heat_kJ_kg=latent_heat_kJ_kg)
    return 3600 * heat_input_W / (latent_heat_kJ_kg * 1000)


def select_orifice(area_mm2):
    """Smallest API 526 letter whose area covers ``area_mm2``, or None above T."""
    _positive(area_mm2=area_mm2)
    return next((k for k, a in ORIFICE_AREAS_MM2.items() if a >= area_mm2), None)
