import unittest

from image_simplifier.speck_cleanup import absorb_specks

SYMBOLS = ".abc"
PALETTE = [None, (0, 0, 0), (100, 100, 100), (200, 200, 200)]


def absorb(rows: list[str], min_size: int) -> list[str]:
    width = len(rows[0])
    labels = [SYMBOLS.index(symbol) for row in rows for symbol in row]
    result = absorb_specks(labels, width, PALETTE, min_size)
    text = "".join(SYMBOLS[label] for label in result)
    return [text[start : start + width] for start in range(0, len(text), width)]


class AbsorbSpecksTest(unittest.TestCase):
    def test_speck_joins_the_surrounding_area(self) -> None:
        self.assertEqual(absorb(["aaaa", "abba", "aaaa"], 3), ["aaaa"] * 3)

    def test_region_of_minimum_size_is_kept(self) -> None:
        rows = ["aaaa", "abba", "aaaa"]
        self.assertEqual(absorb(rows, 2), rows)

    def test_size_counts_the_whole_connected_region(self) -> None:
        rows = ["babaa", "babaa", "bbbaa", "aaaaa"]
        self.assertEqual(absorb(rows, 3), ["bbbaa", "bbbaa", "bbbaa", "aaaaa"])

    def test_speck_joins_the_neighbor_with_the_longest_border(self) -> None:
        rows = ["aaabbb", "aaacbb", "aaabbb"]
        self.assertEqual(absorb(rows, 2), ["aaabbb"] * 3)

    def test_adjacent_specks_join_the_surrounding_area(self) -> None:
        rows = ["aaaaa", "abbca", "aaaaa"]
        self.assertEqual(absorb(rows, 4), ["aaaaa"] * 3)

    def test_silhouette_is_kept(self) -> None:
        rows = [".....", ".b.aa", "...a.", "aaaaa"]
        self.assertEqual(absorb(rows, 3), rows)

    def test_minimum_size_of_zero_changes_nothing(self) -> None:
        self.assertEqual(absorb(["aba"], 0), ["aba"])


if __name__ == "__main__":
    unittest.main()
