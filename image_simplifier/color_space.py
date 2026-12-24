"""Conversion to CIELAB, where distances match the perceived color difference."""

from image_simplifier.raster_image import Rgb

Lab = tuple[float, float, float]

# Reference white D65, the white point of sRGB.
_WHITE_X = 0.95047
_WHITE_Y = 1.0
_WHITE_Z = 1.08883

_LINEAR_THRESHOLD = (6 / 29) ** 3
_LINEAR_SLOPE = (29 / 6) ** 2 / 3


def rgb_to_lab(color: Rgb) -> Lab:
    """Convert an 8-bit sRGB color to CIELAB."""
    red, green, blue = (_LINEAR_BY_SRGB[channel] for channel in color)
    x = 0.4124564 * red + 0.3575761 * green + 0.1804375 * blue
    y = 0.2126729 * red + 0.7151522 * green + 0.0721750 * blue
    z = 0.0193339 * red + 0.1191920 * green + 0.9503041 * blue
    fx = _lab_curve(x / _WHITE_X)
    fy = _lab_curve(y / _WHITE_Y)
    fz = _lab_curve(z / _WHITE_Z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _srgb_to_linear(channel: int) -> float:
    value = channel / 255
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def _lab_curve(value: float) -> float:
    if value > _LINEAR_THRESHOLD:
        return value ** (1 / 3)
    return _LINEAR_SLOPE * value + 4 / 29


_LINEAR_BY_SRGB = [_srgb_to_linear(channel) for channel in range(256)]
