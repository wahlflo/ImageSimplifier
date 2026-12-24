"""Helpers to build small images for the tests."""

from collections.abc import Mapping, Sequence

from image_simplifier.raster_image import RasterImage

Rgba = tuple[int, int, int, int]


def image_from_rows(rows: Sequence[str], colors: Mapping[str, Rgba]) -> RasterImage:
    """Create an image from text, where each character stands for a color."""
    rgba = b"".join(bytes(colors[character]) for row in rows for character in row)
    return RasterImage(len(rows[0]), len(rows), rgba)
