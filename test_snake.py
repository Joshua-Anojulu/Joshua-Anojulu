"""Run with: python3 -m unittest"""

import io
import json
import math
import random
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import snake


def year(share, seed=7):
    dice = random.Random(seed)
    return [[dice.randint(1, 4) if dice.random() < share else 0 for _ in range(7)] for _ in range(53)]


YEARS = {"nothing": year(0), "quiet": year(0.04), "usual": year(0.3), "busy": year(0.7), "every day": year(1)}


class SnakeTest(unittest.TestCase):
    def test_it_eats_every_active_day_and_leaves(self):
        for name, weeks in YEARS.items():
            with self.subTest(name):
                route = snake.best_route(weeks)
                self.assertLessEqual(set(snake.active_days(weeks)), set(route))
                self.assertGreater(route[-1][0], len(weeks))
                self.assertEqual({sum(map(abs, snake.step(a, b))) for a, b in zip(route, route[1:])}, {1})

    def test_it_never_runs_into_itself(self):
        for seed in range(12):
            weeks = year(seed / 11, seed)
            food, grow, length = snake.active_days(weeks), snake.growth(weeks), snake.FIRST_LENGTH
            route = snake.best_route(weeks)
            for i, cell in enumerate(route):
                self.assertNotIn(cell, route[max(0, i - math.ceil(length)):i], f"seed {seed}, cell {i}")
                if cell in food:
                    length += grow[food.pop(cell)]

    def test_it_grows_with_every_day_but_not_for_ever(self):
        for name, weeks in YEARS.items():
            with self.subTest(name):
                lengths = [length for _, length in snake.Plan(weeks).length.points]
                self.assertEqual(lengths, sorted(lengths))
                self.assertLessEqual(lengths[-1], snake.LAST_LENGTH * snake.PITCH + 0.01)

    def test_every_animation_is_sound(self):
        for name, weeks in YEARS.items():
            plan = snake.Plan(weeks)
            for look in snake.THEMES.values():
                with self.subTest(name):
                    picture = snake.draw(weeks, plan, look)
                    self.assertLess(len(picture), 900_000)
                    for part in ET.fromstring(picture).iter():
                        if "keyTimes" not in part.attrib:
                            continue
                        times = [float(t) for t in part.get("keyTimes").split(";")]
                        values = (part.get("keyPoints") or part.get("values")).split(";")
                        self.assertEqual(len(times), len(values))
                        self.assertEqual((times[0], times[-1]), (0, 1))
                        self.assertEqual(times, sorted(times))

    def test_it_reads_the_year_from_github(self):
        days = [{"weekday": 5, "contributionLevel": "NONE"}, {"weekday": 6, "contributionLevel": "FOURTH_QUARTILE"}]
        answer = {"data": {"user": {"contributionsCollection": {"contributionCalendar": {
            "weeks": [{"contributionDays": days}]}}}}}
        with mock.patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(answer).encode())):
            self.assertEqual(snake.fetch_year("someone", "token"), [[None] * 5 + [0, 4]])


if __name__ == "__main__":
    unittest.main()
