import struct
import unittest
import zlib

from image_simplifier.png_codec import (
    PNG_SIGNATURE,
    PngError,
    decode_png,
    encode_png,
)
from image_simplifier.raster_image import RasterImage


def build_chunk(chunk_type: bytes, payload: bytes) -> bytes:
    checksum = struct.pack(">I", zlib.crc32(chunk_type + payload))
    return struct.pack(">I", len(payload)) + chunk_type + payload + checksum


def build_png(
    width: int,
    height: int,
    bit_depth: int,
    color_type: int,
    raw: bytes,
    extra_chunks: bytes = b"",
    interlace: int = 0,
) -> bytes:
    header = struct.pack(
        ">IIBBBBB", width, height, bit_depth, color_type, 0, 0, interlace
    )
    return (
        PNG_SIGNATURE
        + build_chunk(b"IHDR", header)
        + extra_chunks
        + build_chunk(b"IDAT", zlib.compress(raw))
        + build_chunk(b"IEND", b"")
    )


class RoundTripTest(unittest.TestCase):
    def test_decoding_an_encoded_image_restores_it(self) -> None:
        image = RasterImage(3, 2, bytes(range(24)))
        self.assertEqual(decode_png(encode_png(image)), image)


class RowFilterTest(unittest.TestCase):
    """Each second row is filtered; the first is [10, 20, 30] in grayscale."""

    def assert_second_row(self, filter_type: int, filtered: list[int]) -> None:
        raw = bytes([0, 10, 20, 30, filter_type, *filtered])
        image = decode_png(build_png(3, 2, 8, 0, raw))
        self.assertEqual(list(image.rgba[12::4]), [50, 45, 200])

    def test_none(self) -> None:
        self.assert_second_row(0, [50, 45, 200])

    def test_sub(self) -> None:
        self.assert_second_row(1, [50, 251, 155])

    def test_up(self) -> None:
        self.assert_second_row(2, [40, 25, 170])

    def test_average(self) -> None:
        self.assert_second_row(3, [45, 10, 163])

    def test_paeth(self) -> None:
        self.assert_second_row(4, [40, 251, 155])

    def test_unknown_filter_is_rejected(self) -> None:
        with self.assertRaises(PngError):
            decode_png(build_png(1, 1, 8, 0, bytes([5, 0])))


class ColorTypeTest(unittest.TestCase):
    def test_truecolor_is_opaque(self) -> None:
        image = decode_png(build_png(1, 1, 8, 2, bytes([0, 1, 2, 3])))
        self.assertEqual(image.rgba, bytes([1, 2, 3, 255]))

    def test_truecolor_with_transparent_color(self) -> None:
        raw = bytes([0, 1, 2, 3, 4, 5, 6])
        key = build_chunk(b"tRNS", struct.pack(">3H", 4, 5, 6))
        image = decode_png(build_png(2, 1, 8, 2, raw, key))
        self.assertEqual(image.rgba, bytes([1, 2, 3, 255, 4, 5, 6, 0]))

    def test_palette_with_transparency(self) -> None:
        extra_chunks = build_chunk(b"PLTE", bytes([1, 2, 3, 4, 5, 6]))
        extra_chunks += build_chunk(b"tRNS", bytes([7]))
        # Three 1-bit pixels: 0, 1, 0
        image = decode_png(build_png(3, 1, 1, 3, bytes([0, 0b01000000]), extra_chunks))
        self.assertEqual(image.rgba, bytes([1, 2, 3, 7, 4, 5, 6, 255, 1, 2, 3, 7]))

    def test_palette_index_out_of_range_is_rejected(self) -> None:
        palette = build_chunk(b"PLTE", bytes([1, 2, 3]))
        with self.assertRaises(PngError):
            decode_png(build_png(1, 1, 8, 3, bytes([0, 1]), palette))

    def test_grayscale_with_alpha(self) -> None:
        image = decode_png(build_png(1, 1, 8, 4, bytes([0, 9, 77])))
        self.assertEqual(image.rgba, bytes([9, 9, 9, 77]))

    def test_small_grayscale_samples_are_scaled(self) -> None:
        image = decode_png(build_png(2, 1, 4, 0, bytes([0, 0xF3])))
        self.assertEqual(image.rgba, bytes([255, 255, 255, 255, 51, 51, 51, 255]))

    def test_16_bit_samples_are_reduced(self) -> None:
        raw = b"\0" + struct.pack(">4H", 0x1234, 0x5678, 0x9ABC, 0xDEF0)
        image = decode_png(build_png(1, 1, 16, 6, raw))
        self.assertEqual(image.rgba, bytes([0x12, 0x56, 0x9A, 0xDE]))


class InvalidFileTest(unittest.TestCase):
    def setUp(self) -> None:
        self.valid = encode_png(RasterImage(1, 1, bytes(4)))

    def assert_rejected(self, data: bytes) -> None:
        with self.assertRaises(PngError):
            decode_png(data)

    def test_other_file_type(self) -> None:
        self.assert_rejected(b"RIFF....WEBP")

    def test_every_truncation(self) -> None:
        for length in range(len(self.valid)):
            with self.subTest(length=length):
                self.assert_rejected(self.valid[:length])

    def test_wrong_checksum(self) -> None:
        self.assert_rejected(self.valid[:-1] + b"\0")

    def test_missing_pixel_data(self) -> None:
        self.assert_rejected(build_png(2, 2, 8, 0, bytes(3)))

    def test_invalid_bit_depth(self) -> None:
        self.assert_rejected(build_png(1, 1, 3, 0, bytes(2)))

    def test_interlacing(self) -> None:
        self.assert_rejected(build_png(1, 1, 8, 0, bytes(2), interlace=1))


if __name__ == "__main__":
    unittest.main()
