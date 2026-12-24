"""Facts about the wood of a stored tree variant, without Blender: height of the vendor's bark from its normal map, texture density and girth
per UV island, and which wood gets real relief."""
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

RELIEF_WAVELENGTH_PX = 220
THICK_FACES = 26000                     # of the vendor's mesh: about as much relief as 8 GB of memory hold
SMOOTHING_ROUNDS = 6


def bark_height(normal_path, output):
    """Integrate the supplied normal map to a height picture: black crack, white ridge; broad waves removed."""
    normal = np.asarray(Image.open(normal_path).convert("RGB"))[::-1].astype(np.float32)/127.5-1
    depth = np.maximum(normal[..., 2], .2)
    along_u, along_v = np.fft.rfft2(-normal[..., 0]/depth), np.fft.rfft2(-normal[..., 1]/depth)
    height, width = depth.shape
    u, v = np.meshgrid(np.fft.rfftfreq(width)*2*np.pi, np.fft.fftfreq(height)*2*np.pi)
    square = u*u+v*v
    square[0, 0] = 1
    broad = np.exp(-square*(RELIEF_WAVELENGTH_PX/(2*np.pi))**2)
    relief = np.fft.irfft2(-1j*(u*along_u+v*along_v)/square*(1-broad), s=(height, width))
    low, high = np.percentile(relief, [1, 99])
    Image.fromarray((np.clip((relief-low)/(high-low), 0, 1)[::-1]*65535).astype(np.uint16)).save(output)


def standardize(values):
    """Values with mean 0 and standard deviation 1."""
    return (values-values.mean())/values.std()


def valley_response(source, across_px, along_px, angles_deg):
    """Periodic oriented second derivative. Positive response marks a dark valley."""
    from scipy.fft import rfft2, irfft2
    from scipy.ndimage import gaussian_filter

    radius = int(3*along_px)+1
    y, x = np.mgrid[-radius:radius+1, -radius:radius+1]
    spectrum = rfft2(source)
    best = np.full_like(source, -np.inf)
    for angle in np.deg2rad(angles_deg):
        across = (x*np.cos(angle)+y*np.sin(angle))/across_px
        along = (y*np.cos(angle)-x*np.sin(angle))/along_px
        kernel = (across**2-1)*np.exp(-.5*(across**2+along**2))
        kernel -= kernel.mean()
        kernel /= np.abs(kernel).sum()
        padded = np.zeros_like(source)
        padded[:len(kernel), :len(kernel)] = kernel
        centered = np.roll(padded, (-radius, -radius), axis=(0, 1))
        np.maximum(best, irfft2(spectrum*rfft2(centered), s=source.shape), out=best)
    # A shaded or lichen-covered plate still has valleys. Assess each response
    # against the surrounding grain, with a floor to avoid amplifying flat pixels.
    local_power = gaussian_filter(best*best, 36., mode="wrap")
    return standardize(best/np.sqrt(local_power+.08*local_power.mean()))


def periodic_components(mask):
    """Merge 8-connected labels across both seams, including the four corners."""
    from scipy.ndimage import label

    labels, count = label(mask, np.ones((3, 3)))
    pairs = []
    for grid in (labels, labels.T):
        for offset in (-1, 0, 1):
            pairs.append(np.stack((grid[0], np.roll(grid[-1], offset))))
    first, last = np.concatenate(pairs, axis=1)
    valid = (first > 0) & (last > 0)
    seams = coo_matrix((np.ones(valid.sum()), (first[valid], last[valid])), shape=(count+1, count+1))
    _, groups = connected_components(seams, directed=False)
    return groups[labels]


def furrow_lines(response, low, high, minimum_px):
    """Middle lines of the dark valleys that are long enough: a number per line, and the lengths. The picture tiles."""
    from skimage.morphology import skeletonize

    candidates = periodic_components(response > low)
    seeds = np.bincount(candidates[response > high], minlength=candidates.max()+1)
    # Thin with a halo wider than either detector's widest dark line.
    mask = np.pad(seeds[candidates] > 0, 24, mode="wrap")
    lines = skeletonize(mask)[24:-24, 24:-24]
    pieces = periodic_components(lines)
    lengths = np.bincount(pieces.ravel())
    lengths[0] = 0
    pieces[lengths[pieces] < minimum_px] = 0
    return pieces, lengths


def wall_profile(pieces, roughness, strength=None):
    """Distance inside a ragged plate wall. Only the first 12 px affect the profile."""
    from scipy.ndimage import distance_transform_edt

    halo = 16
    distance, indices = distance_transform_edt(np.pad(pieces == 0, halo, mode="wrap"), return_indices=True)
    inner = np.s_[halo:-halo, halo:-halo]
    distance = distance[inner].astype(np.float32)
    if strength is None:
        half_width_px = 2.2
        depth = .175
    else:
        y, x = ((index[inner]-halo) % size for index, size in zip(indices, pieces.shape))
        rank = strength[y, x]
        half_width_px = 2.4+3.7*rank
        depth = .15+.57*rank
    distance += roughness*np.clip(distance/3, 0, 1)
    wall = np.clip((distance/half_width_px-.22)/.78, 0, 1)**.72
    return (1-wall)*depth


def network_height(integral, pigment):
    """Rank continuous clefts by length and support in both Maxtree pictures."""
    from scipy.ndimage import gaussian_filter

    def blur(values, sigma_px):
        return gaussian_filter(values, sigma_px, mode="wrap")

    def local(values, sigma_px):
        return standardize(values-blur(values, sigma_px))

    source = .6*local(integral, 12)+.4*local(pigment, 12)
    main = valley_response(source, 2.6, 11, range(-40, 41, 10))
    pieces, lengths = furrow_lines(main, .58, 1.6, 35)
    force = np.clip(main, 0, 4)
    support = np.bincount(pieces.ravel(), force.ravel(), minlength=len(lengths))/np.maximum(lengths, 1)
    rank = np.clip((support-1.10)/1.4, 0, 1)*np.clip(lengths/160, .12, 1)
    rank[0] = 0
    # Follow a bending groove by averaging only along its skeleton. A long
    # network can contain both deep channels and their weak continuations.
    on_line = (pieces > 0).astype(np.float32)
    local_support = blur(force*on_line, (6., 3.))/np.maximum(blur(on_line, (6., 3.)), 1e-5)
    strength = np.sqrt(rank.astype(np.float32)[pieces])*np.clip(.28+(local_support-.7)/3.05, .35, 1.)
    fibre = standardize(blur(local(pigment, 5), .7))
    grain = standardize(blur(local(integral, 5), .7))
    edge = np.clip(.6*fibre+.4*grain, -2, 2)
    primary = wall_profile(pieces, edge*1.25, strength)
    # Detect transverse breaks independently. Otherwise stronger axial
    # edges win the orientation search at each end of a short cross crack.
    fine = valley_response(source, 1.4, 4, range(-45, 46, 15))
    across = valley_response(.65*local(pigment, 5)+.35*local(integral, 5),
                             1.1, 4, range(50, 131, 10))
    cracks, _ = furrow_lines(fine, .72, 1.8, 12)
    transverse, _ = furrow_lines(across, .75, 1.8, 9)
    cracks = (cracks > 0) | (transverse > 0)
    secondary = wall_profile(cracks, edge*.65)
    tilt = standardize(blur(integral, 6)-blur(integral, 45))
    crown = .8+.067*np.clip(tilt, -2, 2)+.042*edge
    return np.clip(crown-np.maximum(primary, secondary), 0, 1)


def furrowed_height(height_path, albedo_path, output):
    """Height with continuous furrows, from the height of the normal map (bark_height) and the vendor's albedo. Needs scikit-image."""
    integral = np.asarray(Image.open(height_path), np.float32)/65535
    pigment = np.asarray(Image.open(albedo_path).convert("L"), np.float32)/255
    Image.fromarray(np.rint(network_height(integral, pigment)*65535).astype(np.uint16)).save(output)


def picture_size(tree, picture_px, chosen):
    """Width and height in pixels of the picture on each chosen face (0, 0 for parts without one)."""
    return np.array([picture_px.get(str(p), (0, 0)) for p in tree["parts"]])[tree["slot"][chosen]]


def bark_density(tree, picture_px):
    """Per wood face: picture pixels per metre around (u) and along (v), as the median of its UV island, and the
    island's lowest u and u span (a span near 1 means the picture wraps once around the branch), and the girth in
    metres that the span covers.

    picture_px gives width and height of each wood part's picture.

    Islands are faces joined through corners that share both vertex and UV; leaf faces get nan."""
    wood = ~np.char.startswith(tree["parts"], "Leaf")[tree["slot"]]
    faces, uv = tree["triangles"][wood], tree["uv"][wood]
    corner = tree["vertices"][faces]
    edge_1, edge_2 = corner[:, 1]-corner[:, 0], corner[:, 2]-corner[:, 0]
    normal = np.cross(edge_1, edge_2)
    area = np.maximum((normal*normal).sum(1), 1e-14)[:, None]
    step_1, step_2 = uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0]
    gradient = lambda axis: np.linalg.norm((np.cross(normal, edge_2)*step_1[:, axis, None]
                                            + np.cross(edge_1, normal)*step_2[:, axis, None])/area, axis=1)
    size = picture_size(tree, picture_px, wood)
    per_metre = np.c_[gradient(0), gradient(1)]*size
    key = np.c_[faces.reshape(-1, 1), np.round(uv.reshape(-1, 2)*4096)].astype(np.int64)
    _, corner_id = np.unique(key, axis=0, return_inverse=True)
    corner_id = corner_id.reshape(-1, 3)
    edges = np.r_[corner_id[:, :2], corner_id[:, 1:]]
    count = corner_id.max()+1
    _, island = connected_components(coo_matrix((np.ones(len(edges), bool), edges.T), shape=(count, count)), False)
    _, island = np.unique(island[corner_id[:, 0]], return_inverse=True)
    density = np.empty_like(per_metre)
    for axis in (0, 1):
        ranked = np.lexsort((per_metre[:, axis], island))
        starts = np.r_[0, np.flatnonzero(np.diff(island[ranked]))+1, len(ranked)]
        median = per_metre[ranked[(starts[:-1]+starts[1:])//2], axis]
        density[:, axis] = median[island]
    low, high = np.full(island.max()+1, np.inf), np.full(island.max()+1, -np.inf)
    np.minimum.at(low, island, uv[..., 0].min(1))
    np.maximum.at(high, island, uv[..., 0].max(1))
    span = (high-low)[island]
    result = np.full((len(wood), 5), np.nan, np.float32)
    result[wood] = np.c_[density, low[island], span, span*size[:, 0]/np.maximum(density[:, 0], 1e-9)]
    return result

def thick_bark(tree):
    """Mask of the trunk and limb faces that get their own relief: the connected pieces with the largest surface."""
    bark = np.char.startswith(tree["parts"], "Trunk")[tree["slot"]]
    faces, vertices = tree["triangles"][bark], tree["vertices"]
    edges = np.r_[faces[:, :2], faces[:, 1:]]
    _, piece = connected_components(coo_matrix((np.ones(len(edges), bool), edges.T), shape=(len(vertices),)*2), False)
    _, piece = np.unique(piece[faces[:, 0]], return_inverse=True)
    corner = vertices[faces]
    area = np.linalg.norm(np.cross(corner[:, 1]-corner[:, 0], corner[:, 2]-corner[:, 0]), axis=1)
    order = np.argsort(-np.bincount(piece, area))
    within = np.cumsum(np.bincount(piece)[order]) <= THICK_FACES
    within[0] = True                                    # the trunk with its limbs, however fine its mesh
    thick = order[within]
    mask = np.zeros(len(bark), bool)
    mask[np.flatnonzero(bark)[np.isin(piece, thick)]] = True
    return mask


def uv_distortion(tree, density, picture_px):
    """Per vertex, 1 or more: how far the wood UVs shear or squash the bark picture once each island's texture scale
    is taken out (density and picture_px as in bark_density). Vendor UVs pinch and twist where limbs join the trunk,
    which makes any picture there swirl. Measured as the ratio of the largest to the smallest stretch of the UV mapping
    per face, averaged onto vertices and smoothed over SMOOTHING_ROUNDS rings of neighbours (read by
    pinched in wood/joint_pictures.py)."""
    wood = ~np.isnan(density[:, 0]) & (density[:, 0] > 0) & (density[:, 1] > 0)
    faces, uv, vertices = tree["triangles"][wood], tree["uv"][wood], tree["vertices"]
    corner = vertices[faces]
    edge_1, edge_2 = corner[:, 1]-corner[:, 0], corner[:, 2]-corner[:, 0]
    normal = np.cross(edge_1, edge_2)
    first = edge_1/np.maximum(np.linalg.norm(edge_1, axis=1, keepdims=True), 1e-12)
    second = np.cross(normal/np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12), first)
    flat = np.stack([np.c_[(edge_1*first).sum(1), (edge_1*second).sum(1)],
                     np.c_[(edge_2*first).sum(1), (edge_2*second).sum(1)]], 1)
    steps = np.stack([uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0]], 1)
    usable = np.abs(np.linalg.det(flat)) > 1e-14
    mapping = np.zeros_like(flat)
    mapping[usable] = np.linalg.solve(flat[usable], steps[usable])
    size = picture_size(tree, picture_px, wood)
    mapping *= (size/np.maximum(density[wood, :2], 1e-9))[:, None, :]
    stretch = np.linalg.svd(mapping, compute_uv=False)
    ratio = np.where(usable, stretch[:, 0]/np.maximum(stretch[:, 1], 1e-12), 1)
    count = len(vertices)
    total, weight = np.zeros(count), np.zeros(count)
    for k in range(3):
        np.add.at(total, faces[:, k], ratio)
        np.add.at(weight, faces[:, k], 1)
    value = np.where(weight > 0, total/np.maximum(weight, 1), 1)
    edges = np.r_[faces[:, :2], faces[:, 1:], faces[:, ::2]]
    neighbours = coo_matrix((np.ones(len(edges)*2), (np.r_[edges[:, 0], edges[:, 1]], np.r_[edges[:, 1], edges[:, 0]])),
                            shape=(count, count)).tocsr()
    degree = np.maximum(np.asarray(neighbours.sum(1)).ravel(), 1)
    for _ in range(SMOOTHING_ROUNDS):
        value = .5*value+.5*(neighbours@value)/degree
    return value
