"""Bark by species: one record for each, and the rules that turn it into values for one tree. Without Blender.

The records lie in tree/species/<latin-name>.json; references/materials/vegetation/tree-stand.md explains every field and how to measure it.
local: the folder library/local. tree: as in planted_stand.py."""
from functools import cache
import json
import math
from pathlib import Path
import re

from materials.vegetation.tree.tree_settings import laid_over, record_of

RECORDS = Path(__file__).parents[1]/"species"
RIDGE_GROWTH = .3                       # ridges widen with the trunk to this power, as bark/bark_graph.py lets them grow with the size of a tree
CHOSEN = "tone", "warmth"              # fields of a record that a picture may choose for itself: "species" in the bark of its stand
NOT_LATIN = re.compile(r"MT|PM|V?\d+|x")           # in the vendor's "MT_PM_V125_Tilia_x_europaea_01"


@cache
def latin_name(asset):
    """Name of the species of an asset, from the vendor's id in its meta.json."""
    words = json.loads((asset/"meta.json").read_text(encoding="utf-8"))["id"].split("_")
    return "-".join(word for word in words if not NOT_LATIN.fullmatch(word)).lower()


@cache
def bark_record(name):
    """What the record of a species says of its bark. name: its latin name."""
    path = RECORDS/f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: a new species needs its record first (references/materials/vegetation/tree-stand.md)")
    return json.loads(path.read_text(encoding="utf-8"))["bark"]


def asset_and_variant(local, tree):
    """Folder and prepared variant of the model that a tree is planted from."""
    folder, _, variant = tree["kind"].partition("/")
    return local/folder, variant.removesuffix("-light")


def bark_of(local, tree):
    """The bark record of the species of a planted tree."""
    return bark_record(latin_name(asset_and_variant(local, tree)[0]))


def trunk_width_m(local, tree):
    """Of a planted tree, at chest height."""
    return record_of(*asset_and_variant(local, tree))["measured"]["trunk_girth_m"]/math.pi*tree.get("size", 1)


def with_choices(name, choices):
    """The fields CHOSEN of a species, over its record what the picture chooses. choices: {"<latin-name>": {"tone": ..., "warmth": ...}}."""
    return laid_over({field: bark_record(name)[field] for field in CHOSEN}, choices.get(name, {}), "\"species\" of the stand", f"{name}.")


def usual_values(local, tree, choices):
    """What a tree of this species and thickness has before chance: values as in bark/bark_graph.py, which count against the record of its model.
    choices: as in with_choices()."""
    asset, variant = asset_and_variant(local, tree)
    bark, model, colour = bark_of(local, tree), record_of(asset, variant)["bark"], with_choices(latin_name(asset), choices)
    values = {"tree-tone": colour["tone"], "tree-warmth": colour["warmth"]}
    if bark["ridged_from_diameter_m"]:
        wanted_m = bark["ridge_width_on_metre_trunk_m"]*trunk_width_m(local, tree)**RIDGE_GROWTH
        values["tree-ridges"] = math.log2(wanted_m/(model["ridge_spacing_m"]*tree.get("size", 1)**RIDGE_GROWTH))
        values["tree-age"] = math.log2(model["ridged_above_diameter_m"]/bark["ridged_from_diameter_m"])
    return values


def ridged_share(local, tree):
    """How far the bark of a tree is ridged at chest height, from 0, smooth, to 1."""
    bark = bark_of(local, tree)
    if not bark["ridged_from_diameter_m"]:
        return 0.
    cracks_m, ridged_m = bark["cracks_from_diameter_m"], bark["ridged_from_diameter_m"]
    return min(max(math.log(trunk_width_m(local, tree)/cracks_m)/math.log(ridged_m/cracks_m), 0.), 1.)
