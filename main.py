#!/usr/bin/env python3
"""Cat Is Innocent - a single-frame visual gag, rendered with pure stdlib.

Scene: an orange cat sits bolt upright in the perfect innocent pose
(paws neatly together, huge blameless eyes staring at the camera, a
slightly-too-perfect halo tilted above its ears) beside a giant pink
cake with one enormous bite missing from the corner nearest the cat.

Rendering: shapes are rasterised on a 2x supersampled canvas with
scanline span fills, box-downsampled to 1024x1024, and encoded as a
PNG with zlib+struct. No PIL or other third-party packages, fully
deterministic: two runs produce byte-identical output.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor
W = SIZE * SS        # canvas width/height in device pixels

# ---------------------------------------------------------------- palette
OUTLINE = (43, 32, 38)
WALL = (31, 111, 120)
WALL_DARK = (24, 90, 98)
BASEBOARD = (238, 226, 199)
FLOOR = (138, 75, 47)
FLOOR_LINE = (105, 54, 33)
RUG = (64, 51, 94)
RUG_RING = (92, 74, 128)

FUR = (240, 140, 52)
FUR_DARK = (205, 102, 32)
CREAM = (255, 240, 214)
INNER_EAR = (250, 170, 175)
NOSE = (240, 110, 130)
BLUSH = (248, 170, 140)
EYE_WHITE = (255, 255, 255)
PUPIL = (30, 24, 28)
HALO = (250, 200, 60)

FROSTING = (248, 110, 160)
FROSTING_DARK = (224, 84, 138)
SPONGE = (246, 215, 168)
CHOCOLATE = (105, 58, 38)
CHERRY = (214, 40, 57)
PLATE = (245, 242, 235)
PLATE_SHADE = (205, 200, 190)


class Canvas:
    """RGB canvas drawn in 1024-space coordinates, stored at SS scale."""

    def __init__(self, bg):
        self.buf = bytearray(bytes(bg) * (W * W))

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        row = y * W * 3
        self.buf[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self._span(y, int(x0 * SS), int(x1 * SS) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self._span(y, int(cx - dx), int(cx + dx), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, points, color):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            yc = y + 0.5
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    nodes.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i]), int(nodes[i + 1]), color)

    def line(self, p0, p1, width, color):
        """Thick line with round caps (quad + end circles)."""
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.polygon(
            [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
             (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
        self.circle(x0, y0, width / 2.0, color)
        self.circle(x1, y1, width / 2.0, color)

    def polyline(self, points, width, color):
        for a, b in zip(points, points[1:]):
            self.line(a, b, width, color)

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)

    def downsample(self):
        """Box-filter the SS canvas down to SIZE x SIZE RGB bytes."""
        src = self.buf
        out = bytearray(SIZE * SIZE * 3)
        stride = W * 3
        for y in range(SIZE):
            r0 = (2 * y) * stride
            r1 = r0 + stride
            o = y * SIZE * 3
            for x in range(SIZE):
                i = x * 6
                j = o + x * 3
                out[j] = (src[r0 + i] + src[r0 + i + 3] +
                          src[r1 + i] + src[r1 + i + 3] + 2) >> 2
                out[j + 1] = (src[r0 + i + 1] + src[r0 + i + 4] +
                              src[r1 + i + 1] + src[r1 + i + 4] + 2) >> 2
                out[j + 2] = (src[r0 + i + 2] + src[r0 + i + 5] +
                              src[r1 + i + 2] + src[r1 + i + 5] + 2) >> 2
        return bytes(out)


def outlined_ellipse(cv, cx, cy, rx, ry, fill, outline=9):
    cv.ellipse(cx, cy, rx + outline, ry + outline, OUTLINE)
    cv.ellipse(cx, cy, rx, ry, fill)


def outlined_circle(cv, cx, cy, r, fill, outline=9):
    outlined_ellipse(cv, cx, cy, r, r, fill, outline)


def draw_room(cv):
    cv.rect(0, 0, SIZE, 720, WALL)
    # subtle vertical wall panels so the backdrop is not a flat void
    for x in range(128, SIZE, 256):
        cv.rect(x, 0, x + 10, 700, WALL_DARK)
    cv.rect(0, 700, SIZE, 730, BASEBOARD)
    cv.rect(0, 700, SIZE, 708, OUTLINE)
    cv.rect(0, 730, SIZE, SIZE, FLOOR)
    for y in (810, 890, 970):
        cv.rect(0, y, SIZE, y + 6, FLOOR_LINE)
    # rug under cat and cake
    outlined_ellipse(cv, 520, 905, 465, 105, RUG, outline=8)
    cv.ellipse(520, 905, 420, 82, RUG_RING)
    cv.ellipse(520, 905, 392, 68, RUG)


def draw_cake(cv):
    # plate
    outlined_ellipse(cv, 810, 888, 178, 44, PLATE, outline=8)
    cv.ellipse(810, 882, 140, 30, PLATE_SHADE)
    # cake body with visible layers
    cv.rounded_rect(660, 600, 960, 878, 38, OUTLINE)
    cv.rounded_rect(672, 612, 948, 866, 30, SPONGE)
    cv.rect(672, 706, 948, 762, CHOCOLATE)
    cv.rect(672, 796, 948, 836, FROSTING_DARK)
    cv.rect(672, 762, 948, 768, OUTLINE)
    cv.rect(672, 836, 948, 842, OUTLINE)
    # frosting cap with drips running down the front
    cv.rounded_rect(650, 566, 970, 684, 44, OUTLINE)
    cv.rounded_rect(662, 578, 958, 672, 36, FROSTING)
    for x in (712, 786, 860, 928):
        cv.circle(x, 676, 34, OUTLINE)
        cv.circle(x, 674, 27, FROSTING)
    cv.rect(662, 600, 958, 668, FROSTING)
    # the one remaining cherry
    cv.polyline([(888, 512), (902, 488), (924, 478)], 9, CHOCOLATE)
    outlined_circle(cv, 885, 540, 40, CHERRY, outline=8)
    cv.circle(870, 524, 11, EYE_WHITE)
    # THE BITE: scalloped chunk missing from the corner nearest the cat.
    # Thin cream crescents offset toward the cake read as exposed sponge;
    # clipping to the cake silhouette keeps them from floating in the air.
    bites = [(690, 580, 62), (740, 552, 54), (648, 622, 40)]
    for cx, cy, r in bites:
        cv.circle(cx + 14, cy + 14, r, SPONGE)
    for cx, cy, r in bites:
        cv.circle(cx, cy, r, WALL)
    cv.rect(600, 470, 650, 684, WALL)   # left of the frosting edge
    cv.rect(650, 470, 830, 566, WALL)   # above the frosting top
    cv.rect(640, 470, 650, 684, WALL_DARK)  # restore the wall panel line


def draw_cat(cv):
    # tail curving up beside the body, cream tip, clear silhouette
    tail = [(228, 828), (142, 768), (104, 656), (112, 548)]
    cv.polyline(tail, 78, OUTLINE)
    cv.polyline(tail, 58, FUR)
    cv.line((110, 582), (112, 548), 58, CREAM)
    for p in ((116, 706), (105, 648)):
        cv.line((p[0] - 18, p[1] - 6), (p[0] + 18, p[1] + 6), 13, FUR_DARK)

    # body: upright pear, haunches, cream belly
    outlined_ellipse(cv, 370, 685, 228, 248, FUR, outline=10)
    outlined_ellipse(cv, 198, 836, 92, 78, FUR, outline=9)
    outlined_ellipse(cv, 542, 836, 88, 78, FUR, outline=9)
    cv.ellipse(370, 745, 128, 168, CREAM)
    for sx, sy in ((178, 640), (168, 712), (562, 640), (572, 712)):
        cv.line((sx, sy), (sx + (34 if sx < 370 else -34), sy + 16), 15, FUR_DARK)

    # ears (drawn before the head so their bases tuck behind it)
    cv.polygon([(182, 318), (208, 118), (372, 210)], OUTLINE)
    cv.polygon([(558, 318), (532, 118), (368, 210)], OUTLINE)
    cv.polygon([(200, 300), (222, 152), (344, 216)], FUR)
    cv.polygon([(540, 300), (518, 152), (396, 216)], FUR)
    # inner ears before the head, so only the part inside each ear shows
    cv.polygon([(226, 272), (240, 182), (314, 228)], INNER_EAR)
    cv.polygon([(514, 272), (500, 182), (426, 228)], INNER_EAR)

    # head
    outlined_circle(cv, 370, 382, 212, FUR, outline=10)
    # forehead stripes
    for x in (318, 370, 422):
        cv.line((x, 196), (x, 244), 16, FUR_DARK)
    # cheek stripes
    for sx, sy, ex in ((186, 420, 238), (192, 472, 240),
                       (554, 420, 502), (548, 472, 500)):
        cv.line((sx, sy), (ex, sy + 8), 13, FUR_DARK)

    # raised, blameless eyebrows: gentle high arcs, not a scowl
    cv.polyline([(234, 284), (284, 266), (334, 282)], 9, OUTLINE)
    cv.polyline([(406, 282), (456, 266), (506, 284)], 9, OUTLINE)

    # huge innocent eyes staring straight at the camera
    for cx in (284, 456):
        outlined_ellipse(cv, cx, 382, 58, 74, EYE_WHITE, outline=8)
        cv.circle(cx, 392, 31, PUPIL)
        cv.circle(cx - 11, 378, 11, EYE_WHITE)
        cv.circle(cx + 13, 404, 6, EYE_WHITE)

    # blush, nose, tiny w-mouth: the face of total innocence
    cv.ellipse(232, 486, 40, 24, BLUSH)
    cv.ellipse(508, 486, 40, 24, BLUSH)
    cv.polygon([(340, 452), (400, 452), (370, 484)], OUTLINE)
    cv.polygon([(348, 458), (392, 458), (370, 478)], NOSE)
    cv.line((370, 484), (370, 496), 7, OUTLINE)
    cv.polyline([(332, 492), (352, 508), (370, 496),
                 (388, 508), (408, 492)], 8, OUTLINE)

    # whiskers
    for sx, sy, ex, ey in ((300, 468, 128, 440), (302, 492, 138, 502),
                           (440, 468, 612, 440), (438, 492, 602, 502)):
        cv.line((sx, sy), (ex, ey), 7, CREAM)

    # front legs straight down, paws neatly together: perfect posture
    for x in (314, 428):
        cv.line((x, 724), (x, 876), 88, OUTLINE)
        cv.line((x, 724), (x, 876), 68, FUR)
        outlined_ellipse(cv, x, 896, 62, 40, CREAM, outline=8)
        for dx in (-22, 0, 22):
            cv.line((x + dx, 876), (x + dx, 900), 6, OUTLINE)

    # halo, tilted just a little too perfectly
    tilt = math.radians(-9)
    ring = []
    for i in range(49):
        a = 2 * math.pi * i / 48
        ex, ey = 122 * math.cos(a), 30 * math.sin(a)
        ring.append((370 + ex * math.cos(tilt) - ey * math.sin(tilt),
                     84 + ex * math.sin(tilt) + ey * math.cos(tilt)))
    cv.polyline(ring, 30, OUTLINE)
    cv.polyline(ring, 18, HALO)


def draw_evidence(cv):
    """The incriminating trail: one frosting clue, told three ways.

    Pink frosting is smeared on the cat's cheek and front paw (the paw
    nearest the cake), a single frosting pawprint sits on the rug
    between cake and cat, and crumbs scatter along the same path.
    Sprinkles on the surviving frosting match the colour on the cat,
    so the case solves itself at thumbnail size.
    """
    # sprinkles on the frosting that survived (kept clear of the bite)
    sprinkles = [
        (786, 612, EYE_WHITE), (838, 596, HALO), (892, 620, WALL),
        (930, 600, EYE_WHITE), (812, 644, HALO), (876, 652, EYE_WHITE),
        (922, 646, WALL), (758, 640, EYE_WHITE),
    ]
    for x, y, color in sprinkles:
        cv.line((x - 13, y + 6), (x + 13, y - 6), 10, color)

    # frosting smear on the cat's right cheek, dripping toward the mouth
    for cx, cy, r in ((518, 478, 30), (540, 500, 23), (498, 504, 21),
                      (524, 528, 15)):
        cv.circle(cx, cy, r, FROSTING)
    cv.line((524, 528), (520, 556), 18, FROSTING)
    cv.circle(520, 560, 10, FROSTING)
    # one whisker re-drawn over the smear so it reads as on the fur
    cv.line((440, 468), (612, 440), 7, CREAM)

    # the guilty front paw, coated in frosting, toe lines still visible
    outlined_ellipse(cv, 428, 892, 62, 40, FROSTING, outline=8)
    for cx, cy, r in ((392, 862, 22), (428, 852, 26), (464, 864, 20)):
        cv.circle(cx, cy, r, FROSTING)
    cv.line((462, 884), (466, 920), 18, FROSTING)
    cv.circle(466, 924, 10, FROSTING)
    for dx in (-22, 0, 22):
        cv.line((428 + dx, 876), (428 + dx, 902), 6, OUTLINE)

    # one frosting pawprint on the rug, toes pointing back to the cat
    cv.ellipse(588, 922, 34, 27, FROSTING)
    for cx, cy in ((548, 888), (580, 876), (614, 880), (640, 898)):
        cv.ellipse(cx, cy, 13, 17, FROSTING)

    # crumbs along the escape route
    for cx, cy, r, color in ((640, 952, 10, SPONGE), (676, 928, 8, FROSTING),
                             (612, 966, 7, CHOCOLATE), (706, 956, 9, SPONGE),
                             (556, 958, 8, FROSTING)):
        cv.circle(cx, cy, r, color)


def render():
    cv = Canvas(WALL)
    draw_room(cv)
    draw_cake(cv)
    draw_cat(cv)
    draw_evidence(cv)
    return cv.downsample()


def encode_png(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)  # filter type: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(encode_png(render()))
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
