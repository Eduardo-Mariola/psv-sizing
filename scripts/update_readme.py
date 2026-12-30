"""Write the validation section of README.md from the same cases the tests use.

python scripts/update_readme.py           update the file
python scripts/update_readme.py --check   fail if it is out of date
"""

import sys
from pathlib import Path

from fluids.safety_valve import API520_A_g

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from cases import CASES, CROSBY_LIQUID_KD, METHOD_DIFFERENCE, TOLERANCE  # noqa: E402

from psv_sizing import size_gas  # noqa: E402

START, END = "<!-- validation:start -->", "<!-- validation:end -->"


def deviation(case):
    return case.result.area_mm2 / case.published_mm2 - 1


def percent(value, digits):
    text = f"{value:+.{digits}%}"
    return text if float(text[:-1]) else text[1:]


def fluids_deviation():
    """Largest relative difference over gas cases from critical to deeply subcritical flow."""
    worst, count = 0, 0
    for k in (1.05, 1.2, 1.4, 1.67):
        for back in range(0, 1001, 50):
            ours = size_gas(5000, 350, 0.95, 28.96, k, 1000, back_kPag=back).area_mm2
            theirs = 1e6 * API520_A_g(5000 / 3600, 350, 0.95, 28.96, k, 1_201_325, back * 1e3 + 101_325)
            worst, count = max(worst, abs(ours / theirs - 1)), count + 1
    return worst, count


def section():
    lines = ["| Case | Source | Published (mm²) | This tool (mm²) | Difference | Orifice |",
             "|---|---|---:|---:|---:|:---:|"]
    lines += [f"| {c.name} | {c.source} | {c.published_mm2:.4g} | {c.result.area_mm2:.1f} "
              f"| {percent(deviation(c), 2)} | {c.result.orifice} |" for c in CASES]
    worst, count = fluids_deviation()
    other = METHOD_DIFFERENCE
    lines += [
        "",
        "[1] Value computed by the `fluids` documentation, which states that it matches the example in "
        "the standard; the standard itself was not consulted. [2] The handbook folds the discharge "
        f"coefficient into its constant, so Kd = 11.78/15.9 = {CROSBY_LIQUID_KD:.3f} was used here.",
        "",
        f"Largest difference: {max(abs(deviation(c)) for c in CASES):.2%} over {len(CASES)} examples "
        f"(test tolerance {TOLERANCE:.1%}, set by the rounding of the published areas and constants). "
        f"Against the `fluids` implementation of the gas equations, the largest difference over "
        f"{count} critical and subcritical cases is {worst:.0e}. `fluids` codes the same standard, so "
        "it checks the implementation, not the method.",
        "",
        f"One example does not match and is kept out of the table: {other.source}, a conventional valve "
        f"in subcritical flow. The handbook gives {other.published_mm2} mm² and this tool "
        f"{other.result.area_mm2:.1f} mm² ({deviation(other):+.1%}, same orifice {other.orifice}). "
        "The handbook reads the back pressure factor from one curve for every gas; the API 520 "
        "equation used here depends on k.",
    ]
    return "\n".join(lines)


def main():
    path = ROOT / "README.md"
    text = path.read_text(encoding="utf-8")
    head, rest = text.split(START)
    new = f"{head}{START}\n{section()}\n{END}{rest.split(END)[1]}"
    if "--check" in sys.argv:
        sys.exit(0 if new == text else "README.md is out of date: run scripts/update_readme.py")
    path.write_text(new, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
