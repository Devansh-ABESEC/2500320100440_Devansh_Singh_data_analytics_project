"""Run the entire Student Performance & Attendance pipeline end-to-end."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
SCRIPTS = [
    "src/generate_data.py",
    "src/clean_data.py",
    "src/load_and_query.py",
    "src/analyze_and_plot.py",
    "tests/test_pipeline.py",
]


def main() -> None:
    """Execute pipeline scripts sequentially and fail fast on any error."""
    for rel_path in SCRIPTS:
        script = PROJECT_ROOT / rel_path
        print(f"\n=== Running {rel_path} ===")
        subprocess.run([sys.executable, str(script)], check=True)
    print("\nPipeline completed successfully. Launch dashboard with:")
    print("  streamlit run app/streamlit_app.py")


if __name__ == "__main__":
    main()
