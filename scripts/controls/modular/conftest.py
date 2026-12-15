"""Put the skill's Blender packages and this folder on the path for pytest."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1]/"blender")]
