"""Download Poly Haven (CC0) HDRIs, PBR textures and models into a study's library/polyhaven.
Each study owns its assets (RULES AST_01): run with env ARCHVIZ_PROJECT=<study folder>.

Usage:
    python polyhaven_fetch.py hdri  <id> [<id> ...] [--resolution 4k]
    python polyhaven_fetch.py tex   <id> [<id> ...] [--resolution 2k]
    python polyhaven_fetch.py model <id> [<id> ...] [--resolution 2k]
    python polyhaven_fetch.py search <hdris|textures|models> <category> [--top 10]
Exit status 1 when any download failed.
"""
import argparse
import sys

from polyhaven_config import LIBRARY_DIR
from polyhaven_hdri import fetch_hdri
from polyhaven_model import fetch_model
from polyhaven_search import search
from polyhaven_texture import fetch_texture
from study_library import PROJECT_ROOT, project_paths

# command -> (fetch function, default resolution)
FETCHERS = {"hdri": (fetch_hdri, "4k"), "tex": (fetch_texture, "2k"), "model": (fetch_model, "2k")}


def main():
    """Run one search, or fetch every named asset and return how many failed."""
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=[*FETCHERS, "search"])
    parser.add_argument("asset_ids", nargs="+")
    parser.add_argument("--resolution")
    parser.add_argument("--top", type=int, default=10)
    arguments = parser.parse_args()
    if arguments.command == "search":
        search(*arguments.asset_ids, arguments.top)
        return 0
    if not project_paths.is_study(PROJECT_ROOT):
        print(f"NOTE: downloading into {LIBRARY_DIR}, which is not a study's library (RULES AST_01). "
              f"Set ARCHVIZ_PROJECT=<study folder> unless this is meant.")
    fetch, default_resolution = FETCHERS[arguments.command]
    failed = 0
    for asset_id in arguments.asset_ids:
        try:
            fetch(asset_id, arguments.resolution or default_resolution)
        except Exception as error:
            print(f"FAILED {asset_id}: {error}")
            failed += 1
    return failed


if __name__ == '__main__':
    sys.exit(min(main(), 1))
