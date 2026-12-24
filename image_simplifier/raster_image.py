"""In-memory representation of a decoded image."""

from dataclasses import dataclass

BYTES_PER_PIXEL = 4

Rgb = tuple[int, int, int]


@dataclass(frozen=True)
class RasterImage:
    """An 8-bit RGBA image, stored row by row without padding."""

    width: int
    height: int
    rgba: bytes

    def __post_init__(self) -> None:
        expected_size = self.width * self.height * BYTES_PER_PIXEL
        if len(self.rgba) != expected_size:
            raise ValueError(
                f"Expected {expected_size} bytes of pixel data, got {len(self.rgba)}."
            )
