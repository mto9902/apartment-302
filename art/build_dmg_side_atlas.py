#!/usr/bin/env python3
"""
KR Game — Authentic 4-Shade Game Boy DMG Side-Scroller Pixel-Art Atlas Builder
Grounded in A Space for the Unbound & Katana ZERO side-view cutaway interiors,
translated into our exact 4-shade Game Boy DMG warm olive-paper palette.

Every piece of furniture is drawn in full-height front/side elevation (44px-78px tall!)
with rounded pixel silhouettes, soft C1/C2 interior seams, top-left lighting,
curtained Seoul skyline windows, animated states (open wardrobe, open fridge,
spinning drum washer, steaming stove, live CRT TV), and expressive 28x46 characters.

Outputs:
  - art/dmg-side-atlas.png
  - art/dmg-side-atlas.json
  - verify/side-atlas-inspect.png (2x QA sheet of all props, characters & assembled rooms)
"""
import json, math, os, struct, zlib

C_NONE, C0, C1, C2, C3 = 0, 1, 2, 3, 4
IDX_RGBA = [
    (0, 0, 0, 0),            # transparent
    (24, 32, 24, 255),       # C0: Deep DMG ink
    (86, 99, 80, 255),       # C1: Dark olive (interior seams, wood shadow, depth)
    (168, 180, 150, 255),    # C2: Light sage (midtones, fabric, wall panels, shadows)
    (229, 235, 215, 255),    # C3: Paper cream (highlights, porcelain, sheets, sky)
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
        for xx in range(x, x + w): self.px(xx, y, c)

    def vline(self, x, y, h, c):
        for yy in range(y, y + h): self.px(x, yy, c)

    def rrect(self, x, y, w, h, fill, border=None, r=1):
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

    def dither(self, x, y, w, h, ca, cb, pat='check'):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if pat == 'check': self.px(xx, yy, ca if (xx + yy) % 2 == 0 else cb)
                elif pat == 'sparse': self.px(xx, yy, ca if (xx % 2 == 0 and yy % 2 == 0) else cb)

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

    def flip_x(self):
        out = Pix(self.w, self.h)
        for y in range(self.h): out.g[y] = list(reversed(self.g[y]))
        return out


def write_png(path, pix_or_raw, w=None, h=None):
    if isinstance(pix_or_raw, Pix):
        w, h = pix_or_raw.w, pix_or_raw.h
        raw = bytearray()
        for y in range(h):
            raw.append(0)
            for v in pix_or_raw.g[y]: raw.extend(IDX_RGBA[v])
    else:
        raw = pix_or_raw
    def ch(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', ihdr) + ch(b'IDAT', zlib.compress(bytes(raw), 9)) + ch(b'IEND', b''))


# =============================================================================
# 1. FULL-HEIGHT SIDE-VIEW WINDOWS WITH SEOUL SKYLINE (56x54 & 72x58!)
# =============================================================================

def make_side_window(w=56, h=54, open_sash=False, weather='rain', frame=0, has_tower=False):
    """Large side-view Korean apartment sliding window with pleated curtains,
    Seoul rooftop skyline + Namsan Tower silhouette, potted plants & live rain/sun!"""
    p = Pix(w, h, 0)
    # Curtain rod extending cleanly past window frame
    p.hline(1, 2, w - 2, C0); p.hline(2, 1, w - 4, C1)
    p.rect(0, 1, 2, 3, C0); p.rect(w - 2, 1, 2, 3, C0)  # rod finials

    # Outer wooden window frame
    fx, fy, fw, fh = 5, 4, w - 10, h - 9
    p.rrect(fx, fy, fw, fh, C3, C0, r=1)
    p.rect(fx + 2, fy + 2, fw - 4, fh - 4, C1)
    gx, gy, gw, gh = fx + 3, fy + 3, fw - 6, fh - 6

    # Sky backdrop
    if weather == 'clear':
        p.rect(gx, gy, gw, gh, C3)
        # Soft sunlit puffy clouds
        p.rrect(gx + 6, gy + 5, 14, 5, C2, None, r=2); p.rrect(gx + 9, gy + 3, 8, 4, C2, None, r=1)
        if w >= 68:
            p.rrect(gx + gw - 22, gy + 8, 15, 5, C2, None, r=2)
    elif weather == 'rain':
        p.rect(gx, gy, gw, gh, C2)
        p.dither(gx, gy, gw, 10, C1, C2, 'check')
        # Overcast cloud banks
        p.rrect(gx + 4, gy + 4, 18, 6, C1, None, r=2)
        p.rrect(gx + gw - 24, gy + 6, 18, 5, C1, None, r=2)
    else:  # chilly
        p.rect(gx, gy, gw, gh, C3)
        p.dither(gx, gy, gw, 8, C2, C3, 'check')

    # Distant Seoul skyline silhouettes (low hills + Namsan Tower + apartment blocks!)
    sky_bot = gy + gh
    # Distant Bukhansan / Namsan ridge line
    for rx in range(gw):
        hill = int(7 + 4 * math.sin(rx * 0.09 + 0.5) + 2 * math.cos(rx * 0.21))
        p.vline(gx + rx, sky_bot - hill, hill, C2 if weather == 'clear' else C1)
    if has_tower:
        tx = gx + gw // 2 + 6
        # Iconic Namsan Seoul Tower silhouette!
        p.vline(tx, sky_bot - 26, 20, C1)
        p.rect(tx - 2, sky_bot - 21, 5, 3, C1); p.hline(tx - 1, sky_bot - 20, 3, C3)
        p.vline(tx, sky_bot - 29, 3, C0)
    # Midground Seoul apartment rooftops + lit windows
    b_specs = [(2, 11, 13), (15, 9, 17), (26, 10, 10), (38, 11, 15), (50, 10, 12)]
    for bx, bw, bh in b_specs:
        if bx + 4 >= gw: break
        bw2 = min(bw, gw - bx)
        p.rect(gx + bx, sky_bot - bh, bw2, bh, C1)
        p.hline(gx + bx, sky_bot - bh, bw2, C0)
        # Tiny lit apartment window lights
        for wy in range(sky_bot - bh + 2, sky_bot - 2, 4):
            for wx in range(gx + bx + 2, gx + bx + bw2 - 2, 3):
                if (wx + wy) % 3 != 0:
                    p.px(wx, wy, C3 if weather == 'rain' else C2)
    # Power line sweeping gently across sky (classic Asian indie touch from A Space for the Unbound!)
    for rx in range(gw):
        sag = int(2.5 * math.sin(rx / max(1, gw) * math.pi))
        p.px(gx + rx, gy + 15 + sag, C1)

    # Weather animation overlay
    if weather == 'rain':
        off = (frame % 4) * 3
        for rx in range(gx + 2, gx + gw - 2, 6):
            for k in range(2):
                ry = gy + ((rx * 2 + off + k * 19) % max(6, gh - 5))
                p.px(rx + 1, ry, C3); p.px(rx, ry + 1, C3); p.px(rx - 1, ry + 2, C0)
    elif weather == 'chilly':
        off = (frame % 4) * 4
        for wy in (gy + 9, gy + 18, gy + 26):
            wx = gx + ((off + wy * 2) % max(6, gw - 10))
            p.hline(wx, wy, 7, C1); p.px(wx + 7, wy - 1, C1); p.px(wx + 2, wy + 1, C3)
    else:
        # Subtle glass specular streaks
        for i in range(6):
            p.px(gx + 8 + i, gy + 12 - i, C2)
            p.px(gx + gw - 16 + i, gy + 18 - i, C2)

    # Sliding glass sash frame (center vertical track + horizontal bar)
    mid = gx + gw // 2
    p.vline(mid, gy, gh, C0); p.vline(mid - 1, gy, gh, C3); p.vline(mid + 1, gy, gh, C1)
    p.hline(gx, gy + gh // 2 + 2, gw, C1)
    if open_sash:
        # Right sliding glass pane pushed partway open revealing dark fresh-air gap!
        gap = min(13, gw // 2 - 4)
        p.rect(gx + gw - gap, gy, gap, gh, C0)
        # Subtle breeze / rain entering open gap
        for ry in range(gy + 4 + (frame % 3) * 3, gy + gh - 4, 9):
            p.px(gx + gw - gap + 4, ry, C3); p.px(gx + gw - gap + 3, ry + 1, C2)
            p.px(gx + gw - gap + 9, ry + 3, C3)
        p.vline(gx + gw - gap - 1, gy, gh, C3)
        p.vline(gx + gw - gap - 2, gy, gh, C0)

    # Soft pleated tie-back curtains draped down left & right edges!
    for side in (0, 1):
        for yy in range(fy, fy + fh + 2):
            rel = yy - fy
            # Flared softly above tie-back, pinched at waist, gentle flare below!
            if rel < fh * 0.52: cw = 8 - int(rel * 0.08)
            elif rel < fh * 0.62: cw = 5
            else: cw = 7 + int((rel - fh * 0.62) * 0.08)
            cw = max(4, min(9, cw))
            x0 = fx - 2 if side == 0 else fx + fw + 2 - cw
            p.hline(x0, yy, cw, C3)
            p.px(x0, yy, C0); p.px(x0 + cw - 1, yy, C0)
            # Soft fabric vertical folds
            p.px(x0 + cw // 2, yy, C2)
            p.px(x0 + (cw - 2 if side == 0 else 1), yy, C1)
        # Curtain tie-back ribbon
        ty = fy + int(fh * 0.56)
        x0 = fx - 2 if side == 0 else fx + fw - 3
        p.rect(x0, ty, 5, 2, C0); p.hline(x0 + 1, ty, 3, C2)

    # Deep protruding wooden windowsill + cast shadow
    p.rrect(fx - 3, fy + fh - 1, fw + 6, 5, C3, C0, r=1)
    p.hline(fx - 2, fy + fh, fw + 4, C3)
    p.hline(fx - 2, fy + fh + 2, fw + 4, C2)
    p.hline(fx - 1, fy + fh + 4, fw + 2, C1)

    # Potted trailing succulent sitting warmly on windowsill!
    p.stamp(fx + 10, fy + fh - 10, [
        '..01010..',
        '.0323210.',
        '03221210.',
        '.012110..',
        '.032210..',
        '..0210...',
        '..0110...',
        '...00....',
    ])
    return p


# =============================================================================
# 2. FULL-HEIGHT SIDE-VIEW FURNITURE (44px - 78px TALL — ZERO ABSTRACT SLABS!)
# =============================================================================

def make_side_wardrobe(is_open=False):
    """Full-height Korean oak wardrobe (closed 56x74, open 78x74 with wide hinged doors!)."""
    W = 78 if is_open else 56
    H = 74
    p = Pix(W, H, 0)
    ox = 11 if is_open else 0  # center main cabinet when open doors swing outward!

    # Grounded floor shadow
    p.rrect(ox + 2, H - 5, 52, 5, C2, None, r=2)
    p.hline(ox + 5, H - 3, 46, C1)

    # Top crown cornice molding
    p.rrect(ox + 1, 2, 54, 7, C3, C0, r=1)
    p.hline(ox + 3, 3, 50, C3); p.hline(ox + 3, 5, 50, C2); p.hline(ox + 2, 7, 52, C1)

    # Tall cabinet body
    p.rrect(ox + 3, 8, 50, 61, C2, C0, r=1)
    p.vline(ox + 4, 9, 59, C3); p.vline(ox + 51, 9, 59, C1)

    if not is_open:
        # Two tall shaker wooden doors (rows 11..53)
        for dx in (ox + 6, ox + 29):
            p.rrect(dx, 11, 21, 42, C3, C1, r=1)
            # Upper & lower recessed molded door panels
            p.rrect(dx + 3, 14, 15, 22, C2, C1, r=1)
            p.hline(dx + 4, 15, 13, C3); p.vline(dx + 4, 15, 20, C3)
            p.vline(dx + 9, 18, 8, C1); p.vline(dx + 13, 24, 7, C1)
            p.rrect(dx + 3, 38, 15, 12, C2, C1, r=1)
            p.hline(dx + 4, 39, 13, C3); p.vline(dx + 4, 39, 10, C3)
        # Center vertical door gap
        p.vline(ox + 27, 10, 44, C0); p.vline(ox + 28, 10, 44, C0)
        # Turned wooden knobs
        p.rect(ox + 24, 31, 2, 4, C0); p.px(ox + 24, 31, C3)
        p.rect(ox + 30, 31, 2, 4, C0); p.px(ox + 30, 31, C3)
    else:
        # Deep cozy open interior showing steel rod, hanging shirts, knit sweater & folded shelf!
        p.rect(ox + 6, 11, 44, 42, C0)
        # Upper hat/box shelf
        p.rect(ox + 6, 19, 44, 2, C2); p.hline(ox + 6, 19, 44, C3)
        p.rrect(ox + 9, 12, 12, 7, C3, C1, r=1); p.hline(ox + 12, 15, 6, C1)  # storage box
        p.rrect(ox + 25, 13, 14, 6, C2, C1, r=1); p.hline(ox + 26, 14, 12, C3)  # folded blanket
        # Brushed steel hanging rod
        p.hline(ox + 6, 24, 44, C3); p.hline(ox + 6, 25, 44, C2)
        # Hanging collared shirt on wood hanger
        p.stamp(ox + 8, 23, [
            '.....3.....',
            '....232....',
            '..0233320..',
            '.033313330.',
            '03333133330',
            '03323132330',
            '032.313.230',
            '010.313.010',
            '....333....',
            '....333....',
            '....333....',
            '....222....',
            '....111....',
        ])
        # Hanging cable-knit sweater on hanger
        p.stamp(ox + 21, 23, [
            '.....3.....',
            '....232....',
            '..0122210..',
            '.012323210.',
            '01221212210',
            '01212321210',
            '011.212.110',
            '.00.232.00.',
            '....212....',
            '....222....',
            '....121....',
            '....111....',
        ])
        # Hanging denim jeans on clip hanger
        p.stamp(ox + 35, 24, [
            '...33333...',
            '..0222220..',
            '..0121210..',
            '..0120210..',
            '..0120210..',
            '..0120210..',
            '..0110110..',
            '..0110110..',
            '..0110110..',
            '..0110110..',
            '..0110110..',
            '..000.000..',
        ])
        # Left & right hinged doors physically attached to cabinet side jambs (zero floating gap!)
        p.rrect(3, 11, 11, 42, C2, C0, r=1)
        p.rrect(5, 14, 7, 36, C3, C1, r=1); p.vline(6, 15, 34, C2)
        p.px(13, 17, C0); p.px(13, 45, C0)  # brass hinge pins
        p.rrect(W - 14, 11, 11, 42, C2, C0, r=1)
        p.rrect(W - 12, 14, 7, 36, C3, C1, r=1); p.vline(W - 7, 15, 34, C2)
        p.px(W - 14, 17, C0); p.px(W - 14, 45, C0)

    # Bottom wide drawer
    p.hline(ox + 4, 54, 48, C0)
    p.rrect(ox + 6, 56, 44, 11, C3, C1, r=1)
    p.hline(ox + 7, 57, 42, C3); p.hline(ox + 7, 65, 42, C2)
    p.rrect(ox + 22, 60, 12, 3, C0, C0, r=1); p.hline(ox + 24, 61, 8, C2)

    # Short sturdy wooden legs
    p.rect(ox + 5, 69, 6, 4, C0); p.vline(ox + 6, 69, 3, C1)
    p.rect(ox + 45, 69, 6, 4, C0); p.vline(ox + 46, 69, 3, C1)
    return p


def make_side_bed(tidy=False):
    """Plush side-profile Korean wooden bed (80x48) — carved tall headboard, stacked puffy
    pillows, folded cream cuff, draped duvet hanging over side rail & under-bed storage box!"""
    W, H = 80, 48
    p = Pix(W, H, 0)
    # Soft floor shadow underneath bed
    p.rrect(3, 42, 74, 6, C2, None, r=2)
    p.hline(6, 44, 68, C1)

    # Tall carved wooden headboard (right side — bed faces left into room!)
    p.rrect(68, 2, 10, 42, C1, C0, r=2)
    p.vline(70, 4, 38, C3); p.vline(71, 4, 38, C2)
    p.hline(70, 3, 6, C3)
    # Decorative carved rail detail on headboard
    p.rrect(70, 8, 6, 14, C2, C0, r=1); p.vline(71, 9, 12, C3)

    # Wooden footboard (left side)
    p.rrect(2, 18, 9, 26, C1, C0, r=2)
    p.vline(4, 20, 22, C3); p.vline(5, 20, 22, C2)
    p.hline(4, 19, 5, C3)

    # Under-bed cozy storage box tucked neatly under wooden frame!
    p.rrect(20, 36, 36, 8, C2, C0, r=1)
    p.hline(21, 37, 34, C3); p.rect(34, 39, 8, 2, C1)

    # Sturdy wooden side bedframe rail
    p.rect(9, 30, 61, 7, C1)
    p.hline(9, 30, 61, C0); p.hline(10, 31, 59, C3); p.hline(10, 32, 59, C2); p.hline(9, 36, 61, C0)

    # Plump mattress resting on rail (rows 20..31)
    p.rrect(10, 20, 59, 11, C3, C0, r=2)
    p.hline(12, 21, 55, C3); p.hline(11, 28, 57, C2); p.hline(11, 29, 57, C1)

    # Stacked fluffy pillows propped warmly against right headboard!
    # Back tall pillow
    p.rrect(55, 10, 14, 13, C3, C0, r=3)
    p.hline(58, 11, 8, C3); p.vline(66, 13, 7, C2); p.hline(58, 21, 8, C2)
    # Front plump tilted pillow
    p.rrect(47, 15, 17, 9, C3, C1, r=3)
    p.hline(50, 16, 11, C3); p.hline(50, 22, 11, C2); p.hline(53, 19, 5, C2)

    # Folded bright cream sheet cuff draping gracefully over duvet
    for yy in range(18, 33):
        cx = 44 + (1 if yy > 25 else 0)
        p.hline(cx, yy, 5, C3)
        p.px(cx, yy, C1); p.px(cx + 4, yy, C0)
        p.px(cx + 3, yy, C2)

    # Plush quilted blanket / duvet draping down over the mattress & side rail!
    duvet_h = 15 if tidy else 17
    p.rrect(9, 18, 37, duvet_h, C2, C0, r=3)
    # Soft sunlit upper swell along top of duvet
    for xx in range(12, 44):
        p.px(xx, 19, C3); p.px(xx, 20, C3); p.px(xx, 21, C3)
        if xx % 2 == 0: p.px(xx, 22, C3)
    # Soft organic draped blanket folds
    if not tidy:
        for i in range(12):
            p.px(14 + i, 26 + (i // 4), C1); p.px(14 + i, 25 + (i // 4), C3)
        for i in range(10):
            p.px(30 + i, 29 - (i // 4), C1); p.px(30 + i, 28 - (i // 4), C3)
        # Soft wavy scalloped drape overhang at bottom edge of duvet
        for xx in range(11, 44):
            dip = 1 if ((xx // 6) % 2 == 0) else 0
            p.px(xx, 18 + duvet_h - 1 + dip, C0)
            p.px(xx, 18 + duvet_h - 2 + dip, C1)
    else:
        # Crisp tidy smoothed blanket creases!
        p.hline(12, 24, 30, C3)
        p.hline(12, 29, 30, C1)
        p.hline(11, 31, 32, C1)

    # Bed legs touching shadow
    p.rect(4, 43, 5, 3, C0); p.rect(71, 43, 5, 3, C0)
    return p


def make_side_nightstand():
    """Cozy wooden bedside nightstand + tall warm fabric lampshade (26x48)."""
    p = Pix(26, 48, 0)
    p.rrect(2, 43, 22, 5, C2, None, r=1)
    # Warm glowing lampshade (rows 2..16)
    p.stamp(5, 2, [
        '....00000000....',
        '...0333333320...',
        '..033323332320..',
        '.03332333323210.',
        '.03323333332210.',
        '0333233333322110',
        '0222222222221110',
        '.00000011000000.',
        '......0310......',
        '......0310......',
        '......0310......',
        '.....032110.....',
        '....03221110....',
        '....00000000....',
    ])
    # Nightstand wooden cabinet (rows 16..44)
    p.rrect(2, 16, 22, 28, C2, C0, r=1)
    p.hline(3, 17, 20, C3); p.hline(3, 19, 20, C1)
    # Top drawer w/ brass knob
    p.rrect(5, 21, 16, 8, C3, C1, r=1)
    p.hline(6, 22, 14, C3); p.rect(11, 24, 4, 2, C0)
    # Open book cubby below
    p.rrect(5, 31, 16, 10, C1, C0, r=1)
    p.rect(7, 34, 4, 6, C3); p.rect(11, 33, 3, 7, C2); p.rect(14, 35, 5, 5, C3)
    p.vline(10, 34, 6, C0); p.vline(14, 35, 5, C0)
    p.rect(4, 44, 4, 2, C0); p.rect(18, 44, 4, 2, C0)
    return p


def make_side_sofa():
    """Gorgeous plush side-view 2-seat fabric couch (76x44) — curved rolled arms,
    tufted soft backrest cushions, thick plush seats, patterned throw pillow & wooden legs!"""
    W, H = 76, 44
    p = Pix(W, H, 0)
    # Cast floor shadow
    p.rrect(3, 38, 70, 6, C2, None, r=2)
    p.hline(7, 40, 62, C1)

    # Two plush scalloped upholstered backrest cushions (rows 2..22)
    p.rrect(10, 2, 29, 21, C2, C0, r=3)
    p.rrect(37, 2, 29, 21, C2, C0, r=3)
    p.hline(14, 3, 21, C3); p.hline(13, 4, 23, C3)
    p.hline(41, 3, 21, C3); p.hline(40, 4, 23, C3)
    # Subtle cushion button tufts!
    for tx in (24, 51):
        p.px(tx, 11, C0); p.px(tx - 1, 10, C3); p.px(tx + 1, 12, C1)
    p.vline(37, 5, 16, C1); p.vline(38, 5, 16, C1)
    p.hline(11, 20, 54, C1)

    # Two deep plush seat cushions (rows 20..33)
    p.rrect(10, 20, 29, 13, C3, C0, r=2)
    p.rrect(37, 20, 29, 13, C3, C0, r=2)
    p.hline(12, 21, 25, C3); p.hline(12, 29, 25, C2); p.hline(12, 30, 25, C2); p.hline(12, 31, 25, C1)
    p.hline(39, 21, 25, C3); p.hline(39, 29, 25, C2); p.hline(39, 30, 25, C2); p.hline(39, 31, 25, C1)

    # Cozy tilted knit throw pillow nestled in left corner!
    p.stamp(13, 12, [
        '...000000...',
        '..03333220..',
        '.0332323210.',
        '03323232210.',
        '03232322110.',
        '0222222110..',
        '.02211110...',
        '..000000....',
    ])

    # Curved rolled padded armrests on left & right!
    for ax in (1, 64):
        p.rrect(ax, 11, 11, 26, C2, C0, r=3)
        p.hline(ax + 3, 12, 5, C3); p.vline(ax + 2, 14, 19, C3)
        p.vline(ax + 9, 14, 19, C1)
        # Sculpted front rolled scroll
        p.rrect(ax + 2, 18, 7, 10, C3, C1, r=2)
        p.hline(ax + 3, 25, 5, C2)

    # Lower wooden upholstered plinth & angled tapered legs
    p.rect(10, 32, 56, 6, C1)
    p.hline(10, 32, 56, C0); p.hline(11, 33, 54, C2); p.hline(10, 37, 56, C0)
    p.rect(7, 38, 5, 4, C0); p.vline(8, 38, 3, C1)
    p.rect(64, 38, 5, 4, C0); p.vline(65, 38, 3, C1)
    return p


def make_side_tv(is_on=False, frame=0):
    """Iconic retro CRT TV with rabbit-ear antenna sitting atop a mid-century wood media console (54x56)."""
    W, H = 54, 56
    p = Pix(W, H, 0)
    p.rrect(2, 51, 50, 5, C2, None, r=2)

    # V-shaped rabbit-ear antenna
    for i in range(8):
        p.px(23 - i, 8 - i, C0); p.px(30 + i, 8 - i, C0)
    p.px(15, 0, C1); p.px(38, 0, C1)
    p.rrect(22, 7, 10, 4, C1, C0, r=1)

    # Low mid-century wooden media console (rows 33..52)
    p.rrect(2, 33, 50, 19, C2, C0, r=1)
    p.hline(3, 34, 48, C3); p.hline(3, 36, 48, C1)
    # Left open shelf w/ mini VCR/console & books + right wooden cabinet door
    p.rrect(5, 38, 22, 11, C1, C0, r=1)
    p.rect(7, 44, 16, 4, C2); p.hline(8, 45, 5, C3); p.px(20, 45, C0)
    p.rect(8, 39, 10, 3, C3); p.hline(9, 40, 8, C2)  # stacked VHS/book
    p.rrect(29, 38, 20, 11, C3, C1, r=1)
    p.hline(30, 39, 18, C3); p.rect(31, 43, 2, 3, C0)  # brass knob
    # Tapered legs
    p.rect(5, 52, 4, 3, C0); p.rect(45, 52, 4, 3, C0)

    # Rounded retro CRT Television body (rows 10..34)
    p.rrect(8, 10, 38, 24, C1, C0, r=3)
    p.hline(11, 11, 32, C3); p.hline(11, 12, 32, C2); p.vline(9, 13, 18, C2)
    if not is_on:
        p.rrect(11, 14, 24, 16, C0, C0, r=2)
        p.rrect(12, 15, 22, 14, C1, C0, r=2)
        # Curved CRT glass specular shine!
        p.hline(15, 16, 5, C3); p.px(14, 17, C3); p.px(13, 18, C3); p.px(13, 19, C2)
    else:
        p.rrect(11, 14, 24, 16, C3, C0, r=2)
        for sy in range(15 + (frame % 2), 29, 3):
            p.hline(12, sy, 22, C2)
        # Cute animated live TV broadcast scene (weather anchor / umbrella icon!)
        p.stamp(15, 17 + (frame % 2), [
            '..0000..',
            '.033230.',
            '..0000..',
            '.012210.',
            '01233210',
            '01111110',
        ])
        p.hline(25, 18, 7, C0); p.hline(25, 21, 6, C1); p.hline(25, 24, 7, C1)
    # Right channel dials + speaker louvers
    p.ellipse(39.5, 16.5, 2.2, 2.2, C3, C0); p.px(39, 16, C0)
    p.ellipse(39.5, 22.0, 2.2, 2.2, C2, C0); p.px(40, 22, C0)
    for vy in (26, 28, 30): p.hline(37, vy, 6, C0)
    p.px(36, 32, C3 if is_on else C0)
    return p


def make_side_fridge(is_open=False):
    """Tall full-height 2-door Korean refrigerator (38x72) with magnets, Polaroid & open chilled shelves!"""
    W = 48 if is_open else 38
    H = 72
    p = Pix(W, H, 0)
    p.rrect(2, H - 5, 34, 5, C2, None, r=2)
    p.hline(4, H - 3, 30, C1)

    # Rounded fridge body
    p.rrect(2, 2, 34, 65, C3, C0, r=3)
    p.hline(5, 3, 28, C3); p.vline(34, 5, 59, C2)

    if not is_open:
        # Upper freezer door (rows 4..26)
        p.rect(4, 4, 30, 22, C3)
        p.vline(33, 4, 22, C2); p.hline(4, 25, 30, C2)
        # Chrome handle on left edge
        p.rrect(6, 10, 3, 12, C1, C0, r=1); p.vline(7, 11, 10, C3)
        # Cute memo note & round magnet
        p.rrect(16, 9, 12, 10, C3, C1, r=1)
        p.rect(21, 8, 3, 3, C0); p.px(22, 9, C3)
        p.hline(18, 13, 7, C2); p.hline(18, 15, 6, C2); p.hline(18, 17, 5, C2)

        # Door gasket gap
        p.hline(3, 26, 32, C0); p.hline(3, 27, 32, C1)

        # Lower main fridge door (rows 28..62)
        p.rect(4, 28, 30, 34, C3)
        p.vline(33, 28, 34, C2); p.hline(4, 61, 30, C2)
        p.rrect(6, 32, 3, 18, C1, C0, r=1); p.vline(7, 33, 16, C3)
        # Polaroid snapshot held by magnet!
        p.rrect(17, 34, 11, 13, C2, C1, r=1)
        p.rect(19, 36, 7, 6, C1); p.px(21, 38, C3); p.px(24, 39, C2)
        p.rect(21, 33, 3, 2, C0)
    else:
        # Chilled open fridge interior revealing milk carton, eggs, and kimchi container!
        p.rect(4, 4, 30, 58, C2)
        p.rect(6, 6, 26, 54, C3)
        # Shelves
        for sy in (22, 36, 50):
            p.hline(6, sy, 26, C1); p.hline(6, sy + 1, 26, C2)
        # Milk carton on top shelf
        p.stamp(9, 10, ['..000..', '.03320.', '0333220', '0311220', '0333220', '0332210', '0332210', '0222110', '0000000'])
        # Egg carton on middle shelf
        p.stamp(10, 27, ['00000000000', '03203203200', '02102102100', '00000000000'])
        # Kimchi jar on lower shelf
        p.stamp(16, 40, ['.000000.', '03333220', '00000000', '02112110', '01211210', '01121120', '.000000.'])
        # Swung-open right door showing door racks!
        p.rrect(36, 4, 11, 58, C3, C0, r=1)
        p.rect(38, 8, 7, 50, C2)
        for sy in (18, 34, 48): p.hline(38, sy, 7, C0); p.hline(38, sy - 1, 7, C3)

    # Bottom ventilation grille & feet
    p.rect(3, 62, 32, 5, C1); p.hline(3, 62, 32, C0)
    for vx in range(6, 33, 3): p.vline(vx, 64, 2, C0)
    p.rect(4, 67, 5, 2, C0); p.rect(29, 67, 5, 2, C0)
    return p


def make_side_stove(flame=False, frame=0):
    """Side-view Korean gas range + stainless range hood above (54x76) with frying pan,
    glowing flame, sizzling egg, curling steam, knobs & glass oven window!"""
    W, H = 54, 76
    p = Pix(W, H, 0)
    p.rect(0, H - 4, W, 4, C2)

    # Stainless range hood mounted high on kitchen wall (rows 0..15)
    p.rect(14, 0, 26, 7, C2); p.vline(14, 0, 7, C0); p.vline(39, 0, 7, C0); p.vline(16, 0, 7, C3)
    # Angled trapezoid hood canopy
    for dy in range(8):
        lx = 14 - dy * 2; rx = 39 + dy * 2
        lx = max(2, lx); rx = min(W - 3, rx)
        p.hline(lx, 7 + dy, rx - lx + 1, C3 if dy < 3 else C2)
        p.px(lx, 7 + dy, C0); p.px(rx, 7 + dy, C0)
    p.hline(2, 15, W - 4, C0); p.hline(3, 14, W - 6, C1)

    # Kitchen range body (rows 34..72)
    p.rect(0, 34, W, 39, C3)
    p.hline(0, 34, W, C0); p.vline(0, 34, 39, C0); p.vline(W - 1, 34, 39, C0)
    p.hline(1, 35, W - 2, C3); p.hline(1, 37, W - 2, C2); p.hline(0, 38, W, C0)

    # Left & right gas burner grates rising cleanly off stovetop (rows 30..34)
    p.rect(7, 32, 14, 2, C0); p.hline(9, 31, 10, C1)
    p.rect(31, 32, 16, 2, C0); p.hline(33, 31, 12, C1)

    # Stockpot / ramen pot on left burner + cast-iron frying pan on right burner!
    p.rrect(8, 24, 12, 8, C2, C0, r=1)
    p.hline(10, 23, 8, C0); p.hline(11, 22, 6, C1)  # lid & knob
    p.hline(9, 25, 10, C3)
    p.px(6, 26, C0); p.px(7, 26, C0); p.px(20, 26, C0); p.px(21, 26, C0)  # pot ears

    # Frying pan on right burner w/ long angled handle!
    p.rrect(30, 28, 16, 4, C1, C0, r=1); p.hline(32, 29, 12, C2)
    for i in range(7): p.px(46 + i, 29 - (i // 2), C0); p.px(46 + i, 30 - (i // 2), C1)

    if flame:
        # Flickering flame beneath pan & pot + curling animated steam wisps rising to range hood!
        fl = frame % 2
        for fx in (33, 36, 39, 42):
            p.px(fx, 32, C3); p.px(fx + (1 if fl else -1), 33, C2)
        p.px(11, 32, C3); p.px(15, 32, C3)
        # Rising steam wisps (rows 16..27)
        s = frame % 3
        for sx, base_y in ((35, 26), (40, 24), (13, 21)):
            p.px(sx, base_y - s, C3); p.px(sx + 1, base_y - 2 - s, C2)
            p.px(sx, base_y - 4 - s, C3); p.px(sx - 1, base_y - 6 - s, C2)

    # Front stainless control strip with 4 chunky rotary knobs (rows 39..45)
    p.rect(1, 39, W - 2, 7, C2); p.hline(1, 39, W - 2, C3)
    for kx in (8, 18, 32, 42):
        p.rrect(kx, 40, 5, 5, C3, C0, r=1); p.px(kx + 2, 41, C0)
    p.hline(1, 46, W - 2, C0)

    # Oven door w/ wide chrome bar handle & tinted glass oven window (rows 47..70)
    p.rect(1, 47, W - 2, 24, C3)
    p.rrect(9, 49, W - 18, 3, C2, C0, r=1); p.hline(11, 50, W - 22, C3)  # bar handle
    p.rrect(8, 54, W - 16, 14, C1, C0, r=2)
    p.rrect(10, 56, W - 20, 10, C0, C1, r=1)
    # Oven window diagonal specular glint
    for i in range(5): p.px(13 + i, 61 - i, C2); p.px(15 + i, 62 - i, C1)
    p.hline(0, 71, W, C0); p.rect(0, 72, W, 2, C1)
    return p


def make_side_sink():
    """Matching side-view kitchen sink cabinet (38x52) with tall curved chrome faucet & dish soap."""
    W, H = 38, 52
    p = Pix(W, H, 0)
    p.rect(0, H - 4, W, 4, C2)
    # Tall gooseneck chrome faucet rising above countertop (rows 2..13)
    p.stamp(13, 1, [
        '...00000...',
        '..0333320..',
        '.032000320.',
        '.020...020.',
        '.010...000.',
        '.020.......',
        '.020.......',
        '.020.......',
        '.020.......',
        '03210......',
    ])
    # Soap dispenser pump on right edge
    p.stamp(27, 4, ['..000', '.030.', '.030.', '03320', '03210', '02110', '00000'])
    # Countertop slab + recessed steel basin edge (rows 11..15)
    p.rect(0, 11, W, 5, C3); p.hline(0, 11, W, C0); p.hline(0, 15, W, C0)
    p.rect(6, 12, 18, 3, C1); p.hline(7, 13, 16, C2)
    # Double wooden under-sink cupboard doors (rows 16..48)
    p.rect(0, 16, W, 33, C2); p.vline(0, 11, 38, C0); p.vline(W - 1, 11, 38, C0)
    p.rrect(3, 19, 15, 26, C3, C1, r=1); p.vline(15, 26, 6, C0)
    p.rrect(20, 19, 15, 26, C3, C1, r=1); p.vline(22, 26, 6, C0)
    p.hline(0, 48, W, C0); p.rect(0, 49, W, 2, C1)
    return p


def make_side_cooker():
    """Matching kitchen counter (34x52) topped with iconic Korean Cuckoo rice cooker (밥솥) & mug!"""
    W, H = 34, 52
    p = Pix(W, H, 0)
    p.rect(0, H - 4, W, 4, C2)
    # Iconic curved dome Korean Cuckoo rice cooker sitting on counter (rows 0..13)
    p.rrect(5, 1, 20, 13, C3, C0, r=3)
    p.rect(13, 0, 4, 2, C0); p.px(14, 0, C3)  # steam cap
    p.hline(8, 2, 14, C3); p.hline(6, 5, 18, C1)  # lid seam
    p.rrect(9, 7, 12, 4, C1, C0, r=1); p.px(11, 8, C3); p.px(14, 8, C3); p.px(17, 9, C3)
    # Countertop
    p.rect(0, 11, W, 5, C3); p.hline(0, 11, W, C0); p.hline(0, 15, W, C0)
    # Re-stamp cooker bottom cleanly over counter rim
    p.rrect(5, 1, 20, 12, C3, C0, r=3); p.hline(8, 2, 14, C3); p.hline(6, 5, 18, C1)
    p.rrect(9, 7, 12, 4, C1, C0, r=1); p.px(11, 8, C3); p.px(14, 8, C3); p.px(17, 9, C3)
    # Little coffee mug beside rice cooker
    p.stamp(26, 6, ['.0000.', '033200', '032200', '02210.', '0000..'])
    # Under-counter stacked drawers
    p.rect(0, 16, W, 33, C2); p.vline(0, 11, 38, C0); p.vline(W - 1, 11, 38, C0)
    for dy in (18, 28, 38):
        p.rrect(3, dy, 28, 8, C3, C1, r=1)
        p.hline(12, dy + 3, 10, C0); p.hline(13, dy + 4, 8, C2)
    p.hline(0, 48, W, C0); p.rect(0, 49, W, 2, C1)
    return p


def make_side_table(has_meal=False):
    """Side-profile oak dining table + two tall wooden dining chairs (68x44) + steaming meal!"""
    W, H = 68, 44
    p = Pix(W, H, 0)
    p.rrect(4, 39, 60, 5, C2, None, r=2)

    # Left & right wooden dining chairs (tucked gracefully beside table!)
    # Left chair (facing right)
    p.rrect(2, 6, 5, 34, C1, C0, r=1); p.vline(3, 8, 30, C3)  # tall backrest
    p.rrect(5, 23, 13, 4, C2, C0, r=1); p.hline(6, 24, 11, C3)  # seat
    p.rect(14, 27, 3, 13, C1); p.vline(14, 27, 13, C0); p.vline(16, 27, 13, C0)
    # Right chair (facing left)
    p.rrect(61, 6, 5, 34, C1, C0, r=1); p.vline(62, 8, 30, C3)
    p.rrect(50, 23, 13, 4, C2, C0, r=1); p.hline(51, 24, 11, C3)
    p.rect(51, 27, 3, 13, C1); p.vline(51, 27, 13, C0); p.vline(53, 27, 13, C0)

    # Oak dining tabletop & apron (rows 16..23)
    p.rrect(12, 16, 44, 6, C3, C0, r=1)
    p.hline(14, 17, 40, C3); p.hline(13, 19, 42, C2); p.hline(13, 20, 42, C1)
    # Sturdy table legs
    p.rect(16, 22, 4, 19, C1); p.vline(16, 22, 19, C0); p.vline(19, 22, 19, C0); p.vline(17, 22, 18, C3)
    p.rect(48, 22, 4, 19, C1); p.vline(48, 22, 19, C0); p.vline(51, 22, 19, C0); p.vline(49, 22, 18, C3)

    if not has_meal:
        # Small ceramic flower bud vase on table center
        p.stamp(29, 6, [
            '..01010..',
            '.0323230.',
            '..01210..',
            '...030...',
            '..03210..',
            '..03210..',
            '..02110..',
            '...000...',
        ])
    else:
        # Ceramic plate with fried egg / kimchi fried rice + bowl + chopsticks!
        p.stamp(22, 9, [
            '.....3....2........',
            '....2.....3........',
            '...00000000...0000.',
            '.00333113330003320.',
            '033321221233302210.',
            '.000000000000.0000.',
        ])
    return p


def make_side_washer(loaded=False, spinning=False, frame=0):
    """LARGE unmistakable front-load Korean drum washing machine (48x54) with 24px circular
    porthole door, rotary cycle dial, LED display, detergent drawer & spinning soapy laundry!"""
    W, H = 48, 54
    p = Pix(W, H, 0)
    p.rrect(2, H - 5, 44, 5, C2, None, r=2)
    p.hline(5, H - 3, 38, C1)

    # Rounded enamel cabinet
    p.rrect(3, 2, 42, 48, C3, C0, r=2)
    p.hline(5, 3, 38, C3); p.hline(4, 5, 40, C2); p.hline(4, 6, 40, C0)
    p.vline(43, 6, 42, C2)

    # Top control fascia strip (rows 7..16)
    p.rect(4, 7, 40, 10, C3); p.hline(4, 16, 40, C2); p.hline(4, 17, 40, C1)
    # Detergent drawer (left)
    p.rrect(6, 9, 12, 6, C2, C1, r=1); p.hline(8, 11, 8, C3)
    # Center chrome rotary cycle dial
    p.ellipse(24.0, 12.0, 3.2, 3.0, C3, C0); p.px(24, 10, C0); p.px(24, 11, C1)
    # Digital LED screen + power button (right)
    p.rect(31, 9, 8, 4, C0)
    p.px(32, 10, C3); p.px(34, 10, C3 if (spinning and frame % 2 == 0) else C2); p.px(36, 11, C3)
    p.rect(40, 10, 2, 2, C1)

    # BIG 24x24 JEWEL-SMOOTH CIRCULAR GLASS PORTHOLE DOOR (centered at 23.5, 32.5!)
    cx, cy = 23.5, 32.5
    p.ellipse(cx, cy, 12.0, 11.6, C2, C0)
    p.ellipse(cx, cy, 10.2, 9.8, C3, C1)
    p.ellipse(cx, cy, 8.2, 7.8, C0, C0)
    p.ellipse(cx, cy, 7.0, 6.6, C1, C0)
    # Right chrome door handle latch
    p.rrect(33, 29, 4, 7, C0, C0, r=1); p.vline(34, 30, 5, C3)

    if spinning:
        ang = (frame % 4) * (math.pi / 2)
        tx = int(round(cx + math.cos(ang) * 2.8)); ty = int(round(cy + math.sin(ang) * 2.6))
        p.ellipse(tx, ty, 3.5, 3.0, C3, C2)
        tx2 = int(round(cx - math.cos(ang) * 2.8)); ty2 = int(round(cy - math.sin(ang) * 2.6))
        p.ellipse(tx2, ty2, 3.0, 2.5, C2, C0)
        p.px(int(cx) - 3, int(cy) - 3, C3); p.px(int(cx) + 3, int(cy) + 2, C3)
    elif loaded:
        p.ellipse(cx - 1.5, cy + 3.0, 5.2, 3.0, C3, C2)
        p.ellipse(cx + 2.0, cy + 2.2, 3.6, 2.4, C2, C1)
        p.hline(int(cx) - 4, int(cy) + 2, 6, C3)
    else:
        # Subtle stainless drum drum-ribs
        p.hline(int(cx) - 4, int(cy) + 3, 8, C0)
        p.hline(int(cx) - 3, int(cy) - 2, 6, C0)

    # Signature curved specular glass shine arc top-left of porthole
    p.px(18, 27, C3); p.px(19, 26, C3); p.px(20, 26, C3); p.px(17, 28, C3); p.px(17, 29, C2)

    # Bottom utility plinth + rubber feet
    p.hline(4, 47, 40, C2)
    p.rect(5, 50, 5, 2, C0); p.rect(38, 50, 5, 2, C0)
    return p


def make_side_soap_shelf():
    """Laundry side table holding big sculpted detergent jug + folded towels (28x44)."""
    p = Pix(28, 44, 0)
    p.rrect(2, 39, 24, 5, C2, None, r=1)
    # Sculpted laundry detergent jug with spout cap & hollow side handle (rows 1..17)
    p.stamp(6, 1, [
        '....0000......',
        '....0330......',
        '...012210000..',
        '..0333320..00.',
        '.03333320...0.',
        '033211120..00.',
        '033233320000..',
        '0332111220....',
        '0322222210....',
        '0322222110....',
        '0222221110....',
        '.00000000.....',
    ])
    # Wooden utility shelf below (rows 13..40)
    p.rrect(2, 13, 24, 27, C2, C0, r=1)
    p.hline(3, 14, 22, C3); p.hline(3, 16, 22, C1)
    # Open shelves holding neatly folded clean towels!
    p.rrect(5, 18, 18, 9, C1, C0, r=1)
    p.rrect(7, 22, 14, 4, C3, C2, r=1); p.hline(8, 23, 12, C3)
    p.rrect(5, 29, 18, 9, C1, C0, r=1)
    p.rrect(7, 32, 14, 5, C2, C0, r=1); p.hline(8, 33, 12, C3)
    p.rect(4, 40, 4, 2, C0); p.rect(20, 40, 4, 2, C0)
    return p


def make_side_rack(has_cloth=False):
    """Full-height collapsible Korean metal X-frame laundry drying rack (54x46) w/ draped clothes!"""
    W, H = 54, 46
    p = Pix(W, H, 0)
    p.hline(6, 43, 42, C2)
    # Angled metallic X-frame legs on left & right
    for i in range(25):
        p.px(6 + i // 2, 18 + i, C0); p.px(7 + i // 2, 18 + i, C2)
        p.px(18 - i // 2, 18 + i, C1)
        p.px(47 - i // 2, 18 + i, C0); p.px(46 - i // 2, 18 + i, C2)
        p.px(35 + i // 2, 18 + i, C1)
    # Side fold-out drying wings + top bar
    p.rrect(2, 11, 50, 9, None, C0, r=2)
    p.hline(4, 12, 46, C3); p.hline(4, 14, 46, C1); p.hline(4, 16, 46, C3); p.hline(4, 17, 46, C1)
    if has_cloth:
        # Clean draped shirt + pair of hanging socks!
        p.stamp(9, 13, [
            '.00000000000000.',
            '0333333333333320',
            '0333233333323320',
            '0332233333322310',
            '0322.033330.2210',
            '0310.033330.010.',
            '000..032230..00.',
            '.....032230.....',
            '.....032230.....',
            '.....022120.....',
            '.....021120.....',
            '.....011110.....',
            '......0000......',
        ])
        p.stamp(32, 14, [
            '0000...0000.',
            '0330...0330.',
            '0320...0320.',
            '0220...0220.',
            '02330..02330',
            '01220..01220',
            '.0000...0000',
        ])
    return p


def make_side_door():
    """Tall full-height Korean steel security apartment door (54x80) with digital keypad,
    peephole, chrome lever handle & '302' door plaque!"""
    W, H = 54, 80
    p = Pix(W, H, 0)
    # Heavy outer steel door frame
    p.rrect(3, 2, 48, 78, C1, C0, r=1)
    p.rect(6, 5, 42, 74, C2)
    p.vline(6, 5, 74, C3); p.hline(6, 5, 42, C3); p.vline(47, 5, 74, C1)
    # Upper & lower recessed molded panels
    p.rrect(11, 12, 32, 26, C2, C1, r=1)
    p.hline(12, 13, 30, C3); p.vline(12, 13, 24, C3)
    p.rrect(11, 44, 32, 27, C2, C1, r=1)
    p.hline(12, 45, 30, C3); p.vline(12, 45, 25, C3)
    # Peephole
    p.stamp(25, 21, ['010', '131', '010'])
    # Door chain safety latch top-left
    p.hline(7, 30, 8, C0); p.px(10, 31, C1); p.px(12, 31, C1)
    # Iconic Korean digital keypad smart lock + horizontal lever handle!
    p.rrect(38, 35, 7, 13, C0, C0, r=1)
    for ky in (37, 40, 43):
        p.px(40, ky, C3); p.px(42, ky, C2)
    p.hline(34, 46, 9, C0); p.hline(35, 45, 7, C3)
    # Threshold step
    p.hline(4, 78, 46, C0)
    return p


def make_side_umbrella(has_umbrella=True):
    """Tall entryway ceramic umbrella stand (24x48) w/ recognizable J-handle umbrella!"""
    p = Pix(24, 48, 0)
    p.ellipse(11.5, 44.5, 8.0, 2.8, C2)
    # Cylindrical ceramic pot
    p.rrect(5, 22, 14, 23, C3, C0, r=2)
    p.vline(6, 24, 19, C3); p.vline(16, 24, 19, C2); p.vline(17, 24, 19, C1)
    p.hline(6, 30, 12, C1); p.hline(6, 31, 12, C2)
    p.ellipse(11.5, 23.0, 5.5, 2.0, C0, C1)
    if has_umbrella:
        p.stamp(6, 1, [
            '....0000....',
            '...032210...',
            '..03200010..',
            '..020...00..',
            '..00..020...',
            '......020...',
            '......020...',
            '.....03210..',
            '.....03210..',
            '....0332110.',
            '....0322110.',
            '....0000000.',
            '....0321110.',
            '....022110..',
            '.....02110..',
            '.....01110..',
            '.....0110...',
            '......010...',
            '......010...',
            '......010...',
            '......00....',
        ])
    return p


def make_side_shoe_cabinet():
    """Korean entryway wooden shoe cabinet topped with tray & small plant + sneakers below (36x52)."""
    p = Pix(36, 52, 0)
    p.rrect(2, 47, 32, 5, C2, None, r=1)
    # Tiny potted plant & key bowl resting on top
    p.stamp(22, 1, [
        '..01010..',
        '.0323210.',
        '..01210..',
        '..03210..',
        '...010...',
    ])
    p.rrect(5, 3, 11, 3, C3, C0, r=1)  # key tray
    # Shoe cabinet body (rows 6..45)
    p.rrect(2, 6, 32, 40, C2, C0, r=1)
    p.hline(3, 7, 30, C3); p.hline(3, 9, 30, C1)
    # Two louver-vented shoe cabinet doors
    for dx in (5, 19):
        p.rrect(dx, 11, 12, 26, C3, C1, r=1)
        for vy in range(14, 34, 3): p.hline(dx + 2, vy, 8, C2)
    p.vline(17, 11, 26, C0); p.rect(15, 22, 1, 4, C0); p.rect(19, 22, 1, 4, C0)
    # Open lower sneaker cubby
    p.rect(5, 39, 26, 6, C1); p.hline(5, 39, 26, C0)
    p.stamp(7, 40, ['.0000....0000.', '033320..033320', '032210..032210', '000000..000000'])
    p.rect(4, 46, 4, 2, C0); p.rect(28, 46, 4, 2, C0)
    return p


def make_side_plant():
    """Tall sculpted leafy Monstera / Ficus houseplant in tapered terracotta planter (32x48)."""
    p = Pix(32, 48, 0)
    p.ellipse(15.5, 44.5, 9.0, 3.0, C2)
    # Tapered terracotta pot (rows 30..45)
    p.rrect(8, 29, 16, 4, C3, C0, r=1); p.hline(9, 30, 14, C3); p.hline(9, 31, 14, C2)
    for dy in range(12):
        shrink = dy // 4
        lx = 9 + shrink; rx = 22 - shrink
        p.hline(lx, 33 + dy, rx - lx + 1, C2)
        p.px(lx, 33 + dy, C0); p.px(rx, 33 + dy, C0)
        p.px(lx + 1, 33 + dy, C3); p.px(rx - 1, 33 + dy, C1)
    p.hline(12, 44, 8, C0)
    # Hand-pixeled arching leafy botanical fronds (organic pointed leaves, NOT round blobs!)
    p.stamp(2, 2, [
        '...........0000.............',
        '..........033210......000...',
        '....0000..032210.....03310..',
        '...033210.022110....032210..',
        '..03322110021100...032210...',
        '.03321121101100...032110....',
        '.022111111010....022110.....',
        '..0111110010....021110..000.',
        '...000110010...011100..03310',
        '.......00010..01100...032210',
        '..00000..010.0110....0322110',
        '.0333210.0100100....0221110.',
        '03322111001010.....0211100..',
        '0222111110110.....011100....',
        '.01111110010.....01100......',
        '..0001110010....0100........',
        '......000010...010..........',
        '.........010..010...0000....',
        '....0000..010010...033210...',
        '...033210..0110...0322110...',
        '..03221110.0110..0221110....',
        '..022111100011000111100.....',
        '...011111001110011000.......',
        '....0001100111000...........',
        '........0001110.............',
        '..........01110.............',
        '..........01110.............',
    ])
    return p


def make_side_wall_extras():
    """Cozy side-view wall props: hanging pendant lamp, wall shelf w/ books, analog clock, framed art, kitchen upper cabinets!"""
    out = {}
    # 1. Hanging bedroom/living pendant lamp (24x24)
    pl = Pix(24, 24, 0)
    pl.vline(12, 0, 10, C0)
    pl.stamp(3, 10, [
        '......000000......',
        '....0033332200....',
        '..00333332221100..',
        '.033333222211110..',
        '03332222221111110.',
        '00000000000000000.',
        '......03330.......',
        '.......000........',
    ])
    out['pendant_lamp'] = pl

    # 2. Floating wooden wall shelf w/ books & mini succulent (40x20)
    sh = Pix(40, 20, 0)
    sh.rrect(1, 14, 38, 4, C2, C0, r=1); sh.hline(2, 15, 36, C3)
    sh.rect(6, 18, 3, 2, C1); sh.rect(31, 18, 3, 2, C1)
    # Books standing vertically + leaning book + tiny plant
    sh.rrect(5, 4, 5, 10, C3, C0, r=0); sh.vline(7, 6, 6, C2)
    sh.rrect(10, 6, 4, 8, C1, C0, r=0); sh.vline(11, 7, 6, C2)
    sh.rrect(14, 3, 5, 11, C2, C0, r=0); sh.vline(15, 4, 9, C3)
    sh.rrect(21, 9, 8, 5, C3, C0, r=1); sh.hline(22, 11, 6, C1)  # flat stacked book
    sh.stamp(31, 6, ['.010.', '03210', '.020.', '.010.', '..0..'])
    out['wall_shelf'] = sh

    # 3. Analog wall clock (18x18)
    cl = Pix(18, 18, 0)
    cl.ellipse(8.5, 8.5, 7.5, 7.5, C3, C0)
    cl.ellipse(8.5, 8.5, 6.0, 6.0, C3, C2)
    cl.px(8, 3, C1); cl.px(9, 3, C1); cl.px(14, 8, C1); cl.px(8, 14, C1); cl.px(3, 8, C1)
    cl.px(8, 8, C0); cl.px(7, 7, C0); cl.px(6, 6, C0); cl.px(9, 8, C0); cl.px(10, 7, C0); cl.px(11, 6, C0)
    out['wall_clock'] = cl

    # 4. Framed art print (28x24)
    fr = Pix(28, 24, 0)
    fr.px(14, 0, C0); fr.px(13, 1, C1); fr.px(15, 1, C1)
    fr.rrect(2, 2, 24, 20, C3, C0, r=1)
    fr.rect(5, 5, 18, 14, C3)
    fr.ellipse(10, 9, 2.2, 2.2, C2)
    for i in range(8):
        fr.hline(5 + i, 18 - i, 18 - i * 2, C1 if i < 4 else C2)
    fr.hline(3, 22, 22, C1)
    out['wall_frame'] = fr

    # 5. Kitchen upper wooden cupboards + utensil rail (72x26)
    kc = Pix(72, 26, 0)
    kc.rrect(1, 1, 70, 18, C3, C0, r=1)
    for dx in (3, 26, 49):
        kc.rrect(dx, 3, 20, 14, C3, C1, r=1)
        kc.rrect(dx + 2, 5, 16, 10, C2, C1, r=1)
        kc.hline(dx + 3, 6, 14, C3)
        kc.vline(dx + 16, 10, 3, C0)
    kc.hline(2, 19, 68, C1); kc.hline(6, 21, 60, C0)
    # Hanging ladle & spatula
    kc.vline(14, 21, 4, C1); kc.rect(13, 24, 3, 2, C0)
    kc.vline(24, 21, 4, C1); kc.hline(23, 25, 3, C0)
    kc.vline(52, 21, 4, C1); kc.rect(51, 24, 3, 2, C1)
    out['kit_cabinets'] = kc

    # 6. Slippers pair (16x8)
    sl = Pix(16, 8, 0)
    sl.stamp(0, 0, [
        '.00000...00000..',
        '0333220.0333220.',
        '0221110.0221110.',
        '.00000...00000..',
    ])
    out['slippers'] = sl
    return out


# =============================================================================
# 3. EXPRESSIVE 28x46 FULL-BODY SIDE-VIEW CHARACTERS (You w/ Outfits + Minji!)
#    Directly inspired by A Space for the Unbound side-scroller proportions!
# =============================================================================

def make_side_char(kind='player', facing='right', step=0, top=None, bottom=None, socks=False):
    """
    28x46 tall expressive Game Boy side-scroller character:
    - Detailed anime-pixel head w/ flowing hair highlights, bangs, expressive eyes & soft profile
    - Natural torso & arms clearly displaying indoor tee / collared shirt / cable-knit sweater
    - Distinct jeans vs lounge pants + socks/shoes!
    - Smooth 4-frame side walk cycle (step 0=idle, 1=stride A, 2=passing, 3=stride B)
    """
    p = Pix(28, 46, 0)
    # Ground oval contact shadow
    p.ellipse(13.5, 43.2, 7.5, 2.2, C2)
    bob = -1 if step in (1, 3) else 0

    # --- 1. HEAD & HAIR (rows 2..19) — sculpted expressive side-3/4 anime-pixel profile! ---
    if kind == 'minji':
        # Wavy shoulder-length bob w/ cute bright hair clip, bangs, soft nose & warm expression!
        p.stamp(6, 2 + bob, [
            '.....0000000......',
            '...00122222100....',
            '..0123322233210...',
            '.012222111122210..',
            '.012211000012210..',
            '0122103333330110..',
            '012103333033300...',
            '012103333033330...',
            '012103333333330...',
            '01110333233330....',
            '0111003333230.....',
            '.01110033330......',
            '.01110.0000.......',
            '..000.............',
        ])
        p.hline(14, 6 + bob, 2, C3)
    else:
        # Player: soft tousled wavy hair w/ specular highlight, bangs, subtle nose & friendly face!
        p.stamp(6, 2 + bob, [
            '.....0000000......',
            '...00122222100....',
            '..0123322233210...',
            '.012221111122210..',
            '.012110000011210..',
            '.01103333333010...',
            '.01033333033300...',
            '..0033333033330...',
            '...033333333330...',
            '...03333332330....',
            '....033333330.....',
            '.....0033330......',
            '.......0000.......',
        ])

    # Neck
    p.rect(12, 15 + bob, 4, 2, C3); p.px(12, 15 + bob, C2)

    # --- 2. TORSO, OUTFIT & SWINGING ARMS (rows 16..31) ---
    arm_swing = 3 if step == 1 else (-3 if step == 3 else 0)
    if kind == 'minji':
        # Back arm peeking slightly when striding
        p.rrect(16 - arm_swing // 2, 18 + bob, 4, 10, C2, C0, r=1)
        # Cozy open knit cardigan over cream blouse!
        p.rrect(9, 16 + bob, 10, 13, C2, C0, r=2)
        p.rect(14, 17 + bob, 4, 11, C3)  # inner cream blouse
        p.vline(13, 17 + bob, 11, C1)    # cardigan lapel shadow
        p.px(15, 20 + bob, C1); p.px(15, 23 + bob, C1)  # tiny buttons
        # Pleated dark-olive skirt (rows 28..35)
        p.rrect(8, 28 + bob, 12, 8, C1, C0, r=1)
        p.vline(11, 29 + bob, 6, C2); p.vline(15, 29 + bob, 6, C2); p.vline(17, 29 + bob, 6, C0)
        # Front sleeve & hand resting warmly
        ax = 10 + arm_swing // 2
        p.rrect(ax, 18 + bob, 5, 11, C2, C0, r=1)
        p.vline(ax + 1, 19 + bob, 8, C3)
        p.rect(ax + 1, 28 + bob, 3, 2, C3)  # hand
        # Legs, cream socks & shoes
        p.rect(11, 36, 3, 6, C3); p.vline(11, 36, 6, C0); p.vline(13, 36, 6, C0)
        p.rect(15, 36, 3, 6, C3); p.vline(15, 36, 6, C0); p.vline(17, 36, 6, C0)
        p.rrect(10, 41, 5, 3, C0, C0, r=1); p.px(13, 41, C2)
        p.rrect(15, 41, 5, 3, C0, C0, r=1); p.px(18, 41, C2)
    else:
        # Player back arm (swings opposite front arm!)
        t_fill = C1 if top == 'sweater' else (C3 if top == 'shirt' else C2)
        t_hi   = C2 if top == 'sweater' else (C3 if top == 'shirt' else C3)
        t_sh   = C0 if top == 'sweater' else (C2 if top == 'shirt' else C1)
        p.rrect(15 - arm_swing, 18 + bob, 4, 11, t_sh, C0, r=1)
        p.rect(16 - arm_swing, 27 + bob, 2, 2, C3)

        # Player legs & shoes (drawn BEFORE torso hem for natural overlap!)
        leg_c = C0 if bottom == 'jeans' else C1
        leg_hi = C1 if bottom == 'jeans' else C2
        stride = 3 if step == 1 else (-3 if step == 3 else 0)
        # Back leg
        blx = 12 - stride
        p.rect(blx, 29, 4, 12, C0 if bottom == 'jeans' else C1)
        p.vline(blx, 29, 12, C0); p.vline(blx + 3, 29, 12, C0)
        if socks:
            p.rect(blx + 1, 39, 3, 2, C3)
        p.rrect(blx, 41, 6, 3, C0, C0, r=1); p.px(blx + 3, 41, C2)
        # Front leg
        flx = 12 + stride
        p.rect(flx, 29, 5, 12, leg_c)
        p.vline(flx, 29, 12, C0); p.vline(flx + 4, 29, 12, C0)
        p.vline(flx + 1, 30, 10, leg_hi)
        if socks:
            p.rect(flx + 1, 39, 3, 2, C3); p.hline(flx + 1, 39, 3, C2)
        p.rrect(flx, 41, 6, 3, C0, C0, r=1); p.hline(flx + 2, 41, 3, C3 if socks else C2)

        # Player Torso reflecting equipped top!
        p.rrect(9, 16 + bob, 10, 14, t_fill, C0, r=2)
        p.vline(10, 18 + bob, 10, t_hi)
        if top == 'shirt':
            # Crisp collared button-up shirt!
            p.px(14, 17 + bob, C0); p.px(16, 17 + bob, C0)
            p.vline(16, 18 + bob, 11, C2)
            p.px(17, 20 + bob, C0); p.px(17, 23 + bob, C0); p.px(17, 26 + bob, C0)
        elif top == 'sweater':
            # Cozy ribbed cable-knit sweater w/ collar cuff & bottom ribbing!
            p.hline(10, 17 + bob, 8, C2)
            p.px(12, 20 + bob, C3); p.px(15, 20 + bob, C3)
            p.px(13, 23 + bob, C3); p.px(16, 23 + bob, C3)
            p.hline(10, 28 + bob, 8, C2)
        else:
            # Relaxed indoor T-shirt
            p.hline(11, 17 + bob, 6, C3)
            p.hline(10, 28 + bob, 8, C1)

        # Front swinging sleeve & hand
        fax = 10 + arm_swing
        p.rrect(fax, 18 + bob, 5, 11, t_fill, C0, r=1)
        p.vline(fax + 1, 19 + bob, 8, t_hi)
        p.rect(fax + 1, 27 + bob, 3, 3, C3); p.hline(fax + 1, 29 + bob, 3, C0)

    if facing == 'left':
        return p.flip_x()
    return p


def make_emote(kind='ask'):
    p = Pix(16, 15, 0)
    p.rrect(1, 0, 14, 11, C3, C0, r=2)
    p.px(6, 11, C0); p.px(7, 11, C3); p.px(8, 11, C0); p.px(7, 12, C0)
    if kind == 'ask':
        p.rect(7, 2, 2, 5, C0); p.rect(7, 8, 2, 2, C0)
    else:
        p.stamp(4, 2, ['.00.00.', '0120120', '0111110', '.01110.', '..010..', '...0...'])
    return p


def make_carry_side(item):
    """Crisp 14x16 carried item held visibly in player's hand!"""
    p = Pix(14, 16, 0)
    if item == 'umbrella':
        p.stamp(2, 0, [
            '...0000...',
            '.00332200.',
            '0332211110',
            '0000100000',
            '....01....',
            '....01....',
            '....01....',
            '....01....',
            '....01....',
            '....01....',
            '..0001....',
            '..000.....',
        ])
    elif item == 'egg':
        p.stamp(3, 4, ['..0000..', '.033320.', '03332210', '03322210', '03222110', '.021110.', '..0000..'])
    elif item == 'kimchi':
        p.stamp(2, 4, ['.00000000.', '0333333220', '0000000000', '0211211210', '0121121120', '0112112110', '.00000000.'])
    elif item in ('fried', 'bok'):
        p.stamp(1, 5, ['..00000000..', '.0333333320.', '033311333210', '033122132210', '02221122210.', '.000000000..'])
    elif item == 'wetShirt':
        p.stamp(1, 4, ['..000..000..', '.0333003320.', '033233332210', '020.03320.00', '....03220...', '....02210...', '....00000...'])
    return p


# =============================================================================
# 4. PACK ALL SIDE-SCROLLER SPRITES + GENERATE 2x FULL-ROOM QA CONTACT SHEET
# =============================================================================

def build_all():
    sp = {}
    # Windows (56x54 bedroom/laundry & 72x58 living room w/ Namsan Tower!)
    for tag, w, h, twr in (('win_sm', 56, 54, False), ('win_lg', 72, 58, True)):
        for wth in ('rain', 'clear', 'chilly'):
            for op in (0, 1):
                for fr in (0, 1):
                    sp[f'{tag}_{wth}_{op}_{fr}'] = make_side_window(w, h, bool(op), wth, fr, twr)

    # Full-height Furniture
    sp['robe_closed']  = make_side_wardrobe(False)
    sp['robe_open']    = make_side_wardrobe(True)
    sp['bed_normal']   = make_side_bed(False)
    sp['bed_tidy']     = make_side_bed(True)
    sp['nightstand']   = make_side_nightstand()
    sp['sofa']         = make_side_sofa()
    sp['tv_off']       = make_side_tv(False, 0)
    sp['tv_on_0']      = make_side_tv(True, 0)
    sp['tv_on_1']      = make_side_tv(True, 1)
    sp['fridge_closed']= make_side_fridge(False)
    sp['fridge_open']  = make_side_fridge(True)
    sp['stove_off']    = make_side_stove(False, 0)
    sp['stove_on_0']   = make_side_stove(True, 0)
    sp['stove_on_1']   = make_side_stove(True, 1)
    sp['stove_on_2']   = make_side_stove(True, 2)
    sp['sink']         = make_side_sink()
    sp['cooker']       = make_side_cooker()
    sp['table_empty']  = make_side_table(False)
    sp['table_meal']   = make_side_table(True)
    sp['washer_empty'] = make_side_washer(False, False, 0)
    sp['washer_load']  = make_side_washer(True, False, 0)
    for fr in range(4):
        sp[f'washer_spin_{fr}'] = make_side_washer(True, True, fr)
    sp['soap']         = make_side_soap_shelf()
    sp['rack_empty']   = make_side_rack(False)
    sp['rack_full']    = make_side_rack(True)
    sp['door']         = make_side_door()
    sp['umb_full']     = make_side_umbrella(True)
    sp['umb_empty']    = make_side_umbrella(False)
    sp['shoe_cab']     = make_side_shoe_cabinet()
    sp['plant']        = make_side_plant()
    sp.update(make_side_wall_extras())

    # Full-body 28x46 characters (Player across all top/bottom/sock combos x left/right x 4 frames + Minji!)
    for top in ('none', 'shirt', 'sweater'):
        for bot in ('none', 'jeans'):
            for sk in (0, 1):
                for f in ('right', 'left'):
                    for st in (0, 1, 2, 3):
                        sp[f'p_{top}_{bot}_{sk}_{f}_{st}'] = make_side_char(
                            'player', f, st,
                            None if top == 'none' else top,
                            None if bot == 'none' else bot,
                            bool(sk)
                        )
    for f in ('right', 'left'):
        sp[f'minji_{f}_0'] = make_side_char('minji', f, 0)
        sp[f'minji_{f}_1'] = make_side_char('minji', f, 1)

    sp['emote_ask']  = make_emote('ask')
    sp['emote_done'] = make_emote('done')
    for it in ('umbrella', 'egg', 'kimchi', 'fried', 'bok', 'wetShirt'):
        sp[f'carry_{it}'] = make_carry_side(it)

    # Shelf-pack into 1024px-wide atlas
    AW = 1024
    pad = 2
    cx, cy, rh = pad, pad, 0
    manifest = {}
    for name, img in sorted(sp.items(), key=lambda kv: (-kv[1].h, kv[0])):
        if cx + img.w + pad > AW:
            cx = pad; cy += rh + pad; rh = 0
        manifest[name] = [cx, cy, img.w, img.h]
        cx += img.w + pad
        rh = max(rh, img.h)
    AH = cy + rh + pad
    atlas = Pix(AW, AH, 0)
    for name, (x, y, w, h) in manifest.items():
        atlas.paste(sp[name], x, y)

    os.makedirs('art', exist_ok=True)
    os.makedirs('verify', exist_ok=True)
    write_png('art/dmg-side-atlas.png', atlas)
    with open('art/dmg-side-atlas.json', 'w') as f:
        json.dump({'w': AW, 'h': AH, 'sprites': manifest}, f, separators=(',', ':'))
    print(f'Side atlas saved: art/dmg-side-atlas.png ({AW}x{AH}), {len(manifest)} sprites')

    # --- BUILD 2x FULL-ROOM QA CONTACT SHEET SHOWING ALL 5 ROOMS + CHARACTERS! ---
    # 2 panoramic rows: Top row = Laundry + Bedroom + Living; Bottom row = Kitchen + Entryway + Characters
    QW, QH = 640, 290
    qa = Pix(QW, QH, C0)
    def draw_room_bg(x0, y0, rw, rh, style='wood', step_down=0):
        # Ceiling beam
        qa.rect(x0, y0, rw, 5, C1); qa.hline(x0, y0 + 5, rw, C0); qa.hline(x0, y0 + 6, rw, C3)
        # Upper wall
        wall_h = rh - 22 + step_down
        if style == 'wood':
            qa.rect(x0, y0 + 7, rw, wall_h - 30, C2)
            for wx in range(x0, x0 + rw, 16): qa.vline(wx, y0 + 7, wall_h - 30, C3)
            # Dado rail + wainscot
            wy = y0 + 7 + wall_h - 30
            qa.hline(x0, wy, rw, C0); qa.hline(x0, wy + 1, rw, C3)
            qa.rect(x0, wy + 2, rw, 28, C1)
            for wx in range(x0, x0 + rw, 12): qa.vline(wx, wy + 2, 28, C0); qa.vline(wx + 1, wy + 2, 28, C2)
        else:
            # Subway tile kitchen / laundry wall
            qa.rect(x0, y0 + 7, rw, wall_h, C3)
            for ty in range(y0 + 13, y0 + 7 + wall_h, 8): qa.hline(x0, ty, rw, C2)
            for row_i, ty in enumerate(range(y0 + 7, y0 + 7 + wall_h, 8)):
                for tx in range(x0 + (6 if row_i % 2 else 0), x0 + rw, 14):
                    qa.vline(tx, ty, 7, C2)
        # Floor perspective strip (15px tall)
        fy = y0 + rh - 15 + step_down
        qa.hline(x0, fy, rw, C0)
        if style == 'entry':
            qa.rect(x0, fy + 1, rw, 13, C2)
            for tx in range(x0, x0 + rw, 14): qa.vline(tx, fy + 1, 13, C1)
            qa.hline(x0, fy + 7, rw, C1)
        else:
            qa.rect(x0, fy + 1, rw, 13, C3)
            qa.hline(x0, fy + 5, rw, C2); qa.hline(x0, fy + 10, rw, C2)
            for tx in range(x0, x0 + rw, 22): qa.vline(tx, fy + 1, 4, C2); qa.vline(tx + 11, fy + 6, 4, C2)
        # Structural concrete floor slab
        qa.hline(x0, fy + 14, rw, C0)
        qa.rect(x0, fy + 15, rw, 5, C1)
        qa.hline(x0, fy + 15, rw, C2)

    # Row 1: Bedroom (left) + Living Room (right)
    draw_room_bg(8, 8, 304, 126, 'wood')
    draw_room_bg(320, 8, 312, 126, 'wood')
    # Bedroom props (floor at y = 8 + 126 - 8 = 126)
    fl1 = 127
    qa.paste(sp['pendant_lamp'], 148, 14)
    qa.paste(sp['wall_frame'], 188, 30)
    qa.paste(sp['win_sm_rain_0_0'], 102, 34)
    qa.paste(sp['robe_open'], 14, fl1 - 74)
    qa.paste(sp['nightstand'], 172, fl1 - 48)
    qa.paste(sp['bed_normal'], 204, fl1 - 48)
    qa.paste(sp['slippers'], 186, fl1 - 4)
    qa.paste(sp['p_sweater_jeans_1_right_1'], 118, fl1 - 44)
    # Living Room props
    qa.paste(sp['wall_clock'], 478, 28)
    qa.paste(sp['wall_shelf'], 348, 34)
    qa.paste(sp['win_lg_rain_0_0'], 402, 32)
    qa.paste(sp['sofa'], 332, fl1 - 44)
    qa.paste(sp['plant'], 514, fl1 - 48)
    qa.paste(sp['tv_on_0'], 554, fl1 - 56)
    qa.paste(sp['minji_left_0'], 462, fl1 - 44)
    qa.paste(sp['emote_ask'], 468, fl1 - 60)

    # Row 2: Laundry + Kitchen + Entryway!
    draw_room_bg(8, 152, 198, 126, 'tile')
    draw_room_bg(214, 152, 260, 126, 'tile')
    draw_room_bg(482, 152, 150, 126, 'wood', step_down=4)
    # Entryway dark terrazzo floor override
    qa.rect(482, 268, 150, 13, C2)
    for tx in range(482, 632, 14): qa.vline(tx, 268, 13, C1)
    qa.hline(482, 274, 150, C1)
    fl2 = 271
    # Laundry
    qa.paste(sp['win_sm_clear_0_0'], 106, 174)
    qa.paste(sp['washer_spin_0'], 18, fl2 - 54)
    qa.paste(sp['soap'], 70, fl2 - 44)
    qa.paste(sp['rack_full'], 136, fl2 - 46)
    # Kitchen
    qa.paste(sp['kit_cabinets'], 222, 166)
    qa.paste(sp['sink'], 222, fl2 - 52)
    qa.paste(sp['stove_on_0'], 260, fl2 - 76)
    qa.paste(sp['cooker'], 314, fl2 - 52)
    qa.paste(sp['fridge_closed'], 352, fl2 - 72)
    qa.paste(sp['table_meal'], 398, fl2 - 44)
    qa.paste(sp['p_shirt_jeans_1_right_0'], 288, fl2 - 44)
    # Entryway (stepped down 4px!)
    flE = fl2 + 4
    qa.paste(sp['umb_full'], 492, flE - 48)
    qa.paste(sp['shoe_cab'], 520, flE - 52)
    qa.paste(sp['door'], 566, flE - 80)

    # Upscale 2x nearest-neighbor for crystal-clear inspection!
    scale = 2
    raw = bytearray()
    for y in range(QH):
        rb = bytearray()
        for x in range(QW): rb.extend(IDX_RGBA[qa.g[y][x]] * scale)
        for _ in range(scale): raw.append(0); raw.extend(rb)
    write_png('verify/side-atlas-inspect.png', raw, QW * scale, QH * scale)
    print(f'QA sheet saved: verify/side-atlas-inspect.png ({QW*scale}x{QH*scale})')

if __name__ == '__main__':
    build_all()
