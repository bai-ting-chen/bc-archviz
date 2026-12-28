"""Lay the bark of the edited crop into the whole render: bark only, our outline, running on into the render's limbs.

    uv run --no-project --with numpy --with scipy --with opencv-python python lay_in_bark.py <edit.json> <edited crop.png> <result.png>

Every pixel changes by its share of bark, so a blade of grass or a leaf before the trunk stays as it is. Broad hue and light go half way back to
the render. Towards the sides of the crop where the tree goes on, the relief fades to that of the render's limbs, and the last border runs along
dark furrows."""
import sys

import cv2
import numpy as np
from scipy.ndimage import watershed_ift

from edit_facts import bark_share, bgr_of, blurred, broad_of, lab_of, picture_of, read_edit, report_changes, window, write_picture

WORKED_AT = 3                           # times the size of the render, while the place is fitted
SOFTENED_PX = 1.                        # in the enlarged crop, before it is reduced: else the bark is sharper than all around it
SKY_LEAST, SKY_LEAST_OF_AI = 225, 190   # darkest channel of the sky

THIN_LIMB_PX = 9                        # half width: limbs up to here are twigs and stay the render's
BLADES_PX = 8                           # half width of the gaps that grass and leaves cut into the bark
GAP_DEPTH_PX = 14                       # how far from our outline the model may have drawn sky or leaves on our bark
HUE_AND_LIGHT_OF_AI, HUE_AND_LIGHT_PX = .5, 45
FADE_PX, BORDER_STRIP_PX = 130, (8, 45)     # before the crop ends: where the relief begins to fade, and where the last border looks for a furrow
RELIEF_PX = .8, 5                       # finer is grain, broader is light
BORDER_SOFT_PX = 1.

EDGE_LINES_PX, EDGE_LINES_WEAKENED, GRAIN = (.8, 2.2), .6, 1.8      # flat pattern: thin lines at the edges of strands; grain in steps of lightness


def fitted_place(edited, render):
    """The crop at the render's size, without the small shift the model introduced. Both in one step, so that it is sampled once."""
    height, width = render.shape[:2]
    small = cv2.resize(edited, (width, height), interpolation=cv2.INTER_AREA)
    grey = [cv2.GaussianBlur(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY), (0, 0), 2) for i in (render, small)]
    score, warp = cv2.findTransformECC(grey[0], grey[1], np.eye(2, 3, dtype=np.float32), cv2.MOTION_AFFINE, (3, 80, 1e-5), None, 5)
    print(f"PLACE match {score:.3f}, moved by {np.abs(warp[:, 2]).max():.1f} px")
    x, y = np.meshgrid((np.arange(width*WORKED_AT)+.5)/WORKED_AT-.5, (np.arange(height*WORKED_AT)+.5)/WORKED_AT-.5)
    at = np.stack([x, y, np.ones_like(x)], -1)@warp.T
    at = ((at+.5)*np.array([edited.shape[1]/width, edited.shape[0]/height])-.5).astype(np.float32)
    large = cv2.remap(edited, at[..., 0], at[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return cv2.resize(cv2.GaussianBlur(large, (0, 0), SOFTENED_PX), (width, height), interpolation=cv2.INTER_AREA)


def fitted_exposure(edited, render, where):
    """One gain for the whole picture, no hue."""
    linear = [(i.astype(np.float32)/255)**2.2 for i in (edited, render)]
    gain = np.median(linear[1][where].mean(1))/np.median(linear[0][where].mean(1))
    print("EXPOSURE gain", round(float(gain), 2))
    return np.clip(linear[0]*gain, 0, 1)**(1/2.2)*255


def with_sky_of(edited, render, sky):
    """The sky as bright and as blue as in the render, also in the soft edges against it."""
    if not sky.any():
        return edited
    level = np.median(edited[sky], axis=0)
    share = np.clip((edited.min(2)/level.min()-.68)/.24, 0, 1)[..., None]
    return edited*(1+share*(np.median(render[sky], axis=0)/level-1))


def disc(radius_px):
    """A round neighbourhood."""
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*radius_px+1,)*2)


def trunk_and_limbs(bark):
    """The wood that gets new bark, also behind the blades and leaves that stand before it: between them the foot shows only as slivers, which would
    pass for twigs."""
    whole = cv2.morphologyEx(bark.astype(np.uint8), cv2.MORPH_CLOSE, disc(BLADES_PX))
    core = cv2.morphologyEx(whole, cv2.MORPH_OPEN, disc(THIN_LIMB_PX))
    return (whole & cv2.dilate(core, disc(4))) > 0


def with_gaps_closed(edited, render, bark, leaf_green_over_red, palest_bark):
    """Where the model's limb lies a few pixels beside ours, its sky or leaves show on our bark: there the render's bark stays."""
    smooth = blurred(edited, .8)
    leaf = (smooth[..., 1]-smooth[..., 2])/(smooth.mean(2)+1) > leaf_green_over_red        # moss is as green, but its red is as strong as its green
    near_edge = bark & ~(cv2.erode(bark.astype(np.uint8), np.ones((2*GAP_DEPTH_PX+1,)*2, np.uint8), borderValue=1) > 0)
    gap = (near_edge & (leaf | (smooth.min(2) > palest_bark))).astype(np.uint8)
    gap = cv2.morphologyEx(gap, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    print("GAPS closed with our bark", int(gap.sum()), "px")
    share = blurred(cv2.dilate(gap, np.ones((3, 3), np.uint8)), 1)[..., None]
    return edited*(1-share)+render*share


def to_the_end(shape, sides):
    """Distance to those sides of the crop where the tree goes on."""
    y, x = np.mgrid[:shape[0], :shape[1]].astype(np.float32)
    away = {"top": y, "left": x, "right": shape[1]-1-x}
    return np.min([away[side] for side in sides], axis=0) if sides else np.full(shape, 1e4, np.float32)


def relief_of(lightness):
    """Ridges and furrows alone, without grain and broad light."""
    return blurred(lightness, RELIEF_PX[0])-blurred(lightness, RELIEF_PX[1])


def strength(relief, bark):
    """How strong the relief is round every place."""
    weight = bark.astype(np.float32)
    return np.sqrt(blurred(relief**2*weight, 25)/(blurred(weight, 25)+1e-3))+.3


def running_out(ours, theirs, bark, end_px):
    """The new bark with hue and light half way back; towards the end of the crop its relief and hue become the render's. Lab."""
    broad = [broad_of(i, bark, HUE_AND_LIGHT_PX) for i in (ours, theirs)]
    fading = np.clip(1-end_px/FADE_PX, 0, 1)
    fading = fading*fading*(3-2*fading)
    result = theirs+(broad[0]-broad[1])*(1-HUE_AND_LIGHT_OF_AI*(1-fading))[..., None]
    relief = relief_of(result[..., 0])
    weaker = np.minimum(strength(relief_of(ours[..., 0]), bark)/strength(relief, bark), 1)
    result[..., 0] += relief*(weaker-1)*fading
    return result


def up_to_a_furrow(ours, theirs, wood, end_px):
    """The wood that gets new bark: up to the end of the crop, its last border along the darkest lines of either bark."""
    darkness = np.clip(200-3*np.minimum(*(blurred(i[..., 0], .8) for i in (ours, theirs))), 0, 255).astype(np.uint8)
    markers = np.where(end_px < BORDER_STRIP_PX[0], 1, np.where(end_px > BORDER_STRIP_PX[1], 2, 0)).astype(np.int16)
    return (watershed_ift(darkness, markers) == 2) & wood


def with_flat_pattern(lab):
    """Bark painted, not carved: thin lines at the edges of strands weakened, dry grain added. The tone of the strands stays."""
    grain = blurred(np.random.default_rng(5).normal(0, 1, lab.shape[:2]), .6)
    lines = blurred(lab[..., 0], EDGE_LINES_PX[0])-blurred(lab[..., 0], EDGE_LINES_PX[1])
    result = lab.copy()
    result[..., 0] = np.clip(lab[..., 0]-lines*EDGE_LINES_WEAKENED+grain/grain.std()*GRAIN, 0, 100)
    return result


def laid_in(facts, edited):
    """The render with the new bark, and the share of bark it was laid in by."""
    picture = picture_of(facts["render"])
    share = bark_share(facts, picture)
    here = window(facts["crop_px"])
    render, wood = picture[here], trunk_and_limbs(share > .5)[here]
    bark = wood & (share[here] > .5)
    edited = fitted_place(edited, render)
    sky = (render.min(2) > SKY_LEAST) & (edited.min(2) > SKY_LEAST_OF_AI)
    edited = with_sky_of(fitted_exposure(edited, render, ~bark & ~sky), render.astype(np.float32), sky)
    edited = with_gaps_closed(edited, render, bark, facts["leaf_green_over_red"], facts["palest_bark"])

    ours, end_px = lab_of(render), to_the_end(bark.shape, facts["runs_on_at"])
    theirs = running_out(ours, lab_of(edited), bark, end_px)
    if facts["flat_pattern"]:
        theirs = with_flat_pattern(theirs)
    new = blurred(up_to_a_furrow(ours, theirs, wood, end_px), BORDER_SOFT_PX)*share[here]
    result = picture.copy()
    result[here] = np.rint(render*(1-new[..., None])+bgr_of(theirs)*new[..., None]).clip(0, 255).astype(np.uint8)
    return picture, result, share


def main():
    """Lay one edited crop in."""
    picture, result, share = laid_in(read_edit(sys.argv[1]), picture_of(sys.argv[2]))
    write_picture(sys.argv[3], result)
    report_changes(picture, result, share)


if __name__ == "__main__":
    main()
