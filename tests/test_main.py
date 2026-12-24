import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from image_simplifier.__main__ import main
from image_simplifier.png_codec import decode_png, encode_png
from tests.image_factory import image_from_rows

COLORS = {"a": (200, 0, 0, 255), "b": (206, 4, 4, 255)}


class ConvertFileTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name) / "picture.png"
        self.source.write_bytes(encode_png(image_from_rows(["aab"], COLORS)))

    def run_main(self, *arguments: object) -> int:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return main([str(argument) for argument in arguments])

    def test_default_target(self) -> None:
        original = self.source.read_bytes()
        self.assertEqual(self.run_main(self.source), 0)
        target = self.source.with_name("picture_simplified.png")
        expected = image_from_rows(["aaa"], COLORS)
        self.assertEqual(decode_png(target.read_bytes()), expected)
        self.assertEqual(self.source.read_bytes(), original)

    def test_explicit_target_and_tolerance(self) -> None:
        target = self.source.with_name("other.png")
        options = ("--tolerance", 1, "--min-region-size", 0)
        self.assertEqual(self.run_main(self.source, target, *options), 0)
        expected = image_from_rows(["aab"], COLORS)
        self.assertEqual(decode_png(target.read_bytes()), expected)

    def test_missing_file(self) -> None:
        self.assertEqual(self.run_main(self.source.with_name("missing.png")), 1)


if __name__ == "__main__":
    unittest.main()
