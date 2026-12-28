"""Cut scars out of a picture of bark into one small picture that every trunk of a stand can take its marks from. Without Blender:

    uv run --no-project --with numpy --with pillow --with scipy python prepare_scars.py <scars.json>

scars.json says where they lie in one picture, so it belongs beside the result, in library/local/bark-scars/:
{"albedo": "<path of the picture, from scars.json>", "scars": [{"name": "healed branch", "middle": [0.2, 0.5], "half_size": [0.1, 0.1], "swell": 0.8}, ...]}
"middle" and "half_size" are shares of the width and of the height of the picture, counted from its left and its top. "swell" is how far the scar swells out of the
trunk, 1 at most; below 0 it sinks in. The normal map lies beside the albedo (_normal instead of _albedo).

scars.png is written beside scars.json: COLUMNS x ROWS cells, filled in turn if there are fewer scars. Red is the light and dark against the bark round the scar
(.5 is the same, 1 twice as bright), green the height (.5 is the bark), blue how far the scar takes the place of the bark."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from materials.vegetation.tree.bark.scar_cells import CELL_REACH, COLUMNS, ROWS

CELL_PX = 384
LUMINANCE = np.array([.2126, .7152, .0722])
MASK_FROM, MASK_TO, RAGGED = 1.02, .62, .16             # radius where the scar begins, and is whole; how far noise moves that edge
SWELL = .5                              # part of the height that is the swelling, the rest is the relief of the picture


def cut(picture, x, y, half_x, half_y):
    """One scar as a cell, a little wider than the scar."""
    rows, columns = (np.clip(np.round(np.linspace(middle-half*CELL_REACH, middle+half*CELL_REACH, CELL_PX)*side_px).astype(int), 0, side_px-1)
                     for middle, half, side_px in ((y, half_y, picture.shape[0]), (x, half_x, picture.shape[1])))
    return picture[rows[:, None], columns[None]]


def height_from(normal):
    """Relief of a cell from its normal map, without its slow slopes, in deviations."""
    across, along = (-(normal[..., axis]*2-1)/np.maximum(normal[..., 2]*2-1, .3) for axis in (0, 1))
    wave_x, wave_y = 2*np.pi*np.fft.rfftfreq(CELL_PX)[None], 2*np.pi*np.fft.fftfreq(CELL_PX)[:, None]
    squared = wave_x**2+wave_y**2
    squared[0, 0] = 1
    # Rows run down the picture, and green counts upwards.
    height = np.fft.irfft2(-1j*(wave_x*np.fft.rfft2(across)-wave_y*np.fft.rfft2(along))/squared, (CELL_PX, CELL_PX))
    height -= gaussian_filter(height, CELL_PX/5)
    return np.clip(height/height.std(), -3, 3)/3


def cell(albedo, normal, scar, usual, random):
    """Tone, height and mask of one scar. usual: luminance of the bark in the picture."""
    place = *scar["middle"], *scar["half_size"]
    light = cut(albedo, *place)@LUMINANCE
    side = np.linspace(-CELL_REACH, CELL_REACH, CELL_PX)
    radius = np.hypot(side[None], side[:, None])
    noise = zoom(random.normal(size=(12, 12)), CELL_PX/12, order=3)
    ragged = radius+RAGGED*noise/3
    mask = np.clip((MASK_FROM-ragged)/(MASK_FROM-MASK_TO), 0, 1)
    mask = mask*mask*(3-2*mask)*np.clip((CELL_REACH-radius)/(CELL_REACH-MASK_FROM), 0, 1)
    tone = np.clip(light/usual, .12, 2)
    bulge = np.exp(-(radius/.62)**2)
    height = SWELL*scar["swell"]*bulge+(1-SWELL)*height_from(cut(normal, *place))
    return np.dstack([tone/2, .5+.5*np.clip(height, -1, 1)*mask, mask])


def main():
    """Cut what the command names."""
    source = Path(sys.argv[1])
    facts = json.loads(source.read_text(encoding="utf-8"))
    albedo_path, scars = source.parent/facts["albedo"], facts["scars"]
    if not 1 <= len(scars) <= COLUMNS*ROWS:
        raise SystemExit(f"{source} names {len(scars)} scars; scars.png holds 1 to {COLUMNS*ROWS}")
    albedo = (np.asarray(Image.open(albedo_path).convert("RGB"), np.float32)/255)**2.2
    normal = np.asarray(Image.open(albedo_path.with_name(albedo_path.name.replace("_albedo.", "_normal."))).convert("RGB"), np.float32)/255
    random = np.random.default_rng(5)
    usual = np.median(albedo[::8, ::8]@LUMINANCE)
    cells = [cell(albedo, normal, scars[number % len(scars)], usual, random) for number in range(COLUMNS*ROWS)]
    sheet = np.vstack([np.hstack(cells[row*COLUMNS:(row+1)*COLUMNS]) for row in range(ROWS)])
    result = source.with_name("scars.png")
    Image.fromarray(np.rint(255*sheet).astype(np.uint8)).save(result)
    print("SCARS", len(scars), "in", result)


if __name__ == "__main__":
    main()
