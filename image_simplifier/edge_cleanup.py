"""Turn blurry (anti-aliased) edges between two color areas into sharp edges.

Along an edge between dark and light blue, a source image usually contains a narrow
seam of medium blue. Such a seam would show up as an additional outline. It is
recognized by its color lying between the colors on both sides. Thin outlines are
not affected, as they are darker or lighter than both of their sides.
"""

from collections.abc import Callable, Sequence
from math import dist

from image_simplifier.raster_image import Rgb

_DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))

# How much longer the way from side to side may be via the color of the pixel.
_MAX_DETOUR = 1.1


def sharpen_edges(
    labels: Sequence[int],
    width: int,
    palette: Sequence[Rgb | None],
    color_at: Callable[[int], Rgb],
    reach: int,
) -> list[int]:
    """Assign the pixels of blurry seams to one of the two adjacent areas.

    `labels` holds an index into `palette` for each pixel, where the palette entry
    None means transparent. `color_at` returns the original color of a pixel.
    `reach` is how many pixels to look to both sides; 0 disables the cleanup.
    """
    result = list(labels)
    if reach <= 0:
        return result
    for position in _find_border_pixels(labels, width):
        if palette[labels[position]] is None:
            continue
        sides = _find_opposite_sides(labels, width, position, reach)
        if not sides:
            continue
        color = color_at(position)
        for first, second in sides:
            nearer = _nearer_side_if_mixture(color, first, second, palette)
            if nearer is not None:
                result[position] = nearer
                break
    return result


def _find_border_pixels(labels: Sequence[int], width: int) -> set[int]:
    borders: set[int] = set()
    for step in (1, width):
        differing = [
            index
            for index, (label, neighbor) in enumerate(zip(labels, labels[step:]))
            if label != neighbor
        ]
        borders.update(differing)
        borders.update(index + step for index in differing)
    return borders


def _find_opposite_sides(
    labels: Sequence[int], width: int, position: int, reach: int
) -> list[tuple[int, int]]:
    """Return label pairs found on opposite sides of a pixel, the farthest first.

    The farthest come first because the nearer ones may belong to the seam itself.
    """
    height = len(labels) // width
    y, x = divmod(position, width)
    own_label = labels[position]
    sides = []
    for distance in range(reach, 0, -1):
        for direction_x, direction_y in _DIRECTIONS:
            offset_x = direction_x * distance
            offset_y = direction_y * distance
            if not (
                abs(offset_x) <= x < width - abs(offset_x)
                and abs(offset_y) <= y < height - abs(offset_y)
            ):
                continue
            offset = offset_y * width + offset_x
            first = labels[position - offset]
            second = labels[position + offset]
            if first != second and own_label != first and own_label != second:
                sides.append((first, second))
    return sides


def _nearer_side_if_mixture(
    color: Rgb, first: int, second: int, palette: Sequence[Rgb | None]
) -> int | None:
    first_color = palette[first]
    second_color = palette[second]
    if first_color is None or second_color is None:
        return None
    to_first = dist(color, first_color)
    to_second = dist(color, second_color)
    if to_first + to_second > _MAX_DETOUR * dist(first_color, second_color):
        return None
    return first if to_first <= to_second else second
