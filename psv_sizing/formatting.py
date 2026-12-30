"""Text shared by the app and the calculation report."""

DISCLAIMER = (
    "Educational and preliminary use only. This tool does not replace a design made to the "
    "standard in force and reviewed by a responsible engineer."
)


def format_input(value):
    """Inputs keep the digits the user entered; results are rounded by format_number."""
    return value if isinstance(value, str) else f"{value:,.7g}".replace(",", " ")


def format_number(value):
    if abs(value) >= 1000:
        return f"{value:,.0f}".replace(",", " ")
    return f"{value:.4g}"
