import math
import os
import struct
import sys
import zlib

S = 2
W = 1024 * S
H = 1024 * S
canvas = bytearray(W * H * 3)

OUTLINE = (74, 44, 20)
WALL = (255, 243, 214)
FLOOR = (231, 190, 143)
FLOOR_DARK = (214, 168, 116)
ORANGE = (245, 158, 66)
ORANGE_DARK = (217, 119, 6)
ORANGE_LIGHT = (255, 190, 110)
CREAM = (255, 241, 214)
TEAL = (15, 181, 168)
TEAL_DARK = (10, 145, 135)
TEAL_LIGHT = (95, 220, 208)
PINK = (249, 168, 184)
PINK_DARK = (236, 120, 145)
CAN_BODY = (225, 232, 236)
CAN_DARK = (150, 165, 172)
WHITE = (255, 255, 255)


def _set(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        canvas[i] = c[0]
        canvas[i + 1] = c[1]
        canvas[i + 2] = c[2]


def _span(y, x0, x1, c):
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 >= W:
        x1 = W - 1
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    row = bytes(c) * (x1 - x0 + 1)
    canvas[i:i + len(row)] = row


def fill_rect(x0, y0, x1, y1, c):
    x0 = int(x0 * S); y0 = int(y0 * S); x1 = int(x1 * S); y1 = int(y1 * S)
    for y in range(y0, y1 + 1):
        _span(y, x0, x1, c)


def ellipse(cx, cy, rx, ry, c):
    cx = cx * S; cy = cy * S; rx = rx * S; ry = ry * S
    y0 = int(cy - ry); y1 = int(cy + ry)
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry if ry else 0.0
        if t < -1.0 or t > 1.0:
            continue
        dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
        _span(y, int(cx - dx), int(cx + dx), c)


def ellipse_o(cx, cy, rx, ry, c, ow=5):
    ellipse(cx, cy, rx + ow, ry + ow, OUTLINE)
    ellipse(cx, cy, rx, ry, c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def polygon(points, c):
    pts = [(x * S, y * S) for (x, y) in points]
    ys = [p[1] for p in pts]
    y0 = int(min(ys)); y1 = int(max(ys))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i]), int(xs[i + 1]), c)


def thick_line(x1, y1, x2, y2, w, c):
    x1 *= S; y1 *= S; x2 *= S; y2 *= S; w *= S
    r = w / 2.0
    minx = int(min(x1, x2) - r - 1); maxx = int(max(x1, x2) + r + 1)
    miny = int(min(y1, y2) - r - 1); maxy = int(max(y1, y2) + r + 1)
    dx = x2 - x1; dy = y2 - y1
    l2 = dx * dx + dy * dy
    for y in range(miny, maxy + 1):
        for x in range(minx, maxx + 1):
            if l2 == 0:
                d = math.hypot(x - x1, y - y1)
            else:
                t = ((x - x1) * dx + (y - y1) * dy) / l2
                t = max(0.0, min(1.0, t))
                d = math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))
            if d <= r:
                _set(x, y, c)


def polyline(points, w, c):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1], w, c)
    for (x, y) in points:
        circle(x, y, w / 2.0, c)


def poly_outline(points, w=6):
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        thick_line(x1, y1, x2, y2, w, OUTLINE)


def arc(cx, cy, r, a0, a1, w, c):
    steps = max(8, int(abs(a1 - a0) * r / 3.0))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), w / 2.0, c)


def pawprint(cx, cy, rot, scale=1.05):
    # main pad ~64x48 at scale 1 + 4 toes, rotated by rot radians; scale enlarges
    cosr = math.cos(rot); sinr = math.sin(rot)
    def rotp(x, y):
        return (cx + (x * cosr - y * sinr) * scale, cy + (x * sinr + y * cosr) * scale)
    toes = [(-30, -31), (-10, -39), (10, -39), (30, -31)]
    for (tx, ty) in toes:
        px, py = rotp(tx, ty)
        circle(px, py, 12 * scale, TEAL)
    # main pad: smooth rotated ellipse as a polygon
    pad = []
    for i in range(28):
        a = 2 * math.pi * i / 28
        pad.append(rotp(34 * math.cos(a), 25 * math.sin(a)))
    polygon(pad, TEAL)


def star(cx, cy, r_out, r_in, c):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polygon(pts, c)
    circle(cx, cy, r_in * 0.8, c)


def draw():
    # background
    fill_rect(0, 0, 1024, 700, WALL)
    fill_rect(0, 700, 1024, 1024, FLOOR)
    fill_rect(0, 694, 1024, 706, OUTLINE)
    # floor planks hint
    for fx in (120, 340, 560, 780):
        thick_line(fx, 706, fx - 40, 1024, 4, FLOOR_DARK)

    # ---- paint puddle bottom-left ----
    ellipse(235, 885, 150, 50, TEAL)
    ellipse(140, 858, 78, 33, TEAL)
    ellipse(325, 908, 62, 30, TEAL)
    ellipse(240, 872, 85, 24, TEAL_LIGHT)

    # ---- tipped paint can on its side ----
    # body: tilted rectangle from (70,760) to (300,900)
    body = [(95, 735), (285, 790), (255, 900), (65, 845)]
    polygon(body, CAN_BODY)
    # label band
    band = [(140, 752), (235, 780), (218, 878), (122, 850)]
    polygon(band, TEAL)
    # mouth rim (ellipse-ish at right end)
    ellipse_o(272, 845, 34, 58, CAN_DARK, 5)
    ellipse(272, 845, 22, 44, TEAL_DARK)
    ellipse(272, 845, 14, 30, TEAL)
    # bottom rim hint
    ellipse_o(80, 790, 20, 52, CAN_DARK, 5)
    ellipse(80, 790, 11, 38, CAN_BODY)
    poly_outline(body, 7)
    # paint dripping from mouth to puddle
    polyline([(285, 880), (300, 905), (295, 925)], 14, TEAL)
    circle(300, 930, 12, TEAL)

    # ---- pawprint trail: puddle -> cat, 6 prints alternating ----
    # classic pawprints, toes up, alternating left/right along an S-curve
    prints = [
        (395, 960, -0.25),
        (455, 882, 0.25),
        (512, 958, -0.20),
        (562, 885, 0.20),
        (602, 952, -0.10),
        (625, 900, 0.05),
    ]
    for (px, py, r) in prints:
        pawprint(px, py, r)

    # ---- tail (behind body, curls around right side) ----
    tail = [(795, 815), (855, 845), (895, 815), (905, 755), (892, 700), (868, 660)]
    polyline(tail, 58, OUTLINE)
    polyline(tail, 44, ORANGE)
    # tail stripes
    thick_line(892, 800, 866, 826, 12, ORANGE_DARK)
    thick_line(904, 740, 876, 748, 12, ORANGE_DARK)
    # teal-dipped tip: last stretch painted teal, outlined cap
    polyline([(886, 712), (868, 660)], 46, OUTLINE)
    polyline([(886, 712), (868, 660)], 36, TEAL)

    # ---- body ----
    ellipse_o(660, 705, 172, 185, ORANGE, 6)
    # back stripes
    for (sx, sy) in [(545, 640), (535, 700), (550, 760)]:
        thick_line(sx, sy, sx + 34, sy + 8, 13, ORANGE_DARK)
    # cream chest
    ellipse(660, 735, 88, 120, CREAM)

    # ---- planted front leg + paw standing in last print ----
    polyline([(620, 775), (620, 858)], 66, OUTLINE)
    polyline([(620, 775), (620, 858)], 52, ORANGE)
    ellipse_o(620, 875, 52, 28, ORANGE, 5)
    # teal toes on planted paw (big, thumbnail-readable)
    for tx in (588, 612, 636, 658):
        circle(tx, 860, 12, TEAL)
    # other front paw resting beside, clean of teal
    polyline([(705, 790), (705, 860)], 60, OUTLINE)
    polyline([(705, 790), (705, 860)], 47, ORANGE)
    ellipse_o(705, 878, 50, 26, ORANGE, 5)
    thick_line(692, 864, 692, 880, 5, OUTLINE)
    thick_line(716, 864, 716, 880, 5, OUTLINE)
    # haunch shading curves tucked inside the body silhouette
    arc(545, 820, 30, math.radians(30), math.radians(150), 6, ORANGE_DARK)
    arc(778, 820, 30, math.radians(30), math.radians(150), 6, ORANGE_DARK)

    # ---- raised paw arm (viewer-left of head, prim pose) ----
    polyline([(550, 650), (492, 540), (470, 430)], 68, OUTLINE)
    polyline([(550, 650), (492, 540), (470, 430)], 54, ORANGE)
    # raised paw pad facing viewer
    ellipse_o(462, 350, 70, 78, ORANGE_LIGHT, 6)
    # BIG teal pad + toe beans
    ellipse(462, 374, 38, 31, TEAL)
    for (tx, ty) in [(416, 320), (444, 302), (476, 302), (504, 320)]:
        circle(tx, ty, 15, TEAL)
    # one teal drip off the pad
    polyline([(470, 398), (472, 428)], 9, TEAL)
    circle(472, 434, 8, TEAL)

    # ---- head ----
    # ears first (behind head circle)
    ear_l = [(545, 300), (530, 165), (640, 235)]
    ear_r = [(775, 300), (790, 165), (680, 235)]
    polygon(ear_l, ORANGE); poly_outline(ear_l, 7)
    polygon(ear_r, ORANGE); poly_outline(ear_r, 7)
    polygon([(558, 272), (550, 200), (612, 240)], PINK)
    polygon([(762, 272), (770, 200), (708, 240)], PINK)
    # head
    ellipse_o(660, 380, 150, 140, ORANGE, 6)
    # forehead stripes
    for sx in (615, 660, 705):
        thick_line(sx, 252, sx, 292, 13, ORANGE_DARK)
    # teal splat star on forehead (clear of the stripes)
    star(752, 300, 26, 11, TEAL)
    circle(782, 278, 7, TEAL)
    circle(728, 272, 6, TEAL)
    # muzzle cream
    ellipse(660, 455, 78, 52, CREAM)
    # closed serene eyes: gentle downward-bowing arcs (arch shape)
    arc(595, 385, 30, math.radians(200), math.radians(340), 9, OUTLINE)
    arc(725, 385, 30, math.radians(200), math.radians(340), 9, OUTLINE)
    # nose
    polygon([(645, 432), (675, 432), (660, 450)], PINK_DARK)
    # serene slight smile
    arc(660, 452, 26, math.radians(25), math.radians(155), 7, OUTLINE)
    # whiskers
    for (x1, y1, x2, y2) in [(575, 445, 490, 432), (575, 460, 492, 462),
                             (745, 445, 830, 432), (745, 460, 828, 462)]:
        thick_line(x1, y1, x2, y2, 4, OUTLINE)


def downscale():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        for x in range(1024):
            r = g = b = 0
            for dy in (0, 1):
                base = ((2 * y + dy) * W + 2 * x) * 3
                for dx in (0, 1):
                    i = base + dx * 3
                    r += canvas[i]; g += canvas[i + 1]; b += canvas[i + 2]
            o = (y * 1024 + x) * 3
            out[o] = r // 4; out[o + 1] = g // 4; out[o + 2] = b // 4
    return out


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(pixels, path):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw()
    pixels = downscale()
    if os.path.isdir("/output"):
        path = "/output/entry.png"
    else:
        path = "./entry.png"
    write_png(pixels, path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
