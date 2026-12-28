"""What every layer of colour, dirt, water and growth needs to know about a place on the bark.

Large changes of colour belong to whole blocks: every field is read at the middle of the block, and a random part of its own lets
some blocks change sooner than others. So every change ends at a groove or at the edge of a plate. Smooth bark has no blocks;
there an area ends softly in the bark's fine grain.
"""
from materials.vegetation.tree.bark.bark_disturbance import field
from materials.vegetation.tree.bark.bark_patterns import bark_facing, stretched_noise
from materials.vegetation.tree.bark import scan_facts

BLOCK_STRAYS = 1.2                                       # how far single blocks run ahead of an area or stay behind it: over three to six
                                                         # plates fewer and fewer take the other tone
CRACK_LEADS = .35                                        # how far the cracks run ahead of the blocks into a dark place
DAMP_SIDE, RUNS, GROUND, NEAR_GROUND = .7, .8, .45, (.1, .9)       # what each cause weighs; heights in trunk diameters
BY_CHANCE = .3                                           # part of the free patches and of the draw of a block
SHARP, SOFT_ON_SKIN = .06, .5                            # width of the edge of an area on ridged and on smooth bark
SKIN_STRAYS, SKIN_GRAIN_PER_M = 1.8, (70., 70., 22.)     # what the fine grain does to an edge on smooth bark
STREAKS_ON_SKIN = .1                                     # the same for noise along the stem
RAGGED_PATCHES = (.45, .6), (.16, .5)                    # patch width in trunk diameters, and its part of the result


def in_the_tree(g, direction, kind="VECTOR"):
    """A direction of the scene in the space of the tree, however it is turned. kind: "NORMAL" for what stands upright on the bark."""
    turned = g.add("ShaderNodeVectorTransform", vector_type=kind, convert_from="WORLD", convert_to="OBJECT")
    g.put(turned.inputs["Vector"], direction)
    return g.vector_math("NORMALIZE", turned.outputs[0])


class Spot:
    """One place on the bark. Lengths count in trunk diameters.

    crack: 1 in the cracks. face: 1 on the plates. block: a random number of every plate. skin: 1 on smooth bark.
    below: depth under the plate tops in ridge widths. middle: the middle of the plate, in the space of the tree."""

    def __init__(self, g, look, crack, maps, skin, displaced):
        self.g, self.look, self.crack, self.skin = g, look, crack, skin
        self.face = g.math("SUBTRACT", 1., crack, clamp=True)
        self.block, self.below = maps.lot, maps.below
        self.diameter_m = look["trunk_diameter_m"]
        self.place = g.noise_place()
        self.height = g.math("DIVIDE", g.separate(g.object_place())[2], self.diameter_m)
        self.middle = self.place if maps.to_middle is None else self.middle_of_the_block(maps.to_middle, displaced)
        by_block = g.math("MULTIPLY_ADD", self.block, BLOCK_STRAYS, -BLOCK_STRAYS/2)
        by_grain = g.math("MULTIPLY_ADD", self.grain(SKIN_GRAIN_PER_M), SKIN_STRAYS, -SKIN_STRAYS/2)
        by_grain = g.math("MULTIPLY_ADD", maps.streaks, STREAKS_ON_SKIN, by_grain)
        self.stray = g.math("MULTIPLY_ADD", skin, g.math("SUBTRACT", by_grain, by_block), by_block)
        self.edge = g.math("MULTIPLY_ADD", skin, SOFT_ON_SKIN, SHARP)
        self.ragged = self.area(12, RAGGED_PATCHES)
        self.side = g.math("MULTIPLY_ADD", self.ragged, .4, g.weather_side())       # above 0 on the damp side

    def cover(self, layer):
        """The share of the trunk that a layer of growth takes on this tree, 0 without it."""
        return 0 if layer in self.look["layers_off"] else self.g.cover(layer, self.look["wear"][layer])

    def middle_of_the_block(self, to_middle, displaced):
        """The way to the middle counts in tiles of the scan; the tangent of the picture turns it into metres on the bark."""
        g, look = self.g, self.look
        tile_m = scan_facts.trunk_tile_width_m(look)
        size = g.math("DIVIDE", g.bark_size(), tile_m/scan_facts.scan_facts(look["scan"])["width_m"])
        away_x, away_y, _ = g.separate(to_middle)
        # Blender gives the tangent, and the normal of wood that is not displaced, in the space of the scene.
        across = in_the_tree(g, g.add("ShaderNodeTangent", direction_type="UV_MAP").outputs[0])
        facing = bark_facing(g, displaced)
        up = g.vector_math("CROSS_PRODUCT", facing if displaced else in_the_tree(g, facing, "NORMAL"), across)
        place, on_plates = self.place, g.math("SUBTRACT", 1., self.skin, clamp=True)
        for direction, away, length_m in ((across, away_x, tile_m), (up, away_y, tile_m/scan_facts.scan_facts(look["scan"])["width_to_height"])):
            way = g.vector_math("SCALE", direction, scale=g.math("MULTIPLY", g.math("MULTIPLY", away, length_m), g.math("MULTIPLY", size, on_plates)))
            place = g.vector_math("ADD", place, way)
        return place

    def area(self, seed, patches):
        """A field from about -1 to 1 that has one value on every block."""
        return self.g.math("ADD", field(self.g, self.diameter_m, seed, patches, self.middle), self.stray)

    def weathered(self, seed, patches):
        """Above 0 on the dry side, below it on the damp side, where water runs and near the ground; one value on every block, moved a
        little by chance. So large tones have a cause, and a block between two places takes a tone between them."""
        g = self.g
        wet = g.math("MULTIPLY_ADD", self.side, DAMP_SIDE, g.math("MULTIPLY", g.attribute("bark-runoff"), RUNS))
        wet = g.math("MULTIPLY_ADD", g.math("SUBTRACT", 1., g.smooth_range(self.height, *NEAR_GROUND)), GROUND, wet)
        chance = g.math("MULTIPLY", self.area(seed, patches), BY_CHANCE)
        return g.math("SUBTRACT", chance, wet)

    def beyond(self, value, limit, soft=1.):
        """1 where a value of an area lies beyond the limit, away from 0. The edge is sharp between blocks and soft on smooth bark."""
        g, half = self.g, (.5 if limit > 0 else -.5)*soft
        return g.smooth_range(value, g.math("MULTIPLY_ADD", self.edge, -half, limit), g.math("MULTIPLY_ADD", self.edge, half, limit))

    def edged(self, name, stray, limit, soft=1.):
        """A soft place of the geometry, taken over block by block and in the cracks first. Nothing shows where the field is 0."""
        g, place = self.g, self.g.attribute(name)
        reach = g.math("MULTIPLY_ADD", self.crack, CRACK_LEADS, g.math("MULTIPLY_ADD", self.ragged, stray, place))
        return g.math("MULTIPLY", self.beyond(reach, limit, soft), g.smooth_range(place, .02, .25))

    def strands(self, width, upright, start, full, detail=3):
        """Noise drawn out along gravity, from 0 to 1. width: of one strand, in trunk diameters."""
        wave = .5/(width*self.diameter_m)
        noise = stretched_noise(self.g, self.place, (wave, wave, wave/upright), detail).outputs["Fac"]
        return self.g.smooth_range(noise, start, full)

    def grain(self, per_m):
        return stretched_noise(self.g, self.place, per_m, 2).outputs["Fac"]
