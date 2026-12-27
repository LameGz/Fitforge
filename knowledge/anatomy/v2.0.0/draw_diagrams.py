"""Render original garment plates. Run with Pillow and Windows fonts, or set
FF_FONT_DIR to a folder containing msyh.ttc, msyhbd.ttc, georgia.ttf and georgiai.ttf.
Use --sync to update card ratios from the visible panel masks before publication.
"""

import argparse
import json
import os
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "diagrams"
FONTS = Path(os.getenv("FF_FONT_DIR", "C:/Windows/Fonts"))
PAPER, INK, GOLD, GREY = "#F6F4EF", "#202925", "#995832", "#68695E"
S = 3
X = 450
GROUPS = ["base", "bridge", "accent", "bottom_light"]


@lru_cache(None)
def face(style, size):
    names = ["msyh.ttc", "msyhbd.ttc", "georgia.ttf", "georgiai.ttf"]
    return ImageFont.truetype(str(FONTS / names[style]), size * S)


def point(x, y):
    return round(x * S), round(y * S)


def blend(a, b, f):
    return tuple(round(x + (y - x) * f) for x, y in zip(a, b))


def shade(c, v):
    return blend(c, (255, 252, 244) if v > 0 else (0, 0, 0), abs(v))


def curve(pts):
    """Pairs are straight endpoints, sextuples are cubic control points and endpoint."""
    path = []
    for p in pts:
        if len(p) == 2:
            path.append(p)
        else:
            x, y = path[-1]
            a, b, c, d, e, f = p
            for i in range(1, 21):
                t = i / 20
                u = 1 - t
                path.append(
                    (
                        x * u**3 + 3 * a * t * u * u + 3 * c * u * t * t + e * t**3,
                        y * u**3 + 3 * b * t * u * u + 3 * d * u * t * t + f * t**3,
                    )
                )
    return path


def render(card):
    canvas = Image.new("RGB", point(900, 1200), PAPER)
    draw = ImageDraw.Draw(canvas)
    mask = Image.new("L", (900, 1200))
    md = ImageDraw.Draw(mask)
    cid = card["card_id"]
    ap = int(cid[-2:]) if cid.startswith("AP") else 0
    n = int(card.get("positive_card_id", cid)[-2:])
    logic = card["color_logic"]
    swatches = (
        [logic[k][0] for k in GROUPS[:3]]
        + (logic["bottom_light"] or logic["base"][1:])
        + logic["accent"][1:]
    )
    colors = [ImageColor.getrgb(t["hex"]) for t in swatches]
    outer, mid, trim, pant = colors[:4]
    rng = random.Random(n)
    side = 1

    def text(x, y, word, size=18, font=0, ink=INK, anchor="lm", limit=800):
        while draw.textlength(word, font=face(font, size)) > limit * S:
            size -= 1
        draw.text(point(x, y), word, font=face(font, size), fill=ink, anchor=anchor)

    def rule(points, color="#BEB9AC", width=1):
        draw.line(
            [point(*p) for p in points],
            fill=color,
            width=round(S * width),
            joint="curve",
        )

    def path(pts, col, width=1.1, fill=False, group=None):
        p = [(X + side * x, y) for x, y in curve(pts)]
        if fill:
            draw.polygon([point(*q) for q in p], col)
            if group is not None:
                md.polygon([(round(x), round(y)) for x, y in p], group + 1)
        else:
            rule(p, col, width)

    def panel(g, pts, tone=0):
        path(pts, shade(colors[g], tone), fill=True, group=g)

    def dot(x, y, r, col):
        cx = X + side * x
        draw.ellipse([point(cx - r, y - r), point(cx + r, y + r)], fill=col)

    def rivet(x, y, r=3):
        dot(x, y, r + 1, "#24221F")
        dot(x, y, r, "#B4A389")
        dot(x - 0.6, y - 0.6, r * 0.54, "#EDE2C8")
        dot(x, y, r * 0.36, "#605848")

    def rect(g, x, y, w, h, tone=0):
        panel(g, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], tone)

    # A fine construction grid stays behind the silhouette.
    rule([(44, 78), (856, 78)], INK, 1.3)
    text(44, 45, "FITFORGE", 29, 2)
    text(219, 47, "/    MENSWEAR    STUDIES", 15, 2, GREY)
    text(
        855,
        46,
        ("COUNTERPOINT     " if ap else "FORM    &    CLOTH     ") + cid,
        15,
        2,
        GOLD,
        "rm",
    )
    text(44, 121, card["title"], 32, 1, limit=808)
    text(46, 166, card["one_line_lesson"], 20, 0, GREY)
    for x in (329, 450, 571):
        for y in range(210, 974, 9):
            rule([(x, y), (x, y + 3)], "#DCD7CB", 0.65)
    for y in (264, 534, 793, 951):
        rule([(240, y), (660, y)], "#DED8CC", 0.65)
    for j in range(17):
        draw.ellipse(
            [point(278 + j * 3, 954 + j * 0.7), point(622 - j * 3, 991 - j * 0.7)],
            fill=blend((245, 243, 238), (195, 188, 177), j / 16),
        )

    # Shoes, welt, quarters, curved toe cap, laces.
    narrow = n in (4, 11) and ap != 7
    sneaker = n in (8, 9, 14) or ap == 7
    shoe = ImageColor.getrgb(
        {
            2: "#50382B",
            6: "#4E362A",
            9: "#A8A59A",
            10: "#674330",
            12: "#9D673B",
            13: "#422E24",
            14: "#545557",
        }.get(n, "#242223")
    )
    if ap == 7:
        shoe = colors[4]
    toe = 149 if narrow else 141
    for side in (-1, 1):
        path(
            [
                (24, 902),
                (100, 901),
                (107, 924),
                (124, 934, toe + 5, 937, toe, 961),
                (toe - 2, 976, 47, 973, 23, 965),
                (20, 956),
            ],
            "#211E1B",
            fill=True,
            group=4 if ap == 7 else None,
        )
        path(
            [
                (24, 906),
                (98, 902),
                (104, 925),
                (114, 936, toe, 935, toe, 955),
                (toe - 5, 965, 51, 964, 23, 955),
            ],
            shoe,
            fill=True,
        )
        path(
            [(24, 951), (55, 957, 118, 964, toe, 953)],
            "#E6DDCB" if sneaker else shade(shoe, 0.26),
            9 if sneaker else 2,
        )
        path(
            [(35, 949), (63, 926, 116, 935, toe - 5, 950), (94, 941, 58, 947, 35, 949)],
            shade(shoe, 0.19),
            fill=True,
        )
        path([(46, 948), (85, 938, 119, 942, 132, 951)], shade(shoe, 0.34), 1.2)
        for j in range(4):
            path(
                [(49 + j * 4, 920 + 4 * j), (82 + j * 4, 917 + 4 * j)],
                shade(shoe, 0.35),
                2,
            )
        if n in (4, 11):
            path([(78, 940), (101, 939, 112, 950, 115, 959)], shade(shoe, -0.35))

    # Two tailored legs. The folded ridge and inset panels follow the side seam.
    w = {3: 132, 4: 100, 5: 125, 10: 122, 11: 104, 12: 129, 16: 104}.get(n, 114)
    if ap == 4:
        w = 83
    h = 950 if ap == 5 else 917
    for side in (-1, 1):
        b = 41 if ap == 4 else 10
        panel(
            3,
            [
                (0, 523),
                (99, 524),
                (112, 568, 113, 619, 111, 670),
                (w - 3, 793),
                (w, h - 15),
                (w + 2, h - 7),
                (w, h),
                (w - 32, h + 8, 27, h + 8, b, h + 1),
                (b + 1, 828),
                (7, 767, 7, 674, 0, 636),
                (-1, 610),
            ],
            -0.045 if side == 1 else 0,
        )
        panel(
            3,
            [
                (100, 545),
                (111, 647),
                (w - 2, 790),
                (w, h),
                (w - 15, h + 3),
                (w - 19, 842),
                (93, 679, 101, 639, 100, 545),
            ],
            -0.16,
        )
        panel(
            3,
            [
                (1, 597),
                (30, 723),
                (b + 9, 805),
                (b + 4, h),
                (b, h + 1),
                (6, 747),
                (0, 636),
            ],
            -0.18,
        )
        panel(
            3, [(53, 551), (71, 578), (60, 780), (69, h - 10), (47, h), (55, 801)], 0.10
        )
        path([(60, 567), (58, 734), (61, 839), (57, h - 2)], shade(pant, -0.24), 1.15)
        path([(62, 568), (61, 768), (64, h - 4)], shade(pant, 0.24), 1.25)
        path([(72, 552), (71, 590, 106, 603, 108, 603)], shade(pant, -0.31), 1.5)
        path([(20, 556), (20, 595, 25, 619, 0, 622)], shade(pant, -0.2))
        path([(b, h - 7), (37, h - 2, 81, h - 2, w, h - 9)], shade(pant, -0.29), 1.5)
        panel(3, [(w - 1, h - 29), (w - 4, h - 12), (47, h - 21)], -0.14)
        panel(3, [(b, h - 17), (b, h - 30), (76, h - 9)], 0.14)
        if ap == 5:
            for y in (882, 906):
                panel(3, [(11, y), (w + 3, y + 13), (103, y + 26), (12, y + 20)], -0.17)
        if n == 5:
            rect(3, 21, 684, 82, 132, -0.06)
            path(
                [(23, 688), (100, 688), (100, 812), (23, 812), (23, 688)],
                shade(pant, 0.33),
                1.4,
            )
            for y in (689, 811):
                rivet(24, y, 1.6)
                rivet(99, y, 1.6)
    side = 1
    # Inner panels, rib, plaid and collar. Collar faces sit above the outer lapels later.
    panel(1, [(-105, 302), (-42, 237), (42, 237), (105, 302), (90, 543), (-90, 543)])
    if n in (1, 5, 6, 12):
        for y in range(275, 545, 19 if n == 1 else 35):
            rect(2, -90, y, 180, 5 if n == 1 else 3)
            rect(0, -90, y + 7, 180, 3)
            if n == 1:
                path([(-90, y + 12), (90, y + 12)], "#A26D4E", 3)
        if n != 1:
            for x in range(-80, 90, 35):
                rect(0, x, 278, 5, 262)
                rect(2, x + 8, 278, 2, 262)
    if n in (4, 7, 13, 14):
        for x in range(-82, 85, 5):
            path([(x, 255), (x, 535)], shade(mid, -0.18), 1.2)
    if n in (1, 2, 6, 7, 9, 10, 11, 12):
        path([(0, 311), (0, 538)], shade(mid, -0.48), 2)
        path([(4, 311), (4, 538)], shade(mid, 0.42), 1)
        for y in range(347, 527, 39):
            rivet(0, y, 2.3)
    panel(0, [(-55, 244), (-24, 226, 24, 226, 55, 244), (0, 329)], -0.44)
    if n in (2, 8, 9, 10, 14, 16):
        panel(
            2, [(-43, 247), (-26, 278, 26, 278, 43, 247), (0, 333 if n == 2 else 286)]
        )
        path([(-40, 249), (-26, 277, 26, 277, 40, 249)], shade(trim, 0.24), 3)
    if n in (4, 13):
        rect(1, -41, 214, 82, 61)
        for x in range(-40, 41, 4):
            path([(x, 214), (x, 267)], shade(mid, 0.21), 1.2)
        path([(-41, 216), (0, 220), (41, 216)], shade(mid, -0.29), 2)
    if n in (8, 15):
        panel(
            0 if n == 8 else 1,
            [
                (-95, 267),
                (-103, 216, -65, 201, 0, 206),
                (65, 201, 103, 216, 95, 267),
                (37, 314),
                (42, 230, -42, 230, -37, 314),
            ],
            0.08,
        )
        path([(-75, 252), (-82, 212, 83, 212, 75, 252)], shade(outer, -0.45), 3)
    # Belt and buckle
    rect(3, -104, 525, 208, 28, -0.22)
    rect(0, -101, 529, 202, 20, -0.69)
    for x in (-74, -36, 31, 72):
        rect(3, x, 524, 8, 29, -0.13)
    path([(-16, 530), (16, 530), (16, 547), (-16, 547), (-16, 530)], "#D9D5C9", 4)
    path([(0, 538), (19, 538)], "#AAA498", 3)
    if n == 7:
        for x in (-18, 15):
            rect(2, x, 528, 4, 21)
        for y in (528, 545):
            rect(2, -18, y, 36, 4)
    if n == 15:
        rect(2, -40, 528, 80, 14)
        rect(2, 24, 538, 13, 113)
        rivet(30, 628, 2)
    if n in (5, 12) or ap in (1, 6):
        end = 591 if ap else 560
        rect(1, -88, 509, 176, end - 509)
        for y in range(515, end, 10 if n != 1 else 19):
            if n != 10:
                rect(2, -88, y, 176, 3)
        if n == 12:
            for x in range(-80, 90, 35):
                rect(0, x, 509, 5, 51)

    # Sleeve heads, cuff facings, elbow creases, pocket welts, topstitching.
    shoulder = {9: 151, 10: 138, 3: 144, 11: 119, 16: 120, 5: 137, 14: 126}.get(n, 131)
    edge = {3: 10, 4: 6, 5: 0, 6: 62, 7: 61, 9: 51, 10: 62, 12: 47, 13: 47, 14: 37}.get(
        n, 55
    )
    hem = {3: 533, 4: 531, 5: 534, 9: 510, 10: 595, 12: 535, 14: 546}.get(n, 522)
    padded = n in (3, 14, 15)
    for side in (-1, 1):
        a = shoulder
        arm = 1 if n == 14 else 0
        ac = colors[arm]
        e = 187 if padded or n == 9 else 175
        panel(
            arm,
            [
                (a - 25, 273),
                (a, 265),
                (a + 21, 284, a + 23, 324, e - 8, 376),
                (e, 412),
                (e - 5, 426),
                (e + 3, 448),
                (e - 5, 541),
                (e - 12, 565),
                (e - 62, 557),
                (e - 65, 527),
                (e - 60, 464),
                (a - 23, 394),
                (a - 50, 340),
            ],
            -0.04,
        )
        panel(
            arm,
            [
                (a, 271),
                (a + 13, 297, a + 31, 370, e - 8, 407),
                (e - 20, 396),
                (a + 11, 369),
                (a - 3, 308),
            ],
            0.125,
        )
        panel(
            arm,
            [
                (a - 8, 324),
                (e - 27, 469),
                (e - 49, 526),
                (e - 39, 557),
                (e - 61, 555),
                (e - 55, 442),
            ],
            -0.26,
        )
        for y, sg in [(410, 1), (429, -1), (458, 1), (519, -1)]:
            panel(arm, [(e - 5, y), (e - 51, y - 13 * sg), (e - 17, y + 8)], -0.16)
            path([(e - 9, y + 6), (e - 47, y - 9 * sg)], shade(ac, 0.16))
        if n in (2, 5, 6, 9, 11, 12):
            panel(
                1 if n in (2, 6, 12) else 2,
                [(e - 58, 552), (e - 14, 558), (e - 18, 579), (e - 61, 573)],
            )
        panel(arm, [(e - 62, 530), (e - 6, 536), (e - 11, 565), (e - 64, 558)], -0.1)
        path([(e - 62, 532), (e - 6, 538)], shade(ac, 0.36), 1.3)
        rivet(e - 21, 551)
        if n == 14:
            for x in range(e - 52, e - 10, 6):
                path([(x, 424), (x - 3, 528)], shade(ac, 0.23), 1.35)
        width = 128 if n in (3, 9, 10, 14, 15) else 112
        panel(
            0,
            [
                (35, 234),
                (a, 265),
                (a - 26, 307, a - 12, 359, width, 406),
                (width + 3, hem - 15),
                (width, hem),
                (edge, hem + 3),
                (edge + 3, 420),
                (edge, 330),
            ],
            0.025 if side == -1 else -0.03,
        )
        panel(
            0,
            [
                (width - 24, 350),
                (width + 1, 415),
                (width, hem),
                (width - 26, hem),
                (width - 13, hem - 64),
            ],
            -0.19,
        )
        panel(
            0,
            [(a - 8, 266), (a - 41, 310), (edge + 4, 443), (edge, 339), (48, 251)],
            0.075,
        )
        path([(a, 266), (a - 23, 306, a - 12, 369, width, 395)], shade(outer, -0.42), 2)
        path(
            [(a - 3, 266), (a - 27, 306, a - 15, 368, width - 3, 395)],
            shade(outer, 0.31),
        )
        if padded:
            for y in range(331, hem - 20, 54):
                path([(edge + 1, y), (75, y + 6), (width, y)], shade(outer, -0.42), 4)
                path(
                    [(edge + 2, y + 5), (84, y + 10), (width, y + 4)],
                    shade(outer, 0.18),
                    3,
                )
                if n != 14:
                    path([(width + 3, y + 2), (e - 23, y - 6)], shade(ac, -0.4), 3)
        if n == 5:
            for x in range(12, 112, 17):
                for y in range(321, 513, 25):
                    path(
                        [(x, y), (x - 12, y + 12, x + 10, y + 12, x, y + 25)],
                        shade(outer, 0.24),
                        3,
                    )
                    path(
                        [(x + 4, y), (x - 8, y + 12, x + 14, y + 12, x + 4, y + 25)],
                        shade(outer, -0.48),
                        3,
                    )
        if n in (1, 6, 9, 10, 12):
            y = 357 if n != 10 else 437
            panel(
                0,
                [
                    (edge + 9, y),
                    (width - 6, y),
                    (width - 7, y + 53),
                    (edge + 31, y + 62),
                    (edge + 8, y + 53),
                ],
                -0.13,
            )
            path(
                [
                    (edge + 9, y),
                    (edge + 9, y + 53),
                    (edge + 31, y + 62),
                    (width - 7, y + 53),
                    (width - 6, y),
                ],
                shade(outer, 0.39),
            )
            panel(
                0,
                [
                    (edge + 7, y),
                    (width - 5, y),
                    (width - 6, y + 15),
                    (edge + 27, y + 21),
                    (edge + 7, y + 15),
                ],
                0.14,
            )
            rivet(edge + 28, y + 13, 2.6)
        if n not in (5, 10):
            path(
                [(width - 12, hem - 89), (edge + 13, hem - 36)], shade(outer, -0.52), 8
            )
            path(
                [(width - 10, hem - 86), (edge + 15, hem - 33)], shade(outer, 0.29), 1.8
            )
        seam = "#B8B7AD" if n == 1 else shade(outer, 0.32)
        path([(edge + 5, 320), (edge + 6, hem - 5), (width, hem - 8)], seam, 1.4)
        if n in (4, 11, 16):
            path([(edge + 1, 308), (edge + 1, hem)], "#AC9883", 2)
            path([(a - 8, 272), (a - 19, 286), (edge + 12, 382)], shade(outer, 0.27), 2)
        if n not in (3, 4, 5, 8, 14, 15):
            lapel = 2 if n == 12 else 0
            panel(
                lapel,
                [(35, 230), (76, 252), (91, 317), (54, 299), (edge, 358), (36, 274)],
                0.14,
            )
            path([(37, 234), (72, 255), (87, 311), (54, 296)], seam, 1.3)
        if n in (1, 5, 6, 7, 9, 11, 12):
            g = 2 if n in (1, 5, 9) else 1
            panel(
                g, [(41, 233), (9, 272), (30, 313), (65 if n == 1 else 51, 263)], 0.055
            )
            path([(41, 235), (11, 272), (30, 310)], shade(colors[g], -0.28), 1.3)
        if n == 13:
            for x in range(59, 107, 4):
                rect(2, x, 371, 2, 34 + (x - 59) // 4)
        if n == 4:
            panel(0, [(42, 232), (67, 247), (55, 290), (6, 283), (6, 247)], 0.07)
            rect(2, 9, 262, 40, 8)
            rivet(17, 266, 2.4)
            panel(1, [(4, 491), (5, 532), (26, 532)], -0.13)
        if n == 2:
            path([(3, 333), (3, 524)], "#A0A4AD", 1.8)
            path([(5, 334), (5, 359)], "#D1D2CF", 3)
        if n in (8, 15):
            path([(51, 254), (61, 302), (49, 371)], "#DDD7CA", 2)
            rivet(49, 371, 2.3)
        if n in (3, 12):
            for _ in range(1200):
                u = rng.random()
                x = (36 + u * 61 if n == 3 else 45 + u * 36) + rng.gauss(0, 5)
                y = 243 + u * (36 if n == 3 else 53) + rng.gauss(0, 6)
                path(
                    [(x, y), (x + 5, y + 9)],
                    shade(outer if n == 3 else trim, rng.uniform(-0.38, 0.28)),
                    1.4,
                )
    side = 1
    if n in (4, 13):
        panel(1, [(-42, 232), (42, 232), (0, 327)])
        for x in range(-38, 39, 4):
            path([(x, 221), (x, 316 - abs(x) * 1.95)], shade(mid, 0.16), 1.15)
    if n == 3:
        panel(
            2,
            [
                (-58, 240),
                (-12, 251, 33, 263, 66, 236),
                (57, 295),
                (5, 318, -46, 293, -61, 275),
            ],
        )
        panel(2, [(14, 262), (58, 264), (35, 431), (-8, 422)], -0.11)
        for x in range(-7, 35, 4):
            path([(x, 422), (x - 2, 437)], shade(trim, -0.18), 2)
        path([(-53, 254), (4, 292, 35, 271, 59, 261)], shade(trim, 0.31), 4)
        path([(-44, 279), (12, 311, 44, 276, 59, 275)], shade(trim, -0.29), 4)
    if ap == 3:
        rect(4, -71, 499, 142, 60)
        path([(-60, 512), (61, 512)], INK, 3)
    # Keep a subtle dry textile grain inside the visible garment mask only.
    grain = Image.frombytes("L", (900, 1200), rng.randbytes(900 * 1200))
    grain = grain.point(lambda z: 128 + (z - 128) // 24).resize(
        canvas.size, Image.Resampling.BILINEAR
    )
    textured = ImageChops.add(canvas, grain.convert("RGB"), offset=-128)
    canvas.paste(
        textured, mask=mask.point(lambda z: 255 if z else 0).resize(canvas.size)
    )

    def callout(left, y, dx, dy, index, caption, detail):
        x = 46 if left else 666
        tip = 228 if left else 666
        end = 245 if left else 655
        accent = GOLD if not ap else "#983831"
        rule([(x, y), (x + 182, y)], "#B4A995", 0.9)
        rule([(tip, y), (end, y), (dx, dy)], "#A08C72", 1)
        draw.ellipse(
            [point(dx - 4, dy - 4), point(dx + 4, dy + 4)], accent, "#F8F4EB", S
        )
        text(x, y - 24, index, 18, 3, accent)
        text(x + 44, y - 24, caption, 19, 1, limit=140)
        for line in range(0, len(detail), 11):
            text(x, y + 23 + line * 2, detail[line : line + 11], 16, 0, GREY, limit=184)

    a1, a2, a3, a4 = card["geometry_anchors"].values()
    callout(True, 285, X - shoulder, 266, "A1", "肩峰支点", a1)
    rp = card["reveal_points"][0]
    dx, dy = {"placket": (edge, 345), "cuff": (148, 570), "hem": (35, 552)}.get(
        rp["point"], (29, 271)
    )
    if n in (2, 8, 10, 14, 16) and rp["point"] == "collar":
        dx, dy = 10, 270
    if n in (4, 13):
        dx, dy = 29, 230
    callout(
        False, 378, X + dx, dy, "01", rp["desc"], f"{rp['amount_cm']:g} cm   /   试穿值"
    )
    callout(True, 500, X - 22, 538, "A2", "腰部转折", a2)
    callout(False, 643, X + w - 8, 720, "A3", "垂落直线", a3)
    callout(True, 837, X - 104, 950, "A4", "鞋头承托", a4)
    text(666, 829, "SURFACE", 15, 2, GOLD)
    rule([(666, 849), (848, 849)])
    for j, label in enumerate(card["texture_axes"]):
        text(666, 870 + j * 25, label, 16, 0, GREY)
    rule([(45, 1002), (855, 1002)], INK, 1.2)
    text(
        45,
        1031,
        "衣片分区实测   /   含对照鞋" if ap == 7 else "衣片分区实测   /   不含鞋履",
        17,
        1,
    )
    text(855, 1031, "参考配比     60  /  30  /  10", 16, 0, GREY, "rm")
    hist = mask.histogram()[1 : len(colors) + 1]
    total = sum(hist)
    ratios = [round(v / total, 5) for v in hist]
    ratios[0] = round(1 - sum(ratios[1:]), 5)
    for entry, value in zip(swatches, ratios):
        entry["ratio"] = value
    pos = 45
    for j, (swatch, ratio) in enumerate(zip(swatches, ratios)):
        end = pos + 810 * ratio
        draw.rectangle([point(pos, 1059), point(end, 1083)], colors[j])
        pos = end
        text(
            45 + j * 810 / len(colors),
            1109,
            swatch["name"] + "   " + format(100 * ratio, ".1f") + "%",
            16,
            0,
            limit=800 / len(colors) - 9,
        )
    text(
        45,
        1160,
        "F  /  02      "
        + ("COUNTEREXAMPLE     " + card["fatal_code"] if ap else "ANATOMY    ATLAS")
        + "     ·     "
        + card["source_case"]
        + "     /     REDRAWN",
        14,
        2,
        GREY,
    )
    text(855, 1155, cid, 31, 3, GOLD, "rm")
    return canvas.resize((900, 1200), Image.Resampling.LANCZOS)


def main(sync):
    OUT.mkdir(exist_ok=True)
    preview = Image.new("RGB", (4 * 315, 4 * 420), "#C8C4B9")
    for file in ["cards.jsonl", "anti_patterns.jsonl"]:
        source = ROOT / file
        rows = [json.loads(s) for s in source.read_text("utf8").splitlines()]
        for i, card in enumerate(rows):
            image = render(card)
            image.save(OUT / (card["card_id"] + "_diagram.png"))
            if card["polarity"] == "positive":
                preview.paste(
                    image.resize((312, 416), Image.Resampling.LANCZOS),
                    (i % 4 * 315 + 1, i // 4 * 420 + 2),
                )
        if sync:
            source.write_text(
                "".join(
                    json.dumps(c, ensure_ascii=False, separators=(",", ":")) + "\n"
                    for c in rows
                ),
                encoding="utf8",
            )
    preview.save(OUT / "preview_diagrams.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync", action="store_true")
    main(parser.parse_args().sync)
