"""The settings of one variant of a tree: tree_defaults.json, over it the variant's own record, and last what a scene changes."""
import json
from pathlib import Path

NOT_SETTINGS = {"measured", "views", "trunk_clear_m"}      # facts for people and for the trial scene
WHOLE_VALUES = {"pictures"}             # replaced as a whole: the leaf pictures of one tree mean nothing for another


def laid_over(base, change, source, group=""):
    """base with the values of change. A name that base does not know stops with a message: a value that vanishes without a word looks like
    one that does nothing. source: who gives the values. group: what the names belong to, for the message."""
    unknown = [group+name for name in change if name not in base]
    if unknown:
        raise KeyError(f"{source} names settings that do not exist: {', '.join(unknown)}")
    result = dict(base)
    for name in base.keys() & change.keys():
        inner = isinstance(base[name], dict) and isinstance(change[name], dict) and name not in WHOLE_VALUES
        result[name] = laid_over(base[name], change[name], source, f"{group}{name}.") if inner else change[name]
    return result


def record_of(asset, variant):
    """What is known and chosen about a prepared variant: library/local/<tree>/<variant>.json (prepare/describe_tree.py writes it)."""
    path = asset/f"{variant}.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: prepare this variant first (prepare/describe_tree.py)")
    return json.loads(path.read_text(encoding="utf-8"))


def tree_settings(asset, variant, change=None):
    """Everything build_tree needs to know about a tree. change: values for one scene, in the same groups."""
    defaults = json.loads((Path(__file__).parent/"tree_defaults.json").read_text(encoding="utf-8"))
    record = {name: value for name, value in record_of(asset, variant).items() if name not in NOT_SETTINGS}
    return laid_over(laid_over(defaults, record, asset/f"{variant}.json"), change or {}, "the scene")
