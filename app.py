"""Root launcher for ``streamlit run app.py``."""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).parent / "codegraph" / "app.py"), run_name="__main__")
