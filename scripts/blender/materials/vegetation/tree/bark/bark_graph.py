"""What the bark of one tree has for itself, though it shares its mesh with others.

BarkGraph is for a tree by itself. StandBarkGraph ("in_a_stand" in the settings) reads values that every object carries, so any number of
trees share one mesh and one material. All of them are 0 on an object that has none, and then the tree looks as it does alone:

- "tree-own": three numbers from 0 to 1: which piece of the pictures and of every random field this tree shows
- "tree-tone", "tree-warmth": doublings of lightness; hue from -1, cold, to 1, warm
- "tree-age": doublings by which the bark is ahead of the wood's thickness
- "tree-ridges": doublings of the ridge width against other trees of this thickness
- "tree-film", "tree-lichen", "tree-moss": share of the trunk they cover, added to the species' own

The size of a tree is read from the object itself: a tree scaled up is a thicker one, with older bark and more ridges, not larger ones.
The scene's "weather-side" (x, y, 0; length 1) is the direction the damp comes from, one for all trees however they are turned."""
from materials.shared.compact_graph import CompactGraph

NOISE_APART_M = 60.                     # reads the random fields of every tree somewhere else
PICTURE_APART = 7.                      # the same for the pictures, in tiles
RIDGE_GROWTH = .3                       # width of the ridges against the size of the tree; the rest of the growth is more ridges
WARM = 1.1, 1., .86                     # factor on the colour of the warmest tree
MOSS_LOW, MOSS_CLIMBS = .8, 4.           # trunk widths up to which a trace of moss climbs, and what a full cover would add
SPLASH_HEIGHT, SPLASH_RAGGED, SPLASH_COVER = .75, .45, .8                   # in trunk widths; cover right at the ground
MOSS_CUSHIONS_PER_M, MOSS_CAUSES = (34., 34., 26.), 1.5                      # size of the cushions; what damp, foot and hollows weigh against
MOSS_BREAKS, MOSS_FRAYS, MOSS_IN_CRACKS = 2.1, 1.3, .4                      # the cushions, the tufts and the cracks
MOSS_TIPS_PER_M, MOSS_PATCHES_PER_M = 260., 14.
MOSS_DEEP, MOSS_FRESH = (.028, .040, .010), (.052, .068, .015)
WEATHER_LEAN = .6                       # how much the upper side of leaning wood counts as weather side, as in wood/bark_places.py
TRACE = .02                             # cover up to which a growth fades in; at 0 there is none


class BarkGraph(CompactGraph):
    """The bark of a tree by itself: every question has the plain answer."""
    moss_thick_m = 0.                   # a tree by itself has moss as a colour only

    def noise_place(self):
        """Where the random fields are read, in the space of the tree."""
        return self.object_place()

    def picture_place(self, tiles):
        """Where a tileable picture is read."""
        return tiles

    def scan_place(self, tiles):
        """Where the scan is read. Here the tree's own ridge width counts too."""
        return tiles

    def bark_size(self):
        """Size of the scan on the wood, 1 as it was recorded."""
        return self.attribute("bark-size")

    def real_m(self, length_m):
        """A length on the mesh as it is in the scene."""
        return length_m

    def mesh_m(self, length_m):
        """A length in the scene as it is on the mesh."""
        return length_m

    def telling_m(self, diameter_m):
        """The diameter that tells the age of the bark, from the one on the mesh."""
        return diameter_m

    def climbing(self, reach):
        """How far something climbs that grows with age."""
        return reach

    def weather_side(self):
        """-1 to 1, above 0 on the damp side."""
        return self.attribute("bark-side")

    def cover(self, layer, usual):
        """Share of the trunk under one kind of growth. 0 leaves the layer out."""
        return usual

    def grown(self, share, cover):
        """Share of a growth at one place, for a tree with this cover."""
        return share

    def splashed(self, soil, height, ragged):
        """Share of soil on the bark, from the share right at the ground. height: in trunk widths. ragged: a field from -1 to 1."""
        return soil

    def moss_colour(self, usual, tuft):
        """Colour of the moss, light and dark by its tufts."""
        return self.scaled(usual, self.math("MULTIPLY_ADD", tuft, 1.6, .2))

    def moss_share(self, spot, place, tuft):
        """Share of moss at a place, by how far its causes go beyond what this cover needs. Here it runs up in strands, on the plates more than in the cracks."""
        place = self.math("ADD", place, self.math("MULTIPLY_ADD", spot.strands(.04, 4., .2, .8), 1.2, -1.))
        moss = self.smooth_range(self.math("MULTIPLY_ADD", tuft, .5, place), .35, .5)
        return self.math("MULTIPLY", moss, self.math("MULTIPLY_ADD", spot.face, .75, .25))

    def moss_climbs(self, cover):
        """Height in trunk widths that moss of this cover reaches at the foot."""
        return MOSS_LOW

    def toned(self, colour):
        """The colour in the tree's own tone."""
        return colour


class StandBarkGraph(BarkGraph):
    """The bark of one tree among others that share its mesh."""
    moss_thick_m = .012

    def __init__(self, target):
        super().__init__(target)
        self.made = {}

    def once(self, name, make):
        """The same few sockets serve the whole material."""
        if name not in self.made:
            self.made[name] = make()
        return self.made[name]

    def of_the_tree(self, name, output="Fac"):
        """A value the object carries, 0 without it."""
        return self.once(name, lambda: self.add("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name=name).outputs[output])

    def size(self):
        """Size of the tree against its mesh."""
        def make():
            across = self.add("ShaderNodeVectorTransform", vector_type="VECTOR", convert_from="OBJECT", convert_to="WORLD")
            across.inputs["Vector"].default_value = 1, 0, 0
            return self.vector_math("LENGTH", across.outputs[0])
        return self.once("size", make)

    def more_ridges(self):
        """How many ridges the tree has for one on the mesh."""
        def make():
            grown = self.math("POWER", self.size(), 1-RIDGE_GROWTH)
            return self.math("DIVIDE", grown, self.math("POWER", 2., self.of_the_tree("tree-ridges")))
        return self.once("more-ridges", make)

    def aged(self):
        return self.once("aged", lambda: self.math("POWER", 2., self.of_the_tree("tree-age")))

    def noise_place(self):
        return self.once("noise-place", lambda: self.vector_math("MULTIPLY_ADD", self.of_the_tree("tree-own", "Vector"), (NOISE_APART_M,)*3, self.object_place()))

    def picture_place(self, tiles):
        return self.vector_math("MULTIPLY_ADD", self.of_the_tree("tree-own", "Vector"), (PICTURE_APART, PICTURE_APART, 0.), tiles)

    def scan_place(self, tiles):
        return self.picture_place(self.vector_math("SCALE", tiles, scale=self.more_ridges()))

    def bark_size(self):
        return self.once("bark-size", lambda: self.math("DIVIDE", self.attribute("bark-size"), self.more_ridges()))

    def real_m(self, length_m):
        return self.math("MULTIPLY", length_m, self.size())

    def mesh_m(self, length_m):
        return self.math("DIVIDE", length_m, self.size())

    def telling_m(self, diameter_m):
        return self.math("MULTIPLY", self.real_m(diameter_m), self.aged())

    def climbing(self, reach):
        return self.math("MULTIPLY", reach, self.aged())

    def weather_side(self):
        """The mesh knows a side of its own; the common one counts as soon as the scene names it. Thin wood has neither."""
        def make():
            common = self.add("ShaderNodeAttribute", attribute_type="VIEW_LAYER", attribute_name="weather-side").outputs["Vector"]
            facing = self.add("ShaderNodeVectorTransform", vector_type="NORMAL", convert_from="OBJECT", convert_to="WORLD")
            self.put(facing.inputs["Vector"], self.add("ShaderNodeAttribute", attribute_name="bark-facing").outputs["Vector"])
            up = self.math("MAXIMUM", self.separate(facing.outputs[0])[2], 0.)
            side = self.math("MULTIPLY_ADD", up, WEATHER_LEAN, self.vector_math("DOT_PRODUCT", facing.outputs[0], common))
            side = self.math("MAXIMUM", self.math("MINIMUM", side, 1.), -1.)
            own = self.attribute("bark-side")
            named = self.math("GREATER_THAN", self.vector_math("LENGTH", common), .5)
            return self.math("MULTIPLY_ADD", named, self.math("SUBTRACT", side, own), own)
        return self.once("weather-side", make)

    def cover(self, layer, usual):
        return self.once(f"cover-{layer}", lambda: self.math("MAXIMUM", self.math("ADD", self.of_the_tree(f"tree-{layer}"), usual), 0.))

    def grown(self, share, cover):
        return self.math("MULTIPLY", share, self.math("DIVIDE", cover, TRACE, clamp=True))

    def splashed(self, soil, height, ragged):
        """Rain throws the bare soil of a wood up the foot, higher in places, so that no pale trunk stands in the ground with a level line."""
        reach = self.math("MULTIPLY_ADD", ragged, SPLASH_RAGGED, SPLASH_HEIGHT)
        splash = self.math("MULTIPLY", self.smooth_range(height, reach, 0.), SPLASH_COVER)
        return self.math("MAXIMUM", soil, splash)

    def moss_colour(self, usual, tuft):
        """Light tips over dark gaps, and patches of yellower and of darker green, since here moss covers whole feet."""
        def noise(per_m, detail):
            node = self.add("ShaderNodeTexNoise")
            self.put(node.inputs["Vector"], self.noise_place())
            node.inputs["Scale"].default_value, node.inputs["Detail"].default_value = per_m, detail
            return node.outputs["Fac"]
        tips = self.smooth_range(self.math("MULTIPLY_ADD", tuft, .4, self.math("MULTIPLY", noise(MOSS_TIPS_PER_M, 3), .6)), .36, .64)
        green = self.blend(self.smooth_range(noise(MOSS_PATCHES_PER_M, 2), .35, .65), MOSS_DEEP, MOSS_FRESH)
        return self.scaled(green, self.math("MULTIPLY_ADD", tips, 1.25, .2))

    def moss_share(self, spot, place, tuft):
        """Broken into cushions already at the soil, farther up single small ones, last in the cracks: no edge that reads as a line."""
        cushions = self.smooth_range(spot.grain(MOSS_CUSHIONS_PER_M), .3, .7)
        broken = self.math("MULTIPLY_ADD", self.math("SUBTRACT", cushions, .5), MOSS_BREAKS, self.math("MULTIPLY", self.math("SUBTRACT", tuft, .5), MOSS_FRAYS))
        place = self.math("MULTIPLY_ADD", spot.crack, MOSS_IN_CRACKS, self.math("MULTIPLY", place, MOSS_CAUSES))
        return self.smooth_range(self.math("ADD", place, broken), .75, 1.15)

    def moss_climbs(self, cover):
        return self.math("MULTIPLY_ADD", cover, MOSS_CLIMBS, MOSS_LOW)

    def toned(self, colour):
        warmth, light = self.of_the_tree("tree-warmth"), self.math("POWER", 2., self.of_the_tree("tree-tone"))
        gain = self.add("ShaderNodeCombineColor")
        for name, most in zip(("Red", "Green", "Blue"), WARM):
            self.put(gain.inputs[name], self.math("MULTIPLY", light, self.math("POWER", most, warmth)))
        return self.blend(1., colour, gain.outputs[0], mode="MULTIPLY")


def bark_graph(name, look):
    """The graph of a new material of this tree."""
    return (StandBarkGraph if look["in_a_stand"] else BarkGraph)(name)
