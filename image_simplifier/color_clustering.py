"""Group similar colors around the most frequent colors of an image."""

from collections.abc import Mapping
from dataclasses import dataclass
from itertools import product
from math import dist, floor, inf

from image_simplifier.color_space import Lab, rgb_to_lab
from image_simplifier.raster_image import Rgb

# Colors that only differ in the lowest bits are indistinguishable. Merging them
# up front keeps the clustering fast for images with many thousand colors.
_IGNORED_BITS = 2

_NEIGHBOR_OFFSETS = tuple(product((-1, 0, 1), repeat=3))

_Cell = tuple[int, int, int]


@dataclass(frozen=True)
class ColorClusters:
    """The cluster colors and the index of the cluster each color belongs to."""

    centers: list[Rgb]
    index_by_color: dict[Rgb, int]


@dataclass
class _ColorBin:
    """Nearly identical colors, represented by the most frequent of them."""

    representative: Rgb
    pixel_count: int
    members: list[Rgb]


class _CenterGrid:
    """Finds cluster centers within the tolerance without comparing them all."""

    def __init__(self, tolerance: float) -> None:
        self._tolerance = tolerance
        self._cells: dict[_Cell, list[tuple[int, Lab]]] = {}

    def add(self, index: int, center: Lab) -> None:
        self._cells.setdefault(self._cell_of(center), []).append((index, center))

    def find_nearest(self, color: Lab) -> int | None:
        """Return the nearest center within the tolerance, if there is one."""
        cell_l, cell_a, cell_b = self._cell_of(color)
        nearest_index = None
        nearest_distance = inf
        for offset_l, offset_a, offset_b in _NEIGHBOR_OFFSETS:
            cell = (cell_l + offset_l, cell_a + offset_a, cell_b + offset_b)
            for index, center in self._cells.get(cell, ()):
                distance = dist(color, center)
                if distance <= self._tolerance and distance < nearest_distance:
                    nearest_index = index
                    nearest_distance = distance
        return nearest_index

    def _cell_of(self, color: Lab) -> _Cell:
        lightness, a, b = color
        size = self._tolerance
        return floor(lightness / size), floor(a / size), floor(b / size)


def cluster_colors(pixel_counts: Mapping[Rgb, int], tolerance: float) -> ColorClusters:
    """Cluster colors whose CIELAB distance to a cluster center is within tolerance.

    The most frequent colors become the centers. Hence, a cluster color is always a
    color of the original image and never a mixture.
    """
    if tolerance <= 0:
        raise ValueError("The tolerance must be greater than zero.")

    bins = _bin_colors(pixel_counts)
    lab_colors = [rgb_to_lab(color_bin.representative) for color_bin in bins]
    centers: list[Rgb] = []
    grid = _CenterGrid(tolerance)
    for color_bin, lab in zip(bins, lab_colors):
        if grid.find_nearest(lab) is None:
            grid.add(len(centers), lab)
            centers.append(color_bin.representative)

    # Assign only now that all centers are known, so each color gets the nearest.
    index_by_color = {}
    for color_bin, lab in zip(bins, lab_colors):
        index = grid.find_nearest(lab)
        for member in color_bin.members:
            index_by_color[member] = index
    return ColorClusters(centers, index_by_color)


def _bin_colors(pixel_counts: Mapping[Rgb, int]) -> list[_ColorBin]:
    """Return bins of nearly identical colors, the most frequent bin first."""
    bins: dict[Rgb, _ColorBin] = {}
    most_frequent_first = sorted(
        pixel_counts.items(), key=lambda item: (-item[1], item[0])
    )
    for color, count in most_frequent_first:
        red, green, blue = color
        key = (red >> _IGNORED_BITS, green >> _IGNORED_BITS, blue >> _IGNORED_BITS)
        color_bin = bins.get(key)
        if color_bin is None:
            bins[key] = _ColorBin(color, count, [color])
        else:
            color_bin.pixel_count += count
            color_bin.members.append(color)
    return sorted(bins.values(), key=lambda color_bin: -color_bin.pixel_count)
