import subprocess
import sys
from pathlib import Path


def test_readme_validation_section_is_current():
    script = Path(__file__).parents[1] / "scripts" / "update_readme.py"
    run = subprocess.run([sys.executable, str(script), "--check"], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
