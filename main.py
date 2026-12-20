#!/usr/bin/env python3
"""One wordless picture: the reindeer asleep in the sleigh, Santa pulling it.

Pure standard library. Renders a deterministic 1600x1200 PNG to
$MAKEFUN_OUTPUT_DIR/image.png (falling back to ./output/image.png).
"""
import math
import os
import struct
import zlib

W, H = 1600, 1200

# palette
INK = (24, 28, 58)
CREAM = (255, 243, 214)
MOON = (255, 236, 180)
SNOW = (240, 247, 255)
SNOW_SH = (190, 212, 240)
RED = (205, 32, 45)
RED_DK = (150, 20, 38)
RED_LT = (238, 84, 84)
GOLD = (247, 183, 49)
GOLD_DK = (196, 128, 26)
GREEN = (27, 122, 82)
GREEN_DK = (16, 84, 60)
BROWN = (146, 92, 52)
BROWN_DK = (104, 62, 34)
BROWN_LT = (186, 130, 80)
TAN = (232, 196, 150)
SKIN = (255, 205, 168)
PINK = (244, 130, 150)
TEAL = (38, 166, 178)
PURPLE = (108, 72, 160)
BRICK = (150, 70, 62)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i:i + 3] = bytes(c)

    def span(self, y, x0, x1, c):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, int(x0), int(x1), c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(self.h - 1, int(max(ys))) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(round(nodes[i])), int(round(nodes[i + 1])), c)

    def ellipse(self, cx, cy, rx, ry, c, rot=0.0):
        ca, sa = math.cos(rot), math.sin(rot)
        ext = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
        exty = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
        for y in range(max(0, int(cy - exty)), min(self.h - 1, int(cy + exty)) + 1):
            dy = y - cy
            # solve for x range on the rotated ellipse
            # ((dx*ca+dy*sa)/rx)^2 + ((-dx*sa+dy*ca)/ry)^2 = 1
            A = (ca / rx) ** 2 + (sa / ry) ** 2
            B = 2 * dy * (ca * sa / rx ** 2 - sa * ca / ry ** 2)
            Cc = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1
            disc = B * B - 4 * A * Cc
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            x0 = cx + (-B - sq) / (2 * A)
            x1 = cx + (-B + sq) / (2 * A)
            self.span(y, int(round(x0)), int(round(x1)), c)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def disc_stamp(self, cx, cy, r, c):
        r = max(1.0, r)
        for y in range(int(cy - r), int(cy + r) + 1):
            dy = y - cy
            if abs(dy) > r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            self.span(y, int(round(cx - dx)), int(round(cx + dx)), c)

    def line(self, pts, width, c):
        r = width / 2.0
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            dist = math.hypot(x1 - x0, y1 - y0)
            steps = max(1, int(dist / max(1.0, r * 0.55)))
            for s in range(steps + 1):
                t = s / steps
                self.disc_stamp(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, c)

    def arc(self, cx, cy, rx, ry, a0, a1, width, c, rot=0.0):
        pts = []
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        ca, sa = math.cos(rot), math.sin(rot)
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.line(pts, width, c)

    def ellipse_outline(self, cx, cy, rx, ry, width, c, rot=0.0):
        self.arc(cx, cy, rx, ry, 0, math.tau, width, c, rot)

    def poly_outline(self, pts, width, c):
        self.line(list(pts) + [pts[0]], width, c)

    def star(self, cx, cy, r, c):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        self.poly(pts, c)

    def save_png(self, path):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.buf[y * stride:(y + 1) * stride]

        def chunk(kind, data):
            out = struct.pack(">I", len(data)) + kind + data
            out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
            return out

        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        png += chunk(b"IEND", b"")
        with open(path, "wb") as f:
            f.write(png)
        os.chmod(path, 0o644)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def draw(cv):
    # ---- sky -------------------------------------------------------------
    top, mid, low = (13, 22, 66), (35, 48, 110), (86, 92, 160)
    for y in range(H):
        t = y / H
        c = lerp(top, mid, t * 2) if t < 0.5 else lerp(mid, low, (t - 0.5) * 2)
        cv.span(y, 0, W - 1, c)
    # deterministic stars
    seed = 1234567
    for _ in range(220):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % W
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % 760
        r = 2 + (seed >> 8) % 3
        cv.circle(x, y, r, (255, 248, 220) if r > 3 else (190, 205, 245))
    cv.star(210, 150, 16, CREAM)
    cv.star(560, 110, 12, CREAM)
    cv.star(1010, 150, 13, CREAM)
    # moon with halo and craters
    cv.circle(1365, 215, 178, (58, 70, 140))
    cv.circle(1365, 215, 150, MOON)
    for cx, cy, r in ((1310, 165, 26), (1425, 260, 34), (1345, 300, 18), (1450, 150, 16)):
        cv.circle(cx, cy, r, (238, 214, 150))
    cv.ellipse_outline(1365, 215, 150, 150, 7, INK)

    # ---- distant rooftops -------------------------------------------------
    cv.poly([(0, 900), (180, 820), (360, 900), (360, 1200), (0, 1200)], (30, 38, 84))
    cv.poly([(1180, 880), (1400, 790), (1600, 880), (1600, 1200), (1180, 1200)], (30, 38, 84))
    for x, y in ((90, 960), (220, 1010), (1280, 950), (1470, 1000)):
        cv.rect(x, y, x + 46, y + 58, (255, 196, 86))
        cv.line([(x + 23, y), (x + 23, y + 58)], 5, INK)
        cv.line([(x, y + 29), (x + 46, y + 29)], 5, INK)

    # chimney with smoke, behind the sleigh's tail
    cv.rect(38, 668, 152, 1012, BRICK)
    for y in range(712, 1000, 44):
        cv.line([(38, y), (152, y)], 5, (116, 50, 46))
    cv.poly_outline([(38, 668), (152, 668), (152, 1012), (38, 1012)], 8, INK)
    cv.ellipse(95, 668, 82, 28, SNOW)
    cv.ellipse_outline(95, 668, 82, 28, 6, INK)
    for cx, cy, r in ((100, 592, 30), (132, 522, 42), (182, 442, 52)):
        cv.circle(cx, cy, r, (205, 216, 242))
        cv.arc(cx, cy, r, r, math.pi * 0.9, math.pi * 1.9, 6, INK)

    # ---- main snowy roof ---------------------------------------------------
    cv.poly([(0, 1010), (1600, 905), (1600, 1200), (0, 1200)], (43, 54, 104))
    cv.poly([(0, 1010), (1600, 905), (1600, 985), (0, 1095)], SNOW)
    cv.poly([(0, 1062), (1600, 955), (1600, 985), (0, 1095)], SNOW_SH)
    cv.line([(0, 1012), (1600, 907)], 8, INK)
    # drag marks / footprints in the snow
    for i in range(7):
        x = 120 + i * 95
        y = 1128 - i * 7
        cv.ellipse(x, y, 30, 10, SNOW_SH, rot=-0.06)
    cv.line([(520, 1090), (1480, 1018)], 10, SNOW_SH)
    cv.line([(520, 1130), (1480, 1058)], 10, SNOW_SH)

    # string of coloured bulbs along the eave
    bulb_cols = [RED_LT, GOLD, TEAL, PINK, (140, 230, 140)]
    pts = []
    for i in range(41):
        x = 30 + i * 39
        y = 1108 - i * 2.6 + 20 * math.sin(i * math.pi / 5)
        pts.append((x, y))
    cv.line(pts, 5, INK)
    for i in range(0, 41, 2):
        x, y = pts[i]
        cv.circle(x, y + 16, 13, bulb_cols[(i // 2) % len(bulb_cols)])
        cv.circle(x - 4, y + 11, 4, CREAM)

    # ---- sleigh -------------------------------------------------------------
    # runners
    cv.line([(630, 1012), (900, 995), (1300, 980), (1475, 972)], 20, GOLD_DK)
    cv.line([(630, 1012), (900, 995), (1300, 980), (1475, 972)], 9, GOLD)
    cv.arc(645, 982, 46, 42, math.pi * 0.4, math.pi * 1.75, 16, GOLD_DK)
    for x in (800, 1080, 1340):
        cv.line([(x, 918), (x - 14, 998)], 18, GOLD_DK)
    # body
    body = [(675, 720), (730, 855), (855, 940), (1230, 928), (1415, 855),
            (1478, 665), (1405, 625), (1330, 700), (905, 700), (730, 688)]
    cv.poly(body, RED)
    cv.poly([(760, 880), (880, 945), (1240, 930), (1420, 860), (1400, 800),
             (900, 845), (790, 815)], RED_DK)
    cv.poly_outline(body, 10, INK)
    cv.line([(725, 770), (900, 745), (1400, 725)], 14, GOLD)
    cv.line([(760, 835), (1050, 815), (1395, 790)], 8, GOLD)
    for x in (880, 1080, 1280):
        cv.star(x, 782, 20, GOLD)
    # runner supports drawn over the body so sleigh and runner read as one
    for x, top in ((820, 905), (1090, 918), (1345, 888)):
        cv.line([(x, top), (x - 12, 992)], 20, GOLD_DK)
        cv.line([(x, top), (x - 12, 992)], 10, GOLD)
    # front curl
    cv.arc(700, 720, 62, 58, math.pi * 0.2, math.pi * 1.9, 22, GOLD_DK)
    cv.arc(700, 720, 62, 58, math.pi * 0.2, math.pi * 1.9, 10, GOLD)
    cv.circle(700, 720, 17, GOLD)

    # presents piled in the sleigh (the reindeer's mattress)
    def present(x, y, w, h, box, ribbon, rot=0.0):
        ca, sa = math.cos(rot), math.sin(rot)
        corners = []
        for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)):
            corners.append((x + dx * ca - dy * sa, y + dx * sa + dy * ca))
        cv.poly(corners, box)
        cv.poly_outline(corners, 7, INK)
        cv.line([(x - (w/2) * ca, y - (w/2) * sa), (x + (w/2) * ca, y + (w/2) * sa)], 13, ribbon)
        cv.line([(x + (h/2) * sa, y - (h/2) * ca), (x - (h/2) * sa, y + (h/2) * ca)], 13, ribbon)

    present(1195, 462, 175, 125, GREEN, GOLD, rot=0.10)
    present(790, 790, 165, 120, PURPLE, PINK, rot=-0.10)
    present(1418, 745, 150, 120, TEAL, CREAM, rot=0.18)
    # gift sack behind
    cv.ellipse(985, 468, 92, 76, (122, 82, 48), rot=0.3)
    cv.ellipse_outline(985, 468, 92, 76, 8, INK, rot=0.3)
    cv.poly([(950, 408), (1015, 380), (1042, 432), (968, 452)], (150, 104, 60))
    cv.poly_outline([(950, 408), (1015, 380), (1042, 432), (968, 452)], 7, INK)

    # ---- the reindeer, belly-up asleep on the presents ----------------------
    # legs kicked up in the air (behind body)
    def leg(hip, knee, hoof):
        cv.line([hip, knee], 52, BROWN_DK)
        cv.line([hip, knee], 40, BROWN)
        cv.line([knee, hoof], 42, BROWN_DK)
        cv.line([knee, hoof], 31, BROWN_LT)
        cv.ellipse(hoof[0], hoof[1], 34, 24, INK, rot=0.5)
        cv.line([(hoof[0] - 4, hoof[1] - 20), (hoof[0] + 8, hoof[1] + 18)], 6, SNOW_SH)

    leg((1210, 585), (1310, 445), (1240, 340))
    leg((1025, 560), (1085, 400), (1005, 310))
    # tail
    cv.ellipse(1372, 650, 58, 34, CREAM, rot=0.7)
    cv.ellipse_outline(1372, 650, 58, 34, 7, INK, rot=0.7)
    # body
    cv.ellipse(1075, 645, 335, 158, BROWN, rot=-0.10)
    cv.ellipse_outline(1075, 645, 335, 158, 10, INK, rot=-0.10)
    # cream belly facing the sky
    cv.ellipse(1105, 615, 185, 76, TAN, rot=-0.10)
    cv.ellipse(1105, 606, 148, 58, CREAM, rot=-0.10)
    cv.ellipse(1300, 640, 105, 118, BROWN_LT, rot=0.25)
    cv.arc(1300, 640, 105, 118, math.pi * 0.6, math.pi * 1.7, 8, BROWN_DK, rot=0.25)
    cv.ellipse(905, 625, 92, 105, BROWN_LT, rot=-0.2)
    cv.arc(905, 625, 92, 105, math.pi * 1.1, math.pi * 2.1, 8, BROWN_DK, rot=-0.2)
    for bx, by in ((950, 720), (1080, 745), (1220, 725), (980, 565), (1245, 575)):
        cv.arc(bx, by, 52, 26, math.pi * 0.1, math.pi * 0.9, 7, BROWN_DK)
    cv.arc(1075, 645, 300, 128, math.pi * 0.15, math.pi * 0.75, 9, BROWN_LT, rot=-0.10)
    # front legs up, one draped over the sleigh side
    leg((905, 580), (820, 430), (885, 330))
    cv.line([(930, 700), (905, 830)], 50, BROWN_DK)
    cv.line([(930, 700), (905, 830)], 38, BROWN)
    cv.ellipse(902, 858, 36, 26, INK, rot=0.2)

    # harness half on: one strap buckled, one loose and dangling with bells
    cv.line([(1015, 500), (1065, 760)], 34, GREEN_DK)
    cv.line([(1015, 500), (1065, 760)], 24, GREEN)
    cv.rect(1018, 612, 1078, 668, GOLD)
    cv.rect(1032, 626, 1064, 654, GREEN_DK)
    cv.poly_outline([(1018, 612), (1078, 612), (1078, 668), (1018, 668)], 6, INK)
    # loose strap flapping off the belly, unbuckled end with bells
    cv.line([(1180, 545), (1300, 640), (1335, 790), (1285, 905)], 30, GREEN_DK)
    cv.line([(1180, 545), (1300, 640), (1335, 790), (1285, 905)], 20, GREEN)
    for x, y in ((1318, 720), (1332, 800), (1305, 875)):
        cv.circle(x, y, 21, GOLD)
        cv.circle(x - 6, y - 7, 6, CREAM)
        cv.line([(x - 14, y + 9), (x + 14, y + 9)], 5, GOLD_DK)
    # collar, slipped sideways
    cv.arc(845, 640, 95, 120, math.pi * 0.55, math.pi * 1.65, 30, RED_DK, rot=0.35)
    cv.arc(845, 640, 95, 120, math.pi * 0.55, math.pi * 1.65, 19, RED, rot=0.35)
    for a in (0.75, 1.0, 1.25, 1.5):
        x = 845 + 95 * math.cos(a * math.pi)
        y = 640 + 120 * math.sin(a * math.pi)
        cv.circle(x, y, 16, GOLD)
        cv.circle(x - 5, y - 5, 5, CREAM)

    # head hanging over the front of the sleigh, fast asleep
    # antlers first
    def antler(base, pts, branches):
        cv.line([base] + pts, 17, (96, 64, 40))
        cv.line([base] + pts, 10, (150, 110, 70))
        for b0, b1 in branches:
            cv.line([b0, b1], 13, (96, 64, 40))
            cv.line([b0, b1], 7, (150, 110, 70))

    antler((770, 520), [(735, 400), (700, 300)],
           [((748, 445), (665, 405)), ((722, 350), (640, 335)), ((710, 315), (735, 225))])
    antler((835, 505), [(845, 380), (880, 285)],
           [((842, 430), (925, 395)), ((862, 330), (945, 330)), ((878, 300), (845, 215))])
    # a bauble and tinsel caught on one antler
    cv.line([(700, 300), (700, 345)], 5, GOLD)
    cv.circle(700, 368, 24, TEAL)
    cv.circle(691, 359, 7, CREAM)
    cv.star(880, 270, 22, GOLD)
    # ears
    cv.ellipse(700, 545, 58, 30, BROWN_DK, rot=0.65)
    cv.ellipse(700, 545, 38, 18, PINK, rot=0.65)
    cv.ellipse(905, 530, 58, 30, BROWN_DK, rot=-0.55)
    cv.ellipse(905, 530, 38, 18, PINK, rot=-0.55)
    # skull + muzzle
    cv.ellipse(800, 600, 128, 112, BROWN, rot=0.25)
    cv.ellipse_outline(800, 600, 128, 112, 9, INK, rot=0.25)
    cv.ellipse(712, 672, 92, 68, TAN, rot=0.35)
    cv.ellipse_outline(712, 672, 92, 68, 8, INK, rot=0.35)
    # glowing red nose with halo
    cv.circle(648, 700, 58, (150, 60, 90))
    cv.circle(648, 700, 42, RED_LT)
    cv.circle(648, 700, 30, RED)
    cv.circle(636, 688, 10, (255, 210, 200))
    cv.ellipse_outline(648, 700, 42, 42, 6, INK)
    # closed eye, contented arc; raised brow; cheek blush
    cv.arc(782, 592, 34, 26, math.pi * 0.15, math.pi * 0.95, 10, INK)
    cv.arc(782, 552, 36, 20, math.pi * 1.15, math.pi * 1.85, 8, BROWN_DK)
    cv.ellipse(845, 650, 34, 20, PINK, rot=0.3)
    # sleep mask pushed up on the forehead
    cv.line([(705, 520), (800, 478), (900, 512)], 16, TEAL)
    cv.ellipse(800, 500, 88, 42, TEAL, rot=-0.05)
    cv.ellipse_outline(800, 500, 88, 42, 7, INK, rot=-0.05)
    cv.star(765, 498, 17, GOLD)
    cv.star(838, 502, 13, CREAM)
    # tongue lolling out, a drool drop
    cv.ellipse(672, 748, 30, 44, PINK, rot=0.35)
    cv.ellipse_outline(672, 748, 30, 44, 6, INK, rot=0.35)
    cv.line([(668, 718), (678, 772)], 5, (214, 92, 120))
    cv.poly([(640, 800), (622, 845), (640, 868), (660, 845)], TEAL)
    # untouched carrot beside the head
    cv.poly([(585, 795), (500, 845), (600, 838)], (240, 130, 40))
    cv.poly_outline([(585, 795), (500, 845), (600, 838)], 6, INK)
    cv.line([(588, 800), (625, 760)], 10, GREEN)
    cv.line([(592, 806), (640, 790)], 10, GREEN)

    # big sleepy Zzz rising from the nose
    def zed(cx, cy, s, c):
        pts = [(cx - s, cy - s), (cx + s, cy - s), (cx - s, cy + s), (cx + s, cy + s)]
        cv.line(pts, max(9, s // 3), INK)
        cv.line(pts, max(6, s // 4), c)

    zed(612, 500, 32, (200, 225, 255))
    zed(560, 385, 46, (215, 235, 255))
    zed(478, 245, 64, CREAM)

    # alarm clock ringing unheard on the sleigh's back corner
    cv.circle(1448, 585, 62, CREAM)
    cv.ellipse_outline(1448, 585, 62, 62, 12, GOLD_DK)
    cv.circle(1402, 520, 26, GOLD)
    cv.circle(1494, 520, 26, GOLD)
    cv.line([(1420, 545), (1395, 500)], 10, GOLD_DK)
    cv.line([(1476, 545), (1501, 500)], 10, GOLD_DK)
    cv.line([(1448, 585), (1448, 540)], 9, INK)   # midnight: both hands up
    cv.line([(1448, 585), (1478, 560)], 9, RED)
    cv.circle(1448, 585, 9, INK)
    for r in (92, 122):
        cv.arc(1448, 585, r, r, math.pi * 1.15, math.pi * 1.5, 8, GOLD)
        cv.arc(1448, 585, r, r, math.pi * 1.5, math.pi * 1.85, 8, GOLD)

    # ---- Santa, harnessed and pulling the sleigh himself ---------------------
    # twin tow ropes from his hands low to the sleigh's front bar
    cv.line([(548, 762), (660, 822), (738, 862)], 16, (120, 84, 44))
    cv.line([(548, 762), (660, 822), (738, 862)], 9, (196, 156, 96))
    cv.line([(528, 818), (650, 878), (742, 908)], 14, (120, 84, 44))
    cv.line([(528, 818), (650, 878), (742, 908)], 8, (196, 156, 96))
    # legs in a wide straining stride, boots dug into the snow
    cv.poly([(310, 825), (200, 975), (292, 1005), (385, 868)], RED_DK)
    cv.poly_outline([(310, 825), (200, 975), (292, 1005), (385, 868)], 8, INK)
    cv.poly([(410, 840), (425, 995), (512, 990), (485, 855)], RED)
    cv.poly_outline([(410, 840), (425, 995), (512, 990), (485, 855)], 8, INK)
    cv.poly([(168, 978), (300, 978), (318, 1038), (152, 1038)], INK)   # back boot
    cv.poly([(408, 988), (538, 982), (566, 1042), (402, 1048)], INK)   # front boot
    cv.poly([(172, 950), (302, 950), (300, 982), (170, 982)], CREAM)
    cv.poly([(410, 960), (540, 954), (538, 986), (408, 992)], CREAM)
    for x, y in ((150, 1045), (205, 1062), (555, 1055), (600, 1040)):
        cv.ellipse(x, y, 34, 13, SNOW)                    # kicked-up snow
    # coat tilted hard into the pull, shoulders well left of his hips
    coat = [(285, 548), (445, 585), (512, 785), (478, 898), (300, 892), (232, 705)]
    cv.poly(coat, RED)
    cv.poly_outline(coat, 10, INK)
    cv.line([(368, 575), (398, 888)], 30, CREAM)          # fur trim
    cv.poly([(268, 738), (500, 762), (496, 828), (278, 805)], INK)  # belt
    cv.rect(372, 755, 438, 816, GOLD)
    cv.rect(389, 769, 421, 802, INK)
    cv.poly([(292, 862), (482, 868), (478, 898), (300, 892)], CREAM)  # hem
    # harness strap across Santa's chest (he is the reindeer now)
    cv.line([(292, 592), (482, 712)], 34, GREEN_DK)
    cv.line([(292, 592), (482, 712)], 23, GREEN)
    for x, y in ((340, 622), (392, 655), (442, 686)):
        cv.circle(x, y, 17, GOLD)
        cv.circle(x - 5, y - 5, 5, CREAM)
    # both arms hauling the ropes, hands clear of the reindeer's muzzle
    cv.line([(440, 632), (520, 700), (550, 758)], 58, RED_DK)
    cv.line([(440, 632), (520, 700), (550, 758)], 44, RED)
    cv.line([(330, 655), (440, 782), (530, 815)], 52, RED_DK)
    cv.line([(330, 655), (440, 782), (530, 815)], 39, RED)
    cv.circle(540, 752, 33, CREAM)                        # cuffs
    cv.circle(518, 810, 30, CREAM)
    cv.circle(558, 770, 27, SKIN)                         # hands gripping rope
    cv.ellipse_outline(558, 770, 27, 27, 6, INK)
    cv.circle(536, 824, 24, SKIN)
    cv.ellipse_outline(536, 824, 24, 24, 6, INK)
    # head turned back toward the reindeer, exasperated
    cv.circle(378, 472, 88, SKIN)
    cv.ellipse_outline(378, 472, 88, 88, 9, INK)
    cv.ellipse(322, 512, 25, 16, PINK)                    # cheek
    # rounded beard below the mouth line, with wavy bottom edge
    beard = [(302, 492), (312, 612), (352, 678), (398, 652), (428, 692),
             (462, 618), (468, 500), (430, 548), (392, 562), (348, 545)]
    cv.poly(beard, SNOW)
    cv.poly_outline(beard, 8, INK)
    for bx, by in ((345, 612), (400, 628), (438, 585)):
        cv.arc(bx, by, 26, 18, math.pi * 0.1, math.pi * 0.9, 6, SNOW_SH)
    cv.ellipse(432, 532, 34, 19, SNOW, rot=-0.15)         # moustache
    cv.circle(448, 500, 18, PINK)                         # nose, pointing back
    cv.ellipse_outline(448, 500, 18, 18, 5, INK)
    # eye glancing back at the sleeper, angled brow, flat mouth
    cv.circle(420, 462, 16, (255, 255, 255))
    cv.ellipse_outline(420, 462, 16, 16, 5, INK)
    cv.circle(430, 464, 7, INK)
    cv.line([(392, 428), (448, 444)], 12, SNOW)
    cv.line([(392, 428), (448, 444)], 6, INK)
    cv.line([(418, 552), (458, 546)], 8, INK)
    # hat flopping backward with the effort, brim above the eye
    cv.poly([(298, 432), (332, 318), (445, 288), (498, 368), (452, 432)], RED)
    cv.poly_outline([(298, 432), (332, 318), (445, 288), (498, 368), (452, 432)], 9, INK)
    cv.line([(445, 288), (522, 348), (538, 438)], 52, RED)
    cv.circle(540, 466, 34, SNOW)
    cv.ellipse_outline(540, 466, 34, 34, 7, INK)
    cv.ellipse(378, 420, 98, 30, SNOW, rot=0.05)
    cv.ellipse_outline(378, 420, 98, 30, 7, INK, rot=0.05)
    # sweat drops flying
    for x, y, s in ((272, 368, 16), (238, 442, 13), (500, 282, 12)):
        cv.poly([(x, y - s), (x - s * 0.7, y + s * 0.6), (x, y + s), (x + s * 0.7, y + s * 0.6)], TEAL)

    # falling snow in front, sparse and deterministic
    seed = 987654
    for _ in range(130):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % W
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % H
        cv.circle(x, y, 3 + (seed >> 9) % 4, (255, 255, 255))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas(W, H)
    draw(cv)
    cv.save_png(os.path.join(out_dir, "image.png"))


if __name__ == "__main__":
    main()
