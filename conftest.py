"""Test setup: keep the project folder clean and make `import app` work from anywhere."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # tests should not leave __pycache__ folders in the project
sys.path.insert(0, str(Path(__file__).resolve().parent))
