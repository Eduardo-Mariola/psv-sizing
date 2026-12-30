"""Self-contained HTML calculation report, ready to print to PDF."""

from datetime import date
from html import escape

from .formatting import DISCLAIMER, format_input, format_number

STYLE = """
body { font: 14px/1.5 "Segoe UI", Arial, sans-serif; color: #1c2733; max-width: 60rem;
       margin: 2rem auto; padding: 0 1rem; }
h1 { font-size: 1.6rem; margin-bottom: 0; }
h2 { font-size: 1.1rem; margin-top: 2rem; }
table { border-collapse: collapse; width: 100%; }
th, td { border-bottom: 1px solid #ccd4dc; padding: .4rem .6rem; text-align: left;
         vertical-align: top; }
td.number, th.number { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.notice { border: 1px solid #b7791f; background: #fff8e6; padding: .6rem .9rem; }
.result { font-size: 1.15rem; font-weight: 600; }
@media print { body { margin: 0; max-width: none; } tr { break-inside: avoid; } }
"""

REFERENCES = [
    "API Standard 520 Part I, Sizing, Selection, and Installation of Pressure-relieving Devices: "
    "Sizing and Selection.",
    "API Standard 521, Pressure-relieving and Depressuring Systems.",
    "API Standard 526, Flanged Steel Pressure-relief Valves.",
]


def _rows(rows):
    return "\n".join(
        "<tr>" + "".join(
            f'<td class="number">{escape(c)}</td>' if i == numeric else f"<td>{escape(c)}</td>"
            for i, c in enumerate(cells)) + "</tr>"
        for cells, numeric in rows)


def _unit(unit):
    return "" if unit == "-" else unit


def report_html(result, tag="", report_date=None):
    """Return the report for a ``SizingResult`` as one HTML document."""
    title = "PSV sizing report" + (f": {tag}" if tag else "")
    inputs = _rows(((label, format_input(value), _unit(unit)), 1)
                   for label, value, unit in result.inputs)
    steps = _rows(((s.description, s.equation, format_number(s.value), _unit(s.unit), s.source), 2)
                  for s in result.steps)
    orifice = (f"orifice {result.orifice} ({format_number(result.orifice_area_mm2)} mm²)"
               if result.orifice else "no single standard orifice is large enough")
    warnings = "\n".join(f"<li>{escape(w)}</li>" for w in result.warnings)
    references = "\n".join(f"<li>{escape(r)}</li>" for r in REFERENCES)
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>{escape(title)}</title><style>{STYLE}</style></head>
<body>
<h1>{escape(title)}</h1>
<p>{escape(result.mode)}. {(report_date or date.today()).isoformat()}</p>
<p class="notice">{escape(DISCLAIMER)}</p>
<h2>Result</h2>
<p class="result">Required area {format_number(result.area_mm2)} mm²: {escape(orifice)}</p>
<h2>Inputs</h2>
<table><tr><th>Input</th><th class="number">Value</th><th>Unit</th></tr>
{inputs}
</table>
<h2>Calculation</h2>
<table><tr><th>Step</th><th>Equation</th><th class="number">Value</th><th>Unit</th><th>Source</th></tr>
{steps}
</table>
<h2>Warnings</h2>
<ul>
{warnings or "<li>None</li>"}
</ul>
<h2>References</h2>
<ul>
{references}
</ul>
</body>
</html>
"""
