"""Repository entry point, using the same runner as the backend image."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from backends.library.database.migrate import main

if __name__ == "__main__":
    main()
