"""Run the app straight from a source checkout, no install needed:  python run.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from fintool.__main__ import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
