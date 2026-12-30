"""Streamlit front end: streamlit run app.py"""

import streamlit as st

from psv_sizing import SizingError, size_fire, size_gas, size_liquid, size_steam
from psv_sizing.equations import horizontal_vessel_wetted_area_m2
from psv_sizing.formatting import DISCLAIMER, format_number
from psv_sizing.report import report_html

st.set_page_config(page_title="PSV sizing", layout="wide")
st.title("Pressure safety valve sizing")
st.write("Required area and standard orifice (D to T) with the API 520, 521 and 526 equations, in SI units.")
st.warning(DISCLAIMER)

GAS, STEAM, LIQUID, FIRE = "Gas or vapour", "Steam", "Liquid", "External fire"


def number(label, value, **kwargs):
    # Range checks live in the library, so the app shows the same messages.
    return st.number_input(label, value=float(value), **kwargs)


def pressure_inputs(set_kPag, back_kPag, fire=False):
    left, right = st.columns(2)
    with left:
        p_set = number("Set pressure (kPa gauge)", set_kPag, step=50.0)
    with right:
        p_back = number("Back pressure (kPa gauge)", back_kPag, step=10.0)
    values = {"set_kPag": p_set, "back_kPag": p_back}
    if fire:
        st.caption("Overpressure is fixed at 21 % for the fire case.")
    else:
        values["overpressure"] = st.selectbox(
            "Allowable overpressure", [0.10, 0.16, 0.21], format_func=lambda x: f"{x:.0%}",
            help="10 % single valve, 16 % multiple valves, 21 % fire")
    return values


def valve_inputs(Kd, factor):
    with st.expander("Valve and site"):
        balanced = st.checkbox("Balanced valve (bellows)")
        values = {
            "Kd": number("Discharge coefficient Kd", Kd, step=0.005, format="%.3f"),
            "Kc": number("Rupture disk factor Kc", 1.0, step=0.05,
                         help="0.9 with an uncertified rupture disk upstream, 1.0 without disk"),
            "atmospheric_kPa": number("Atmospheric pressure (kPa abs)", 101.325, format="%.3f"),
            "balanced": balanced,
        }
        if balanced:
            values[factor] = number(f"Back pressure factor {factor}", 1.0, step=0.01, format="%.3f",
                                    help="From the valve manufacturer")
    return values


def vapour_inputs(T_C, Z, M, k):
    left, right = st.columns(2)
    with left:
        T = number("Relieving temperature (°C)", T_C)
        molar_mass = number("Molar mass (kg/kmol)", M)
    with right:
        z = number("Compressibility factor Z", Z, step=0.01, format="%.3f")
        ratio = number("Heat capacity ratio k = Cp/Cv", k, step=0.01, format="%.3f")
    return {"T_K": T + 273.15, "Z": z, "M_kg_kmol": molar_mass, "k": ratio}


def gas_form():
    W = number("Required mass flow (kg/h)", 2675, step=100.0)
    return size_gas(W, **vapour_inputs(50, 1.0, 19, 1.27), **pressure_inputs(1450, 0),
                    **valve_inputs(0.975, "Kb"))


def steam_form():
    W = number("Required mass flow (kg/h)", 9750, step=100.0)
    KSH = number("Superheat factor KSH", 1.0, step=0.01, format="%.3f",
                 help="1.0 for saturated steam; otherwise from API 520 or the manufacturer")
    return size_steam(W, KSH=KSH, **pressure_inputs(1550, 0), **valve_inputs(0.975, "Kb"))


def liquid_form():
    Q = number("Required flow (L/min)", 6814, step=100.0)
    G = number("Relative density (water = 1)", 0.9, step=0.01, format="%.3f")
    viscous = st.checkbox("Correct for viscosity")
    mu = number("Viscosity (mPa·s)", 388) if viscous else None
    return size_liquid(Q, G, viscosity_mPa_s=mu, **pressure_inputs(1724, 0),
                       **valve_inputs(0.65, "Kw"))


def fire_form():
    vessel = ()
    if st.radio("Wetted area", ["From horizontal vessel", "Enter value"], horizontal=True) == "Enter value":
        area = number("Wetted area up to 7.62 m above grade (m²)", 80)
    else:
        left, right = st.columns(2)
        with left:
            D = number("Diameter (m)", 4.572, format="%.3f")
            L = number("End-to-end length (m)", 9.144, format="%.3f")
        with right:
            depth = number("Liquid depth (m)", 3.734, format="%.3f")
            elevation = number("Vessel bottom above grade (m)", 4.572, format="%.3f")
        area = horizontal_vessel_wetted_area_m2(D, L, depth, elevation)
        st.caption("Horizontal cylinder with hemispherical ends. "
                   f"Wetted area up to 7.62 m above grade: {format_number(area)} m².")
        vessel = (("Horizontal vessel, hemispherical ends: diameter", D, "m"),
                  ("End-to-end length", L, "m"), ("Liquid depth", depth, "m"),
                  ("Vessel bottom above grade", elevation, "m"))
    latent = number("Latent heat at relieving conditions (kJ/kg)", 400.07)
    F = number("Environment factor F", 1.0, step=0.05, format="%.4f",
               help="1.0 for a bare vessel; lower only for fire-resistant insulation")
    drainage = st.checkbox("Adequate drainage and prompt firefighting", value=True)
    return size_fire(area, latent, **vapour_inputs(37.78, 1.0, 78.11, 1.12),
                     **pressure_inputs(1378.95, 0, fire=True), environment_factor=F,
                     adequate_drainage=drainage, vessel=vessel, **valve_inputs(0.975, "Kb"))


FORMS = {GAS: gas_form, STEAM: steam_form, LIQUID: liquid_form, FIRE: fire_form}

mode = st.segmented_control("Case", list(FORMS), default=GAS, required=True)
inputs, output = st.columns([2, 3], gap="large")
with inputs:
    st.subheader("Inputs")
    try:
        result, error = FORMS[mode](), None
    except SizingError as exc:
        result, error = None, exc

with output:
    st.subheader("Result")
    if error:
        st.error(str(error))
    else:
        area, orifice, capacity = st.columns(3)
        area.metric("Required area", f"{format_number(result.area_mm2)} mm²")
        orifice.metric("Standard orifice", result.orifice or "above T")
        if result.orifice:
            capacity.metric("Orifice area", f"{format_number(result.orifice_area_mm2)} mm²")
        for warning in result.warnings:
            st.info(warning)
        st.subheader("Calculation steps")
        st.table([{"Step": s.description, "Equation": s.equation,
                   "Value": f"{format_number(s.value)} {s.unit.replace('-', '')}".strip().replace(" ", "\u00a0"),
                   "Source": s.source.replace(" ", "\u00a0")} for s in result.steps])
        tag = st.text_input("Valve tag for the report", placeholder="PSV-101")
        st.download_button("Download calculation report (HTML)", report_html(result, tag),
                           file_name="psv-sizing-report.html", mime="text/html")
