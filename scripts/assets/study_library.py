"""Where the asset scripts save: the study's library/local folders, metadata and candidate rows."""
import json
import os
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender"))
import core.project_paths as project_paths  # noqa: E402  (bpy-free; the same resolver archviz.library() uses)


def _project():
    """env ARCHVIZ_PROJECT, else project_paths.find_project from the working directory (a study
    stops the search at itself), else the working directory (library/ is created there)."""
    if os.environ.get("ARCHVIZ_PROJECT"):
        return os.environ["ARCHVIZ_PROJECT"]
    return project_paths.find_project([os.getcwd()]) or os.getcwd()


PROJECT_ROOT = _project()


def local_folder(name):
    """The folder of one asset, <project>/library/local/<name>, created if missing."""
    folder = os.path.join(PROJECT_ROOT, "library", "local", name)
    os.makedirs(folder, exist_ok=True)
    return folder


def write_meta(folder, meta):
    """Write an asset's meta.json."""
    with open(os.path.join(folder, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


def write_rows(path, rows):
    """Write candidate rows for asset_sheet.py, creating the folder, and print their count."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print(f"{len(rows)} rows -> {path}")


def unzip_inside(zip_path, destination):
    """Extract a zip, refusing any member that would land outside destination, then delete the zip."""
    root = os.path.realpath(destination)
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if not os.path.realpath(os.path.join(root, name)).startswith(root + os.sep):
                raise RuntimeError(f"{zip_path}: unsafe member {name}")
        z.extractall(root)
    os.remove(zip_path)
