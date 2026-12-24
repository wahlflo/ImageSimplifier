import unittest

from image_simplifier.random_palette import create_random_palette


class CreateRandomPaletteTest(unittest.TestCase):
    def test_first_entry_is_transparent(self) -> None:
        self.assertEqual(create_random_palette(0, seed=1), [None])

    def test_colors_are_distinct(self) -> None:
        palette = create_random_palette(50, seed=1)
        self.assertEqual(len(palette), 51)
        self.assertEqual(len(set(palette)), 51)

    def test_seed_determines_the_colors(self) -> None:
        self.assertEqual(create_random_palette(5, 1), create_random_palette(5, 1))
        self.assertNotEqual(create_random_palette(5, 1), create_random_palette(5, 2))


if __name__ == "__main__":
    unittest.main()
