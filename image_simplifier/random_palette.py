"""Random palettes that make the clusters of an image easy to tell apart."""

import random
from colorsys import hsv_to_rgb

from image_simplifier.raster_image import Rgb

# Stepping the hue by the golden ratio keeps successive colors far apart.
_GOLDEN_RATIO = 0.618033988749895


def create_random_palette(color_count: int, seed: int) -> list[Rgb | None]:
    """Create a random palette whose first entry (None) means transparent."""
    generator = random.Random(seed)
    hue = generator.random()
    palette: list[Rgb | None] = [None]
    for _ in range(color_count):
        hue = (hue + _GOLDEN_RATIO) % 1.0
        saturation = generator.uniform(0.45, 1.0)
        brightness = generator.uniform(0.5, 1.0)
        red, green, blue = hsv_to_rgb(hue, saturation, brightness)
        palette.append((round(red * 255), round(green * 255), round(blue * 255)))
    return palette
