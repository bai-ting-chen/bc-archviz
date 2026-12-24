"""Set the exposure of a view as a photographer does: by the brightness of one subject.

A place in shade needs an exposure of its own. The meter renders small test pictures and says how many stops the exposure set by
camera.physical_camera has to move until a box of the picture reaches the wanted brightness.
"""
import math

TEST_SHARE, TEST_RELIEF_PX, TEST_SAMPLES = 4, 4, 24     # the test picture: a quarter of the size, coarse and quick
TRIES, NEAR_ENOUGH = 4, 3.                              # test pictures at most; values from 0 to 255 that count as reached
FIRST_SLOPE = .8                                        # stops of exposure for each doubling of the shown light, until two tests tell it


def shown_light(value):
    """Light of a value from 0 to 255, in doublings."""
    return 2.2*math.log2(max(value, 1.)/255)


def mean_in(pixels, box):
    """Mean value of the box, from 0 to 255. pixels: rows from the bottom up, as Blender keeps them, from 0 to 1."""
    rows, columns = pixels.shape[:2]
    left, top, right, bottom = box
    part = pixels[round((1-bottom)*rows):round((1-top)*rows), round(left*columns):round(right*columns), :3]
    return float(part.mean()*255)


def exposure_offset(box, wanted, size_px, offset, test):
    """Stops of exposure with which the box reaches its mean. box: left, top, right, bottom in shares of the picture. wanted: mean of its values
    from 0 to 255 in the finished picture. offset: where to start. test(size_px, relief_px, samples, offset) renders and returns the pixels."""
    seen = []
    for _ in range(TRIES):
        mean = mean_in(test([side//TEST_SHARE for side in size_px], TEST_RELIEF_PX, TEST_SAMPLES, offset), box)
        print("METER exposure offset", round(offset, 2), "gives", round(mean, 1), "wanted", wanted, flush=True)
        if abs(mean-wanted) < NEAR_ENOUGH:
            return offset
        seen.append((offset, shown_light(mean)))
        slope = FIRST_SLOPE
        if len(seen) > 1 and abs(seen[-1][1]-seen[-2][1]) > .05:
            slope = (seen[-1][0]-seen[-2][0])/(seen[-1][1]-seen[-2][1])
        offset += slope*(shown_light(wanted)-seen[-1][1])
    return offset
