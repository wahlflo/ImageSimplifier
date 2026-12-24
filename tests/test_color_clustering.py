import random
import unittest
from math import dist

from image_simplifier.color_clustering import cluster_colors
from image_simplifier.color_space import rgb_to_lab

DARK_BLUE = (10, 20, 90)
SIMILAR_DARK_BLUE = (16, 26, 98)
LIGHT_BLUE = (120, 170, 240)
BLACK = (0, 0, 0)


class ClusterColorsTest(unittest.TestCase):
    def test_similar_colors_take_the_most_frequent_color(self) -> None:
        clusters = cluster_colors({SIMILAR_DARK_BLUE: 5, DARK_BLUE: 100}, 12)
        self.assertEqual(clusters.centers, [DARK_BLUE])
        self.assertEqual(clusters.index_by_color[SIMILAR_DARK_BLUE], 0)

    def test_different_colors_stay_separate(self) -> None:
        clusters = cluster_colors({DARK_BLUE: 3, LIGHT_BLUE: 2, BLACK: 1}, 12)
        self.assertEqual(clusters.centers, [DARK_BLUE, LIGHT_BLUE, BLACK])

    def test_higher_tolerance_merges_more(self) -> None:
        grays = {(value, value, value): 1 for value in range(256)}
        counts = [
            len(cluster_colors(grays, tolerance).centers) for tolerance in (2, 10, 40)
        ]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertGreater(counts[0], counts[-1])

    def test_colors_are_assigned_to_the_nearest_center(self) -> None:
        generator = random.Random(1)
        colors = {
            tuple(generator.randrange(0, 256, 4) for _ in range(3)): 1
            for _ in range(500)
        }
        tolerance = 15
        clusters = cluster_colors(colors, tolerance)
        centers = [rgb_to_lab(center) for center in clusters.centers]
        for color, index in clusters.index_by_color.items():
            distances = [dist(rgb_to_lab(color), center) for center in centers]
            self.assertEqual(distances[index], min(distances))
            self.assertLessEqual(distances[index], tolerance)

    def test_no_colors(self) -> None:
        self.assertEqual(cluster_colors({}, 12).centers, [])

    def test_tolerance_must_be_positive(self) -> None:
        with self.assertRaises(ValueError):
            cluster_colors({BLACK: 1}, 0)


if __name__ == "__main__":
    unittest.main()
