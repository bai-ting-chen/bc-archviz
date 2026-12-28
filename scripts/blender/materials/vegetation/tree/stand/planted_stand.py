"""Plant a list of trees that share a few built ones, each with bark of its own (bark_values.py).

    kinds = stand_trees.StandKinds(Path(archviz.library("local")))
    planted = planted_stand.plant(trees, kinds, look)          # look: group "bark" of stand_defaults.json, with your changes

A tree: {"kind": "<tree>/<variant>-light", "at_m": [x, y], "turn_deg": 0, "size": 1, "tall": 1, "mirrored": false, "lean_deg": [0, 0], "relief": false, "bark": {}}
"relief": true gives it a copy of the trunk's mesh with real depth; every other tree shares one, and costs almost no memory.
"tall" is the height against the thickness. "mirrored" and "tall" give one mesh other bends at other heights for nothing.
"root_feet" in the look of the stand: how many feet with roots each kind gets to share (root_feet.py); 0 leaves the trunks as stored.
"root_reach": how far they run, 1 for a wood, whose soil hides them; more on a lawn.
"by_species": true takes ridges, age, colour, marks and the body of near trunks from the record of each tree's species (species.py).
"species": with by_species, lightness and hue that this picture chooses for a species, {"<latin-name>": {"tone": -0.5, "warmth": 0.2}}."""
import json
import math

import bpy

from materials.vegetation.tree.stand import bark_values, root_feet, slim_stem_marks, species, stand_trees, trunk_body

SUNK_M = .06                            # the lowest wood of some trees is cut level, and shows as a line on the ground
BARK = "trunk-and-limbs", "bark-knots"  # parts that are trunk and limbs
THIN_WOOD = "twigs-and-branches",       # the part the vendor calls twigs, which holds limbs too


def object_name(number, part):
    """Name of one part of tree number 1, 2 …; an AI edit finds the trees by it."""
    return f"tree-{number:03d}-{part}"


def plant(trees, kinds, look, ground_m=lambda x, y: 0.):
    """trees: as above. kinds: stand_trees.StandKinds. look: group "bark" of the stand. ground_m: height of the ground at a place. Returns the
    objects of every tree by its number in the list, from 1."""
    if not isinstance(kinds, stand_trees.StandKinds):
        raise TypeError("plant() needs stand_trees.StandKinds: trees from another loader have bark that knows no values of its own, and all come out alike")
    side = math.radians(look["weather_side_deg"])
    bpy.context.scene["weather-side"] = [math.cos(side), math.sin(side), 0.]
    feet = root_feet.RootFeet(look["root_feet"], look["root_reach"], look["seed"])
    local, planted = kinds.local, {}
    choices = look["species"] or {}
    for name in choices:                # a misspelled name stops here, also of a species that is not planted
        species.with_choices(name, choices)
    usual = [species.usual_values(local, tree, choices) if look["by_species"] else {} for tree in trees]
    for number, (tree, values, of_species) in enumerate(zip(trees, bark_values.drawn(trees, look, usual), usual), 1):
        ahead, wood = values["tree-age"]-of_species.get("tree-age", 0), []          # of its own species, which decides how far its foot spreads
        for part in kinds.stored(tree["kind"]):
            mesh = feet.mesh(tree["kind"], part, ahead+math.log2(tree.get("size", 1)))
            copy = part.copy() if tree.get("relief") else bpy.data.objects.new("", mesh)
            copy.data = mesh
            copy.name = object_name(number, part.data.name.split(".")[0])
            copy.location = *tree["at_m"], ground_m(*tree["at_m"])-SUNK_M
            copy.rotation_euler = *(math.radians(angle) for angle in tree.get("lean_deg", (0, 0))), math.radians(tree.get("turn_deg", 0))
            size = tree.get("size", 1)
            copy.scale = -size if tree.get("mirrored") else size, size, size*tree.get("tall", 1)
            if not part.data.name.startswith("leaves"):
                for name, value in values.items():
                    copy[name] = value
                copy["bark-values"] = json.dumps(values)
                wood.append(copy)
            bpy.context.scene.collection.objects.link(copy)
            planted.setdefault(number, []).append(copy)
        if look["by_species"]:
            give_species_look(wood, tree, local, tree.get("id", number))
    print("STAND", len(trees), "trees,", sum(bool(tree.get("relief")) for tree in trees), "with real relief", flush=True)
    return planted


def give_species_look(wood, tree, local, number):
    """What the values of a tree cannot say: marks on slim stems, and body and colour of a trunk with real depth. wood: its parts but the leaves.
    number: of the tree, for what is drawn for it."""
    marks, ridged = species.bark_of(local, tree)["marks"], species.ridged_share(local, tree)
    trunk = [part for part in wood if part.data.name.startswith(BARK)]
    if marks:
        slim_stem_marks.give(trunk, marks, species.trunk_width_m(local, tree), bool(tree.get("relief")), number)
    if tree.get("relief"):
        for part in trunk:
            trunk_body.flute(part, number, ridged)
        if ridged:
            trunk_body.recolour(wood, species.bark_of(local, tree)["ridged_look"], ridged)
