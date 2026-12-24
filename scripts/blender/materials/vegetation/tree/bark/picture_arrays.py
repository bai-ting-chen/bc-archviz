"""Pictures as arrays, for what the shader needs to know about them beforehand."""
import bpy
import numpy as np

MADE_FROM = "made-from"


def linear_picture(path, width_px):
    """A picture in linear colour, averaged down to about the given width."""
    image = bpy.data.images.load(str(path), check_existing=True)
    width, height = image.size
    step = max(1, width//width_px)
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    colour = pixels.reshape(height, width, 4)[:height//step*step, :width//step*step, :3]**2.2
    return colour.reshape(height//step, step, width//step, step, 3).mean((1, 3))


def averaged(picture, distance_px):
    """Gaussian average that wraps round, as the pictures tile."""
    across, along = np.fft.rfftfreq(picture.shape[1]), np.fft.fftfreq(picture.shape[0])
    weight = np.exp(-2*(np.pi*distance_px)**2*(across[None, :]**2+along[:, None]**2))
    return np.fft.irfft2(np.fft.rfft2(picture, axes=(0, 1))*weight[..., None], picture.shape[:2], axes=(0, 1))


def calculated_picture(name, made_from, make_pixels):
    """A picture for the shader, kept inside the file: data, not colour. Made once per scene. name: for people. made_from: everything that decides
    its content, such as paths and values. make_pixels: gives an array of three channels."""
    made_from = "|".join(map(str, made_from))
    known = next((image for image in bpy.data.images if image.get(MADE_FROM) == made_from), None)
    if known:
        return known
    pixels = make_pixels()
    image = bpy.data.images.new(name, pixels.shape[1], pixels.shape[0], float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.dstack([pixels, np.ones(pixels.shape[:2], np.float32)]).astype(np.float32).ravel())
    image.pack()
    image[MADE_FROM] = made_from
    return image
