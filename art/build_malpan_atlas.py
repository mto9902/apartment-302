#!/usr/bin/env python3
"""
말판 (MALPAN) — Authentic 4-Shade Game Boy DMG Pixel-Art Atlas Builder
Hand-crafted expressive characters, animals, multi-state props & icons in our
exact 4-shade DMG olive-paper palette (#e5ebd7, #a8b496, #566350, #182018).

Outputs:
  - art/malpan-atlas.png
  - art/malpan-atlas.json
  - verify/malpan-atlas-inspect.png (2x QA sheet for visual review)
"""
import json, math, os, struct, zlib

C_NONE, C0, C1, C2, C3 = 0, 1, 2, 3, 4
IDX_RGBA = [
    (0, 0, 0, 0),            # transparent
    (24, 32, 24, 255),       # C0: Deep DMG ink
    (86, 99, 80, 255),       # C1: Dark olive (shading, interior seams)
    (168, 180, 150, 255),    # C2: Light sage (midtones, cloth, walls)
    (229, 235, 215, 255),    # C3: Paper cream (highlights, porcelain, sky)
]
CH = {'.': 0, ' ': 0, '0': 1, '1': 2, '2': 3, '3': 4}


class Pix:
    def __init__(self, w, h, fill=0):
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
        for xx in range(x, x + w):
            self.px(xx, y, c)

    def vline(self, x, y, h, c):
        for yy in range(y, y + h):
            self.px(x, yy, c)

    def line(self, x0, y0, x1, y1, c):
        dx = abs(x1 - x0); dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1; sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.px(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy; x0 += sx
            if e2 <= dx:
                err += dx; y0 += sy

    def rrect(self, x, y, w, h, fill, border=None, r=1):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                dx = min(xx - x, x + w - 1 - xx)
                dy = min(yy - y, y + h - 1 - yy)
                if r == 1 and dx == 0 and dy == 0: continue
                if r == 2 and dx + dy < 2: continue
                if r == 3 and ((dx == 0 and dy <= 2) or (dy == 0 and dx <= 2) or (dx == 1 and dy == 1)): continue
                if fill is not None:
                    self.px(xx, yy, fill)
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
                    if on:
                        self.px(xx, yy, border)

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
                        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            mx = (xx + ox - cx) / max(0.5, rx); my = (yy + oy - cy) / max(0.5, ry)
                            if mx * mx + my * my > 1.0:
                                pts.append((xx, yy)); break
            for xx, yy in pts:
                self.px(xx, yy, border)

    def dither(self, x, y, w, h, ca, cb):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.px(xx, yy, ca if (xx + yy) % 2 == 0 else cb)

    def stamp(self, x, y, lines):
        for dy, row in enumerate(lines):
            for dx, ch in enumerate(row):
                ci = CH.get(ch, 0)
                if ci:
                    self.px(x + dx, y + dy, ci)

    def paste(self, other, ox, oy):
        for y in range(other.h):
            for x in range(other.w):
                c = other.g[y][x]
                if c:
                    self.px(ox + x, oy + y, c)

    def flip_x(self):
        out = Pix(self.w, self.h)
        for y in range(self.h):
            out.g[y] = list(reversed(self.g[y]))
        return out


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


# =============================================================================
# 1. HUMAN CHARACTERS (24 x 34 expressive Game Boy side-profile sprites)
# =============================================================================
def draw_human(style="me", pose="idle"):
    p = Pix(24, 34)
    if pose == "sleep":
        # Curled up sleeping peacefully (24x20 lower zone)
        p.rrect(2, 20, 20, 11, C2, C0, r=3)
        p.rect(4, 21, 12, 3, C3)
        # Head tucked on left
        p.ellipse(7, 23, 5, 4.5, C3, C0)
        p.rect(3, 19, 8, 3, C0)
        if style == "guard":
            p.rect(2, 18, 9, 2, C1); p.hline(2, 18, 9, C0)
        p.hline(6, 24, 3, C0)  # closed eye
        p.px(10, 25, C1)
        # Feet tucked on right
        p.rrect(18, 26, 4, 4, C1, C0, r=1)
        return p

    bob = -1 if pose == "walk" else 0
    # Ground shadow
    p.ellipse(12, 32, 6, 1.5, C2)

    # Legs & Shoes
    if pose == "walk":
        p.rrect(6, 25, 4, 7, C1, C0, r=1)
        p.rrect(13, 24, 4, 7, C1, C0, r=1)
        p.rect(6, 30, 5, 3, C0)
        p.rect(13, 29, 5, 3, C0)
    else:
        p.rrect(7, 25, 4, 7, C1, C0, r=1)
        p.rrect(12, 25, 4, 7, C1, C0, r=1)
        p.rect(7, 30, 5, 3, C0)
        p.rect(12, 30, 5, 3, C0)

    # Torso / Shirt based on style
    shirt_fill = C2
    shirt_hi = C3
    if style == "me_under":
        shirt_fill = C3; shirt_hi = C3
    elif style == "me_muddy":
        shirt_fill = C1; shirt_hi = C2
    elif style == "me_clean":
        shirt_fill = C3; shirt_hi = C3
    elif style == "minji":
        shirt_fill = C3; shirt_hi = C2
    elif style == "guard":
        shirt_fill = C1; shirt_hi = C2

    p.rrect(6, 16 + bob, 12, 11, shirt_fill, C0, r=2)
    p.vline(7, 17 + bob, 8, shirt_hi)
    if style == "me":
        # Cozy cardigan placket & collar
        p.vline(13, 17 + bob, 8, C1)
        p.rect(10, 16 + bob, 4, 2, C3)
        p.px(13, 19 + bob, C0); p.px(13, 22 + bob, C0)
    elif style == "me_under":
        # Tank/undershirt neckline
        p.rrect(9, 16 + bob, 6, 3, C2, C1, r=1)
        p.rect(10, 16 + bob, 4, 2, C3)
    elif style == "me_muddy":
        # Mud splats & dripping hem
        for mx, my in ((8, 19), (11, 22), (14, 18), (10, 24), (15, 23)):
            p.px(mx, my + bob, C0)
        p.px(8, 27 + bob, C1); p.px(15, 27 + bob, C1)
    elif style == "me_clean":
        # Crisp bright shirt with clean pocket & subtle collar
        p.rect(9, 16 + bob, 5, 2, C2)
        p.rect(13, 20 + bob, 3, 3, C2)
        p.hline(8, 25 + bob, 8, C2)
    elif style == "minji":
        # Ribbed sweater with horizontal stripe
        p.hline(7, 20 + bob, 10, C1)
        p.hline(7, 22 + bob, 10, C2)
        p.rect(10, 16 + bob, 4, 2, C1)
    elif style == "guard":
        # Security uniform w/ bright badge & belt
        p.hline(7, 24 + bob, 10, C0)
        p.rect(11, 24 + bob, 3, 1, C3)  # buckle
        p.rect(13, 18 + bob, 3, 3, C3)  # badge
        p.px(14, 19 + bob, C0)

    # Arms
    if pose == "cheer":
        # Joyful arms flared up & slightly outward away from head!
        p.rrect(2, 10 + bob, 4, 8, shirt_fill, C0, r=1)
        p.rrect(18, 10 + bob, 4, 8, shirt_fill, C0, r=1)
        p.rect(2, 8 + bob, 3, 3, C3); p.hline(2, 8 + bob, 3, C0)
        p.rect(19, 8 + bob, 3, 3, C3); p.hline(19, 8 + bob, 3, C0)
    elif pose == "coffee":
        p.rrect(4, 18 + bob, 4, 7, shirt_fill, C0, r=1)
        p.rrect(16, 17 + bob, 5, 4, shirt_fill, C0, r=1)
        # Holding steaming coffee cup!
        p.rrect(19, 15 + bob, 5, 6, C3, C0, r=1)
        p.hline(20, 17 + bob, 3, C1)
        p.px(21, 13 + bob, C1); p.px(22, 12 + bob, C2)
    else:
        ay = 18 + bob if pose == "idle" else 17 + bob
        p.rrect(4, ay, 3, 7, shirt_fill, C0, r=1)
        p.rrect(17, ay + (1 if pose == "walk" else 0), 3, 7, shirt_fill, C0, r=1)
        p.px(5, ay + 6, C3); p.px(18, ay + 6, C3)

    # Head (expressive rounded GB face facing right!)
    p.ellipse(12, 10 + bob, 6.2, 5.8, C3, C0)
    # Ear
    p.rrect(5, 9 + bob, 3, 4, C3, C0, r=1)

    # Hair / Hat
    if style == "minji":
        # Cute bob + side twin-bun silhouette
        p.rrect(5, 3 + bob, 13, 6, C0, C0, r=2)
        p.ellipse(5, 6 + bob, 3, 3, C0, C0)
        p.hline(8, 4 + bob, 6, C1)  # hair sheen
        p.hline(6, 6 + bob, 11, C2)  # headband!
        p.rect(5, 8 + bob, 3, 7, C0)
    elif style == "guard":
        # Peaked security cap!
        p.rrect(5, 3 + bob, 13, 5, C1, C0, r=2)
        p.hline(6, 4 + bob, 10, C2)
        p.rect(10, 4 + bob, 4, 2, C3)  # cap emblem
        p.rect(12, 6 + bob, 9, 2, C0)  # brim visor!
    else:
        # Cozy messy hair with cowlick
        p.rrect(5, 3 + bob, 13, 5, C0, C0, r=2)
        p.rect(5, 6 + bob, 4, 4, C0)
        p.px(9, 2 + bob, C0); p.px(10, 2 + bob, C0)  # tuft
        p.hline(8, 4 + bob, 5, C1)  # sheen
        p.px(14, 7 + bob, C0); p.px(16, 7 + bob, C0)  # fringe

    # Face (facing right)
    if style == "guard" and pose != "coffee":
        # Stern brow + mustache
        p.hline(11, 8 + bob, 6, C0)
        p.rect(12, 10 + bob, 2, 2, C0)
        p.rect(16, 10 + bob, 2, 2, C0)
        p.hline(12, 13 + bob, 5, C0)  # mustache
    else:
        # Bright expressive eyes
        p.rect(11, 9 + bob, 2, 3, C0)
        p.rect(15, 9 + bob, 2, 3, C0)
        p.px(11, 9 + bob, C3); p.px(15, 9 + bob, C3)  # eye shine
        # Cheek tint
        p.px(10, 12 + bob, C2); p.px(17, 12 + bob, C2)
        # Mouth
        if pose == "cheer":
            p.rect(13, 13 + bob, 3, 2, C0)
        elif style == "me_muddy":
            p.hline(12, 13 + bob, 4, C1)
        else:
            p.hline(13, 13 + bob, 2, C0)
    return p


# =============================================================================
# 2. ANIMALS (Cat, Mouse, Watchdog — super expressive pixel charm!)
# =============================================================================
def draw_cat(pose="idle"):
    p = Pix(26, 22)
    if pose == "sleep":
        p.ellipse(13, 15, 9, 5, C2, C0)
        p.ellipse(9, 14, 4.5, 4, C3, C0)
        p.stamp(6, 9, ["0...0", "02.20"])
        p.hline(8, 15, 3, C0)  # sleeping eye
        p.hline(14, 13, 5, C1); p.hline(15, 16, 4, C1)  # tabby stripes
        return p

    # Ground shadow
    p.ellipse(13, 20, 7, 1.5, C2)
    yoff = -3 if pose == "scared" else 0
    # Tail
    if pose == "scared":
        p.rrect(2, 4 + yoff, 4, 11, C1, C0, r=1)  # puffed vertical tail!
    else:
        p.rrect(2, 7 + yoff, 3, 9, C2, C0, r=1)
        p.px(3, 6 + yoff, C0); p.px(4, 6 + yoff, C0)

    # Body
    p.rrect(5, 10 + yoff, 14, 9, C2, C0, r=3)
    # Tabby stripes (or cute shirt in Stage 6!)
    if pose == "shirt":
        p.rrect(6, 10 + yoff, 11, 8, C3, C0, r=1)
        p.hline(7, 12 + yoff, 9, C1)
        p.hline(7, 15 + yoff, 9, C2)
        p.px(11, 13 + yoff, C0)  # tiny button!
    else:
        p.vline(9, 11 + yoff, 4, C1)
        p.vline(12, 11 + yoff, 4, C1)
        p.hline(7, 17 + yoff, 10, C3)  # belly

    # Paws
    if pose == "chase":
        p.rrect(4, 17, 4, 4, C3, C0, r=1)
        p.rrect(16, 16, 4, 4, C3, C0, r=1)
    elif pose == "scared":
        p.rrect(6, 16 + yoff, 3, 5, C3, C0, r=1)
        p.rrect(15, 16 + yoff, 3, 5, C3, C0, r=1)
    else:
        p.rrect(6, 17, 4, 4, C3, C0, r=1)
        p.rrect(14, 17, 4, 4, C3, C0, r=1)

    # Head (on right side, facing right)
    p.ellipse(18, 9 + yoff, 5.5, 4.8, C2, C0)
    p.ellipse(19, 10 + yoff, 3.5, 2.8, C3)
    # Pointy ears
    p.stamp(13, 2 + yoff, [
        ".0....0.",
        "020..020",
        "02200220",
    ])
    # Whiskers
    p.hline(23, 10 + yoff, 2, C0); p.hline(23, 12 + yoff, 2, C0)
    # Eyes & expression
    if pose == "scared":
        p.rect(16, 7 + yoff, 3, 3, C3); p.px(17, 8 + yoff, C0)
        p.rect(20, 7 + yoff, 3, 3, C3); p.px(21, 8 + yoff, C0)
        p.rect(18, 11 + yoff, 3, 2, C0)  # open gasp!
    elif pose == "chase":
        p.line(15, 7, 18, 8, C0); p.line(22, 7, 20, 8, C0)  # fierce brow
        p.px(17, 9, C0); p.px(21, 9, C0)
        p.hline(18, 11, 3, C0)
    else:
        p.rect(16, 8 + yoff, 2, 2, C0)
        p.rect(20, 8 + yoff, 2, 2, C0)
        p.px(19, 10 + yoff, C0)  # nose
        p.px(18, 11 + yoff, C1); p.px(20, 11 + yoff, C1)
    return p


def draw_mouse(fierce=False):
    p = Pix(22, 16)
    p.ellipse(12, 14, 5.5, 1.2, C2)
    # Curved whisker-thin tail on left
    p.line(1, 11, 4, 12, C0); p.px(1, 10, C0); p.px(2, 9, C0); p.px(3, 9, C0)
    # Plump pear-shaped mouse body
    p.ellipse(10, 10.5, 5.5, 3.8, C3, C0)
    p.hline(7, 12, 7, C2)
    # Head + pointed snout seamlessly joined on right
    p.ellipse(15, 10, 4.2, 3.2, C3, C0)
    p.rrect(16, 9, 5, 3, C3, C0, r=1)
    p.px(20, 10, C0)  # tiny black nose tip
    # Cute round ear tucked neatly behind eye (not floating!)
    p.ellipse(12, 6.5, 2.6, 2.6, C2, C0)
    p.px(12, 7, C3); p.px(13, 7, C3)
    # Tiny paws
    p.rect(7, 13, 3, 2, C0); p.rect(13, 13, 3, 2, C0)
    # Eye & expression
    p.rect(16, 9, 2, 2, C0); p.px(16, 9, C3)
    if fierce:
        # Angry furrowed eyebrow + tiny anime anger puff!
        p.line(15, 7, 18, 8, C0)
        p.px(16, 4, C0); p.px(18, 3, C0); p.px(18, 5, C0)
    return p


def draw_dog(pose="awake"):
    p = Pix(28, 24)
    if pose == "sleep":
        p.ellipse(14, 17, 10, 5.5, C2, C0)
        p.ellipse(9, 16, 5, 4, C3, C0)
        p.rrect(4, 15, 4, 5, C1, C0, r=1)  # floppy ear
        p.hline(8, 16, 3, C0)  # shut eye
        p.px(12, 17, C0)  # nose
        p.hline(15, 15, 6, C1)
        return p

    p.ellipse(14, 22, 8, 1.5, C2)
    # Wagging tail
    p.line(3, 10, 6, 14, C0); p.line(4, 10, 6, 13, C2)
    # Body
    p.rrect(6, 12, 13, 9, C2, C0, r=3)
    p.hline(8, 19, 9, C3)
    # Legs
    p.rrect(7, 19, 3, 4, C3, C0, r=1)
    p.rrect(15, 19, 3, 4, C3, C0, r=1)
    # Head (facing right)
    p.rrect(14, 4, 11, 10, C3, C0, r=3)
    # Floppy ear
    p.rrect(13, 6, 4, 7, C1, C0, r=1)
    # Snout
    p.rrect(21, 8, 5, 5, C3, C0, r=1)
    p.rect(24, 9, 2, 2, C0)  # black nose
    p.rect(19, 7, 2, 2, C0)  # eye
    if pose == "bark":
        p.rect(22, 11, 3, 3, C0)  # open barking mouth!
        # Bark sound lines
        p.line(26, 6, 27, 5, C0); p.line(26, 9, 27, 9, C0)
    else:
        p.hline(21, 12, 3, C0)
    return p


# =============================================================================
# 3. INTERACTIVE PROPS & MULTI-STATE OBJECTS
# =============================================================================
def draw_key():
    p = Pix(16, 14)
    p.ellipse(5, 7, 3.5, 3.5, C3, C0)
    p.px(5, 7, C0)
    p.rect(8, 6, 7, 3, C3); p.hline(8, 5, 7, C0); p.hline(8, 9, 7, C0); p.vline(14, 5, 5, C0)
    p.rect(11, 9, 2, 3, C0); p.rect(13, 9, 2, 2, C0)
    p.px(4, 5, C3)
    return p


def draw_cushion():
    p = Pix(28, 12)
    p.rrect(1, 3, 26, 8, C2, C0, r=3)
    p.hline(4, 4, 20, C3)
    p.hline(4, 9, 20, C1)
    p.px(8, 6, C1); p.px(14, 6, C1); p.px(20, 6, C1)  # tufts
    return p


def draw_mousehole():
    p = Pix(18, 18)
    p.rrect(1, 3, 16, 15, C0, C0, r=3)
    p.rrect(2, 4, 14, 14, C0, C1, r=3)
    p.hline(0, 17, 18, C0)
    return p


def draw_shelf():
    p = Pix(48, 12)
    p.rrect(0, 0, 48, 5, C2, C0, r=1)
    p.hline(1, 1, 46, C3)
    p.rrect(6, 5, 4, 7, C1, C0, r=0)
    p.rrect(38, 5, 4, 7, C1, C0, r=0)
    return p


def draw_cloth(state="muddy"):
    if state in ("hang_wet", "hang_dry"):
        p = Pix(24, 24)
        # Hanging T-shirt on clothespins!
        p.rect(5, 0, 2, 4, C0); p.rect(17, 0, 2, 4, C0)  # clothespins
        fill = C2 if state == "hang_wet" else C3
        p.rrect(4, 3, 16, 16, fill, C0, r=1)
        p.rrect(1, 4, 5, 7, fill, C0, r=1)   # left sleeve
        p.rrect(18, 4, 5, 7, fill, C0, r=1)  # right sleeve
        p.hline(9, 4, 6, C1)  # collar
        if state == "hang_wet":
            p.vline(8, 9, 7, C1); p.vline(15, 9, 7, C1)
            # Dripping water droplets!
            p.rect(7, 21, 2, 2, C0); p.rect(15, 20, 2, 3, C1)
        else:
            # Crisp fresh sparkles!
            p.hline(7, 16, 10, C2)
            p.px(2, 16, C0); p.px(21, 15, C0)
        return p

    if state == "folded":
        p = Pix(22, 14)
        # Crisp neat 3-layer folded laundry stack!
        p.rrect(2, 7, 18, 6, C2, C0, r=1)
        p.hline(3, 8, 16, C3)
        p.rrect(3, 2, 16, 6, C3, C0, r=1)
        p.hline(5, 4, 12, C2)
        p.rect(9, 2, 4, 2, C1)  # collar fold!
        return p

    # Crumpled T-shirt on ground (unmistakable sleeves + collar silhouette!)
    p = Pix(26, 18)
    fill = C1 if state == "muddy" else (C2 if state == "wet" else C3)
    hi = C2 if state == "muddy" else C3
    # Left & right splayed sleeves
    p.rrect(1, 6, 7, 6, fill, C0, r=1)
    p.rrect(18, 6, 7, 6, fill, C0, r=1)
    # Main crumpled shirt torso
    p.rrect(5, 4, 16, 12, fill, C0, r=2)
    # Collar cutout at top center
    p.rrect(9, 4, 8, 3, C1 if state != "muddy" else C0, C0, r=1)
    # Fabric wrinkle folds
    p.hline(7, 9, 10, hi)
    p.line(8, 13, 16, 12, C1 if state == "dry" else C0)
    if state == "muddy":
        for mx, my in ((7, 8), (11, 11), (15, 8), (14, 13), (9, 13), (3, 9), (21, 9)):
            p.px(mx, my, C0)
        p.px(10, 1, C1); p.px(15, 0, C1); p.px(16, 2, C1)
    elif state == "wet":
        p.hline(3, 17, 20, C1)
        p.px(10, 10, C3); p.px(16, 11, C3)
    else:
        p.hline(8, 11, 10, C2)
    return p


def draw_washtub(suds=False):
    p = Pix(36, 24)
    # Wooden/enamel laundry tub
    p.rrect(2, 8, 32, 15, C2, C0, r=2)
    p.rrect(1, 6, 34, 5, C3, C0, r=1)
    p.hline(3, 14, 30, C1); p.hline(3, 18, 30, C1)  # metal bands
    if suds:
        for bx, by, br in ((8, 6, 3), (14, 4, 4), (21, 5, 3.5), (27, 6, 3)):
            p.ellipse(bx, by, br, br * 0.8, C3, C0)
        p.px(13, 3, C3); p.px(20, 4, C3)
    else:
        p.hline(4, 8, 28, C1)  # water surface inside
    return p


def draw_suitcase(packed=False):
    p = Pix(30, 22)
    # Handle
    p.rrect(10, 1, 10, 5, C_NONE, C0, r=1)
    # Main suitcase body
    p.rrect(2, 5, 26, 16, C2, C0, r=2)
    p.hline(3, 6, 24, C3)
    p.vline(8, 6, 14, C1); p.vline(21, 6, 14, C1)  # straps
    p.rect(13, 9, 4, 4, C3); p.rect(14, 10, 2, 2, C0)  # clasp
    if not packed:
        # Open lid gap showing empty interior waiting for folded clothes!
        p.rect(4, 6, 22, 4, C0)
        p.hline(5, 7, 20, C1)
    else:
        # Crisp folded shirt tucked neatly + closed latch!
        p.rrect(10, 6, 10, 4, C3, C0, r=1)
    return p


def draw_cloud_rain():
    p = Pix(40, 24)
    p.ellipse(12, 14, 8, 6, C1, C0)
    p.ellipse(21, 11, 10, 8, C1, C0)
    p.ellipse(30, 14, 7, 6, C1, C0)
    p.rect(10, 12, 22, 8, C1)
    p.hline(10, 20, 22, C0)
    p.ellipse(19, 9, 6, 4, C2)
    p.hline(12, 18, 18, C0)
    return p


def draw_sun():
    p = Pix(28, 28)
    p.ellipse(14, 14, 7.5, 7.5, C3, C0)
    p.ellipse(13, 13, 5, 5, C3)
    # Sun rays
    for dx, dy in ((0,-11),(0,11),(-11,0),(11,0),(-8,-8),(8,-8),(-8,8),(8,8)):
        p.line(14 + int(dx*0.75), 14 + int(dy*0.75), 14 + dx, 14 + dy, C0)
    return p


def draw_vault_door(opened=False):
    p = Pix(28, 48)
    p.rrect(0, 0, 28, 48, C1, C0, r=1)
    if opened:
        p.rect(3, 3, 22, 45, C0)
        p.dither(4, 4, 20, 43, C0, C1)
        # Slid-up door bottom edge peeking at top
        p.rect(3, 3, 22, 5, C2); p.hline(3, 7, 22, C0)
    else:
        p.rect(3, 3, 22, 44, C2)
        p.rrect(5, 6, 18, 16, C3, C1, r=1)
        p.rrect(5, 25, 18, 19, C2, C1, r=1)
        # Heavy lock wheel
        p.ellipse(14, 22, 5, 5, C3, C0)
        p.hline(10, 22, 9, C0); p.vline(14, 18, 9, C0)
    return p


def draw_switch(down=False):
    p = Pix(24, 10)
    p.rrect(1, 6, 22, 4, C1, C0, r=1)
    if down:
        p.rrect(4, 4, 16, 3, C2, C0, r=1)
    else:
        p.rrect(4, 1, 16, 6, C3, C0, r=1)
        p.hline(6, 2, 12, C3); p.hline(6, 4, 12, C2)
    return p


def draw_gem():
    p = Pix(16, 16)
    p.stamp(1, 1, [
        "......00......",
        ".....0330.....",
        "....033320....",
        "...03333220...",
        "..0332222120..",
        ".033222211120.",
        "03322221111120",
        "02222211111110",
        ".022211111110.",
        "..0211111110..",
        "...01111110...",
        "....011110....",
        ".....0110.....",
        "......00......",
    ])
    return p


def draw_lamp(on=True):
    p = Pix(28, 22)
    p.vline(14, 0, 8, C0)
    p.rrect(4, 8, 20, 10, C3 if on else C1, C0, r=2)
    p.hline(6, 10, 16, C3 if on else C2)
    p.ellipse(14, 18, 4, 2.5, C3 if on else C2, C0)
    return p


def draw_window(opened=True):
    p = Pix(38, 38)
    p.rrect(0, 0, 38, 38, C1, C0, r=1)
    # Night sky inside
    p.rect(3, 3, 32, 31, C0)
    # Crescent moon & stars
    p.ellipse(13, 12, 4, 4, C3)
    p.ellipse(15, 11, 3.5, 3.5, C0)
    p.px(25, 9, C3); p.px(29, 15, C2); p.px(21, 18, C3)
    # Window sill
    p.rrect(0, 34, 38, 4, C2, C0, r=0)
    if opened:
        # Blowing curtains + open sash
        p.rrect(3, 3, 6, 26, C3, C0, r=1)
        p.rrect(29, 3, 6, 22, C3, C0, r=1)
        p.line(12, 23, 26, 21, C2); p.line(15, 28, 28, 26, C2)  # breeze lines!
    else:
        # Closed glass panes with muntins & glare
        p.vline(19, 3, 31, C2); p.hline(3, 19, 32, C2)
        p.line(6, 8, 10, 4, C1); p.line(23, 24, 28, 19, C1)
        # Calm curtains on edges
        p.rect(3, 3, 4, 31, C2); p.rect(31, 3, 4, 31, C2)
    return p


def draw_fridge(opened=False):
    p = Pix(34, 54)
    if opened:
        p.rrect(2, 2, 24, 50, C3, C0, r=2)
        p.rect(4, 5, 20, 44, C2)
        p.rect(5, 6, 18, 42, C3)
        # Shelves
        p.hline(5, 18, 18, C1); p.hline(5, 31, 18, C1); p.hline(5, 42, 18, C1)
        # Milk & jars on top/bottom shelves
        p.rrect(7, 9, 5, 9, C2, C0, r=1)
        p.rrect(14, 11, 6, 7, C1, C0, r=1)
        p.rrect(7, 34, 7, 8, C2, C0, r=1)
        # Swung-open door on right side
        p.rrect(26, 2, 7, 50, C2, C0, r=1)
        p.vline(28, 5, 44, C3)
    else:
        p.rrect(3, 2, 26, 50, C3, C0, r=2)
        p.hline(4, 20, 24, C1)  # freezer split
        p.rect(6, 10, 2, 7, C0)  # upper handle
        p.rect(6, 24, 2, 10, C0)  # lower handle
        p.vline(27, 4, 46, C2)
        # Cute fridge magnets
        p.rect(18, 9, 4, 4, C2); p.px(19, 10, C0)
        p.rect(16, 26, 6, 5, C2); p.hline(17, 28, 4, C1)
    return p


def draw_bread():
    p = Pix(20, 14)
    # Golden bakery baguette/bun loaf with crisp crust & diagonal slashes!
    p.rrect(2, 4, 16, 9, C2, C0, r=3)
    p.rrect(4, 5, 12, 4, C3, None, r=1)
    p.hline(4, 11, 12, C1)  # bottom crust shadow
    p.line(6, 5, 8, 8, C0); p.line(10, 5, 12, 8, C0); p.line(14, 6, 15, 8, C0)
    return p


def draw_radio(on=True):
    p = Pix(26, 20)
    # Antenna
    p.line(19, 6, 24, 0, C0)
    # Body
    p.rrect(2, 6, 22, 13, C1, C0, r=2)
    p.rrect(4, 8, 9, 9, C2, C0, r=1)  # speaker grill
    p.dither(5, 9, 7, 7, C0, C2)
    p.rect(15, 9, 7, 4, C3 if on else C2)  # frequency dial
    if on:
        p.vline(18, 9, 4, C0)
    p.ellipse(16, 15, 1.5, 1.5, C3, C0)
    p.ellipse(20, 15, 1.5, 1.5, C3, C0)
    return p


def draw_bench():
    p = Pix(48, 22)
    # Backrest slats
    p.rrect(3, 3, 42, 4, C2, C0, r=1); p.hline(4, 4, 40, C3)
    p.rrect(3, 8, 42, 4, C2, C0, r=1)
    # Seat
    p.rrect(1, 13, 46, 4, C3, C0, r=1); p.hline(2, 15, 44, C2)
    # Legs
    p.rect(5, 17, 4, 5, C0); p.rect(39, 17, 4, 5, C0)
    p.vline(6, 4, 13, C1); p.vline(40, 4, 13, C1)
    return p


def draw_coffee_machine():
    p = Pix(26, 36)
    p.rrect(2, 2, 22, 32, C2, C0, r=2)
    p.hline(4, 4, 18, C3)
    # Top display panel
    p.rect(5, 6, 16, 6, C1); p.rect(7, 8, 5, 2, C3); p.rect(15, 8, 4, 2, C0)
    # Dispenser recess
    p.rect(5, 15, 16, 13, C0)
    p.rect(11, 15, 4, 3, C2)  # nozzle
    # Empty cup silhouette / drip tray
    p.hline(5, 27, 16, C2)
    p.rrect(4, 30, 18, 3, C1, C0, r=0)
    return p


def draw_exit_door(opened=False):
    p = Pix(30, 50)
    p.rrect(0, 0, 30, 50, C1, C0, r=1)
    if opened:
        # Bright sunny exit beyond!
        p.rect(3, 3, 24, 47, C3)
        p.dither(4, 4, 22, 16, C3, C2)
        p.rect(22, 3, 5, 47, C2); p.vline(22, 3, 47, C0)
    else:
        p.rect(3, 3, 24, 47, C2)
        p.rrect(6, 7, 18, 16, C3, C1, r=1)
        p.rrect(6, 26, 18, 20, C2, C1, r=1)
        p.rect(21, 25, 3, 4, C0)  # doorknob
        # EXIT sign above door
        p.rect(8, 10, 14, 6, C0)
        p.hline(10, 12, 10, C3); p.hline(10, 14, 10, C2)
    return p


# =============================================================================
# 4. PIXEL COMIC / FX ICONS
# =============================================================================
def draw_note():
    p = Pix(10, 12)
    p.stamp(0, 0, [
        "...000000.",
        "...022220.",
        "...0....0.",
        "...0....0.",
        "...0....0.",
        ".000..000.",
        "0330.0330.",
        "0330.0330.",
        ".00...00..",
    ])
    return p


def draw_sparkle():
    p = Pix(11, 11)
    p.stamp(0, 0, [
        ".....0.....",
        ".....0.....",
        "....030....",
        "...03330...",
        "00033333000",
        "....030....",
        ".....0.....",
        ".....0.....",
    ])
    return p


def build_all():
    sprites = {}
    # Humans (right + flipped left)
    for style in ("me", "me_under", "me_muddy", "me_clean", "minji", "guard"):
        poses = ["idle", "walk", "cheer", "sleep"]
        if style == "guard":
            poses.append("coffee")
        for pose in poses:
            sp = draw_human(style, pose)
            if pose == "sleep":
                sprites[f"{style}_sleep"] = sp
            else:
                sprites[f"{style}_{pose}_r"] = sp
                sprites[f"{style}_{pose}_l"] = sp.flip_x()

    # Animals
    for pose in ("idle", "chase", "scared", "shirt", "sleep"):
        sp = draw_cat(pose)
        if pose == "sleep":
            sprites["cat_sleep"] = sp
        else:
            sprites[f"cat_{pose}_r"] = sp
            sprites[f"cat_{pose}_l"] = sp.flip_x()

    for nm, f in (("mouse_idle", False), ("mouse_fierce", True)):
        sp = draw_mouse(f)
        sprites[f"{nm}_r"] = sp
        sprites[f"{nm}_l"] = sp.flip_x()

    for pose in ("awake", "bark", "sleep"):
        sp = draw_dog(pose)
        if pose == "sleep":
            sprites["dog_sleep"] = sp
        else:
            sprites[f"dog_{pose}_r"] = sp
            sprites[f"dog_{pose}_l"] = sp.flip_x()

    # Props
    sprites["key"] = draw_key()
    sprites["cushion"] = draw_cushion()
    sprites["mousehole"] = draw_mousehole()
    sprites["shelf"] = draw_shelf()
    for st in ("muddy", "wet", "dry", "hang_wet", "hang_dry", "folded"):
        sprites[f"cloth_{st}"] = draw_cloth(st)
    sprites["washtub"] = draw_washtub(False)
    sprites["washtub_suds"] = draw_washtub(True)
    sprites["suitcase_open"] = draw_suitcase(False)
    sprites["suitcase_packed"] = draw_suitcase(True)
    sprites["cloud_rain"] = draw_cloud_rain()
    sprites["sun"] = draw_sun()
    sprites["vault_closed"] = draw_vault_door(False)
    sprites["vault_open"] = draw_vault_door(True)
    sprites["switch_up"] = draw_switch(False)
    sprites["switch_down"] = draw_switch(True)
    sprites["gem"] = draw_gem()
    sprites["lamp_on"] = draw_lamp(True)
    sprites["lamp_off"] = draw_lamp(False)
    sprites["win_open"] = draw_window(True)
    sprites["win_closed"] = draw_window(False)
    sprites["fridge_closed"] = draw_fridge(False)
    sprites["fridge_open"] = draw_fridge(True)
    sprites["bread"] = draw_bread()
    sprites["radio_on"] = draw_radio(True)
    sprites["radio_off"] = draw_radio(False)
    sprites["bench"] = draw_bench()
    sprites["coffee_mach"] = draw_coffee_machine()
    sprites["door_closed"] = draw_exit_door(False)
    sprites["door_open"] = draw_exit_door(True)
    sprites["note"] = draw_note()
    sprites["sparkle"] = draw_sparkle()

    # Shelf-pack into atlas (width 512)
    ATLAS_W = 512
    pad = 2
    x = pad; y = pad; row_h = 0
    items = sorted(sprites.items(), key=lambda kv: (-kv[1].h, kv[0]))
    placed = {}
    for name, sp in items:
        if x + sp.w + pad > ATLAS_W:
            x = pad; y += row_h + pad; row_h = 0
        placed[name] = [x, y, sp.w, sp.h]
        x += sp.w + pad
        row_h = max(row_h, sp.h)
    ATLAS_H = y + row_h + pad

    atlas = Pix(ATLAS_W, ATLAS_H, 0)
    for name, (px, py, pw, ph) in placed.items():
        atlas.paste(sprites[name], px, py)

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_png = os.path.join(root, "art", "malpan-atlas.png")
    out_json = os.path.join(root, "art", "malpan-atlas.json")
    write_png(out_png, atlas)
    with open(out_json, "w") as f:
        json.dump(placed, f, separators=(",", ":"))

    # 2x QA sheet over light sage/cream backdrop so every silhouette & outline pops clearly
    qa = Pix(ATLAS_W * 2, ATLAS_H * 2, C3)
    for gy in range(ATLAS_H * 2):
        for gx in range(ATLAS_W * 2):
            c = atlas.g[gy // 2][gx // 2]
            if c:
                qa.g[gy][gx] = c
            elif ((gx // 16) + (gy // 16)) % 2 == 0:
                qa.g[gy][gx] = C3
            else:
                qa.g[gy][gx] = C2
    qa_path = os.path.join(root, "verify", "malpan-atlas-inspect.png")
    write_png(qa_path, qa)
    print(f"Built 말판 atlas: {len(placed)} sprites -> {ATLAS_W}x{ATLAS_H} ({os.path.getsize(out_png)//1024} KB)")


if __name__ == "__main__":
    build_all()
