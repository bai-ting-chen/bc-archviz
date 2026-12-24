"""The settings of a trial: trial_defaults.json, over it trial.json; views with the cameras of the tree's record. The scene and the search for
a grove read them here, so both see the same view. Without Blender."""
import json
from pathlib import Path

from materials.vegetation.tree.tree_settings import laid_over

NOT_THE_SCENE = {"tree", "variant", "views", "tree-settings"}
MAY_BE_ADDED = {"meter": None, "exposure_as": None, "bark_mask": False, "grain": False}        # to any view: tree-grove.md, trees.md


def trial_settings(trial, record, source):
    """Everything about the scene. Every view comes out complete, with its own neighbours; one with a new name takes what it leaves out from
    the trunk view of this trial, but not its meter or anything else of MAY_BE_ADDED. trial: contents of trial.json. source: where they come from, for messages."""
    defaults = json.loads(Path(__file__).with_name("trial_defaults.json").read_text(encoding="utf-8"))
    settings = laid_over(defaults, {name: value for name, value in trial.items() if name not in NOT_THE_SCENE}, source)
    settings["meadow"]["trunk_clear_m"] = settings["meadow"]["trunk_clear_m"] or record["trunk_clear_m"]
    shared = MAY_BE_ADDED | {"samples": settings["samples"], "neighbours": settings["neighbours"]}
    views = {name: shared | view | record["views"][name] for name, view in defaults["views"].items()}
    changes = trial.get("views", {})
    views = {name: laid_over(view, changes.get(name, {}), source, f"views.{name}.") for name, view in views.items()}
    like_trunk = views["trunk"] | MAY_BE_ADDED
    settings["views"] = views | {name: laid_over(like_trunk, view, source, f"views.{name}.") for name, view in changes.items() if name not in views}
    return settings
