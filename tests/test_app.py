"""Runs the real app headless; the defaults are the published examples."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parents[1] / "app.py")


def run(mode):
    app = AppTest.from_file(APP, default_timeout=30).run()
    if mode != "Gas or vapour":
        app.segmented_control[0].set_value(mode).run()
    assert not app.exception
    return app


@pytest.mark.parametrize("mode, area, orifice", [
    ("Gas or vapour", "255.3 mm²", "G"),
    ("Steam", "1 055 mm²", "K"),  # 1054.6; Crosby prints 1054 with 190.4 instead of 190.5
    ("External fire", "679.1 mm²", "J"),
])
def test_default_inputs(mode, area, orifice):
    app = run(mode)
    assert [m.value for m in app.metric[:2]] == [area, orifice]


def test_viscous_liquid_example():
    # API 520 example 5: 3122 mm2
    app = run("Liquid")
    for box in ("Correct for viscosity", "Balanced valve (bellows)"):
        next(c for c in app.checkbox if c.label == box).check().run()
    for label, value in (("Back pressure (kPa", 344.8), ("Back pressure factor", 0.97)):
        next(n for n in app.number_input if n.label.startswith(label)).set_value(value).run()
    assert [m.value for m in app.metric[:2]] == ["3 122 mm²", "P"]


def test_report_can_be_downloaded():
    assert run("Steam").get("download_button")


def test_disclaimer_is_visible():
    assert "does not replace" in run("Gas or vapour").warning[0].value


def test_out_of_range_input_shows_the_message():
    app = run("Gas or vapour")
    next(n for n in app.number_input if n.label.startswith("Set pressure")).set_value(50.0).run()
    assert "Set pressure must be at least" in app.error[0].value
    assert not app.exception and not app.metric
