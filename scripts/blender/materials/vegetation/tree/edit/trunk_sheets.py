"""New bark for many trunks of one picture in a few images: trunks side by side on sheets for an image model that may draw freely, and back again, tree by tree.

    uv run --no-project --with numpy --with opencv-python python trunk_sheets.py suggest <view.png> <edit folder> [least trunk width in px]
    ... trunk_sheets.py pack <edit folder>
    ... trunk_sheets.py lay <edit folder> <result.png> <sheet name>=<edited sheet>[@<tree>,<tree>] [...]

suggest reads what stand/tree_masks.py wrote beside the view and writes sheets.json: the widest trunks two to a sheet, about pixel for pixel and with their limbs, the
others six to a sheet, enlarged to like width. Look at it and change it by hand. pack writes <sheet name>.png for every sheet. lay puts the bark back through one mask for
each tree; with @ only these trees are taken from that image, so that each can come from the model that drew it better: slim-1=first.png@4,9 slim-1=second.png@12.
The result has the bits and the transparency of the view. Dry run without a model: give lay the packed sheets themselves; the picture must come back almost unchanged.

sheets.json, places in pixels of the view, paths beside it:
- "view", "bark_mask" (share of bark in every pixel), "trees" (number of the tree on every pixel)
- "limbs_mask": share of the wood the vendor calls twigs; its thick limbs get new bark too. "in_front_mask", if something was laid into the view after its masks were made
- "sheets": {name: [{"trees": [numbers], "crop_px": [left, top, width, height], "sheet_px": [left, top, width, height] on the sheet, "fade_top": see FADE}]}"""
import json
from pathlib import Path
import re
import sys

import cv2
import numpy as np

from edit_facts import picture_of, write_picture

SHEET_PX, GAP_PX, GREY = (2716, 1530), 20, 128          # what the model draws at one pixel for a pixel; grey between the trunks
SLIM_A_SHEET, LARGE_A_SHEET = 6, 2
LARGE_FROM_PX = 160                     # trunk width from which a tree shares its sheet with one other only
TRUNK_SHARE, MOST_ENLARGED = .35, 6     # of a slim tile's width that the trunk takes, so that a long stretch of it is seen; more enlarged than this shows only blur
BELOW_FOOT = .04                        # of a tile's height that shows the ground
FADE = .08                              # share of a crop over which the new bark begins at its top and sides; .3 at the top where a pale trunk goes on far above it
LEAST_LIMB_PX = 21                      # what is thinner stays the render's
RIM_PX = 1, 4                           # this rim of a trunk keeps the render, so that no edge of the model shows
LIGHT_OF_RENDER, LIGHT_PX = .35, 40     # how much of the render's broad light is put back, and what is broad; at .8 the edit can hardly be seen
MOST_DARKER, MOST_LIGHTER = .4, 2.
CAST_OUT = .85                          # how far the model's colour cast is taken out; moss and lichen stay


def tile_px(count):
    """Width and height of a tile when so many share a sheet."""
    return (SHEET_PX[0]-GAP_PX*(count-1))//count, SHEET_PX[1]


def crop_of(tree, tile, wide, shape):
    """A crop of this width in the shape of a tile, from just below the foot of a trunk upwards."""
    runs = np.array(tree["shaft_px"])
    middle = np.median((runs[:, 1]+runs[:, 2])/2)
    tall = min(wide*tile[1]/tile[0], shape[0])
    wide = min(tall*tile[0]/tile[1], shape[1])
    foot = min(tree["box_px"][3]+BELOW_FOOT*tall, shape[0])
    return [int(value) for value in (np.clip(middle-wide/2, 0, shape[1]-wide), max(0, foot-tall), wide, tall)]


def suggest(view, folder, least_px):
    """Write sheets.json from the trunks a view shows."""
    shape = picture_of(view).shape
    beside = lambda end: view.with_name(f"{view.stem}-{end}")
    trees = sorted((tree for tree in json.loads(beside("trees.json").read_text()) if tree["width_px"] >= least_px and tree["shaft_px"]), key=lambda tree: -tree["width_px"])
    large = [tree for tree in trees if tree["width_px"] >= LARGE_FROM_PX]
    sheets = {}
    for name, some, count in (("large", large, LARGE_A_SHEET), ("slim", trees[len(large):], SLIM_A_SHEET)):
        tile = tile_px(count)
        for start in range(0, len(some), count):
            pieces = []
            for place, tree in enumerate(sorted(some[start:start+count], key=lambda tree: tree["box_px"][0])):
                wide = tile[0] if count == LARGE_A_SHEET else max(tree["width_px"]/TRUNK_SHARE, tile[0]/MOST_ENLARGED)
                pieces.append({"trees": [tree["number"]], "crop_px": crop_of(tree, tile, wide, shape), "sheet_px": [place*(tile[0]+GAP_PX), 0, *tile]})
            sheets[f"{name}-{start//count+1}"] = pieces
    folder.mkdir(parents=True, exist_ok=True)
    facts = {"view": str(view.resolve()), "bark_mask": str(beside("bark-mask.png").resolve()), "trees": str(beside("trees.png").resolve())}
    if beside("limbs-mask.png").exists():
        facts["limbs_mask"] = str(beside("limbs-mask.png").resolve())
    facts["sheets"] = sheets
    (folder/"sheets.json").write_text(json.dumps(facts, indent=1))
    print("SHEETS", {name: [piece["trees"] for piece in pieces] for name, pieces in sheets.items()})


def pack(folder):
    """Write every sheet."""
    facts = json.loads((folder/"sheets.json").read_text())
    picture = picture_of(folder/facts["view"])
    for name, pieces in facts["sheets"].items():
        sheet = np.full((SHEET_PX[1], SHEET_PX[0], 3), GREY, np.uint8)
        for piece in pieces:
            (left, top, width, height), (x, y, wide, tall) = piece["crop_px"], piece["sheet_px"]
            how = cv2.INTER_AREA if width > wide else cv2.INTER_LANCZOS4
            sheet[y:y+tall, x:x+wide] = cv2.resize(picture[top:top+height, left:left+width], (wide, tall), interpolation=how)
        write_picture(folder/f"{name}.png", sheet)


def view_of(path):
    """The view as it is in its file, BGR and perhaps transparency, of 8 or 16 bits."""
    picture = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if picture is None or picture.ndim < 3:
        raise SystemExit(f"{path} is no colour picture that can be read")
    return picture


def share_from(path):
    """A grey picture of 8 or 16 bits as shares, 0 to 1."""
    mask = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if mask is None:
        raise SystemExit(f"{path} is no mask that can be read")
    return mask.astype(np.float32)/np.iinfo(mask.dtype).max


class Bark:
    """The bark of every tree of a view, with its thick limbs, less what lies in front."""

    def __init__(self, folder, facts):
        self.numbers = cv2.imread(str(folder/facts["trees"]), cv2.IMREAD_UNCHANGED)
        self.bark = share_from(folder/facts["bark_mask"])
        self.limbs = share_from(folder/facts["limbs_mask"]) if "limbs_mask" in facts else None
        self.seen = 1-share_from(folder/facts["in_front_mask"]) if "in_front_mask" in facts else 1.

    def of(self, tree):
        """The share of one tree's bark in every pixel."""
        own = self.numbers == tree
        share = self.bark*own
        if self.limbs is not None:
            whole = ((self.bark+self.limbs)*own > .5).astype(np.uint8)
            thick = cv2.morphologyEx(whole, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (LEAST_LIMB_PX,)*2))
            share = np.minimum(share+self.limbs*own*cv2.dilate(thick, np.ones((3, 3), np.uint8)), 1)
        return share*self.seen


def inside(share):
    """The share, running out over the rim."""
    away = cv2.distanceTransform((share > .5).astype(np.uint8), cv2.DIST_L2, 5)
    return share*np.clip((away-RIM_PX[0])/(RIM_PX[1]-RIM_PX[0]), 0, 1)


def begins(height, width, at_top):
    """1 inside a crop, running out towards its top and sides; the foot is always in the crop."""
    y, x = np.mgrid[:height, :width].astype(np.float32)
    beside = np.minimum(x, width-1-x)/width/FADE
    return np.clip(beside, 0, 1)*np.clip(y/height/at_top, 0, 1)


def without_cast(tile, ours, share):
    """The new bark with its mean colour brought to the render's by one factor for each channel."""
    drawn, wanted = (np.average(picture.reshape(-1, 3), 0, share.ravel()) for picture in (tile, ours))
    return np.clip(tile*((wanted/wanted.mean())/(drawn/drawn.mean()))**CAST_OUT, 0, 255)


def with_our_light(tile, ours, share):
    """The new bark with part of the render's broad light and shade."""
    soft = lambda values: cv2.GaussianBlur(values, (0, 0), LIGHT_PX)
    broad = lambda picture: soft(picture*share[..., None])/(soft(share)[..., None]+1e-3)
    gain = (broad(ours).mean(2, keepdims=True)+2)/(broad(tile).mean(2, keepdims=True)+2)
    return np.clip(tile*np.clip(gain, MOST_DARKER, MOST_LIGHTER)**LIGHT_OF_RENDER, 0, 255)


def lay(folder, output, edited):
    """Lay the edited sheets into the view. edited: list of sheet name, file and the trees to take from it, None for all."""
    facts = json.loads((folder/"sheets.json").read_text())
    view, bark = view_of(folder/facts["view"]), Bark(folder, facts)
    white = np.iinfo(view.dtype).max
    render = view[..., :3].astype(np.float32)*(255/white)
    result, every_share = render.copy(), np.zeros(render.shape[:2], np.float32)
    for name, path, wanted in edited:
        sheet = cv2.resize(picture_of(path), SHEET_PX, interpolation=cv2.INTER_LANCZOS4)
        for piece in facts["sheets"][name]:
            (left, top, width, height), (x, y, wide, tall) = piece["crop_px"], piece["sheet_px"]
            here = np.s_[top:top+height, left:left+width]
            how = cv2.INTER_AREA if width < wide else cv2.INTER_CUBIC
            tile = cv2.resize(sheet[y:y+tall, x:x+wide], (width, height), interpolation=how).astype(np.float32)
            for tree in (tree for tree in piece["trees"] if wanted is None or tree in wanted):
                share = inside(bark.of(tree)[here])*begins(height, width, piece.get("fade_top", FADE))
                if not share.any():
                    print("tree", tree, "shows no bark in its crop, left as it is")
                    continue
                new = with_our_light(without_cast(tile, render[here], share), render[here], share)
                result[here] += (new-result[here])*share[..., None]
                every_share[here] = np.maximum(every_share[here], share)
                print("tree", tree, int((share > .5).sum()), "px new")
    laid, is_new = view.copy(), every_share > 0
    laid[is_new, :3] = np.rint(result[is_new]*(white/255)).clip(0, white)
    write_picture(output, laid)
    saved = view_of(output)
    changed = (saved != view).any(2) & ~is_new if saved.shape == view.shape else ~is_new
    print(f"NEW BARK on {(every_share > .5).mean():.1%} of the picture; {int(changed.sum())} pixels changed where there is none")


def choice(argument):
    """Sheet name, file and trees of one argument of lay."""
    name, path, trees = re.fullmatch(r"([^=]+)=(.+?)(?:@(\d+(?:,\d+)*))?", argument).groups()
    return name, path, {int(tree) for tree in trees.split(",")} if trees else None


if __name__ == "__main__":
    command, folder = sys.argv[1], Path(sys.argv[3] if sys.argv[1] == "suggest" else sys.argv[2])
    if command == "suggest":
        suggest(Path(sys.argv[2]), folder, float((sys.argv[4:] or [50])[0]))
    elif command == "pack":
        pack(folder)
    else:
        lay(folder, sys.argv[3], [choice(argument) for argument in sys.argv[4:]])
