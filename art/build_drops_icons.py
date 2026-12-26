#!/usr/bin/env python3
"""
방울 (BANGUL) — Hand-Crafted 48x48 4-Shade Game Boy DMG Icon & Action Atlas
Every noun, verb, opposite, and grammar concept across all 6 Cluster Units
is drawn on a crisp 48x48 pixel grid in our authentic 4-shade olive-paper DMG palette:
  C0 #182018 (Deep Ink) | C1 #566350 (Dark Olive) | C2 #a8b496 (Sage) | C3 #e5ebd7 (Paper Cream)

Outputs:
  - art/drops-icons.png
  - art/drops-icons.json
  - verify/drops-icons-inspect.png (2x visual QA contact sheet)
"""
import json, math, os, struct, zlib

C_NONE, C0, C1, C2, C3 = 0, 1, 2, 3, 4
IDX_RGBA = [
    (0, 0, 0, 0),
    (24, 32, 24, 255),
    (86, 99, 80, 255),
    (168, 180, 150, 255),
    (229, 235, 215, 255),
]
CH = {'.': 0, ' ': 0, '0': 1, '1': 2, '2': 3, '3': 4}


class Pix:
    def __init__(self, w=48, h=48, fill=0):
        self.w = w; self.h = h
        self.g = [[fill] * w for _ in range(h)]

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.g[y][x] = c

    def get(self, x, y):
        return self.g[y][x] if (0 <= x < self.w and 0 <= y < self.h) else 0

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.px(xx, yy, c)

    def hline(self, x, y, w, c):
        for xx in range(x, x + w): self.px(xx, y, c)

    def vline(self, x, y, h, c):
        for yy in range(y, y + h): self.px(x, yy, c)

    def line(self, x0, y0, x1, y1, c, thick=1):
        dx = abs(x1 - x0); dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1; sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            for oy in range(thick):
                for ox in range(thick):
                    self.px(x0 + ox, y0 + oy, c)
            if x0 == x1 and y0 == y1: break
            e2 = 2 * err
            if e2 >= dy: err += dy; x0 += sx
            if e2 <= dx: err += dx; y0 += sy

    def rrect(self, x, y, w, h, fill, border=None, r=2):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                dx = min(xx - x, x + w - 1 - xx)
                dy = min(yy - y, y + h - 1 - yy)
                if r == 1 and dx == 0 and dy == 0: continue
                if r == 2 and dx + dy < 2: continue
                if r == 3 and ((dx == 0 and dy <= 2) or (dy == 0 and dx <= 2) or (dx == 1 and dy == 1)): continue
                if fill is not None: self.px(xx, yy, fill)
        if border is not None:
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    if self.get(xx, yy) == 0: continue
                    dx = min(xx - x, x + w - 1 - xx)
                    dy = min(yy - y, y + h - 1 - yy)
                    on = (
                        xx == x or xx == x + w - 1 or yy == y or yy == y + h - 1
                        or (r == 1 and dx == 1 and dy == 1)
                        or (r == 2 and dx + dy == 2)
                        or (r == 3 and ((dx == 1 and dy == 2) or (dx == 2 and dy == 1) or (dx == 0 and dy == 3) or (dy == 0 and dx == 3)))
                    )
                    if on: self.px(xx, yy, border)

    def ellipse(self, cx, cy, rx, ry, fill=None, border=None):
        for yy in range(int(cy - ry - 1), int(cy + ry + 2)):
            for xx in range(int(cx - rx - 1), int(cx + rx + 2)):
                nx = (xx - cx) / max(0.5, rx); ny = (yy - cy) / max(0.5, ry)
                if nx * nx + ny * ny <= 1.0 and fill is not None:
                    self.px(xx, yy, fill)
        if border is not None:
            pts = []
            for yy in range(int(cy - ry - 1), int(cy + ry + 2)):
                for xx in range(int(cx - rx - 1), int(cx + rx + 2)):
                    nx = (xx - cx) / max(0.5, rx); ny = (yy - cy) / max(0.5, ry)
                    if nx * nx + ny * ny <= 1.0:
                        for ox, oy in ((1,0),(-1,0),(0,1),(0,-1)):
                            mx = (xx + ox - cx) / max(0.5, rx); my = (yy + oy - cy) / max(0.5, ry)
                            if mx * mx + my * my > 1.0:
                                pts.append((xx, yy)); break
            for xx, yy in pts: self.px(xx, yy, border)

    def dither(self, x, y, w, h, ca, cb):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.px(xx, yy, ca if (xx + yy) % 2 == 0 else cb)

    def stamp(self, x, y, lines):
        for dy, row in enumerate(lines):
            for dx, ch in enumerate(row):
                ci = CH.get(ch, 0)
                if ci: self.px(x + dx, y + dy, ci)

    def paste(self, other, ox, oy):
        for y in range(other.h):
            for x in range(other.w):
                c = other.g[y][x]
                if c: self.px(ox + x, oy + y, c)


def write_png(path, pix):
    w, h = pix.w, pix.h
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw.extend(IDX_RGBA[pix.g[y][x]])
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


# Reusable Helpers
def arrow_up(p, cx, top_y, len_h=12, fill=C0):
    for i in range(6):
        p.hline(cx - i, top_y + i, 2 * i + 1, fill)
    p.rect(cx - 2, top_y + 6, 5, max(2, len_h - 6), fill)
    p.vline(cx, top_y + 2, max(2, len_h - 4), C3)


def arrow_down(p, cx, top_y, len_h=12, fill=C0):
    bot = top_y + len_h
    p.rect(cx - 2, top_y, 5, max(2, len_h - 6), fill)
    for i in range(6):
        p.hline(cx - (5 - i), bot - 6 + i, 2 * (5 - i) + 1, fill)
    p.vline(cx, top_y + 1, max(2, len_h - 4), C3)


def arrow_right(p, left_x, cy, len_w=13, fill=C0):
    p.rect(left_x, cy - 2, max(2, len_w - 6), 5, fill)
    for i in range(6):
        p.vline(left_x + len_w - 6 + i, cy - (5 - i), 2 * (5 - i) + 1, fill)
    p.hline(left_x + 1, cy, max(2, len_w - 4), C3)


def arrow_left(p, left_x, cy, len_w=13, fill=C0):
    for i in range(6):
        p.vline(left_x + i, cy - i, 2 * i + 1, fill)
    p.rect(left_x + 6, cy - 2, max(2, len_w - 6), 5, fill)
    p.hline(left_x + 3, cy, max(2, len_w - 4), C3)


def draw_mini_person(p, x, y, pose="stand", shirt=C2):
    # Cute crisp 16x24 person for action scenes!
    p.ellipse(x + 8, y + 5, 4.5, 4.5, C3, C0)
    p.rrect(x + 3, y, 10, 4, C0, C0, r=1)
    p.px(x + 7, y + 5, C0); p.px(x + 10, y + 5, C0)
    p.rrect(x + 4, y + 10, 8, 8, shirt, C0, r=1)
    if pose == "walk":
        p.rrect(x + 3, y + 18, 4, 6, C1, C0, r=1)
        p.rrect(x + 9, y + 17, 4, 6, C1, C0, r=1)
    elif pose == "run":
        p.line(x + 6, y + 18, x + 2, y + 23, C0, 2)
        p.line(x + 10, y + 18, x + 14, y + 22, C0, 2)
        p.line(x + 2, y + 12, x + 4, y + 14, C0, 2)
        p.line(x + 12, y + 12, x + 16, y + 10, C0, 2)
    else:
        p.rrect(x + 4, y + 18, 3, 6, C1, C0, r=1)
        p.rrect(x + 9, y + 18, 3, 6, C1, C0, r=1)


# =============================================================================
# UNIT 1: 옷 (CLOTHES & ACTIONS)
# =============================================================================
def ico_clothes():
    p = Pix()
    # Hanger hook + diagonal hanger arms
    p.rect(22, 4, 5, 5, C0); p.rect(23, 5, 3, 3, C_NONE); p.rect(22, 7, 2, 2, C_NONE)
    p.vline(24, 8, 3, C0)
    p.line(24, 10, 10, 15, C0, 2); p.line(24, 10, 37, 15, C0, 2)
    # Crisp T-shirt body + sleeves
    p.rrect(6, 15, 11, 12, C2, C0, r=2)
    p.rrect(31, 15, 11, 12, C2, C0, r=2)
    p.rrect(13, 14, 22, 27, C3, C0, r=2)
    # Neckline collar
    p.ellipse(24, 15, 5, 3, C2, C0)
    p.rect(19, 11, 10, 4, C_NONE)
    p.hline(16, 37, 16, C2)
    p.rrect(26, 21, 6, 6, C2, C1, r=1)
    p.vline(15, 18, 20, C2)
    return p


def ico_shirt():
    p = Pix()
    # Button-down collared shirt!
    p.rrect(6, 12, 11, 14, C3, C0, r=2)
    p.rrect(31, 12, 11, 14, C3, C0, r=2)
    p.rrect(13, 10, 22, 31, C3, C0, r=2)
    # Pointed collars
    p.line(18, 10, 24, 17, C0, 1); p.line(30, 10, 24, 17, C0, 1)
    p.rrect(18, 8, 12, 5, C2, C0, r=1)
    # Center button placket
    p.vline(24, 16, 24, C1)
    for by in (19, 24, 29, 34):
        p.rect(23, by, 2, 2, C0)
    p.rrect(27, 19, 5, 6, C2, C1, r=1)
    p.hline(14, 38, 20, C2)
    return p


def ico_shoes():
    p = Pix()
    # Clean crisp retro low-top sneaker side profile + angled second shoe!
    for ox, oy, shade in ((4, 7, C2), (10, 22, C3)):
        # Heel & ankle collar
        p.rrect(ox + 2, oy + 3, 12, 13, shade, C0, r=2)
        p.rect(ox + 5, oy + 2, 7, 3, C0); p.rect(ox + 6, oy + 3, 5, 2, C1)  # collar opening
        # Sloped lace vamp & rounded toe box
        p.rrect(ox + 10, oy + 8, 19, 9, shade, C0, r=3)
        p.rrect(ox + 2, oy + 9, 24, 8, shade, C0, r=2)
        p.rrect(ox + 22, oy + 10, 9, 7, C3, C0, r=3)  # bright toe cap
        # Crisp rubber sole
        p.rrect(ox + 2, oy + 15, 29, 4, C3, C0, r=1)
        p.hline(ox + 4, oy + 17, 25, C1)
        # Laces & side stripe
        p.hline(ox + 14, oy + 8, 4, C0); p.hline(ox + 17, oy + 10, 4, C0)
        p.line(ox + 7, oy + 13, ox + 15, oy + 13, C1, 1)
    return p


def ico_hat():
    p = Pix()
    # Baseball cap!
    p.ellipse(24, 12, 2.5, 2, C1, C0)  # top button
    p.ellipse(22, 24, 14, 12, C2, C0)
    p.rect(6, 26, 32, 12, C_NONE)  # flat bottom crop
    p.hline(8, 26, 28, C0)
    # Panel highlight
    p.ellipse(19, 20, 6, 6, C3)
    p.line(22, 13, 22, 26, C1, 1)
    # Curved visor brim extending right!
    p.rrect(22, 25, 22, 7, C1, C0, r=3)
    p.hline(24, 27, 17, C2)
    return p


def ico_wear():
    p = Pix()
    # Person with shirt dropping ONTO torso + crisp down arrows!
    p.ellipse(24, 14, 6, 6, C3, C0)
    p.rrect(18, 8, 12, 5, C0, C0, r=2)
    p.px(22, 14, C0); p.px(26, 14, C0); p.hline(23, 17, 3, C0)
    # Crisp bright shirt being worn
    p.rrect(12, 22, 24, 19, C3, C0, r=2)
    p.rrect(7, 23, 7, 10, C3, C0, r=1)
    p.rrect(34, 23, 7, 10, C3, C0, r=1)
    p.hline(14, 37, 20, C2)
    # Downward arrows into shirt showing "put on"!
    arrow_down(p, 11, 5, 13, C0)
    arrow_down(p, 37, 5, 13, C0)
    return p


def ico_takeoff():
    p = Pix()
    # Shirt lifting UP & OFF with twin upward arrows!
    p.rrect(13, 18, 22, 22, C2, C0, r=2)
    p.rrect(8, 19, 7, 9, C2, C0, r=1)
    p.rrect(33, 19, 7, 9, C2, C0, r=1)
    p.dither(15, 22, 18, 14, C2, C3)
    # Upward lift arrows!
    arrow_up(p, 14, 4, 12, C0)
    arrow_up(p, 34, 4, 12, C0)
    return p


def ico_fold():
    p = Pix()
    # Crisp layered folded laundry stack + curved fold arrow!
    p.rrect(7, 30, 34, 10, C1, C0, r=2); p.hline(9, 32, 30, C2)
    p.rrect(9, 21, 30, 10, C2, C0, r=2); p.hline(11, 23, 26, C3)
    p.rrect(11, 12, 26, 10, C3, C0, r=2); p.rect(20, 12, 8, 3, C1)  # collar fold!
    p.hline(13, 18, 22, C2)
    # Small neat sparkle + down-fold arrow on right
    arrow_down(p, 39, 5, 11, C0)
    return p


def ico_wash():
    p = Pix()
    # Enamel washtub full of soapy bubbles & shirt dipping inside!
    p.rrect(7, 21, 34, 21, C2, C0, r=3)
    p.rrect(5, 18, 38, 6, C3, C0, r=2)
    p.hline(8, 29, 32, C1); p.hline(8, 35, 32, C1)
    # Frothy bubbles on top
    for bx, by, br in ((14, 17, 5), (24, 14, 6), (33, 17, 5), (19, 10, 3), (30, 9, 2.5)):
        p.ellipse(bx, by, br, br * 0.85, C3, C0)
        p.px(bx - 1, by - 1, C3)
    return p


# =============================================================================
# UNIT 2: 방향 (GO, COME, UP, DOWN, IN, OUT)
# =============================================================================
def ico_up():
    p = Pix()
    p.rrect(6, 37, 36, 5, C2, C0, r=1)
    # Unified solid bold UP arrow (seamless shaft + arrowhead!)
    p.rrect(19, 17, 11, 17, C2, C0, r=1)
    for i in range(13):
        p.hline(24 - i, 6 + i, 2 * i + 1, C0)
    for i in range(10):
        p.hline(24 - i, 9 + i, 2 * i + 1, C3)
    p.rect(21, 17, 7, 15, C3)
    p.vline(21, 18, 13, C2)
    return p


def ico_down():
    p = Pix()
    p.rrect(6, 6, 36, 5, C2, C0, r=1)
    # Unified solid bold DOWN arrow!
    p.rrect(19, 14, 11, 17, C2, C0, r=1)
    for i in range(13):
        p.hline(24 - (12 - i), 29 + i, 2 * (12 - i) + 1, C0)
    for i in range(10):
        p.hline(24 - (9 - i), 29 + i, 2 * (9 - i) + 1, C3)
    p.rect(21, 16, 7, 15, C3)
    p.vline(21, 16, 13, C2)
    return p


def ico_inside():
    p = Pix()
    # Open box/room on right, bold arrow pointing INSIDE!
    p.rrect(18, 8, 24, 32, C2, C0, r=2)
    p.rect(21, 11, 18, 26, C3)
    p.rect(17, 16, 4, 16, C3)  # doorway gap on left!
    arrow_right(p, 5, 24, 24, C0)
    return p


def ico_outside():
    p = Pix()
    # Open box/room on left, bold arrow stepping OUTSIDE!
    p.rrect(6, 8, 24, 32, C2, C0, r=2)
    p.rect(9, 11, 18, 26, C3)
    p.rect(27, 16, 4, 16, C3)  # doorway gap on right!
    arrow_right(p, 18, 24, 24, C0)
    return p


def ico_go():
    p = Pix()
    # Person walking RIGHT away toward little house!
    p.hline(4, 41, 40, C0)
    draw_mini_person(p, 6, 17, "walk", C2)
    # Little destination house on right
    p.rrect(32, 25, 12, 16, C3, C0, r=1)
    for i in range(7): p.hline(38 - i, 18 + i, 2 * i + 1, C0)
    p.rect(36, 33, 4, 8, C1)
    arrow_right(p, 16, 11, 16, C0)
    return p


def ico_come():
    p = Pix()
    # Person coming LEFT toward waving friend!
    p.hline(4, 41, 40, C0)
    draw_mini_person(p, 5, 17, "stand", C3)
    draw_mini_person(p, 28, 17, "walk", C2)
    arrow_left(p, 16, 11, 16, C0)
    return p


def ico_go_up():
    p = Pix()
    # Crisp 4-step stairs going UP-RIGHT + little person + arrow!
    for s in range(4):
        p.rrect(6 + s * 9, 36 - s * 7, 11, 6 + s * 7, C2, C0, r=1)
    draw_mini_person(p, 14, 7, "walk", C3)
    arrow_up(p, 38, 5, 13, C0)
    return p


def ico_go_down():
    p = Pix()
    # Crisp 4-step stairs going DOWN-RIGHT + little person + down arrow!
    for s in range(4):
        p.rrect(6 + s * 9, 15 + s * 7, 11, 27 - s * 7, C2, C0, r=1)
    draw_mini_person(p, 20, 7, "walk", C3)
    arrow_down(p, 39, 16, 13, C0)
    return p


def ico_go_in():
    p = Pix()
    p.hline(4, 42, 40, C0)
    p.rrect(24, 8, 18, 34, C1, C0, r=1)
    p.rect(27, 11, 12, 31, C0)
    draw_mini_person(p, 7, 18, "walk", C3)
    arrow_right(p, 14, 11, 14, C0)
    return p


def ico_come_out():
    p = Pix()
    p.hline(4, 42, 40, C0)
    p.rrect(6, 8, 18, 34, C1, C0, r=1)
    p.rect(9, 11, 12, 31, C3)
    draw_mini_person(p, 26, 18, "walk", C2)
    arrow_right(p, 18, 11, 14, C0)
    return p


# =============================================================================
# UNIT 3: 집 (HOME OBJECTS & OPPOSITES)
# =============================================================================
def ico_door():
    p = Pix()
    p.rrect(11, 5, 26, 39, C1, C0, r=1)
    p.rrect(14, 8, 20, 35, C2, C0, r=1)
    p.rrect(17, 11, 14, 11, C3, C1, r=1)
    p.rrect(17, 25, 14, 14, C2, C1, r=1)
    p.ellipse(31, 24, 2, 2, C0, C0)
    return p


def ico_window():
    p = Pix()
    p.rrect(6, 7, 36, 32, C1, C0, r=2)
    p.rect(10, 11, 28, 24, C3)
    # Soft clouds outside
    p.ellipse(18, 18, 5, 3, C2); p.ellipse(30, 26, 6, 3, C2)
    # Cross muntins
    p.rect(23, 11, 2, 24, C0); p.rect(10, 22, 28, 2, C0)
    # Sill
    p.rrect(4, 38, 40, 4, C2, C0, r=1)
    return p


def ico_light():
    p = Pix()
    # Hanging lamp shade + warm bulb
    p.rect(23, 3, 2, 11, C0)
    p.rrect(10, 14, 28, 14, C2, C0, r=3)
    p.hline(13, 17, 22, C3)
    p.ellipse(24, 30, 5, 4, C3, C0)
    return p


def ico_fridge():
    p = Pix()
    p.rrect(12, 4, 24, 40, C3, C0, r=2)
    p.hline(13, 19, 22, C0)
    p.rect(15, 10, 2, 6, C0); p.rect(15, 23, 2, 9, C0)
    p.vline(34, 6, 36, C2)
    p.rrect(25, 9, 5, 5, C2, C1, r=1)  # magnet!
    return p


def ico_open():
    p = Pix()
    # Wide open door swinging outward + bright interior!
    p.rrect(10, 6, 22, 37, C1, C0, r=1)
    p.rect(13, 9, 16, 33, C3)
    p.dither(14, 10, 14, 14, C3, C2)
    # Swung open door leaf on right!
    p.rrect(29, 7, 10, 35, C2, C0, r=1)
    p.vline(32, 10, 29, C3)
    arrow_right(p, 16, 25, 13, C0)
    return p


def ico_close():
    p = Pix()
    # Shut door with twin inward arrows closing tightly!
    p.rrect(14, 6, 20, 36, C2, C0, r=1)
    p.rrect(17, 10, 14, 12, C3, C1, r=1)
    p.rect(29, 24, 2, 4, C0)
    arrow_right(p, 3, 24, 10, C0)
    arrow_left(p, 35, 24, 10, C0)
    return p


def ico_turn_on():
    p = Pix()
    # Glowing radiant bulb with 8 sunbeams!
    p.ellipse(24, 22, 10, 10, C3, C0)
    p.rrect(19, 31, 10, 7, C2, C0, r=1)
    p.hline(20, 34, 8, C0); p.hline(21, 39, 6, C0)
    # Filament
    p.line(22, 26, 24, 20, C0, 1); p.line(26, 26, 24, 20, C0, 1)
    # Crisp rays
    for dx, dy in ((0,-16),(-16,0),(16,0),(-12,-12),(12,-12),(-12,10),(12,10)):
        p.line(24 + int(dx*0.72), 22 + int(dy*0.72), 24 + dx, 22 + dy, C0, 2)
    return p


def ico_turn_off():
    p = Pix()
    # Dark unlit bulb + crisp slash!
    p.ellipse(24, 22, 10, 10, C1, C0)
    p.ellipse(21, 19, 3, 3, C2)
    p.rrect(19, 31, 10, 7, C2, C0, r=1)
    p.hline(20, 34, 8, C0); p.hline(21, 39, 6, C0)
    p.line(10, 36, 38, 8, C0, 2)
    return p


# =============================================================================
# UNIT 4: 음식 (FOOD & EATING/DRINKING)
# =============================================================================
def ico_rice():
    p = Pix()
    # Fluffy mound of white rice + ceramic bowl + steam!
    p.ellipse(24, 23, 13, 8, C3, C0)
    p.px(20, 20, C2); p.px(26, 19, C2); p.px(23, 22, C2)
    p.rrect(9, 24, 30, 14, C2, C0, r=3)
    p.rrect(16, 37, 16, 4, C1, C0, r=1)
    p.hline(12, 28, 24, C3)
    # Steam curls
    for sx in (18, 24, 30):
        p.line(sx, 12, sx + 1, 7, C1, 1)
    return p


def ico_water():
    p = Pix()
    # Clear tumbler glass of water + bright droplet!
    p.rrect(13, 10, 22, 32, C3, C0, r=2)
    p.rrect(15, 21, 18, 19, C2, C1, r=1)
    p.hline(16, 23, 16, C3)  # water ripple
    p.vline(17, 13, 24, C3)  # glass highlight
    # Water droplet above
    p.ellipse(24, 6, 3, 3.5, C2, C0); p.px(23, 5, C3)
    return p


def ico_bread():
    p = Pix()
    # Crusty bakery loaf!
    p.rrect(6, 14, 36, 22, C2, C0, r=3)
    p.rrect(9, 16, 30, 11, C3, None, r=2)
    p.hline(10, 32, 28, C1)
    # Diagonal crust slashes
    p.line(15, 16, 19, 23, C0, 2)
    p.line(23, 16, 27, 23, C0, 2)
    p.line(31, 16, 35, 23, C0, 2)
    return p


def ico_coffee():
    p = Pix()
    # Ceramic mug + bold D-shaped curved handle + steam!
    p.rrect(30, 19, 11, 14, C2, C0, r=3)
    p.rrect(32, 22, 6, 8, C_NONE, C0, r=1)
    p.rect(32, 23, 5, 6, C_NONE)
    p.rrect(9, 16, 24, 24, C3, C0, r=2)
    p.rect(11, 18, 20, 4, C1)  # dark coffee top!
    p.hline(11, 36, 20, C2)
    p.vline(12, 23, 12, C2)
    for sx in (16, 22, 28):
        p.line(sx, 12, sx + 2, 6, C1, 1)
    return p


def ico_eat():
    p = Pix()
    # Bowl + chopsticks lifting food!
    p.rrect(11, 25, 26, 14, C2, C0, r=3)
    p.ellipse(24, 25, 11, 5, C3, C0)
    # Chopsticks angled in from top-right
    p.line(23, 19, 41, 6, C0, 2)
    p.line(25, 23, 43, 12, C0, 2)
    p.ellipse(21, 19, 4, 3, C3, C0)  # bite of food!
    return p


def ico_drink():
    p = Pix()
    # Cup tilted pouring refreshing sip + sparkles!
    p.rrect(18, 12, 20, 22, C3, C0, r=2)
    p.rect(20, 22, 16, 10, C2)
    # Sipping straw!
    p.line(24, 18, 12, 6, C0, 2)
    p.line(12, 6, 7, 8, C0, 2)
    # Refresh droplets
    p.ellipse(11, 24, 2.5, 3, C2, C0)
    p.ellipse(11, 33, 2, 2.5, C2, C0)
    return p


def ico_make():
    p = Pix()
    # Frying pan with sizzling egg + flame below!
    p.rrect(5, 22, 26, 10, C1, C0, r=2)
    p.rrect(30, 24, 13, 4, C0, C0, r=1)  # handle
    # Fried egg on pan!
    p.ellipse(18, 21, 8, 4, C3, C0)
    p.ellipse(18, 20, 3, 2, C2, C0)
    # Little stove flames underneath
    for fx in (12, 18, 24):
        p.ellipse(fx, 36, 2.5, 4, C3, C0)
    return p


def ico_delicious():
    p = Pix()
    # Happy squinting face with sparkles!
    p.ellipse(24, 25, 14, 14, C3, C0)
    # Happy ^ ^ eyes
    p.line(16, 22, 19, 19, C0, 2); p.line(19, 19, 21, 22, C0, 2)
    p.line(27, 22, 29, 19, C0, 2); p.line(29, 19, 32, 22, C0, 2)
    # Big joyful open smile + cheeks
    p.rrect(19, 28, 10, 6, C0, C0, r=2); p.hline(21, 32, 6, C2)
    p.rect(13, 26, 3, 2, C2); p.rect(32, 26, 3, 2, C2)
    # Sparkles around head
    for sx, sy in ((8, 10), (39, 10)):
        p.vline(sx, sy - 4, 9, C0); p.hline(sx - 4, sy, 9, C0)
    return p


# =============================================================================
# UNIT 5: 하루 (DAILY VERB OPPOSITES)
# =============================================================================
def ico_sleep():
    p = Pix()
    # Cozy bed with sleeping head + Zzz!
    p.rrect(5, 24, 38, 16, C2, C0, r=2)
    p.rrect(16, 24, 26, 13, C3, C0, r=2)  # blanket
    p.ellipse(13, 23, 5, 5, C3, C0)       # head on pillow
    p.hline(11, 23, 4, C0)                # shut eye
    # Crisp pixel Z z
    p.stamp(24, 8, [
        "00000.......",
        "...0........",
        "..0....0000.",
        ".0.......0..",
        "00000...0...",
        ".......0000.",
    ])
    return p


def ico_wakeup():
    p = Pix()
    # Ringing alarm clock + radiant wake lines!
    p.ellipse(15, 13, 5, 4, C2, C0)
    p.ellipse(33, 13, 5, 4, C2, C0)
    p.ellipse(24, 26, 13, 13, C3, C0)
    p.ellipse(24, 26, 10, 10, C3, C1)
    p.line(24, 26, 24, 18, C0, 2)
    p.line(24, 26, 30, 26, C0, 2)
    # Ring wiggle arcs
    p.line(7, 10, 9, 16, C0, 2); p.line(41, 10, 39, 16, C0, 2)
    p.rrect(13, 38, 5, 4, C0, C0, r=1); p.rrect(30, 38, 5, 4, C0, C0, r=1)
    return p


def ico_sit():
    p = Pix()
    p.hline(6, 42, 36, C0)
    # Wooden chair
    p.rrect(12, 18, 4, 24, C1, C0, r=1)
    p.rrect(12, 28, 18, 4, C2, C0, r=1)
    p.rrect(26, 30, 4, 12, C1, C0, r=1)
    # Sitting person!
    p.ellipse(22, 12, 5, 5, C3, C0); p.rrect(17, 7, 10, 4, C0, C0, r=1)
    p.px(24, 12, C0)
    p.rrect(17, 18, 9, 11, C3, C0, r=1)
    p.rrect(22, 25, 12, 5, C2, C0, r=1)
    p.rrect(30, 28, 5, 14, C1, C0, r=1)
    return p


def ico_stand():
    p = Pix()
    p.hline(6, 42, 36, C0)
    # Upright standing person (tall & clear!)
    p.ellipse(24, 10, 5.5, 5.5, C3, C0); p.rrect(18, 4, 12, 5, C0, C0, r=1)
    p.px(22, 10, C0); p.px(26, 10, C0)
    p.rrect(18, 16, 12, 13, C3, C0, r=2)
    p.rrect(18, 29, 5, 13, C1, C0, r=1)
    p.rrect(25, 29, 5, 13, C1, C0, r=1)
    return p


def ico_walk():
    p = Pix()
    p.hline(4, 42, 40, C0)
    draw_mini_person(p, 16, 16, "walk", C3)
    # Calm pace dots behind
    p.rect(6, 38, 3, 2, C1); p.rect(11, 38, 3, 2, C1)
    return p


def ico_run():
    p = Pix()
    p.hline(4, 42, 40, C0)
    draw_mini_person(p, 20, 16, "run", C2)
    # Crisp speed streaks behind!
    p.hline(4, 20, 12, C0); p.hline(7, 25, 10, C0); p.hline(5, 30, 11, C1)
    return p


def ico_see():
    p = Pix()
    # Large crisp expressive eye!
    p.ellipse(24, 24, 18, 11, C3, C0)
    p.ellipse(24, 24, 8, 8, C2, C0)
    p.ellipse(24, 24, 4, 4, C0, C0)
    p.rect(21, 21, 2, 2, C3)  # bright eye sparkle
    return p


def ico_listen():
    p = Pix()
    # Headphones + floating musical note!
    p.ellipse(24, 22, 14, 14, C_NONE, C0)
    p.ellipse(24, 22, 13, 13, C_NONE, C0)
    p.rect(6, 24, 36, 20, C_NONE)
    p.rrect(8, 21, 7, 15, C2, C0, r=2)
    p.rrect(33, 21, 7, 15, C2, C0, r=2)
    # Music note in center
    p.rect(20, 20, 10, 3, C0); p.vline(20, 20, 14, C0); p.vline(29, 20, 12, C0)
    p.ellipse(18, 34, 3, 2.5, C0, C0); p.ellipse(27, 32, 3, 2.5, C0, C0)
    return p


# =============================================================================
# UNIT 6: 문법 (GRAMMAR FLIPPERS)
# =============================================================================
def ico_not():
    p = Pix()
    # Iconic bold prohibition/negation circle + slash!
    p.ellipse(24, 24, 17, 17, C2, C0)
    p.ellipse(24, 24, 12, 12, C3, C0)
    p.line(14, 34, 34, 14, C0, 4)
    return p


def ico_want():
    p = Pix()
    # Fluffy thought bubble with crisp pixel heart inside!
    p.ellipse(16, 19, 9, 8, C3, C0)
    p.ellipse(25, 16, 10, 9, C3, C0)
    p.ellipse(33, 20, 8, 7, C3, C0)
    p.rect(14, 15, 21, 11, C3)
    p.hline(14, 26, 21, C0)
    # Little trailing thought dots
    p.ellipse(15, 34, 3, 3, C3, C0)
    p.ellipse(10, 40, 2, 2, C3, C0)
    # Pixel heart inside thought cloud
    p.stamp(19, 13, [
        ".00.00.",
        "0110110",
        "0111110",
        ".01110.",
        "..010..",
        "...0...",
    ])
    return p


def ico_and_then():
    p = Pix()
    # Two linked action blocks connected by bold arrow (A -> B = ~고)!
    p.rrect(4, 15, 15, 18, C3, C0, r=2); p.hline(7, 21, 9, C1); p.hline(7, 25, 7, C2)
    p.rrect(29, 15, 15, 18, C2, C0, r=2); p.hline(32, 21, 9, C3); p.hline(32, 25, 7, C0)
    arrow_right(p, 18, 24, 13, C0)
    return p


def ico_grammar_hub():
    p = Pix()
    # Clean interlocking puzzle tiles for Unit 6 cover!
    p.rrect(6, 8, 17, 17, C3, C0, r=2); p.rect(11, 13, 7, 7, C2)
    p.rrect(25, 8, 17, 17, C2, C0, r=2); p.line(29, 20, 38, 11, C0, 2)
    p.rrect(15, 24, 18, 17, C1, C0, r=2); p.rect(20, 29, 8, 7, C3)
    return p


def build_all():
    icons = {
        # Unit 1: Clothes
        "clothes": ico_clothes(), "shirt": ico_shirt(), "shoes": ico_shoes(), "hat": ico_hat(),
        "wear": ico_wear(), "takeoff": ico_takeoff(), "fold": ico_fold(), "wash": ico_wash(),
        # Unit 2: Go & Come / Directions
        "up": ico_up(), "down": ico_down(), "inside": ico_inside(), "outside": ico_outside(),
        "go": ico_go(), "come": ico_come(), "go_up": ico_go_up(), "go_down": ico_go_down(),
        "go_in": ico_go_in(), "come_out": ico_come_out(),
        # Unit 3: Home & Opposites
        "door": ico_door(), "window": ico_window(), "light": ico_light(), "fridge": ico_fridge(),
        "open": ico_open(), "close": ico_close(), "turn_on": ico_turn_on(), "turn_off": ico_turn_off(),
        # Unit 4: Food
        "rice": ico_rice(), "water": ico_water(), "bread": ico_bread(), "coffee": ico_coffee(),
        "eat": ico_eat(), "drink": ico_drink(), "make": ico_make(), "delicious": ico_delicious(),
        # Unit 5: Daily Verbs
        "sleep": ico_sleep(), "wakeup": ico_wakeup(), "sit": ico_sit(), "stand": ico_stand(),
        "walk": ico_walk(), "run": ico_run(), "see": ico_see(), "listen": ico_listen(),
        # Unit 6: Grammar
        "not": ico_not(), "want": ico_want(), "and_then": ico_and_then(), "grammar": ico_grammar_hub(),
    }

    cols = 8
    size = 48
    pad = 2
    rows = math.ceil(len(icons) / cols)
    W = cols * (size + pad) + pad
    H = rows * (size + pad) + pad
    atlas = Pix(W, H, 0)
    meta = {}

    for idx, (name, sp) in enumerate(icons.items()):
        c = idx % cols; r = idx // cols
        x = pad + c * (size + pad); y = pad + r * (size + pad)
        atlas.paste(sp, x, y)
        meta[name] = [x, y, size, size]

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_png = os.path.join(root, "art", "drops-icons.png")
    out_json = os.path.join(root, "art", "drops-icons.json")
    write_png(out_png, atlas)
    with open(out_json, "w") as f:
        json.dump(meta, f, separators=(",", ":"))

    # 2x QA sheet over crisp olive paper grid
    qa = Pix(W * 2, H * 2, C3)
    for gy in range(H * 2):
        for gx in range(W * 2):
            c = atlas.g[gy // 2][gx // 2]
            if c:
                qa.g[gy][gx] = c
            elif ((gx // 25) + (gy // 25)) % 2 == 1:
                qa.g[gy][gx] = C3
    # Draw subtle cell dividers on QA sheet
    for r in range(rows + 1):
        qa.hline(0, min(H * 2 - 1, (pad + r * (size + pad)) * 2), W * 2, C2)
    for c in range(cols + 1):
        qa.vline(min(W * 2 - 1, (pad + c * (size + pad)) * 2), 0, H * 2, C2)

    write_png(os.path.join(root, "verify", "drops-icons-inspect.png"), qa)
    print(f"Built 방울 icons: {len(meta)} icons -> {W}x{H} ({os.path.getsize(out_png)//1024} KB)")


if __name__ == "__main__":
    build_all()
