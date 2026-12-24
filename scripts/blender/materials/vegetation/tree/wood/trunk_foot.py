"""The foot of a trunk as the vendor made it: its outline, and how thick its wood counts for the bark."""
import numpy as np

HEIGHT_PER_GIRTH = .35          # vendor trunks of 0.7 to 3.1 m girth all start to widen about here
ROOT_SHARE, ROOTS_FROM = .45, .5        # thickness of a root against the shaft, reached at the ground; and where roots begin to
                                        # stand apart, against the height of the flare
ANGLES = np.linspace(-np.pi, np.pi, 72, endpoint=False)


def section_radii(points, faces, centre, height_m):
    """Distance from the centre to the trunk surface at one height, for every angle."""
    corner = points[faces]
    above_m = corner[..., 2]-height_m
    cuts = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        crossing = above_m[:, i]*above_m[:, j] < 0
        share = above_m[crossing, i]/(above_m[crossing, i]-above_m[crossing, j])
        cuts.append(corner[crossing, i]+share[:, None]*(corner[crossing, j]-corner[crossing, i]))
    x, y = (np.vstack(cuts)[:, :2]-centre).T
    angle = np.arctan2(y, x)
    order = np.argsort(angle)
    return np.interp(ANGLES, angle[order], np.hypot(x, y)[order], period=2*np.pi)


def in_stretch(height_m, low_m, high_m):
    """Which points lie in a stretch of the trunk. A coarse mesh may have none there: then its nearest ring of points counts."""
    inside = (height_m > low_m) & (height_m < high_m)
    if inside.any():
        return inside
    away_m = abs(height_m-(low_m+high_m)/2)
    return away_m <= away_m.min()+(high_m-low_m)/4


def bark_girth(height_m, girth_m, trunk_girth_m):
    """Girth that counts for the bark at the foot: the flare is not thicker wood, and roots are thinner than the shaft."""
    flare_m = HEIGHT_PER_GIRTH*trunk_girth_m
    shaft_m = np.median(girth_m[in_stretch(height_m, flare_m, 1.4*flare_m)])
    low = np.clip(1-height_m/(ROOTS_FROM*flare_m), 0, 1)
    return np.where(height_m < flare_m, np.minimum(girth_m, shaft_m)*(1-(1-ROOT_SHARE)*low), girth_m)
