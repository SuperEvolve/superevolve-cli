import sys
from pathlib import Path

# The tests import their fakes as a sibling module.
sys.path.insert(0, str(Path(__file__).parent))
