import re
import unittest
from pathlib import Path

import header

IMG = Path(__file__).parent / "img"


def numbers(text):
    return [float(x) for x in re.findall(r"-?\d*\.?\d+", text)]


class HeaderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shapes = header.all_shapes()

    def test_every_shape_of_a_line_has_the_same_commands(self):
        """Otherwise a browser jumps from shape to shape instead of moving."""
        for (_, points), line in zip(header.LINES, self.shapes):
            self.assertEqual(len(line), header.SHAPES)
            for shape in line:
                self.assertEqual(re.sub(r"-?\d+", "", shape).replace(" ", ""), "Mlz")
                self.assertEqual(len(numbers(shape)), 2 * points)

    def test_no_point_jumps(self):
        """A wrong square root would throw half of a line to the other side."""
        for line in self.shapes:
            corners = []
            for shape in line:
                steps, x, y, places = numbers(shape), 0, 0, []
                for dx, dy in zip(steps[::2], steps[1::2]):
                    x, y = x + dx, y + dy
                    places.append((x / 10, y / 10))
                corners.append(places)
            for now, after in zip(corners, corners[1:] + corners[:1]):
                far = max(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(now, after))
                self.assertLess(far, 90)  # pixels, of 1280

    def test_the_round_ends_where_it_began(self):
        text = (IMG / "header-dark.svg").read_text(encoding="utf-8")
        rounds = re.findall(r'attributeName="d"[^>]* values="([^"]*)"', text)
        self.assertEqual(len(rounds), len(header.LINES))
        for values in rounds:
            shapes = values.split(";")
            self.assertEqual(len(shapes), header.SHAPES + 1)
            self.assertEqual(shapes[0], shapes[-1])

    def test_the_still_picture_stands_still(self):
        self.assertNotIn("<animate", (IMG / "header-still.svg").read_text(encoding="utf-8"))

    def test_the_pictures_are_the_ones_it_draws(self):
        """To a tenth of a pixel or two, because computers round the last digit differently."""
        drawn = {name: header.draw(theme, self.shapes) for name, theme in header.THEMES.items()}
        drawn["header-still.svg"] = header.draw(header.THEMES["header-dark.svg"], self.shapes, still=True)
        for name, text in drawn.items():
            kept, new = numbers((IMG / name).read_text(encoding="utf-8")), numbers(text)
            self.assertEqual(len(kept), len(new), name)
            self.assertLessEqual(max(abs(a - b) for a, b in zip(kept, new)), 2, name)


if __name__ == "__main__":
    unittest.main()
