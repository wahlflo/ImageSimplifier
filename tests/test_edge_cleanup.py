import unittest

from image_simplifier.edge_cleanup import sharpen_edges

COLOR_BY_SYMBOL = {
    ".": None,
    "K": (0, 0, 0),
    "W": (255, 255, 255),
    "g": (100, 100, 100),
    "G": (170, 170, 170),
    "R": (255, 0, 0),
}
SYMBOLS = "".join(COLOR_BY_SYMBOL)
PALETTE = list(COLOR_BY_SYMBOL.values())


def sharpen(rows: list[str], reach: int = 2) -> list[str]:
    width = len(rows[0])
    labels = [SYMBOLS.index(symbol) for row in rows for symbol in row]
    result = sharpen_edges(
        labels, width, PALETTE, lambda position: PALETTE[labels[position]], reach
    )
    text = "".join(SYMBOLS[label] for label in result)
    return [text[start : start + width] for start in range(0, len(text), width)]


class SharpenEdgesTest(unittest.TestCase):
    def test_seam_joins_the_more_similar_side(self) -> None:
        self.assertEqual(sharpen(["KKKgWWW"]), ["KKKKWWW"])
        self.assertEqual(sharpen(["KKKGWWW"]), ["KKKWWWW"])

    def test_seam_of_several_colors(self) -> None:
        self.assertEqual(sharpen(["KKKgGWWW"]), ["KKKKWWWW"])

    def test_vertical_seam(self) -> None:
        self.assertEqual(sharpen(["K", "K", "g", "W", "W"]), ["K", "K", "K", "W", "W"])

    def test_direct_edge_is_kept(self) -> None:
        self.assertEqual(sharpen(["KKKWWW"]), ["KKKWWW"])

    def test_thin_outline_is_kept(self) -> None:
        self.assertEqual(sharpen(["WWWKWWW"]), ["WWWKWWW"])
        self.assertEqual(sharpen(["GGGKWWW"]), ["GGGKWWW"])

    def test_line_of_another_color_is_kept(self) -> None:
        self.assertEqual(sharpen(["KKKRWWW"]), ["KKKRWWW"])

    def test_wide_area_is_kept(self) -> None:
        self.assertEqual(sharpen(["KKKggggWWW"]), ["KKKggggWWW"])

    def test_transparency_is_kept(self) -> None:
        self.assertEqual(sharpen(["...gWW", "KKK.WW"]), ["...gWW", "KKK.WW"])

    def test_reach_of_zero_changes_nothing(self) -> None:
        self.assertEqual(sharpen(["KKKgWWW"], reach=0), ["KKKgWWW"])

    def test_rows_do_not_wrap_around(self) -> None:
        self.assertEqual(sharpen(["KKKg", "WWWW"], reach=1), ["KKKg", "WWWW"])


if __name__ == "__main__":
    unittest.main()
