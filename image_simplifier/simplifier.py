"""Simplify an image to a small set of flat colors."""

import sys
from array import array
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from image_simplifier.color_clustering import cluster_colors
from image_simplifier.edge_cleanup import sharpen_edges
from image_simplifier.raster_image import BYTES_PER_PIXEL, RasterImage, Rgb
from image_simplifier.speck_cleanup import absorb_specks

TRANSPARENT_LABEL = 0

_TRANSPARENT_PIXEL = bytes(BYTES_PER_PIXEL)
_OPAQUE = b"\xff"


@dataclass(frozen=True)
class SimplifierSettings:
    """The knobs of the simplification.

    tolerance: maximum perceived difference (CIELAB) of colors that are merged.
    edge_reach: how far, in pixels, to look for blurry edges; 0 keeps them.
    min_region_size: smaller areas, in pixels, join their surroundings; 0 keeps them.
    alpha_threshold: pixels with a lower alpha become transparent, others opaque.
    """

    tolerance: float = 12.0
    edge_reach: int = 2
    min_region_size: int = 12
    alpha_threshold: int = 128

    def __post_init__(self) -> None:
        if not 1 <= self.tolerance <= 100:
            raise ValueError("The color tolerance must be between 1 and 100.")
        if not 0 <= self.edge_reach <= 5:
            raise ValueError("The edge cleanup must be between 0 and 5.")
        if not 0 <= self.min_region_size <= 1000:
            raise ValueError("The speck size must be between 0 and 1000.")
        if not 1 <= self.alpha_threshold <= 255:
            raise ValueError("The transparency threshold must be between 1 and 255.")


@dataclass(frozen=True)
class SimplifiedImage:
    """An image in which each pixel refers to an entry of a small palette.

    The entry at TRANSPARENT_LABEL is None. All other entries are used by at least
    one pixel.
    """

    width: int
    height: int
    labels: list[int]
    palette: list[Rgb | None]

    @property
    def color_count(self) -> int:
        """Number of colors, not counting transparency."""
        return len(self.palette) - 1

    def render(self, palette: Sequence[Rgb | None] | None = None) -> RasterImage:
        """Render with the image's own palette or with a substitute for it."""
        colors = self.palette if palette is None else palette
        pixels = [
            _TRANSPARENT_PIXEL if color is None else bytes(color) + _OPAQUE
            for color in colors
        ]
        rgba = b"".join([pixels[label] for label in self.labels])
        return RasterImage(self.width, self.height, rgba)


def simplify(image: RasterImage, settings: SimplifierSettings) -> SimplifiedImage:
    """Replace similar colors by a single one and clean up edges and specks."""
    pixels = array("I", image.rgba)
    pixel_counts = Counter(pixels)
    rgb_by_pixel = _visible_colors(pixel_counts, settings.alpha_threshold)

    color_counts: Counter[Rgb] = Counter()
    for pixel, color in rgb_by_pixel.items():
        color_counts[color] += pixel_counts[pixel]
    clusters = cluster_colors(color_counts, settings.tolerance)

    palette: list[Rgb | None] = [None, *clusters.centers]
    label_by_pixel = dict.fromkeys(pixel_counts, TRANSPARENT_LABEL)
    for pixel, color in rgb_by_pixel.items():
        label_by_pixel[pixel] = clusters.index_by_color[color] + 1

    labels = sharpen_edges(
        labels=[label_by_pixel[pixel] for pixel in pixels],
        width=image.width,
        palette=palette,
        color_at=lambda position: rgb_by_pixel[pixels[position]],
        reach=settings.edge_reach,
    )
    labels = absorb_specks(labels, image.width, palette, settings.min_region_size)
    return _without_unused_colors(image.width, image.height, labels, palette)


def _visible_colors(
    pixel_values: Counter[int], alpha_threshold: int
) -> dict[int, Rgb]:
    """Map the packed RGBA value of each sufficiently opaque pixel to its color."""
    colors = {}
    for pixel in pixel_values:
        red, green, blue, alpha = pixel.to_bytes(BYTES_PER_PIXEL, sys.byteorder)
        if alpha >= alpha_threshold:
            colors[pixel] = (red, green, blue)
    return colors


def _without_unused_colors(
    width: int, height: int, labels: list[int], palette: list[Rgb | None]
) -> SimplifiedImage:
    """Drop colors that only occurred in removed seams and specks."""
    used_labels = sorted(set(labels) | {TRANSPARENT_LABEL})
    new_label_by_old = {old: new for new, old in enumerate(used_labels)}
    return SimplifiedImage(
        width=width,
        height=height,
        labels=[new_label_by_old[label] for label in labels],
        palette=[palette[label] for label in used_labels],
    )
