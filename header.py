"""Draws the picture at the top of the profile: a fractal that never stops changing shape, as an animated SVG.

    python3 header.py img

The shape is the Julia set of z*z + c, while c walks once round the inside edge of the Mandelbrot set. Needs only
Python's standard library. The letters are outlines of the typeface Space Grotesk (SIL Open Font License).
"""

import bisect
import cmath
import itertools
import math
import sys
from pathlib import Path

WIDE, HIGH = 1280, 600  # the size of the picture
SCALE = 236  # pixels for a distance of 1 in the plane of the fractal
SHAPES, ROUND = 36, 36  # shapes in one walk round, and its seconds. The browser moves the points in between
DEPTH = 0.9985  # 1 is the very edge, where the coast gets infinitely long
STILL = 24  # the shape on the picture for people who have switched motion off
ANGLES = 8192
# Lines round the shape: how far out each one runs, and its points. The last one is the coast itself.
LINES = [(0.5, 48), (0.3, 64), (0.17, 80), (0.09, 128), (0.042, 192), (0.016, 288), (0.0016, 900)]

# Four soft lights wander over the shape. Blue stays near cyan and orange near pink, because blue over orange is brown.
WALKS = [
    (4200, "2900 1300;9300 1500;9900 4500;3600 4700;2900 1300"),
    (3600, "4700 900;10300 2900;8200 5100;2500 3300;4700 900"),
    (4400, "9700 4700;3500 4500;2900 1500;9000 1400;9700 4700"),
    (2700, "8600 5300;2500 3500;4300 900;10300 2400;8600 5300"),
]
WALK_SECONDS = 23
THEMES = {
    "header-dark.svg": dict(
        name="#ffffff", base="#3b1fa8", lights=["#06b6d4", "#3b82f6", "#ec4899", "#fb7a45"],
        glow=(0.035, 0.30), coast="#ffffff", coast_opacity=0.8),
    "header-light.svg": dict(
        name="#0d1117", base="#a78bfa", lights=["#22d3ee", "#60a5fa", "#f472b6", "#fdba74"],
        glow=(0.05, 0.34), coast="#4c1d95", coast_opacity=0.55),
}
NAME = (
    "M198.1 346.6Q184.3 346.6 176.2 339Q168.1 331.5 168.1 317.9V309.5H185V317.9Q185 323.9 188.3 327.3"
    "Q191.6 330.7 197.6 330.7Q203.3 330.7 206.4 327.4Q209.5 324.1 209.5 317.9V270.6H194.2V255.2H236.7V270.6"
    "H226.4V317.9Q226.4 331.9 218.9 339.2Q211.3 346.6 198.1 346.6ZM281.2 346.6Q271.7 346.6 264.2 342.8"
    "Q256.6 338.9 252.3 331.6Q247.9 324.3 247.9 314.1V312Q247.9 301.8 252.3 294.5Q256.6 287.2 264.2 283.4"
    "Q271.7 279.5 281.2 279.5Q290.7 279.5 298.2 283.4Q305.8 287.2 310.1 294.5Q314.5 301.8 314.5 312V314.1"
    "Q314.5 324.3 310.1 331.6Q305.8 338.9 298.2 342.8Q290.7 346.6 281.2 346.6ZM281.2 332.3"
    "Q288.6 332.3 293.5 327.5Q298.4 322.7 298.4 313.7V312.4Q298.4 303.5 293.6 298.7Q288.8 293.9 281.2 293.9"
    "Q273.8 293.9 268.9 298.7Q264.1 303.5 264.1 312.4V313.7Q264.1 322.7 268.9 327.5Q273.8 332.3 281.2 332.3Z"
    "M355.7 346.6Q343.3 346.6 335.4 341.2Q327.4 335.8 325.8 325.9L340.6 322Q341.5 326.5 343.6 329.1"
    "Q345.7 331.6 348.9 332.7Q352 333.8 355.7 333.8Q361.3 333.8 364 331.8Q366.7 329.8 366.7 326.9"
    "Q366.7 323.9 364.2 322.3Q361.6 320.7 356 319.7L352.4 319.1Q345.7 317.8 340.2 315.6"
    "Q334.7 313.3 331.4 309.3Q328.1 305.4 328.1 299.1Q328.1 289.6 335 284.6Q341.9 279.5 353.2 279.5"
    "Q363.8 279.5 370.8 284.3Q377.9 289 380 296.7L365.1 301.3Q364 296.4 360.9 294.4Q357.8 292.3 353.2 292.3"
    "Q348.5 292.3 346.1 293.9Q343.7 295.5 343.7 298.3Q343.7 301.4 346.2 302.9Q348.8 304.4 353.2 305.1"
    "L356.7 305.8Q363.9 307 369.7 309.2Q375.6 311.3 378.9 315.2Q382.3 319.1 382.3 325.7"
    "Q382.3 335.7 375.1 341.2Q367.9 346.6 355.7 346.6ZM396.4 344.8V255.2H412.5V289.1H414.8"
    "Q415.9 287.1 418 285Q420.2 283 423.9 281.6Q427.5 280.3 433.2 280.3Q440.6 280.3 446.1 283.7"
    "Q451.7 287.1 454.8 293Q457.9 299 457.9 306.9V344.8H441.7V308.2Q441.7 301 438.2 297.4"
    "Q434.7 293.9 428.2 293.9Q420.7 293.9 416.6 298.8Q412.5 303.7 412.5 312.5V344.8ZM499.5 345.8"
    "Q492 345.8 486.5 342.4Q480.9 339 477.8 333Q474.8 327 474.8 319.2V281.3H490.9V317.9"
    "Q490.9 325.1 494.4 328.7Q497.9 332.3 504.4 332.3Q511.9 332.3 516 327.3Q520.1 322.4 520.1 313.6V281.3"
    "H536.2V344.8H520.3V336.5H518Q516.5 339.7 512.3 342.8Q508 345.8 499.5 345.8ZM573.8 346.6"
    "Q567 346.6 561.7 344.2Q556.3 341.9 553.2 337.3Q550 332.8 550 326.2Q550 319.7 553.2 315.3"
    "Q556.3 310.9 561.9 308.6Q567.4 306.4 574.6 306.4H592V302.8Q592 298.3 589.2 295.5Q586.4 292.6 580.2 292.6"
    "Q574.2 292.6 571.3 295.3Q568.3 298.1 567.4 302.4L552.6 297.4Q554.1 292.6 557.5 288.5"
    "Q560.9 284.5 566.6 282Q572.3 279.5 580.5 279.5Q593 279.5 600.3 285.8Q607.6 292.1 607.6 304V327.6"
    "Q607.6 331.5 611.2 331.5H616.3V344.8H605.6Q600.8 344.8 597.8 342.5Q594.7 340.2 594.7 336.4V336.2H592.3"
    "Q591.7 337.8 590 340.3Q588.2 342.8 584.3 344.7Q580.5 346.6 573.8 346.6ZM576.6 333.5"
    "Q583.4 333.5 587.7 329.8Q592 326 592 319.7V318.4H575.7Q571.3 318.4 568.7 320.4Q566.1 322.3 566.1 325.7"
    "Q566.1 329.2 568.8 331.4Q571.5 333.5 576.6 333.5ZM654 344.8 677.5 255.2H706.9L730.5 344.8H713.1"
    "L708.2 325.1H676.2L671.4 344.8ZM680.2 309.5H704.3L693.4 265.8H691.1ZM741.8 344.8V281.3H757.6V289.6H759.9"
    "Q761.5 286.3 765.7 283.3Q769.9 280.3 778.5 280.3Q785.9 280.3 791.5 283.7Q797.1 287.1 800.1 293"
    "Q803.2 299 803.2 306.9V344.8H787.1V308.2Q787.1 301 783.6 297.4Q780 293.9 773.5 293.9"
    "Q766.1 293.9 762 298.8Q757.9 303.7 757.9 312.5V344.8ZM850.8 346.6Q841.3 346.6 833.8 342.8"
    "Q826.2 338.9 821.9 331.6Q817.5 324.3 817.5 314.1V312Q817.5 301.8 821.9 294.5Q826.2 287.2 833.8 283.4"
    "Q841.3 279.5 850.8 279.5Q860.3 279.5 867.8 283.4Q875.4 287.2 879.7 294.5Q884.1 301.8 884.1 312V314.1"
    "Q884.1 324.3 879.7 331.6Q875.4 338.9 867.8 342.8Q860.3 346.6 850.8 346.6ZM850.8 332.3"
    "Q858.2 332.3 863.1 327.5Q868 322.7 868 313.7V312.4Q868 303.5 863.2 298.7Q858.4 293.9 850.8 293.9"
    "Q843.4 293.9 838.5 298.7Q833.7 303.5 833.7 312.4V313.7Q833.7 322.7 838.5 327.5Q843.4 332.3 850.8 332.3Z"
    "M887.2 370.4V356.6H895.6Q899.2 356.6 899.2 352.7V281.3H915.3V356.1Q915.3 362.6 911.5 366.5"
    "Q907.6 370.4 901.2 370.4ZM907.3 273.9Q902.9 273.9 899.9 271.1Q896.9 268.3 896.9 263.6"
    "Q896.9 259 899.9 256.2Q902.9 253.4 907.3 253.4Q911.7 253.4 914.7 256.2Q917.6 259 917.6 263.6"
    "Q917.6 268.3 914.7 271.1Q911.7 273.9 907.3 273.9ZM957.4 345.8Q950 345.8 944.4 342.4Q938.9 339 935.8 333"
    "Q932.7 327 932.7 319.2V281.3H948.9V317.9Q948.9 325.1 952.4 328.7Q955.9 332.3 962.4 332.3"
    "Q969.9 332.3 974 327.3Q978 322.4 978 313.6V281.3H994.2V344.8H978.3V336.5H976Q974.5 339.7 970.2 342.8"
    "Q966 345.8 957.4 345.8ZM1012.1 344.8V255.2H1028.2V344.8ZM1070.3 345.8Q1062.9 345.8 1057.3 342.4"
    "Q1051.8 339 1048.7 333Q1045.6 327 1045.6 319.2V281.3H1061.8V317.9Q1061.8 325.1 1065.3 328.7"
    "Q1068.8 332.3 1075.3 332.3Q1082.8 332.3 1086.8 327.3Q1090.9 322.4 1090.9 313.6V281.3H1107.1V344.8H1091.2"
    "V336.5H1088.9Q1087.4 339.7 1083.1 342.8Q1078.9 345.8 1070.3 345.8Z"
)


# ------------------------------------------------------------------ the shape

def edge(turn):
    """A point just inside the edge of the Mandelbrot set's heart, so that the Julia set is in one piece."""
    e = cmath.exp(2j * math.pi * turn)
    return DEPTH * (e / 2 - e * e / 4)


def line_round(c, distance, angles=ANGLES):
    """Points all the way round the Julia set of z*z + c, one for each external angle.

    Far out such a line is a circle. Squaring and adding c carries a line to the one twice as far out, so each square
    root here goes one step back in. Of the two roots it takes the one that doesn't jump, and so point number j stays
    at the same angle in every shape. That is what lets one shape flow into the next.
    """
    steps = math.ceil(math.log2(12 / distance))
    radius = math.exp(distance * 2**steps)
    line = [radius * cmath.exp(2j * math.pi * j / angles) for j in range(angles)]
    for _ in range(steps):
        last, closer = line[0], []
        for j in range(angles):
            z = cmath.sqrt(line[2 * j % angles] - c)
            if abs(z - last) > abs(z + last):
                z = -z
            closer.append(z)
            last = z
        line = closer
    return line


def choose(lines, points):
    """Which angles to keep: many where any of the shapes needs them, few where all of them are smooth."""
    angles = len(lines[0])
    reach = [max(abs(line[j] - line[j - 1]) for line in lines) for j in range(angles)]
    even = sum(reach) / angles / 4  # a few everywhere, so that no stretch is empty
    far = list(itertools.accumulate(r + even for r in reach))
    return [bisect.bisect_left(far, far[-1] * (i + 0.5) / points) for i in range(points)]


def path(line, chosen):
    """In tenths of a pixel, each point seen from the one before. All shapes have the same commands."""
    spots = [(round(10 * (WIDE / 2 + SCALE * line[j].real)), round(10 * (HIGH / 2 - SCALE * line[j].imag))) for j in chosen]
    moves = " ".join(f"{b[0] - a[0]} {b[1] - a[1]}" for a, b in zip(spots, spots[1:]))
    return f"M{spots[0][0]} {spots[0][1]}l{moves}z".replace(" -", "-")


def all_shapes():
    """For each line, its path in each shape of the round."""
    walk = [edge(i / SHAPES) for i in range(SHAPES)]
    drawn = []
    for distance, points in LINES:
        lines = [line_round(c, distance) for c in walk]
        chosen = choose(lines, points)
        drawn.append([path(line, chosen) for line in lines])
    return drawn


# ------------------------------------------------------------------ the picture

def moves(attribute, values, seconds, more=""):
    return f'<animate attributeName="{attribute}" dur="{seconds}s" repeatCount="indefinite"{more} values="{";".join(values)}"/>'


def light(number, colour, radius, walk, still):
    """One soft light, walking from spot to spot. It slows down before each of them."""
    spots = list(zip(*(spot.split() for spot in walk.split(";"))))
    slow = ' calcMode="spline" keyTimes="0;.25;.5;.75;1" keySplines="' + ";".join([".45 0 .55 1"] * 4) + '"'
    walks = "" if still else moves("cx", spots[0], WALK_SECONDS, slow) + moves("cy", spots[1], WALK_SECONDS, slow)
    return (
        f'<radialGradient id="c{number}" gradientUnits="userSpaceOnUse" cx="{spots[0][0]}" cy="{spots[1][0]}" r="{radius}">{walks}'
        f'<stop offset="0" stop-color="{colour}"/><stop offset="1" stop-color="{colour}" stop-opacity="0"/></radialGradient>')


def draw(theme, shapes, still=False):
    """The picture. With `still` it is one moment of it, on a dark card that suits a light page and a dark one."""
    coast, (low, high) = len(LINES) - 1, theme["glow"]
    defs = [light(k, colour, *WALKS[k], still) for k, colour in enumerate(theme["lights"])]
    for i, line in enumerate(shapes):
        defs.append(f'<path id="l{i}" d="{line[STILL]}"/>' if still else
                    f'<path id="l{i}" d="{line[0]}">{moves("d", [*line, line[0]], ROUND)}</path>')
    glow, shape = [], []
    for i in range(coast):  # the glow: every line further out is filled faintly, with the same lights
        strength = low + (high - low) * ((i + 1) / coast) ** 2
        glow += [f'<use href="#l{i}" fill="url(#c{k})" opacity="{strength:.3f}"/>' for k in (0, 2)]
        glow.append(f'<use href="#l{i}" fill="none" stroke="url(#c{2 * (i % 2)})" stroke-width="{6 + 2 * i}" opacity="{0.25 + 0.08 * i:.2f}"/>')
    shape.append(f'<use href="#l{coast}" fill="{theme["base"]}"/>')
    shape += [f'<use href="#l{coast}" fill="url(#c{k})"/>' for k in range(len(theme["lights"]))]
    shape.append(f'<use href="#l{coast}" fill="none" stroke="{theme["coast"]}" stroke-width="11" opacity="{theme["coast_opacity"]}"/>')
    fade = (  # the glow fades towards the top and the bottom, or it would end in a straight line
        f'<linearGradient id="f" x2="0" y2="1"><stop offset="0" stop-color="#000"/><stop offset=".16" stop-color="#fff"/>'
        f'<stop offset=".84" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
        f'<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{WIDE}" height="{HIGH}"><rect width="{WIDE}" height="{HIGH}" fill="url(#f)"/></mask>')
    card = f'<rect width="{WIDE}" height="{HIGH}" rx="24" fill="#0d1117"/>' if still else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDE} {HIGH}" role="img" aria-label="Joshua Anojulu">'
        f'<defs>{"".join(defs)}{fade}</defs>{card}<g mask="url(#m)"><g transform="scale(.1)">{"".join(glow)}</g></g>'
        f'<g transform="scale(.1)" stroke-linejoin="round">{"".join(shape)}</g>'
        f'<path fill="{theme["name"]}" d="{NAME}"/></svg>\n')


def main(folder):
    shapes = all_shapes()
    Path(folder).mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        Path(folder, name).write_text(draw(theme, shapes), encoding="utf-8")
    still = draw(THEMES["header-dark.svg"], shapes, still=True)
    Path(folder, "header-still.svg").write_text(still, encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "img")
