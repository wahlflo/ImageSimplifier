import unittest

from image_simplifier.simplifier import SimplifierSettings, simplify
from tests.image_factory import image_from_rows

COLORS = {
    ".": (0, 0, 0, 0),
    "D": (10, 20, 90, 255),  # dark blue
    "d": (16, 26, 98, 255),  # similar dark blue
    "m": (60, 90, 160, 255),  # mixture of dark and light blue
    "L": (120, 170, 240, 255),  # light blue
    "s": (10, 20, 90, 40),  # mostly transparent dark blue
    "S": (10, 20, 90, 200),  # mostly opaque dark blue
}


class SimplifyTest(unittest.TestCase):
    def assert_simplified(
        self, rows: list[str], expected: list[str], **settings: float
    ) -> None:
        # The test images are so small that every area would count as a speck.
        settings.setdefault("min_region_size", 0)
        result = simplify(
            image_from_rows(rows, COLORS), SimplifierSettings(**settings)
        )
        self.assertEqual(result.render(), image_from_rows(expected, COLORS))

    def test_similar_colors_are_merged_and_edges_kept(self) -> None:
        self.assert_simplified(["DDdDLLLL", "DdDDLLLL"], ["DDDDLLLL", "DDDDLLLL"])

    def test_blurry_edge_becomes_sharp(self) -> None:
        self.assert_simplified(["DDDDmLLLL"], ["DDDDDLLLL"])

    def test_blurry_edge_is_kept_on_request(self) -> None:
        self.assert_simplified(["DDDDmLLLL"], ["DDDDmLLLL"], edge_reach=0)

    def test_specks_are_removed_on_request(self) -> None:
        rows = ["DDDDD", "DDLDD", "DDDDD"]
        self.assert_simplified(rows, rows)
        self.assert_simplified(rows, ["DDDDD"] * 3, min_region_size=2)

    def test_partial_transparency_is_resolved(self) -> None:
        self.assert_simplified([".sSDD"], ["..DDD"])
        self.assert_simplified([".sSDD"], [".DDDD"], alpha_threshold=30)

    def test_fully_transparent_image(self) -> None:
        result = simplify(image_from_rows(["..", ".."], COLORS), SimplifierSettings())
        self.assertEqual(result.color_count, 0)
        self.assertEqual(result.render().rgba, bytes(16))

    def test_removed_seam_colors_are_not_counted(self) -> None:
        image = image_from_rows(["DDDDmLLLL"], COLORS)
        settings = SimplifierSettings(min_region_size=0)
        self.assertEqual(simplify(image, settings).color_count, 2)

    def test_render_with_substitute_palette(self) -> None:
        result = simplify(image_from_rows(["DD."], COLORS), SimplifierSettings())
        rendered = result.render([None, (1, 2, 3)])
        self.assertEqual(rendered.rgba, bytes([1, 2, 3, 255] * 2 + [0] * 4))


class SimplifierSettingsTest(unittest.TestCase):
    def test_values_out_of_range_are_rejected(self) -> None:
        invalid_settings = (
            {"tolerance": 0},
            {"tolerance": float("nan")},
            {"edge_reach": -1},
            {"min_region_size": -1},
            {"alpha_threshold": 0},
            {"alpha_threshold": 256},
        )
        for settings in invalid_settings:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                SimplifierSettings(**settings)


if __name__ == "__main__":
    unittest.main()
