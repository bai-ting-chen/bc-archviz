"""Make the bark of a stored tree anew from its record: its mesh keeps the places, so a change of the look needs no new tree."""
import numpy as np

from materials.vegetation.tree import tree_facts
from materials.vegetation.tree.bark import bark_materials
from materials.vegetation.tree.bark.thin_wood import height_name
from materials.vegetation.tree.build_tree import bark_look
from materials.vegetation.tree.tree_settings import record_of, tree_settings


def parts_in_order(arrays):
    """Names of the vendor's parts in the order of the build, knots last: a joint finds the picture of its parent by the number of the trunk part.
    arrays: of the prepared tree."""
    tree = tree_facts.with_parts_in_order(arrays)
    return [str(part) for part in (*tree["parts"], *(tree["knots"]["parts"] if "knots" in tree else ()))]


def renew(objects, asset, variant, change):
    """objects: a stored tree. asset: library/local/<tree>. change: values of the group "bark" for this scene."""
    derived, stem = asset/"derived", str(asset/"maps"/tree_facts.map_stem(asset))
    parts = parts_in_order(dict(np.load(asset/f"{variant}.npz")))
    look, _ = bark_look(asset, {"parts": parts}, tree_settings(asset, variant, {"bark": change})["bark"], stem)
    look["trunk_diameter_m"] = record_of(asset, variant)["measured"]["trunk_girth_m"]/np.pi
    heights = {part: (derived/"relief" if part.startswith("Trunk") else derived)/height_name(part) for part in parts}
    makers = {}
    for part in (part for part in parts if part.startswith(("Trunk", "Branch"))):
        makers[bark_materials.material_name(part, "-relief")] = lambda part=part: bark_materials.thick_material(stem, part, look)
        for suffix, at_joint in (("", False), ("-insertion", True)):
            makers[bark_materials.material_name(part, suffix)] = lambda part=part, joint=at_joint: bark_materials.thin_material(stem, part, look, heights, joint)
    for part in (part for part in parts if part.startswith("Scar")):
        makers[bark_materials.material_name(part)] = lambda part=part: bark_materials.knot_material(stem, part, look)
    made = {}
    for item in objects:
        for number, material in enumerate(item.data.materials):
            name = material.name.split(".")[0]
            if name in makers:
                made[name] = made.get(name) or makers[name]()
                item.data.materials[number] = made[name]
