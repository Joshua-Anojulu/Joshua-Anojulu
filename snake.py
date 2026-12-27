"""Draws a snake that eats a year of GitHub activity, as an animated SVG.

    GITHUB_TOKEN=... python3 snake.py Joshua-Anojulu dist

It takes two bites out of every active day, swallows, and grows. Busier days
make it grow more. Needs only Python's standard library.

The idea of a snake eating the graph comes from https://github.com/Platane/snk.
None of its code is used here.
"""

import bisect
import heapq
import json
import math
import os
import sys
import urllib.request

PITCH = 16  # pixels from one day to the next
SQUARE = 12  # pixels a day is wide
TURN = PITCH / 2  # radius of a corner, so that a corner fits in one cell
FIRST_LENGTH = 3.2  # in cells
LAST_LENGTH = 28  # the most it grows to, however busy the year was
FAST, SLOW = 235, 110  # pixels a second across empty weeks, and close to food

THEMES = {
    "snake.svg": dict(
        empty="#eff2f5", days=["#aceebb", "#4ac26b", "#2da44e", "#116329"],
        body="#3f87c5", edge="#1c4b75", mark="#ffd43b"),
    "snake-dark.svg": dict(
        empty="#151b23", days=["#033a16", "#196c2e", "#2ea043", "#56d364"],
        body="#4b8fcb", edge="#143050", mark="#ffd43b"),
}


# ------------------------------------------------------------------ the year

QUERY = """query($user: String!) { user(login: $user) { contributionsCollection {
  contributionCalendar { weeks { contributionDays { weekday contributionLevel } } } } } }"""
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]


def fetch_year(user, token):
    """Weeks of seven days. A day is 0 (nothing) to 4 (busiest), None outside the year."""
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"user": user}}).encode(),
        {"Authorization": f"Bearer {token}", "User-Agent": "profile-snake"},
    )
    with urllib.request.urlopen(request, timeout=30) as reply:
        answer = json.load(reply)
    if answer.get("errors") or not answer["data"]["user"]:
        raise SystemExit(f"GitHub gave no activity for {user}: {answer.get('errors')}")
    calendar = answer["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = []
    for week in calendar["weeks"]:
        days = [None] * 7
        for day in week["contributionDays"]:
            days[day["weekday"]] = LEVELS.index(day["contributionLevel"])
        weeks.append(days)
    return weeks


def active_days(weeks):
    return {(x, y): level for x, week in enumerate(weeks) for y, level in enumerate(week) if level}


def growth(weeks):
    """How many cells longer a day of each level makes it."""
    weight = {level: 1 + 0.35 * (level - 1) for level in (1, 2, 3, 4)}
    total = sum(weight[level] for level in active_days(weeks).values())
    unit = min(0.9, (LAST_LENGTH - FIRST_LENGTH) / total) if total else 0
    return {level: unit * weight[level] for level in weight}


# ------------------------------------------------------------------ the way round

def step(a, b):
    return b[0] - a[0], b[1] - a[1]


def find_way(start, heading, goals, body, length, wide):
    """The cheapest way to one of the goals, with few turns, never through its own body.

    `goals` is {cell: extra cost}. This is Dijkstra's algorithm with one twist: a cell
    under the body is closed only until the tail has left it. None if there is no way.
    """
    free_after = {}
    for behind, cell in enumerate(reversed(body)):
        if behind > length + 1:
            break
        free_after.setdefault(cell, math.ceil(length) - behind + 2)
    came_from, best = {}, (math.inf, None)
    queue = [(0.0, 0, start, heading, None)]
    while queue and queue[0][0] < best[0]:
        cost, steps, cell, way, before = heapq.heappop(queue)
        if (cell, way) in came_from:
            continue
        came_from[cell, way] = before
        if cell in goals:
            best = min(best, (cost + goals[cell], (cell, way)))
        for turn in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            there = cell[0] + turn[0], cell[1] + turn[1]
            if turn == (-way[0], -way[1]) or (there, turn) in came_from:
                continue
            if not (-1 <= there[0] <= wide and -1 <= there[1] <= 7):
                continue
            if steps + 1 >= free_after.get(there, 0):
                price = 1 if turn == way else 1.35
                heapq.heappush(queue, (cost + price, steps + 1, there, turn, (cell, way)))
    if not best[1]:
        return None
    cells, at = [], best[1]
    while came_from[at]:
        cells.append(at[0])
        at = came_from[at]
    return cells[::-1]


def plan_route(weeks, order):
    """The cells it passes, from outside the picture on the left to outside on the right.

    It always goes for the nearest food. A higher `order` makes it care more about
    eating the year from its first week to its last. None if it shuts itself in.
    """
    left, grow, wide = active_days(weeks), growth(weeks), len(weeks)
    row = min(left, key=lambda day: (day[0], abs(day[1] - 3)))[1] if left else 3
    length = FIRST_LENGTH
    route = [(x, row) for x in range(-3 - math.ceil(FIRST_LENGTH), 0)]

    def go(goals):
        nonlocal length
        cells = find_way(route[-1], step(route[-2], route[-1]), goals, route, length, wide)
        for cell in cells or []:
            route.append(cell)
            if cell in left:
                length += grow[left.pop(cell)]
        return bool(cells)

    while left:
        oldest = min(x for x, _ in left)
        if not go({day: order * (day[0] - oldest) for day in left}):
            return None
    doors = {(wide, y): 0 for y in range(-1, 8)}
    if route[-1] not in doors and not go(doors):
        return None
    x, y = route[-1]
    return route + [(x + i, y) for i in range(1, math.ceil(length) + 5)]


def best_route(weeks):
    routes = [plan_route(weeks, order / 5) for order in range(11)]
    routes = [route for route in routes if route]
    if not routes:
        raise SystemExit("The snake found no way round this year")
    return min(routes, key=len)


# ------------------------------------------------------------------ numbers and curves

def n(value, digits=2):
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


class Curve:
    """A value that moves in straight lines from one (time, value) to the next."""

    def __init__(self, points):
        self.points = points
        self.moments = [t for t, _ in points]

    def at(self, t):
        i = bisect.bisect_right(self.moments, t)
        if i == 0:
            return self.points[0][1]
        if i == len(self.points):
            return self.points[-1][1]
        (t0, v0), (t1, v1) = self.points[i - 1], self.points[i]
        return v0 + (v1 - v0) * (t - t0) / (t1 - t0)

    def between(self, start, end):
        return [start, *(t for t in self.moments if start < t < end), end]


def draw_path(route):
    """The way as an SVG path, and the distance at which each of its cells begins."""
    def border(a, b):
        return f"{n((a[0] + b[0]) * PITCH / 2 + SQUARE / 2)} {n((a[1] + b[1]) * PITCH / 2 + SQUARE / 2)}"

    def beyond(a, b):
        return 2 * a[0] - b[0], 2 * a[1] - b[1]

    cells = [beyond(route[0], route[1]), *route, beyond(route[-1], route[-2])]
    path, begins, distance, straight = ["M" + border(*cells[:2])], [], 0.0, False
    for before, cell, after in zip(cells, cells[1:], cells[2:]):
        begins.append(distance)
        came, goes = step(before, cell), step(cell, after)
        if came == goes:
            if straight:
                path.pop()
            path.append("L" + border(cell, after))
            distance += PITCH
        else:
            clockwise = came[0] * goes[1] - came[1] * goes[0] > 0
            path.append(f"A{n(TURN)} {n(TURN)} 0 0 {int(clockwise)} {border(cell, after)}")
            distance += math.pi * TURN / 2
        straight = came == goes
    return "".join(path), begins + [distance]


# ------------------------------------------------------------------ when things happen

class Plan:
    """Where the head is at every moment, when it bites, and how long the body is."""

    def __init__(self, weeks):
        self.route = best_route(weeks)
        self.path, begins = draw_path(self.route)
        self.back, _ = draw_path(self.route[::-1])
        self.way = begins[-1]
        food, grow = active_days(weeks), growth(weeks)
        self.meals = []
        for i, cell in enumerate(self.route):
            if cell in food:
                self.meals.append(dict(cell=cell, level=food.pop(cell), middle=(begins[i] + begins[i + 1]) / 2,
                                       came=step(self.route[i - 1], cell)))
        self.chew = min(0.18, 26 / max(1, len(self.meals)))  # seconds between two bites
        self._move()
        self._digest(grow)

    def _move(self):
        t, s = 0.0, FIRST_LENGTH * PITCH + 16
        head = [(t, s)]

        def go(to, seconds):
            nonlocal t, s
            t, s = t + seconds, to
            head.append((t, s))

        def travel(to):
            gap = to - s
            if gap <= 40:
                return go(to, max(self.chew, gap / SLOW))
            go(s + 12, 12 / (SLOW * 1.3))
            go(to - 16, (gap - 28) / FAST)
            go(to, 16 / SLOW)

        for meal in self.meals:
            travel(meal["middle"] - 11.5)
            meal["bite1"] = t
            go(meal["middle"] - 4, self.chew)
            meal["bite2"] = t
        travel(self.way - 1)
        self.head, self.gone = Curve(head), t

    def _digest(self, grow):
        """A mouthful travels down the body, and when it reaches the tail the snake grows."""
        length, steps = FIRST_LENGTH * PITCH, []
        for meal in self.meals:
            meal["length"] = length
            meal["down"] = meal["bite2"] + 0.35 + length / 520
            gain = grow[meal["level"]] * PITCH
            steps.append((meal["down"] - 0.1, meal["down"] + 0.15, gain))
            length += gain
        moments = sorted({0.0, *(t for a, b, _ in steps for t in (a, b))})
        self.length = Curve([
            (t, FIRST_LENGTH * PITCH + sum(gain * min(1, max(0, (t - a) / (b - a))) for a, b, gain in steps))
            for t in moments])


# ------------------------------------------------------------------ the picture

class Clock:
    """Turns (time, value) points into SVG animations that share one endless loop."""

    def __init__(self, total):
        self.total = total

    def _spread(self, points):
        points = [(min(t, self.total), v) for t, v in points]
        if points[0][0] > 0:
            points.insert(0, (0, points[0][1]))
        if points[-1][0] < self.total:
            points.append((self.total, points[-1][1]))
        times = ";".join(n(t / self.total, 5) for t, _ in points)
        return times, ";".join(v if isinstance(v, str) else n(v) for _, v in points)

    def animate(self, name, points, jump=False):
        return f'<animate attributeName="{name}" {self._rest(points, jump)}/>'

    def transform(self, kind, points, jump=False):
        return f'<animateTransform attributeName="transform" type="{kind}" {self._rest(points, jump)}/>'

    def _rest(self, points, jump):
        times, values = self._spread(points)
        how = 'calcMode="discrete" ' if jump else ""
        return f'values="{values}" keyTimes="{times}" {how}dur="{n(self.total)}s" repeatCount="indefinite"'

    def along(self, points):
        """Moves something along the way. A point is a time and a share of the way."""
        times, values = self._spread([(t, n(min(1, max(0, share)), 5)) for t, share in points])
        return (f'<animateMotion rotate="auto" calcMode="linear" keyPoints="{values}" keyTimes="{times}" '
                f'dur="{n(self.total)}s" repeatCount="indefinite"><mpath href="#way"/></animateMotion>')


ANGLE = {(1, 0): 0, (0, 1): 90, (-1, 0): 180, (0, -1): 270}
WHOLE = "M-3-6H3A3 3 0 0 1 6-3V3A3 3 0 0 1 3 6H-3A3 3 0 0 1-6 3V-3A3 3 0 0 1-3-6Z"
BITTEN = "M1-6H3A3 3 0 0 1 6-3V3A3 3 0 0 1 3 6H1A2 2 0 0 0 1 2A2 2 0 0 0 1-2A2 2 0 0 0 1-6Z"
CRUMBS = "M-3-8h2.6v2.6h-2.6zM3-7h3v3h-3zM6 0h2.2v2.2h-2.2zM2 5h3v3h-3zM-5 5h2.6v2.6h-2.6zM-8-2h2.2v2.2h-2.2z"
# The upper jaw, seen from above, turning about 0 0. The lower one is its mirror image.
JAW = "M-4 .4L-4.4-6.6C-1-11 8.5-11.2 14-8.4C18-6.2 21-3 20 .4Z"
JAW_EDGE = "M-4.4-6.6C-1-11 8.5-11.2 14-8.4C18-6.2 21-3 20 0"
TEETH = "M9.4-.4h3.6l-1.8 4zM13.8-.4h3.4l-1.7 3.6z"
# The body is a stack of lines. The later ones reach further back and are thinner: the tail.
TAIL = [(26, 13.6), (19, 12), (13, 10), (8, 7.8), (4, 5.6), (0, 3.8)]
NECK = 4  # the body starts this far behind the head, so that it never shows in the open mouth


def middle(cell):
    return f"{cell[0] * PITCH + SQUARE // 2} {cell[1] * PITCH + SQUARE // 2}"


def take_turns(events):
    """Shares (start, end, ...) events out among as few drawn things as possible."""
    turns = []
    for event in events:
        free = next((turn for turn in turns if turn[-1][1] < event[0]), None)
        if free:
            free.append(event)
        else:
            turns.append([event])
    return turns


def draw_food(plan, clock, look, wide):
    """Every active day, until it is eaten. All of them grow back for the next round."""
    out, where, angle, colour, seen = [], [], [], [], []
    for meal in plan.meals:
        one, two, green = meal["bite1"], meal["bite2"], look["days"][meal["level"] - 1]
        back = plan.gone + 0.3 + 0.9 * meal["cell"][0] / wide
        whole = clock.animate("opacity", [(0, 1), (one, 1), (one + 0.01, 0), (back, 0), (back + 0.3, 1)])
        out.append(f'<path d="{WHOLE}" transform="translate({middle(meal["cell"])})" fill="{green}">{whole}</path>')
        where.append((one, middle(meal["cell"])))
        angle.append((one, str(ANGLE[meal["came"]])))
        colour.append((one, green))
        seen += [(one, 1), (two, 0)]
    if plan.meals:  # what one bite leaves over: a single shape that moves from day to day
        out.append(f'<g>{clock.transform("translate", where, jump=True)}<g>{clock.transform("rotate", angle, jump=True)}'
                   f'<path d="{BITTEN}" opacity="0">{clock.animate("fill", colour, jump=True)}'
                   f'{clock.animate("opacity", [(0, 0), *seen], jump=True)}</path></g></g>')
    return "".join(out)


def draw_crumbs(plan, clock, look):
    events = [(bite, bite + 0.4, meal) for meal in plan.meals for bite in (meal["bite1"], meal["bite2"])]
    out = []
    for turn in take_turns(events):
        where, colour, size, seen = [], [], [(0, ".5")], [(0, 0)]
        for start, end, meal in turn:
            where.append((start, middle(meal["cell"])))
            colour.append((start, look["days"][meal["level"] - 1]))
            size += [(start, ".5"), (end - 0.01, "1.9"), (end, ".5")]
            seen += [(start, 0), (start + 0.01, 1), (start + 0.18, 1), (end - 0.01, 0)]
        out.append(f'<g>{clock.transform("translate", where, jump=True)}<path d="{CRUMBS}" opacity="0">'
                   f'{clock.transform("scale", size)}{clock.animate("fill", colour, jump=True)}'
                   f'{clock.animate("opacity", seen)}</path></g>')
    return "".join(out)


def draw_mouthfuls(plan, clock, look):
    """What it swallowed, on its way down: a bump under the skin and the day's own colour."""
    bumps, bits = [], []
    for turn in take_turns([(meal["bite2"], meal["down"], meal) for meal in plan.meals]):
        way, bump, bit, colour = [], [(0, 0)], [(0, "0")], []
        for start, end, meal in turn:
            for t in plan.head.between(start, end):
                inside = 4 + (meal["length"] - 10) * (t - start) / (end - start)
                way.append((t, (plan.head.at(t) - inside) / plan.way))
            bump += [(start, 0), (start + 0.06, 9.4), (end - 0.1, 7.4), (end, 0)]
            bit += [(start, "0"), (start + 0.06, "1.1"), (end - 0.1, ".7"), (end, "0")]
            colour.append((start, look["days"][meal["level"] - 1]))
        move = clock.along(way)
        bumps.append(f'<g>{move}<circle r="0">{clock.animate("r", bump)}</circle></g>')
        bits.append(f'<g>{move}<rect x="-4" y="-4" width="8" height="8" rx="2" transform="scale(0)">'
                    f'{clock.transform("scale", bit)}{clock.animate("fill", colour, jump=True)}</rect></g>')
    return "".join(bumps), "".join(bits)


def draw_body(plan, clock, look):
    """Lines along the whole way, of which only one dash shows: the body.

    Sliding the dash moves the snake, stretching it makes the snake longer.
    """
    period = 2 * plan.way
    slide = clock.animate("stroke-dashoffset", [(t, plan.way + s - NECK) for t, s in plan.head.points])

    def line(width, colour, dashes):
        return (f'<path d="{plan.back}" pathLength="{n(plan.way)}" stroke="{colour}" stroke-width="{n(width)}" '
                f'stroke-dasharray="{dashes[0][1]}">{clock.animate("stroke-dasharray", dashes)}</path>')

    def group(lines, cap="butt"):
        return (f'<g fill="none" stroke-linecap="{cap}" stroke-dashoffset="{n(plan.way + plan.head.at(0) - NECK)}">'
                f"{slide}{lines}</g>")

    def stack(thinner, colour):
        return group("".join(
            line(width - thinner, colour, [(t, f"{n(v - NECK - short, 1)} {n(period - v + NECK + short, 1)}")
                                           for t, v in plan.length.points])
            for short, width in TAIL), "round")

    # A yellow square on its back for every cell it is long.
    marks, most = [], int(plan.length.points[-1][1] // PITCH)
    for t, v in plan.length.points:
        dashes = [0, 18 - NECK]
        for k in range(most):
            size = min(5.0, max(0.0, v - 34 - PITCH * k))
            dashes += [size, PITCH - size]
        dashes[-1] += period - sum(dashes)
        marks.append((t, " ".join(n(dash, 1) for dash in dashes)))
    marks = [mark for i, mark in enumerate(marks)
             if i in (0, len(marks) - 1) or not marks[i - 1][1] == mark[1] == marks[i + 1][1]]
    bumps, bits = draw_mouthfuls(plan, clock, look)
    return (f'{stack(0, look["edge"])}<g fill="{look["body"]}" stroke="{look["edge"]}" stroke-width="1.3">{bumps}</g>'
            f'{stack(2.6, look["body"])}{group(line(5, look["mark"], marks))}{bits}')


def draw_head(plan, clock, look):
    """Two jaws that turn about the same point, with the eyes on them."""
    opening = [(0, 0)]
    for meal in plan.meals:
        for bite in (meal["bite1"], meal["bite2"]):
            opening += [(bite - plan.chew * 0.8, 0), (bite - plan.chew * 0.26, 43), (bite, 0)]
    up = clock.transform("rotate", [(t, -angle) for t, angle in opening])
    down = clock.transform("rotate", opening)

    flick = [(0, "0 1")]
    for (t0, s0), (t1, s1) in zip(plan.head.points, plan.head.points[1:]):
        times = int((s1 - s0) / 130)
        for i in range(times):
            t = t0 + (t1 - t0) * (i + 0.5) / times - 0.15
            flick += [(t, "0 1"), (t + 0.07, "1 1"), (t + 0.22, "1 1"), (t + 0.3, "0 1")]

    jaw = (f'<path d="{JAW}" fill="{look["body"]}"/>'
           f'<path d="{JAW_EDGE}" fill="none" stroke="{look["edge"]}" stroke-width="1.4" stroke-linecap="round"/>'
           f'<circle cx="16.6" cy="-3.4" r=".8" fill="{look["edge"]}"/>'
           '<circle cx="6.8" cy="-6.2" r="3.3" fill="#fff"/><circle cx="7.9" cy="-6" r="1.8" fill="#10202e"/>')
    nose = clock.along([(t, s / plan.way) for t, s in plan.head.points])
    return (
        f'<g>{nose}<g transform="translate(-5 0)">'
        '<g transform="translate(18 0)"><path d="M0 0H8L11-2.6M8 0L11 2.6" fill="none" stroke="#f43f5e" '
        f'stroke-width="1.6" stroke-linecap="round" transform="scale(0 1)">{clock.transform("scale", flick)}</path></g>'
        '<circle cx="6" r="6.6" fill="#7a1f33"/>'
        f'<g><path d="{TEETH}" fill="#fff"/>{up}</g>'
        f'<g><path d="{TEETH}" fill="#fff" transform="scale(1 -1)"/>{down}</g>'
        f'<g>{jaw}{up}</g><g><g transform="scale(1 -1)">{jaw}</g>{down}</g></g></g>'
    )


def draw(weeks, plan, look):
    wide = len(weeks)
    clock = Clock(plan.gone + 1.6)
    width, height = wide * PITCH + 44, 7 * PITCH + 44
    corner = lambda x, y: f"M{x * PITCH + 3} {y * PITCH}"
    empty = "".join(corner(x, y) + "h6a3 3 0 0 1 3 3v6a3 3 0 0 1-3 3h-6a3 3 0 0 1-3-3v-6a3 3 0 0 1 3-3z"
                    for x, week in enumerate(weeks) for y, level in enumerate(week) if level is not None)
    still = "".join(f'<path d="{WHOLE}" transform="translate({middle(day)})" fill="{look["days"][level - 1]}"/>'
                    for day, level in active_days(weeks).items())
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-24 -24 {width} {height}" width="{width}" height="{height}" role="img">'
        "<title>A snake eating a year of GitHub activity</title>"
        "<style>.still{display:none}@media(prefers-reduced-motion:reduce){.moving{display:none}.still{display:inline}}</style>"
        f'<defs><path id="way" d="{plan.path}"/></defs><path fill="{look["empty"]}" d="{empty}"/>'
        f'<g class="still">{still}</g><g class="moving">{draw_food(plan, clock, look, wide)}'
        f"{draw_body(plan, clock, look)}{draw_crumbs(plan, clock, look)}{draw_head(plan, clock, look)}</g></svg>"
    )


def main(user, folder, saved=None):
    """`saved` is a file with weeks in it, for trying things out without GitHub."""
    if saved:
        with open(saved, encoding="utf-8") as file:
            weeks = json.load(file)
    else:
        weeks = fetch_year(user, os.environ["GITHUB_TOKEN"])
    plan = Plan(weeks)
    os.makedirs(folder, exist_ok=True)
    for name, look in THEMES.items():
        with open(os.path.join(folder, name), "w", encoding="utf-8") as picture:
            picture.write(draw(weeks, plan, look))


if __name__ == "__main__":
    main(*sys.argv[1:])
