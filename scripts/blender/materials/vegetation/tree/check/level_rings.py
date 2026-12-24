"""Find bark that changes all round the trunk at one height. Nothing on a real trunk does that but the soil line, and the eye
catches such a ring at once."""
import numpy as np

SECTORS, STATIONS = 8, .05              # parts of the way round; distance of the stations along the trunk, in its widths
WINDOW, MOST = 10, .35                  # stations a change may take; share of the field's range that may change in all sectors at once
ABOVE_SOIL = .5                         # in trunk widths
EXPECTED = {"bark-foot"}                 # level by nature


def trunk_laid_flat(points, girth_m):
    """For points of the trunk: how far round (a share of a turn), height, and mean width. A mask leaves
    out its thin top and its end, where limbs stand all round it."""
    height_m = points[:, 2]-points[:, 2].min()
    width_m = np.median(girth_m)/np.pi
    station = (height_m/(.25*width_m)).astype(int)
    count = np.maximum(np.bincount(station), 1)
    centre = np.stack([np.bincount(station, points[:, i])/count for i in (0, 1)], 1)[station]
    around = np.arctan2(points[:, 1]-centre[:, 1], points[:, 0]-centre[:, 0])/(2*np.pi) % 1
    return around, height_m, width_m, (girth_m > .6*np.median(girth_m)) & (height_m < height_m.max()-width_m)


def rings(around, along_m, fields, width_m):
    """The fields that step all round the trunk: name, share of the change, height along the trunk in metres."""
    found = ((name, *largest_step(around, along_m, values, width_m)) for name, values in fields.items() if name not in EXPECTED)
    return [step for step in found if step[1] > MOST]


def largest_step(around, along_m, values, width_m):
    """The largest change within half a trunk width that happens in every sector and in the same direction, as a share of 1, and
    its height along the trunk in metres. around is a share of a turn."""
    station = (along_m/(STATIONS*width_m)).astype(int)
    sector = (around*SECTORS).astype(int) % SECTORS
    count = station.max()+1
    total = np.zeros((SECTORS, count))
    number = np.zeros((SECTORS, count))
    np.add.at(total, (sector, station), values)
    np.add.at(number, (sector, station), 1)
    rows = np.arange(count)
    mean = np.array([np.interp(rows, rows[n > 0], (t[n > 0]/n[n > 0])) for t, n in zip(total, number)])
    if count <= WINDOW:
        return 0., 0.
    change = mean[:, WINDOW:]-mean[:, :-WINDOW]
    common = np.where((np.sign(change) == np.sign(change[0])).all(0), abs(change).min(0), 0)
    common[:int(ABOVE_SOIL/STATIONS)] = 0
    worst = int(np.argmax(common))
    return float(common[worst]), (worst+WINDOW/2)*STATIONS*width_m
