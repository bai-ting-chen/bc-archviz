"""Poly Haven endpoint, map formats and the study's Poly Haven library folder."""
import os

from study_library import PROJECT_ROOT

API_BASE_URL = "https://api.polyhaven.com"
LIBRARY_DIR = os.path.join(PROJECT_ROOT, "library", "polyhaven")

# Poly Haven map key -> (local suffix, preferred formats). "arm" = AO/Rough/Metal packed in R/G/B.
TEXTURE_MAP_FORMATS = {
    "Diffuse": ("diff", ("jpg",)),
    "arm": ("arm", ("jpg",)),
    "nor_gl": ("nor_gl", ("jpg", "png")),
    "Displacement": ("disp", ("png", "jpg")),
}
