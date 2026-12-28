"""The rules that give planted trees the bark of their species, checked without Blender:

    uv run --no-project --with numpy python scripts/controls/vegetation/species_rules_check.py"""
import ast
import json
import math
from pathlib import Path
import sys
import tempfile
from unittest import mock

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS/"blender"))
sys.modules |= {name: mock.MagicMock() for name in ("bpy",)}
from materials.vegetation.tree.bark import bark_graph
from materials.vegetation.tree.stand import bark_values, species

TREE = SCRIPTS/"blender/materials/vegetation/tree"
COMMON_NAMES = "oak", "birch", "linden", "hornbeam", "cherry", "beech", "pine", "plane", "maple", "spruce"
MODEL = {"ridge_spacing_m": .02, "ridged_above_diameter_m": .5}
CRACKED = {"ridge_width_on_metre_trunk_m": .06, "cracks_from_diameter_m": .1, "ridged_from_diameter_m": .25, "tone": .1, "warmth": -.2,
           "ridged_look": {"saturation": 1.2, "tint": [1, 1, 1], "lightness": 1.2}, "marks": None}
SMOOTH = CRACKED | {"ridge_width_on_metre_trunk_m": None, "cracks_from_diameter_m": None, "ridged_from_diameter_m": None, "ridged_look": None}


def names_in_code(path, names):
    """Lines of a script whose code, notes left out, holds one of these names: in a text, a variable, a function or a parameter."""
    code = ast.parse(path.read_text(encoding="utf-8"))
    notes = {id(node.body[0].value) for node in ast.walk(code) if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
             and node.body and isinstance(node.body[0], ast.Expr)}
    found = []
    for node in ast.walk(code):
        text = node.value if isinstance(node, ast.Constant) and id(node) not in notes else None
        text = text or getattr(node, "id", None) or getattr(node, "attr", None) or getattr(node, "arg", None) or getattr(node, "name", None)
        words = text.lower().replace("-", " ").replace("_", " ").split() if isinstance(text, str) else ()
        found += [f"{path.name}:{node.lineno} {text}" for name in names if name in words]
    return found


def check_no_species_in_code():
    """A species is a record, never a case in the code."""
    names = {word for path in species.RECORDS.glob("*.json") for word in path.stem.split("-")} | set(COMMON_NAMES)
    found = [line for path in (*sorted((TREE/"stand").glob("*.py")), TREE/"prepare/prepare_scars.py") for line in names_in_code(path, names)]
    assert not found, found
    with tempfile.TemporaryDirectory() as folder:                   # the check itself must see one
        case = Path(folder)/"case.py"
        case.write_text('def bark(kind):\n    """An oak."""\n    return 2 if "silver-birch" in kind else 1\n')
        assert len(names_in_code(case, names)) == 1


def check_records():
    """Every record has the same fields, and a cracked species has all that the rules need."""
    for path in species.RECORDS.glob("*.json"):
        bark = json.loads(path.read_text(encoding="utf-8"))["bark"]
        assert bark.keys() == CRACKED.keys(), path.name
        cracked = [bark[name] is not None for name in ("ridge_width_on_metre_trunk_m", "cracks_from_diameter_m", "ridged_from_diameter_m", "ridged_look")]
        assert all(cracked) or not any(cracked), path.name


def library(folder, bark):
    """A library with one tree 40 cm thick, and one species record."""
    asset = Path(folder)/"local/some-tree"
    asset.mkdir(parents=True)
    (asset/"meta.json").write_text('{"id": "MT_PM_V12_Arbor_x_nova_01"}')
    (asset/"variant-01.json").write_text(json.dumps({"measured": {"trunk_girth_m": .4*math.pi}, "bark": MODEL}))
    records = Path(folder)/"species"
    records.mkdir()
    (records/"arbor-nova.json").write_text(json.dumps({"bark": bark}))
    return asset.parent, mock.patch.object(species, "RECORDS", records)


def tree(size=1., **more):
    """One planted tree."""
    return {"kind": "some-tree/variant-01-light", "at_m": [0, 0], "size": size} | more


def check_ridges_and_age():
    """The width on the trunk follows the curve of the species, and the shader reaches full age at its diameter, whatever the model says."""
    assert species.RIDGE_GROWTH == bark_graph.RIDGE_GROWTH
    with tempfile.TemporaryDirectory() as folder:
        local, records = library(folder, CRACKED)
        with records:
            for size in (.2, .4, 1, 2):
                usual, trunk_m = species.usual_values(local, tree(size), {}), .4*size
                laid_m = MODEL["ridge_spacing_m"]*size**bark_graph.RIDGE_GROWTH*2**usual["tree-ridges"]
                assert math.isclose(laid_m, .06*trunk_m**.3), size
                assert math.isclose(.25*2**usual["tree-age"], MODEL["ridged_above_diameter_m"])
            shares = [species.ridged_share(local, tree(size)) for size in (.2, .4, 1)]
            assert shares[0] == 0 < shares[1] < 1 == shares[2]


def check_smooth_bark():
    """A species that never cracks keeps the scale of its photograph at any size."""
    with tempfile.TemporaryDirectory() as folder:
        local, records = library(folder, SMOOTH)
        with records:
            assert species.usual_values(local, tree(3), {}) == {"tree-tone": .1, "tree-warmth": -.2} and species.ridged_share(local, tree(3)) == 0


def check_choice_of_the_picture():
    """What the stand chooses for a species lies over its record, before the draw; a name that does not exist stops."""
    look = json.loads((TREE/"stand/stand_defaults.json").read_text())["bark"]
    assert not look["species"]
    with tempfile.TemporaryDirectory() as folder:
        local, records = library(folder, CRACKED)
        with records:
            trees, choices = [tree(id=number) for number in range(3)], {"arbor-nova": {"tone": -.75}}
            plain, chosen = ([species.usual_values(local, one, wanted) for one in trees] for wanted in ({}, choices))
            assert chosen[0] == plain[0] | {"tree-tone": -.75}
            tones = [[values["tree-tone"] for values in bark_values.drawn(trees, look, usual)] for usual in (plain, chosen)]
            assert np.allclose(np.subtract(*tones), .1+.75) and len(set(tones[1])) == 3
            for wrong, error in (({"arbor-vetus": {"tone": 0}}, FileNotFoundError), ({"arbor-nova": {"tones": 0}}, KeyError)):
                name = next(iter(wrong))
                try:
                    species.with_choices(name, wrong)
                except error as message:
                    assert (name if error is FileNotFoundError else "arbor-nova.tones") in str(message)
                else:
                    raise AssertionError(f"{wrong} went through")


def check_missing_record_stops():
    """A species without a record stops the scene and names the file."""
    with tempfile.TemporaryDirectory() as folder:
        local, records = library(folder, CRACKED)
        with records:
            (species.RECORDS/"arbor-nova.json").unlink()
            try:
                species.usual_values(local, tree(), {})
            except FileNotFoundError as error:
                assert "arbor-nova.json" in str(error)
            else:
                raise AssertionError("a species without a record went through")


def check_draws():
    """The draws scatter round the species' values; what a tree brings of its own stands as it is; without species nothing changes."""
    look = json.loads((TREE/"stand/stand_defaults.json").read_text())["bark"]
    trees, usual = [tree(id=1), tree(id=2, bark={"tree-age": .5})], [{"tree-age": 1.5, "tree-tone": -.75}]*2
    plain, moved = bark_values.drawn(trees, look), bark_values.drawn(trees, look, usual)
    assert not look["by_species"] and plain == bark_values.drawn(trees, look, [{}, {}])
    assert math.isclose(moved[0]["tree-age"]-plain[0]["tree-age"], 1.5) and moved[1]["tree-age"] == .5
    assert moved[0]["tree-ridges"] == plain[0]["tree-ridges"]


if __name__ == "__main__":
    for name, check in list(globals().items()):
        if name.startswith("check_"):
            species.latin_name.cache_clear()
            species.bark_record.cache_clear()
            check()
            print("ok", name.removeprefix("check_").replace("_", " "))
