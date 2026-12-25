import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from regression_lab.__main__ import main

main()
