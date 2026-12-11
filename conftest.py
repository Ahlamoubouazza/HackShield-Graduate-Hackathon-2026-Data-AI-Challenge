"""Generate the team-authored evaluation splits on demand, so `pytest` works on a fresh clone."""
import runpy
from pathlib import Path

ROOT = Path(__file__).parent


def pytest_configure(config):
    for script, folder in (("make_hidden_split.py", "hidden-eval"), ("make_stress_split.py", "stress-eval")):
        if not (ROOT / "data" / folder / "claims.json").exists():
            runpy.run_path(str(ROOT / "scripts" / script), run_name="__main__")
