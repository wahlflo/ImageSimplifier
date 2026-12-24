"""Minimal PNG reader and writer based on the standard library only.

Reads every non-interlaced PNG color type and bit depth. Always writes 8-bit RGBA,
because image editors restrict which colors can be added to palette-based files.
"""

import struct
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import accumulate

from image_simplifier.raster_image import BYTES_PER_PIXEL, RasterImage

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

GRAYSCALE = 0
TRUECOLOR = 2
INDEXED = 3
GRAYSCALE_ALPHA = 4
TRUECOLOR_ALPHA = 6

CHANNELS_BY_COLOR_TYPE = {
    GRAYSCALE: 1,
    TRUECOLOR: 3,
    INDEXED: 1,
    GRAYSCALE_ALPHA: 2,
    TRUECOLOR_ALPHA: 4,
}
BIT_DEPTHS_BY_COLOR_TYPE = {
    GRAYSCALE: (1, 2, 4, 8, 16),
    TRUECOLOR: (8, 16),
    INDEXED: (1, 2, 4, 8),
    GRAYSCALE_ALPHA: (8, 16),
    TRUECOLOR_ALPHA: (8, 16),
}

FILTER_NONE = 0
FILTER_SUB = 1
FILTER_UP = 2
FILTER_AVERAGE = 3
FILTER_PAETH = 4


class PngError(ValueError):
    """Raised when data is not a PNG file that this module can read."""


@dataclass(frozen=True)
class _Header:
    width: int
    height: int
    bit_depth: int
    color_type: int

    @property
    def channels(self) -> int:
        return CHANNELS_BY_COLOR_TYPE[self.color_type]

    @property
    def bytes_per_row(self) -> int:
        return (self.width * self.channels * self.bit_depth + 7) // 8

    @property
    def filter_distance(self) -> int:
        """Distance in bytes to the "left" neighbor used by the row filters."""
        return max(1, self.channels * self.bit_depth // 8)


def decode_png(data: bytes) -> RasterImage:
    """Decode the contents of a PNG file."""
    chunks = _collect_chunks(data)
    header = _parse_header(chunks.get(b"IHDR", b""))
    rows = _unfilter_rows(_decompress(chunks.get(b"IDAT", b""), header), header)
    samples = _unpack_samples(rows, header)
    rgba = _samples_to_rgba(
        samples, header, chunks.get(b"PLTE", b""), chunks.get(b"tRNS")
    )
    return RasterImage(header.width, header.height, rgba)


def encode_png(image: RasterImage) -> bytes:
    """Encode an image as an 8-bit RGBA PNG file."""
    stride = image.width * BYTES_PER_PIXEL
    filter_prefix = bytes([FILTER_NONE])
    raw = b"".join(
        filter_prefix + image.rgba[start : start + stride]
        for start in range(0, len(image.rgba), stride)
    )
    header = struct.pack(
        ">IIBBBBB", image.width, image.height, 8, TRUECOLOR_ALPHA, 0, 0, 0
    )
    return (
        PNG_SIGNATURE
        + _build_chunk(b"IHDR", header)
        + _build_chunk(b"IDAT", zlib.compress(raw))
        + _build_chunk(b"IEND", b"")
    )


def _build_chunk(chunk_type: bytes, payload: bytes) -> bytes:
    checksum = zlib.crc32(chunk_type + payload)
    return (
        struct.pack(">I", len(payload))
        + chunk_type
        + payload
        + struct.pack(">I", checksum)
    )


def _collect_chunks(data: bytes) -> dict[bytes, bytes]:
    """Return the payload per chunk type; split chunks (IDAT) are joined."""
    if not data.startswith(PNG_SIGNATURE):
        raise PngError("The file is not a PNG file.")
    payloads: dict[bytes, list[bytes]] = {}
    for chunk_type, payload in _iterate_chunks(data):
        payloads.setdefault(chunk_type, []).append(payload)
    return {chunk_type: b"".join(parts) for chunk_type, parts in payloads.items()}


def _iterate_chunks(data: bytes) -> Iterator[tuple[bytes, bytes]]:
    position = len(PNG_SIGNATURE)
    chunk_type = b""
    while chunk_type != b"IEND":
        if position + 12 > len(data):
            raise PngError("The PNG file is incomplete.")
        length, chunk_type = struct.unpack_from(">I4s", data, position)
        payload_end = position + 8 + length
        if payload_end + 4 > len(data):
            raise PngError("The PNG file is incomplete.")
        payload = data[position + 8 : payload_end]
        (checksum,) = struct.unpack_from(">I", data, payload_end)
        if checksum != zlib.crc32(chunk_type + payload):
            raise PngError("The PNG file is damaged (wrong checksum).")
        yield chunk_type, payload
        position = payload_end + 4


def _parse_header(payload: bytes) -> _Header:
    if len(payload) != 13:
        raise PngError("The PNG file has no valid header.")
    width, height, bit_depth, color_type, _, _, interlace = struct.unpack(
        ">IIBBBBB", payload
    )
    if width == 0 or height == 0:
        raise PngError("The PNG file has no valid image size.")
    if bit_depth not in BIT_DEPTHS_BY_COLOR_TYPE.get(color_type, ()):
        raise PngError("The PNG file uses an invalid color format.")
    if interlace:
        raise PngError("Interlaced PNG files are not supported.")
    return _Header(width, height, bit_depth, color_type)


def _decompress(compressed: bytes, header: _Header) -> bytes:
    expected_size = (header.bytes_per_row + 1) * header.height
    try:
        raw = zlib.decompressobj().decompress(compressed, expected_size)
    except zlib.error as error:
        raise PngError("The image data of the PNG file is damaged.") from error
    if len(raw) != expected_size:
        raise PngError("The image data of the PNG file is incomplete.")
    return raw


def _unfilter_rows(raw: bytes, header: _Header) -> list[bytes]:
    stride = header.bytes_per_row + 1
    previous = bytes(header.bytes_per_row)
    rows = []
    for start in range(0, len(raw), stride):
        filtered = raw[start + 1 : start + stride]
        previous = _unfilter_row(
            raw[start], filtered, previous, header.filter_distance
        )
        rows.append(previous)
    return rows


def _unfilter_row(
    filter_type: int, filtered: bytes, previous: bytes, distance: int
) -> bytes:
    if filter_type == FILTER_NONE:
        return filtered
    if filter_type == FILTER_SUB:
        return _unfilter_sub(filtered, distance)
    if filter_type == FILTER_UP:
        return bytes([(x + up) & 255 for x, up in zip(filtered, previous)])
    if filter_type == FILTER_AVERAGE:
        return _unfilter_average(filtered, previous, distance)
    if filter_type == FILTER_PAETH:
        return _unfilter_paeth(filtered, previous, distance)
    raise PngError("The PNG file uses an unknown row filter.")


def _unfilter_sub(filtered: bytes, distance: int) -> bytes:
    row = bytearray(len(filtered))
    for offset in range(distance):
        sums = accumulate(filtered[offset::distance])
        row[offset::distance] = bytes([total & 255 for total in sums])
    return bytes(row)


def _unfilter_average(filtered: bytes, previous: bytes, distance: int) -> bytes:
    row = bytearray(distance) + filtered
    for index, up in enumerate(previous):
        average = (row[index] + up) >> 1
        row[index + distance] = (row[index + distance] + average) & 255
    return bytes(row[distance:])


def _unfilter_paeth(filtered: bytes, previous: bytes, distance: int) -> bytes:
    row = bytearray(distance) + filtered
    shifted_previous = bytes(distance) + previous
    # This is the hot loop of the decoder, so the predictor is inlined.
    for index, (up, up_left) in enumerate(zip(previous, shifted_previous)):
        left = row[index]
        distance_left = abs(up - up_left)
        distance_up = abs(left - up_left)
        distance_up_left = abs(left + up - 2 * up_left)
        if distance_left <= distance_up and distance_left <= distance_up_left:
            predictor = left
        elif distance_up <= distance_up_left:
            predictor = up
        else:
            predictor = up_left
        row[index + distance] = (row[index + distance] + predictor) & 255
    return bytes(row[distance:])


def _unpack_samples(rows: list[bytes], header: _Header) -> bytes:
    """Return one byte per sample; 16-bit samples keep only their high byte.

    Samples of less than 8 bits are not scaled, as they may be palette indices.
    """
    if header.bit_depth == 8:
        return b"".join(rows)
    if header.bit_depth == 16:
        return b"".join(rows)[::2]
    return b"".join(
        _unpack_small_samples(row, header.bit_depth)[: header.width] for row in rows
    )


def _unpack_small_samples(row: bytes, bit_depth: int) -> bytes:
    mask = (1 << bit_depth) - 1
    shifts = range(8 - bit_depth, -1, -bit_depth)
    return bytes([(byte >> shift) & mask for byte in row for shift in shifts])


def _samples_to_rgba(
    samples: bytes, header: _Header, palette: bytes, transparency: bytes | None
) -> bytes:
    if header.color_type == TRUECOLOR_ALPHA:
        return samples
    if header.color_type == INDEXED:
        return _indexed_to_rgba(samples, palette, transparency or b"")

    if header.color_type == TRUECOLOR:
        red, green, blue = samples[::3], samples[1::3], samples[2::3]
        alpha = _alpha_from_color_key((red, green, blue), header, transparency)
    elif header.color_type == GRAYSCALE_ALPHA:
        red = green = blue = samples[::2]
        alpha = samples[1::2]
    else:
        alpha = _alpha_from_color_key((samples,), header, transparency)
        red = green = blue = _scale_to_8_bit(samples, header.bit_depth)
    return _interleave(red, green, blue, alpha)


def _indexed_to_rgba(samples: bytes, palette: bytes, alphas: bytes) -> bytes:
    color_count = len(palette) // 3
    if max(samples) >= color_count:
        raise PngError("The color palette of the PNG file is incomplete.")
    padded_alphas = alphas.ljust(color_count, b"\xff")
    colors = [
        palette[3 * index : 3 * index + 3] + padded_alphas[index : index + 1]
        for index in range(color_count)
    ]
    return b"".join([colors[index] for index in samples])


def _alpha_from_color_key(
    channels: tuple[bytes, ...], header: _Header, transparency: bytes | None
) -> bytes:
    """Make pixels transparent that match the single color given in tRNS."""
    pixel_count = header.width * header.height
    if transparency is None:
        return b"\xff" * pixel_count
    if len(transparency) != 2 * len(channels):
        raise PngError("The transparency data of the PNG file is invalid.")
    color_key = struct.unpack(f">{len(channels)}H", transparency)
    if header.bit_depth == 16:
        color_key = tuple(sample >> 8 for sample in color_key)
    return bytes([0 if pixel == color_key else 255 for pixel in zip(*channels)])


def _scale_to_8_bit(samples: bytes, bit_depth: int) -> bytes:
    if bit_depth >= 8:
        return samples
    factor = 255 // ((1 << bit_depth) - 1)
    return bytes([sample * factor for sample in samples])


def _interleave(red: bytes, green: bytes, blue: bytes, alpha: bytes) -> bytes:
    rgba = bytearray(len(red) * BYTES_PER_PIXEL)
    for offset, channel in enumerate((red, green, blue, alpha)):
        rgba[offset::BYTES_PER_PIXEL] = channel
    return bytes(rgba)
