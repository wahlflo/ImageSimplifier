import unittest

from image_simplifier.color_space import rgb_to_lab


class RgbToLabTest(unittest.TestCase):
    def test_known_colors(self) -> None:
        expected_by_color = {
            (0, 0, 0): (0.0, 0.0, 0.0),
            (255, 255, 255): (100.0, 0.0, 0.0),
            (255, 0, 0): (53.24, 80.09, 67.20),
            (0, 0, 255): (32.30, 79.19, -107.86),
        }
        for color, expected in expected_by_color.items():
            with self.subTest(color=color):
                for actual, value in zip(rgb_to_lab(color), expected, strict=True):
                    self.assertAlmostEqual(actual, value, delta=0.05)


if __name__ == "__main__":
    unittest.main()
