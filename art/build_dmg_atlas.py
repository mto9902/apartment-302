#!/usr/bin/env python3
"""
KR Game — Authentic 4-Shade Game Boy DMG Pixel-Art Atlas Builder (TS = 24px)
Inspired directly by Pokemon Crystal (PlayersHouse 1F/2F), Pokemon Red, and GB Studio.

Every sprite is authored on a true 24px tile grid using selective outlining (sel-out),
trimmed/rounded corners, consistent top-left lighting, soft C1/C2 interior linework,
and grounded contact shadows — zero harsh SVG boxes or mechanical dot slabs.

Outputs:
  - art/dmg-atlas.png       (1x crisp RGBA sprite sheet loaded by index.html)
  - art/dmg-atlas.json      (exact sprite manifest: name -> [x, y, w, h, ox, oy])
  - verify/atlas-inspect.png (4x zoomed QA sheet for pixel-level visual inspection)
"""
import json, math, os, struct, zlib

# Authentic 4-shade Game Boy DMG warm olive-paper palette
PAL = {
    '.': (0, 0, 0, 0),         # transparent
    '0': (24, 32, 24, 255),    # C0: Deep DMG ink (outer accents, deep crevices, eyes)
    '1': (86, 99, 80, 255),    # C1: Dark olive (soft inner linework, form shadow, wood dark)
    '2': (168, 180, 150, 255), # C2: Light sage (midtone body, fabric, wainscot, contact shadow)
    '3': (229, 235, 215, 255), # C3: Paper cream (highlights, enamel, sunlit floor, speculars)
}
# Index helpers for procedural shading on pixel buffers
C_NONE, C0, C1, C2, C3 = 0, 1, 2, 3, 4
IDX_RGBA = [
    (0, 0, 0, 0),
    (24, 32, 24, 255),
    (86, 99, 80, 255),
    (168, 180, 150, 255),
    (229, 235, 215, 255),
]
CHAR_TO_IDX = {'.': 0, ' ': 0, '0': 1, '1': 2, '2': 3, '3': 4}

class Pix:
    def __init__(self, w, h, fill=0):
        self.w = w
        self.h = h
        self.g = [[fill] * w for _ in range(h)]

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.g[y][x] = c

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.g[y][x]
        return 0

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

    def rrect(self, x, y, w, h, fill, border=None, r=1, top_hi=None, bot_sh=None):
        """Rounded pixel rectangle with trimmed corners — NEVER sharp 90-deg SVG boxes."""
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                dx = min(xx - x, x + w - 1 - xx)
                dy = min(yy - y, y + h - 1 - yy)
                if r == 1 and dx == 0 and dy == 0:
                    continue
                if r == 2 and dx + dy < 2:
                    continue
                if r == 3 and ((dx == 0 and dy <= 2) or (dy == 0 and dx <= 2) or (dx == 1 and dy == 1)):
                    continue
                if fill is not None:
                    self.px(xx, yy, fill)
        if top_hi is not None:
            for xx in range(x + r, x + w - r):
                self.px(xx, y + (1 if border else 0), top_hi)
        if bot_sh is not None:
            for xx in range(x + r, x + w - r):
                self.px(xx, y + h - 1 - (1 if border else 0), bot_sh)
        if border is not None:
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    if self.get(xx, yy) == 0:
                        continue
                    # Is perimeter of the filled shape?
                    dx = min(xx - x, x + w - 1 - xx)
                    dy = min(yy - y, y + h - 1 - yy)
                    on_edge = (
                        xx == x or xx == x + w - 1 or yy == y or yy == y + h - 1
                        or (r == 1 and dx == 1 and dy == 1)
                        or (r == 2 and dx + dy == 2)
                        or (r == 3 and ((dx == 1 and dy == 2) or (dx == 2 and dy == 1) or (dx == 0 and dy == 3) or (dy == 0 and dx == 3)))
                    )
                    if on_edge:
                        self.px(xx, yy, border)

    def ellipse(self, cx, cy, rx, ry, fill=None, border=None):
        for yy in range(int(cy - ry - 1), int(cy + ry + 2)):
            for xx in range(int(cx - rx - 1), int(cx + rx + 2)):
                nx = (xx - cx) / max(0.5, rx)
                ny = (yy - cy) / max(0.5, ry)
                d = nx * nx + ny * ny
                if d <= 1.0:
                    if fill is not None:
                        self.px(xx, yy, fill)
        if border is not None:
            pts = []
            for yy in range(int(cy - ry - 1), int(cy + ry + 2)):
                for xx in range(int(cx - rx - 1), int(cx + rx + 2)):
                    nx = (xx - cx) / max(0.5, rx)
                    ny = (yy - cy) / max(0.5, ry)
                    if nx * nx + ny * ny <= 1.0:
                        # Check 4-neighbor outside ellipse
                        for ox, oy in ((1,0),(-1,0),(0,1),(0,-1)):
                            mx = (xx + ox - cx) / max(0.5, rx)
                            my = (yy + oy - cy) / max(0.5, ry)
                            if mx * mx + my * my > 1.0:
                                pts.append((xx, yy))
                                break
            for xx, yy in pts:
                self.px(xx, yy, border)

    def dither(self, x, y, w, h, c_a, c_b, pattern='check'):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if pattern == 'check':
                    self.px(xx, yy, c_a if (xx + yy) % 2 == 0 else c_b)
                elif pattern == 'sparse':
                    self.px(xx, yy, c_a if (xx % 2 == 0 and yy % 2 == 0) else c_b)
                elif pattern == 'hstripe':
                    self.px(xx, yy, c_a if yy % 2 == 0 else c_b)

    def stamp(self, x, y, lines):
        for dy, row in enumerate(lines):
            for dx, ch in enumerate(row):
                ci = CHAR_TO_IDX.get(ch, 0)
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

    def auto_outline(self, col=C0):
        """Add clean pixel outline around transparent edges."""
        pts = []
        for y in range(self.h):
            for x in range(self.w):
                if self.g[y][x] == 0:
                    for ox, oy in ((1,0),(-1,0),(0,1),(0,-1)):
                        if self.get(x+ox, y+oy) != 0:
                            pts.append((x, y))
                            break
        for x, y in pts:
            self.g[y][x] = col


def write_png_rgba(path, pix_or_rgba, w=None, h=None):
    if isinstance(pix_or_rgba, Pix):
        w, h = pix_or_rgba.w, pix_or_rgba.h
        raw = bytearray()
        for y in range(h):
            raw.append(0)
            row = pix_or_rgba.g[y]
            for v in row:
                raw.extend(IDX_RGBA[v])
    else:
        raw = pix_or_rgba
    def chunk(typ, dat):
        return struct.pack('>I', len(dat)) + typ + dat + struct.pack('>I', zlib.crc32(typ + dat) & 0xffffffff)
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(png)


# =============================================================================
# 1. ARCHITECTURAL FLOOR & 2-TILE WALL TILES (24x24)
# =============================================================================

def make_floor_wood(variant=0):
    """Warm Korean hardwood floorboards — crisp C3 planks with soft staggered C2 seams."""
    p = Pix(24, 24, C3)
    # 3 planks high (8px each)
    for py in (7, 15, 23):
        p.hline(0, py, 24, C2)
    # Staggered vertical plank joints
    joints = [(6, 0, 7), (18, 8, 7), (10, 16, 7)] if variant == 0 else [(14, 0, 7), (4, 8, 7), (20, 16, 7)]
    for jx, jy, jh in joints:
        p.vline(jx, jy, jh, C2)
    # Subtle wood grain flecks (1-3px soft C2 lines, never harsh black!)
    if variant == 0:
        p.hline(12, 3, 4, C2); p.px(2, 11, C2); p.hline(15, 19, 3, C2)
    else:
        p.hline(3, 4, 3, C2); p.hline(10, 12, 4, C2); p.px(16, 20, C2)
    return p

def make_floor_tile(checker=0):
    """Kitchen & laundry porcelain tiles — bright, clean, gentle C2 grout & soft corner glints."""
    p = Pix(24, 24, C3)
    # 2x2 sub-tiles (12x12 each) for finer scale matching Pokemon Red/Crystal
    for sy in (0, 12):
        for sx in (0, 12):
            alt = ((sx // 12) + (sy // 12) + checker) % 2 == 1
            if alt:
                # Subtle stippled sheen (3/4 C3 + 1/4 C2) so floor stays airy & sprites pop!
                for yy in range(sy + 1, sy + 11):
                    for xx in range(sx + 1, sx + 11):
                        if (xx + yy) % 2 == 0 and (xx % 2 == 0):
                            p.px(xx, yy, C2)
            # Soft grout lines on bottom & right
            p.hline(sx, sy + 11, 12, C2)
            p.vline(sx + 11, sy, 12, C2)
            # Tiny tile glaze corner glint
            p.px(sx + 1, sy + 1, C3)
    return p

def make_floor_entry():
    """Korean Hyeongwan (현관) speckled dark-terrazzo entryway tiles."""
    p = Pix(24, 24, C2)
    # 12x12 slate-stone tiles with C3 bevel top-left and C1 grout
    for sy in (0, 12):
        for sx in (0, 12):
            p.hline(sx, sy, 11, C3)
            p.vline(sx, sy, 11, C3)
            p.hline(sx, sy + 11, 12, C1)
            p.vline(sx + 11, sy, 12, C1)
            # Subtle terrazzo stone flecks
            p.px(sx + 3, sy + 4, C3); p.px(sx + 8, sy + 7, C1); p.px(sx + 5, sy + 9, C3)
    return p

def make_wall_top():
    """Outer dark wall cap / cross-section roof top (authentic Game Boy architectural framing)."""
    p = Pix(24, 24, C0)
    return p

def make_wall_upper(style='wood'):
    """Upper half of 2-tile north wall (row 1): calm plaster/wallpaper with crown molding
    so wall clock, picture frame, window curtains, and tall furniture silhouettes pop cleanly."""
    p = Pix(24, 24, C2)
    # Dark architectural crown border at top + soft molding lip
    p.rect(0, 0, 24, 3, C0)
    p.hline(0, 3, 24, C1)
    p.hline(0, 4, 24, C3)
    if style == 'wood':
        # Calm sage plaster with gentle tone-on-tone wide 12px sunlit panels (never busy!)
        p.rect(0, 5, 24, 19, C2)
        for x in (0, 12):
            p.vline(x, 5, 19, C3)
        # Subtle decorative wall trim line near top
        p.hline(0, 7, 24, C3)
    else:
        # Kitchen / laundry clean ceramic subway wall tiles (soft C3 with C2 grout)
        p.rect(0, 5, 24, 19, C3)
        for y in (10, 16, 22):
            p.hline(0, y, 24, C2)
        for y, off in ((5, 0), (11, 6), (17, 0)):
            for x in range(off, 24, 12):
                p.vline(x, y, 5, C2)
    return p

def make_wall_lower(style='wood'):
    """Lower half of 2-tile north wall (row 2): wainscot paneling + baseboard trim."""
    p = Pix(24, 24, C1)
    if style == 'wood':
        # Dado rail across top
        p.hline(0, 0, 24, C0)
        p.hline(0, 1, 24, C3)
        p.hline(0, 2, 24, C2)
        # Vertical wainscot planks (3 panels per 24px, directly echoing ref-pokecrystal-1f!)
        for sx in (0, 8, 16):
            p.rect(sx + 1, 3, 6, 15, C1)
            p.vline(sx, 3, 15, C0)
            p.vline(sx + 1, 4, 13, C2)
            # Subtle wood grain flecks
            p.px(sx + 3, 7, C2); p.px(sx + 4, 13, C2)
        # Molded baseboard + dark floor line
        p.hline(0, 18, 24, C0)
        p.hline(0, 19, 24, C3)
        p.hline(0, 20, 24, C2)
        p.hline(0, 21, 24, C2)
        p.hline(0, 22, 24, C1)
        p.hline(0, 23, 24, C0)
    else:
        # Kitchen/Laundry tiled wainscot + trim
        p.rect(0, 0, 24, 19, C2)
        p.hline(0, 0, 24, C1)
        p.hline(0, 1, 24, C3)
        for y in (6, 12, 18):
            p.hline(0, y, 24, C1)
        for y, off in ((2, 6), (7, 0), (13, 6)):
            for x in range(off, 24, 12):
                p.vline(x, y, 5, C1)
                p.px(x + 1, y, C3)
        p.hline(0, 19, 24, C3)
        p.hline(0, 20, 24, C2)
        p.hline(0, 21, 24, C1)
        p.hline(0, 22, 24, C1)
        p.hline(0, 23, 24, C0)
    return p

def make_wall_mid_cap():
    """Clean 1-tile divider wall seen from top (for thin interior partition walls)."""
    p = Pix(24, 24, C0)
    # Soft beveled C1 top ridge so partition walls read as real plaster walls, not ink void
    p.rect(2, 2, 20, 20, C1)
    p.rect(3, 3, 18, 18, C2)
    p.hline(3, 3, 18, C3)
    return p


# =============================================================================
# 2. WINDOWS, FRONT DOOR & WALL DECOR (Integrated seamlessly into 2-tile walls!)
# =============================================================================

def make_window(tiles_w=1, open_sash=False, weather='rain', frame=0):
    """Real multi-pane apartment window with curtains, mullions, sill, & live weather!"""
    W, H = tiles_w * 24, 42
    p = Pix(W, H, 0)
    # Outer recessed wall shadow + wood window frame
    fx, fy, fw, fh = 2, 4, W - 4, 32
    p.rrect(fx, fy, fw, fh, C3, C0, r=1)
    p.rect(fx + 2, fy + 2, fw - 4, fh - 5, C1)  # inner frame recess
    # Glass sky area
    gx, gy, gw, gh = fx + 3, fy + 3, fw - 6, fh - 7
    if weather == 'clear':
        p.rect(gx, gy, gw, gh, C3)
        # Soft sunlit clouds / sky shimmer
        p.hline(gx + 2, gy + 3, 5, C2); p.hline(gx + 3, gy + 2, 3, C2)
        if tiles_w == 2:
            p.hline(gx + gw - 10, gy + 5, 6, C2)
        # Diagonal glass glint lines (Pokemon Crystal signature!)
        for i in range(4):
            p.px(gx + 2 + i, gy + gh - 3 - i, C2)
            p.px(gx + gw - 7 + i, gy + 3 + i, C2)
    elif weather == 'rain':
        # Moody rainy dusk sky (C2 with C1 top gradient)
        p.rect(gx, gy, gw, gh, C2)
        p.dither(gx, gy, gw, 5, C1, C2, 'check')
        # Distant Seoul apartment silhouette along bottom of window!
        for bx in range(gx, gx + gw, 4):
            bh = 4 + ((bx * 3) % 5)
            p.rect(bx, gy + gh - bh, 3, bh, C1)
            if bh >= 6:
                p.px(bx + 1, gy + gh - bh + 1, C3)  # lit distant apartment window!
        # Animated diagonal rain streaks
        off = frame % 4
        for rx in range(gx + 1, gx + gw - 1, 4):
            ry = gy + ((rx * 2 + off * 3) % max(4, gh - 5))
            p.px(rx + 1, ry, C3); p.px(rx, ry + 1, C3); p.px(rx, ry + 2, C0)
    else:  # chilly windy
        p.rect(gx, gy, gw, gh, C3)
        p.dither(gx, gy, gw, 4, C2, C3, 'check')
        off = frame % 4
        for wy in (gy + 5, gy + 11, gy + 17):
            wx = gx + ((off * 3 + wy) % max(4, gw - 6))
            p.hline(wx, wy, 5, C1); p.px(wx + 5, wy - 1, C1)

    # Center mullion & horizontal transom bar
    mid = gx + gw // 2
    p.vline(mid, gy, gh, C0)
    p.vline(mid - 1, gy, gh, C3)
    p.hline(gx, gy + gh // 2, gw, C1)

    if open_sash:
        # Right sliding sash pulled slightly open showing dark outdoor air gap & breeze ribbons!
        gap = min(7, gw // 2 - 2)
        p.rect(gx + gw - gap, gy, gap, gh, C0)
        # Outdoor rain/breeze peeking through open gap
        for ry in range(gy + 2 + (frame % 3), gy + gh - 2, 5):
            p.px(gx + gw - gap + 2, ry, C3)
            p.px(gx + gw - gap + 1, ry + 1, C2)
        # Shifted sash frame
        p.vline(gx + gw - gap - 1, gy, gh, C3)
        p.vline(gx + gw - gap - 2, gy, gh, C0)

    # Soft gathered side curtains (soft rounded pleated fabric on left & right edges!)
    for side in (0, 1):
        cx = gx if side == 0 else gx + gw - 4
        for yy in range(gy, gy + gh):
            bulge = 1 if (yy - gy) < gh // 2 else (0 if (yy - gy) < gh - 4 else 1)
            w_cur = 3 + bulge
            x0 = cx if side == 0 else gx + gw - w_cur
            p.hline(x0, yy, w_cur, C3)
            # Soft pleat shading
            p.px(x0 + (w_cur - 1 if side == 0 else 0), yy, C1)
            p.px(x0 + (1 if side == 0 else w_cur - 2), yy, C2)
        # Curtain tie-back band
        ty = gy + gh // 2 + 2
        p.hline(gx if side == 0 else gx + gw - 3, ty, 3, C0)

    # Deep protruding windowsill with highlight & under-shadow
    p.rrect(fx - 1, fy + fh - 3, fw + 2, 5, C3, C0, r=1)
    p.hline(fx, fy + fh - 2, fw, C3)
    p.hline(fx, fy + fh, fw, C2)
    p.hline(fx, fy + fh + 2, fw, C1)  # shadow cast on wall under sill

    # Cute miniature potted succulent sitting on the windowsill!
    px0 = fx + fw - 8 if tiles_w == 1 else fx + 7
    py0 = fy + fh - 8
    p.stamp(px0, py0, [
        '.010.',
        '03210',
        '.010.',
        '.020.',
        '.010.',
    ])
    return p

def make_front_door():
    """Authentic Korean apartment steel security door (현관문) with digital keypad & peephole!"""
    p = Pix(48, 46, 0)
    # Outer door jamb frame
    p.rrect(5, 3, 38, 43, C2, C0, r=1)
    p.rect(8, 6, 32, 39, C1)
    # Steel door slab (handsome dark olive C1 with recessed shaker panels!)
    p.rect(9, 7, 30, 37, C2)
    p.vline(9, 7, 37, C3)
    p.hline(9, 7, 30, C3)
    # Upper & lower recessed molded door panels
    p.rrect(13, 11, 22, 13, C2, C1, r=1)
    p.hline(14, 12, 20, C3); p.vline(14, 12, 11, C3)
    p.rrect(13, 27, 22, 13, C2, C1, r=1)
    p.hline(14, 28, 20, C3); p.vline(14, 28, 11, C3)
    # Peephole centered at eye height
    p.stamp(22, 15, ['010', '131', '010'])
    # Korean digital keypad lock + lever handle on right side!
    p.rrect(32, 21, 5, 8, C0, C0, r=1)
    p.px(33, 22, C3); p.px(35, 22, C3)
    p.px(33, 24, C2); p.px(35, 24, C2)
    p.px(33, 26, C2); p.px(35, 26, C2)
    # Horizontal chrome door handle
    p.hline(29, 27, 6, C0)
    p.hline(30, 26, 4, C3)
    # Threshold step bar
    p.hline(6, 44, 36, C0)
    p.hline(7, 45, 34, C1)
    return p

def make_wall_clock():
    """Charming round analog wall clock (16x16)."""
    p = Pix(16, 16, 0)
    p.ellipse(7.5, 7.5, 6.4, 6.4, C3, C0)
    p.ellipse(7.5, 7.5, 5.2, 5.2, C3, C2)
    # 12, 3, 6, 9 tick marks
    p.px(7, 3, C1); p.px(8, 3, C1)
    p.px(12, 7, C1); p.px(7, 12, C1); p.px(3, 7, C1)
    # Clock hands (10:10 cozy morning!)
    p.px(7, 7, C0); p.px(6, 6, C0); p.px(5, 5, C0)
    p.px(8, 7, C0); p.px(9, 6, C0); p.px(10, 5, C0)
    return p

def make_wall_frame():
    """Framed botanical / mountain pixel print for the bedroom wall (20x18)."""
    p = Pix(20, 18, 0)
    # Hanging string + nail
    p.px(10, 0, C0); p.px(9, 1, C1); p.px(11, 1, C1)
    p.rrect(2, 2, 16, 14, C3, C0, r=1)
    p.rect(4, 4, 12, 10, C3)
    # Tiny Namsan / Seoul mountain & sun print inside
    p.px(6, 6, C2); p.px(7, 6, C2); p.px(6, 7, C2); p.px(7, 7, C2)  # moon/sun
    for i in range(6):
        p.hline(4 + i, 13 - i, 12 - i * 2, C1 if i < 3 else C2)
    p.hline(4, 13, 12, C1)
    # Soft drop shadow underneath frame
    p.hline(3, 16, 14, C1)
    return p

def make_kitchen_cabinet():
    """Upper hanging kitchen wall cupboard + hanging ladle & spatula (48x24)."""
    p = Pix(48, 24, 0)
    # Two upper wooden cupboard doors
    p.rrect(2, 2, 44, 15, C3, C0, r=1)
    p.vline(23, 3, 13, C1); p.vline(24, 3, 13, C3)
    # Recessed door panel borders (soft C2)
    p.rrect(4, 4, 17, 11, C3, C2, r=1)
    p.rrect(26, 4, 17, 11, C3, C2, r=1)
    # Little pulls
    p.vline(19, 10, 3, C1); p.vline(28, 10, 3, C1)
    # Under-cabinet shadow + steel utensil rail
    p.hline(3, 17, 42, C1)
    p.hline(6, 19, 36, C0)
    # Hanging frying ladle & spatula silhouettes
    p.vline(12, 19, 4, C1); p.rect(11, 22, 3, 2, C0)
    p.vline(20, 19, 4, C1); p.hline(19, 23, 3, C0)
    p.vline(34, 19, 4, C1); p.rect(33, 22, 3, 2, C1)
    return p


# =============================================================================
# 3. SCULPTED 3/4-VIEW FURNITURE SPRITES (ZERO ABSTRACT SLABS!)
# =============================================================================

def make_bed():
    """Plush, inviting wooden bed (44x54) with carved headboard posts, plump pillow,
    folded sheet cuff, quilted draped duvet with curved creases, footboard & cast shadow."""
    W, H = 44, 54
    p = Pix(W, H, 0)
    # Ground contact shadow underneath entire bed
    p.rrect(2, 47, 40, 6, C2, None, r=2)
    p.hline(4, 49, 36, C1)

    # Carved wooden headboard with raised left & right corner posts!
    p.rrect(3, 1, 6, 13, C1, C0, r=1)     # Left post
    p.hline(4, 2, 4, C3); p.vline(4, 3, 9, C2)
    p.rrect(35, 1, 6, 13, C1, C0, r=1)    # Right post
    p.hline(36, 2, 4, C3); p.vline(36, 3, 9, C2)
    # Horizontal headboard panel between posts
    p.rect(8, 3, 28, 10, C1)
    p.hline(8, 3, 28, C0); p.hline(8, 4, 28, C3); p.hline(8, 5, 28, C2)
    # Vertical wood slats on headboard
    for sx in (13, 19, 25, 31):
        p.vline(sx, 5, 7, C0)
        p.vline(sx + 1, 5, 7, C2)

    # Side wooden rails enclosing mattress
    p.rrect(3, 11, 38, 35, C2, C0, r=2)
    p.vline(4, 12, 32, C1); p.vline(39, 12, 32, C1)

    # Crisp mattress sheet upper area (rows 12..24)
    p.rect(5, 12, 34, 13, C3)
    p.hline(5, 12, 34, C2)  # headboard shadow falling onto sheet

    # TWO plump rounded pillows with soft curved shading (no boxy inner borders!)
    for px0 in (7, 23):
        p.rrect(px0, 13, 14, 9, C3, C1, r=2)
        # Soft corner highlight & rounded puff shadow along lower-right curve
        p.hline(px0 + 3, 14, 8, C3)
        p.hline(px0 + 2, 20, 10, C2)
        p.px(px0 + 12, 18, C2); p.px(px0 + 12, 19, C2)
        p.px(px0 + 1, 19, C2)
        # Gentle organic head dimple in middle of pillow
        p.hline(px0 + 5, 17, 4, C2); p.px(px0 + 6, 18, C2)
        # Soft contact shadow under pillow onto sheet
        p.hline(px0 + 2, 22, 10, C2)

    # Folded-over bright cream sheet cuff (gentle organic curved drape!)
    for xx in range(5, 39):
        dip = 1 if 11 <= xx <= 32 else 0
        p.px(xx, 23 + dip, C1)
        p.px(xx, 24 + dip, C3)
        p.px(xx, 25 + dip, C3)
        p.px(xx, 26 + dip, C3)
        p.px(xx, 27 + dip, C2)
        p.px(xx, 28 + dip, C1)

    # Plush quilted blanket / duvet (rows 28..43) — continuous smooth sculpted form (NO hard dither box!)
    p.rect(5, 28, 34, 16, C2)
    # Soft sunlit upper swell across the top of the duvet
    for xx in range(6, 38):
        swell = 3 if 9 <= xx <= 33 else 2
        for dy in range(swell):
            p.px(xx, 29 + dy, C3)
        # Soft organic transition pixels (varied wave, never a rectangular patch)
        if xx % 2 == 0 and 7 <= xx <= 36:
            p.px(xx, 29 + swell, C3)
    # Two natural curved draped blanket folds flowing gently across the bed
    for i in range(14):
        fy = 34 + (i // 5)
        p.px(8 + i, fy, C1)
        p.px(8 + i, fy - 1, C3)
    for i in range(15):
        fy = 39 - (i // 5)
        p.px(20 + i, fy, C1)
        p.px(20 + i, fy - 1, C3)
    # Soft side tucked shadows & bottom blanket overhang
    p.vline(5, 29, 14, C1); p.vline(38, 29, 14, C1)
    p.hline(6, 41, 32, C1)
    p.hline(6, 42, 32, C1)

    # Wooden footboard + corner posts + short legs
    p.rect(4, 43, 36, 5, C1)
    p.hline(4, 43, 36, C0); p.hline(5, 44, 34, C3); p.hline(5, 45, 34, C2); p.hline(4, 47, 36, C0)
    # Raised footboard posts
    p.rrect(3, 41, 6, 8, C1, C0, r=1); p.hline(4, 42, 4, C3)
    p.rrect(35, 41, 6, 8, C1, C0, r=1); p.hline(36, 42, 4, C3)
    # Short dark bed legs resting on shadow
    p.rect(4, 49, 4, 2, C0); p.rect(36, 49, 4, 2, C0)
    return p


def make_wardrobe(is_open=False):
    """Tall sculpted Korean oak wardrobe (46x46) with angled crown top, double shaker doors,
    round wooden knobs, bottom drawer, short legs & hanging clothes when open!"""
    W, H = 46, 46
    p = Pix(W, H, 0)
    # Ground floor shadow
    p.rrect(2, 41, 42, 5, C2, None, r=2)
    p.hline(4, 43, 38, C1)

    # Top angled cornice surface (3/4 top-down depth!)
    p.rrect(2, 1, 42, 9, C3, C0, r=1)
    p.rect(4, 3, 38, 5, C2)
    p.hline(4, 2, 38, C3)  # bright sunlit crown rim
    p.hline(3, 8, 40, C1)  # lip overhang shadow

    # Main cabinet body
    p.rrect(3, 9, 40, 32, C2, C0, r=1)
    p.vline(4, 10, 29, C3)  # left bevel catchlight
    p.vline(41, 10, 29, C1) # right shadow bevel

    if not is_open:
        # Left & right beveled shaker doors (rows 11..31)
        for dx in (6, 24):
            p.rrect(dx, 11, 16, 21, C3, C1, r=1)
            # Inner inset door frame
            p.rrect(dx + 2, 13, 12, 17, C2, C1, r=1)
            p.hline(dx + 3, 14, 10, C3)
            p.vline(dx + 3, 14, 15, C3)
            # Subtle wood grain flecks
            p.vline(dx + 7, 16, 5, C1)
            p.vline(dx + 10, 21, 5, C1)
        # Center door seam
        p.vline(22, 10, 22, C0)
        p.vline(23, 10, 22, C0)
        # Sculpted round wooden knobs
        p.rect(19, 20, 2, 3, C0); p.px(19, 20, C3)
        p.rect(25, 20, 2, 3, C0); p.px(25, 20, C3)
    else:
        # Dark interior cavity with wood coat hangers, hanging shirt + cozy sweater + folded jeans!
        p.rect(6, 11, 34, 21, C0)
        p.vline(6, 11, 21, C1); p.vline(39, 11, 21, C1)  # inner open door jamb edges
        p.hline(6, 13, 34, C3)  # brushed steel closet rod!
        # Hanging collared shirt on wire hanger (left)
        p.stamp(8, 12, [
            '...3...',
            '..232..',
            '.23332.',
            '2331332',
            '2331332',
            '2231322',
            '.23132.',
            '.23332.',
            '.23332.',
            '.12221.',
        ])
        # Hanging knit sweater on hanger (middle)
        p.stamp(18, 12, [
            '...3...',
            '..232..',
            '.12321.',
            '1223221',
            '1212121',
            '1221221',
            '.12321.',
            '.12221.',
            '.11211.',
            '.11111.',
        ])
        # Folded denim stack on inner side shelf (right)
        p.hline(28, 29, 10, C2)  # inner shelf board
        p.rrect(29, 21, 9, 4, C2, C1, r=1); p.hline(30, 22, 7, C3)
        p.rrect(29, 25, 9, 4, C1, C0, r=1); p.hline(30, 26, 7, C2)

    # Bottom full-width drawer (rows 33..39)
    p.hline(4, 32, 38, C0)
    p.rrect(6, 33, 34, 6, C3, C1, r=1)
    p.hline(7, 34, 32, C3)
    p.hline(7, 37, 32, C2)
    # Recessed brass pull bar
    p.hline(19, 35, 8, C0); p.hline(20, 36, 6, C2)

    # Sturdy short legs
    p.rect(5, 41, 5, 3, C0); p.px(6, 41, C1)
    p.rect(36, 41, 5, 3, C0); p.px(37, 41, C1)
    return p


def make_sofa():
    """Plush 2-seat fabric apartment sofa (48x34) — rounded puffy armrests, contoured
    backrest cushions, plump seat cushions, tilted throw pillow & wooden legs!"""
    W, H = 48, 34
    p = Pix(W, H, 0)
    # Soft cast floor shadow
    p.rrect(2, 28, 44, 6, C2, None, r=2)
    p.hline(5, 30, 38, C1)

    # Curved upholstered backrest (2 plump rounded domes side-by-side!)
    p.rrect(6, 2, 19, 15, C2, C0, r=3)
    p.rrect(23, 2, 19, 15, C2, C0, r=3)
    # Backrest top specular swells
    p.hline(9, 3, 13, C3); p.hline(8, 4, 15, C3)
    p.hline(26, 3, 13, C3); p.hline(25, 4, 15, C3)
    # Soft cushion tufting dimple & shadow crease
    p.px(15, 8, C1); p.px(15, 7, C3)
    p.px(32, 8, C1); p.px(32, 7, C3)
    p.vline(23, 4, 12, C1); p.vline(24, 4, 12, C1)
    p.hline(8, 13, 32, C1)  # crease where backrest meets seat!

    # Two deep plush seat cushions (rows 13..25)
    p.rrect(7, 14, 18, 12, C3, C1, r=2)
    p.rrect(23, 14, 18, 12, C3, C1, r=2)
    # Soft shading along lower front roll of cushions
    p.hline(9, 15, 14, C3); p.hline(9, 22, 14, C2); p.hline(9, 23, 14, C2); p.hline(9, 24, 14, C1)
    p.hline(25, 15, 14, C3); p.hline(25, 22, 14, C2); p.hline(25, 23, 14, C2); p.hline(25, 24, 14, C1)
    # Cozy tilted throw pillow resting on left seat corner!
    p.stamp(9, 9, [
        '..0000..',
        '.033320.',
        '03323210',
        '03232210',
        '0222110.',
        '.01110..',
    ])

    # Rounded rolled left & right armrests (seamlessly merged into base skirt!)
    for ax in (1, 39):
        p.rrect(ax, 7, 8, 21, C2, C0, r=3)
        p.vline(ax + 1, 10, 15, C3)
        p.hline(ax + 2, 8, 4, C3)
        p.vline(ax + 6, 10, 15, C1)
        # Front armrest roll curl
        p.rrect(ax + 1, 17, 6, 7, C3, C1, r=2)
        p.hline(ax + 2, 21, 4, C2)
        p.hline(ax + 2, 26, 4, C1)

    # Lower upholstered apron flowing smoothly between armrests + tapered wooden legs
    p.rect(7, 25, 34, 4, C1)
    p.hline(8, 25, 32, C0)
    p.hline(8, 26, 32, C2)
    p.hline(5, 28, 38, C0)
    p.rect(5, 29, 4, 3, C0); p.px(6, 29, C1)
    p.rect(39, 29, 4, 3, C0); p.px(40, 29, C1)
    return p


def make_tv(is_on=False, frame=0):
    """Retro rounded CRT TV with rabbit-ear antenna sitting atop a wooden media stand (46x42)."""
    W, H = 46, 42
    p = Pix(W, H, 0)
    # Cast floor shadow
    p.rrect(2, 37, 42, 5, C2, None, r=2)

    # Rabbit-ear V antenna rising above TV
    for i in range(6):
        p.px(19 - i, 5 - i, C0)
        p.px(26 + i, 5 - i, C0)
    p.px(13, 0, C1); p.px(32, 0, C1)  # antenna tips
    p.rrect(19, 4, 8, 3, C1, C0, r=1)

    # Low wooden media stand (rows 24..39)
    p.rrect(3, 24, 40, 15, C2, C0, r=1)
    p.hline(4, 25, 38, C3)  # table top catchlight
    p.hline(4, 27, 38, C1)  # overhang lip
    # Left open shelf (holds tiny game console / DVDs!) + right cabinet door
    p.rrect(6, 29, 16, 8, C1, C0, r=1)
    p.rect(8, 33, 12, 3, C2); p.hline(9, 34, 3, C3); p.px(17, 34, C0)  # mini player box
    p.rrect(24, 29, 16, 8, C3, C1, r=1)
    p.hline(25, 30, 14, C3); p.rect(26, 32, 2, 2, C0)  # door knob
    # Stand legs
    p.rect(5, 39, 4, 2, C0); p.rect(37, 39, 4, 2, C0)

    # Rounded retro CRT television body resting on top of stand (rows 6..26)
    p.rrect(7, 6, 32, 20, C1, C0, r=2)
    p.hline(9, 7, 28, C3)   # molded top highlight
    p.hline(9, 8, 28, C2)
    p.vline(8, 9, 15, C2)
    # Curved recessed glass screen (left 21px) + speaker/knobs strip (right 6px)
    if not is_on:
        p.rrect(10, 10, 21, 13, C0, C0, r=2)
        p.rrect(11, 11, 19, 11, C1, C0, r=2)
        # Signature Pokemon-style curved CRT glass specular glint!
        p.hline(13, 12, 4, C3); p.px(12, 13, C3); p.px(12, 14, C2)
    else:
        # Bright glowing CRT broadcast with live animated weather/news icon!
        p.rrect(10, 10, 21, 13, C3, C0, r=2)
        # Subtle animated scanline shimmer
        for sy in range(11 + (frame % 2), 22, 3):
            p.hline(11, sy, 19, C2)
        # Cute pixel broadcast scene (mini news anchor / weather cloud!)
        if frame % 2 == 0:
            p.stamp(14, 12, [
                '..000..',
                '.03230.',
                '..000..',
                '.01110.',
                '0123210',
                '0111110',
            ])
            p.hline(23, 14, 5, C1); p.hline(23, 16, 4, C1); p.hline(23, 18, 5, C1)
        else:
            p.stamp(14, 13, [
                '..000..',
                '.03330.',
                '..000..',
                '.01110.',
                '0123210',
            ])
            p.hline(23, 13, 5, C0); p.hline(23, 15, 4, C1); p.hline(23, 17, 5, C1)
    # Right side rotary tuner knobs & speaker grille vents
    p.rect(33, 11, 3, 3, C3); p.px(34, 12, C0)
    p.rect(33, 15, 3, 3, C2); p.px(34, 16, C0)
    for vy in (19, 21, 23):
        p.hline(33, vy, 4, C0)
    # Power LED dot
    p.px(32, 24, C3 if is_on else C0)
    return p


def make_fridge():
    """Tall sculpted 2-door Korean refrigerator (24x52) directly inspired by Pokemon Crystal!"""
    W, H = 24, 52
    p = Pix(W, H, 0)
    # Cast floor shadow
    p.rrect(1, 47, 22, 5, C2, None, r=2)
    p.hline(3, 49, 18, C1)

    # Rounded top depth bevel
    p.rrect(2, 1, 20, 47, C3, C0, r=2)
    p.rect(4, 2, 16, 4, C2)
    p.hline(4, 2, 16, C3)
    p.hline(3, 6, 18, C1)  # top door lip

    # Upper freezer door (rows 7..20)
    p.rect(3, 7, 18, 13, C3)
    p.vline(3, 7, 13, C3)
    p.vline(20, 7, 13, C2)
    p.hline(3, 19, 18, C2)
    # Freezer recessed vertical handle (left side)
    p.rect(5, 10, 2, 7, C0); p.vline(5, 10, 6, C1); p.px(6, 10, C3)
    # Cute magnet & sticky memo on freezer!
    p.rrect(11, 10, 7, 6, C3, C1, r=1)
    p.px(14, 10, C0)  # round magnet!
    p.hline(12, 13, 4, C2); p.hline(12, 14, 3, C2)

    # Crisp 2px door separation gasket shadow
    p.hline(3, 20, 18, C0)
    p.hline(3, 21, 18, C1)

    # Lower main fridge door (rows 22..44)
    p.rect(3, 22, 18, 22, C3)
    p.hline(3, 22, 18, C3)
    p.vline(20, 22, 22, C2)
    p.hline(3, 43, 18, C2)
    # Long chrome handle
    p.rect(5, 25, 2, 11, C0); p.vline(5, 25, 10, C1)
    # Polaroid photo held by magnet on lower door
    p.rrect(11, 26, 7, 8, C2, C1, r=1)
    p.rect(12, 27, 5, 4, C1); p.px(13, 28, C3)
    p.px(14, 26, C0)

    # Bottom ventilation toe-kick grille & feet
    p.rect(3, 44, 18, 4, C1)
    p.hline(3, 44, 18, C0)
    for vx in range(5, 19, 2):
        p.vline(vx, 45, 2, C0)
    p.rect(3, 48, 3, 2, C0); p.rect(18, 48, 3, 2, C0)
    return p


def make_kitchen_sink():
    """Continuous tiled kitchen sink & counter unit (24x36) with gooseneck faucet & soap."""
    W, H = 24, 36
    p = Pix(W, H, 0)
    # Floor shadow
    p.rect(0, 32, 24, 4, C2)
    # Countertop slab (3/4 top surface rows 6..18)
    p.rect(0, 6, 24, 13, C3)
    p.hline(0, 6, 24, C0)
    p.hline(0, 7, 24, C3)
    p.hline(0, 18, 24, C1)
    p.hline(0, 19, 24, C0)

    # Stainless steel recessed sink basin (rounded corners!)
    p.rrect(3, 8, 16, 9, C2, C0, r=2)
    p.rrect(4, 9, 14, 7, C2, C1, r=1)
    p.hline(5, 10, 12, C1)  # back wall shadow inside basin
    p.rect(9, 13, 3, 2, C0) # drain hole
    p.px(10, 13, C3)

    # Curved chrome gooseneck faucet rising above counter!
    p.stamp(9, 1, [
        '..000.',
        '.03320',
        '.03000',
        '.020..',
        '.020..',
        '.010..',
        '03210.',
    ])
    # Tiny dish soap bottle beside sink
    p.stamp(19, 3, [
        '.00.',
        '.030',
        '0320',
        '0210',
        '0110',
    ])

    # Under-sink double wooden cabinet doors (rows 20..32)
    p.rect(0, 20, 24, 13, C2)
    p.rrect(2, 21, 9, 10, C3, C1, r=1); p.vline(9, 24, 3, C0)
    p.rrect(13, 21, 9, 10, C3, C1, r=1); p.vline(14, 24, 3, C0)
    p.hline(0, 32, 24, C0)
    p.rect(0, 33, 24, 2, C1)
    return p


def make_kitchen_counter_cooker():
    """Matching kitchen counter (24x36) holding an authentic Korean Cuckoo rice cooker (밥솥)!"""
    W, H = 24, 36
    p = Pix(W, H, 0)
    p.rect(0, 32, 24, 4, C2)
    # Matching countertop
    p.rect(0, 6, 24, 13, C3)
    p.hline(0, 6, 24, C0); p.hline(0, 18, 24, C1); p.hline(0, 19, 24, C0)
    # Cute rounded Korean Cuckoo rice cooker (밥솥) sitting on counter!
    p.rrect(4, 2, 15, 14, C3, C0, r=3)
    p.hline(7, 3, 9, C3); p.hline(6, 5, 11, C1)  # lid seam
    p.rect(10, 1, 3, 2, C0); p.px(11, 1, C3)     # steam valve on top
    p.rrect(7, 8, 9, 4, C1, C0, r=1)             # digital display panel
    p.px(9, 9, C3); p.px(11, 9, C3); p.px(13, 10, C3)
    p.hline(6, 13, 11, C2)
    # Under-counter drawers
    p.rect(0, 20, 24, 13, C2)
    for dy in (21, 27):
        p.rrect(2, dy, 20, 5, C3, C1, r=1)
        p.hline(9, dy + 2, 6, C0)
    p.hline(0, 32, 24, C0)
    p.rect(0, 33, 24, 2, C1)
    return p


def make_stove(flame=False, frame=0):
    """2-burner Korean gas stove & range (48x36) with star grates, frying pan, control knobs,
    oven window & live flickering flame + rising steam!"""
    W, H = 48, 36
    p = Pix(W, H, 0)
    p.rect(0, 32, 48, 4, C2)

    # Enamel stovetop deck (rows 6..19)
    p.rect(0, 6, 48, 14, C3)
    p.hline(0, 6, 48, C0)
    p.vline(0, 6, 27, C0); p.vline(47, 6, 27, C0)
    p.hline(1, 18, 46, C2)
    p.hline(0, 19, 48, C0)

    # Left circular gas burner drip-pan + 4-spoke dark grate (just like Pokemon Crystal!)
    p.ellipse(12.5, 12.5, 6.2, 4.5, C2, C1)
    p.ellipse(12.5, 12.5, 3.2, 2.2, C0, C0)
    # 4 grate spokes
    p.hline(6, 12, 13, C0); p.vline(12, 8, 9, C0)
    if flame:
        # Flickering flame ring pixels around left burner
        pts = [(10,11),(14,11),(11,14),(13,14)] if frame % 2 == 0 else [(9,12),(15,12),(12,10),(12,14)]
        for fx, fy in pts:
            p.px(fx, fy, C3)

    # Right burner holding a real round cast-iron frying pan with angled handle!
    p.ellipse(34.5, 12.5, 6.5, 4.8, C1, C0)
    p.ellipse(34.5, 12.2, 5.2, 3.5, C0, C1)
    # Pan interior highlight rim
    p.hline(32, 9, 5, C2)
    # Diagonal wooden/bakelite pan handle pointing right-up
    for i in range(6):
        p.px(40 + i, 12 - (i // 2), C0)
        p.px(40 + i, 13 - (i // 2), C1)
    if flame:
        # Sizzling sunny-side egg / glowing heat inside pan + gently curling animated steam!
        p.ellipse(34.5, 12.0, 3.0, 2.0, C3, C2)
        p.rect(34, 11, 2, 2, C1)  # yolk
        # Animated pixel steam wisps rising above pan (rows 0..7)
        s = frame % 3
        p.px(32, 6 - s, C3); p.px(33, 5 - s, C2); p.px(32, 3 - s, C3)
        p.px(36, 7 - ((s + 1) % 3), C3); p.px(37, 5 - ((s + 1) % 3), C2)
        p.px(35, 3 - ((s + 2) % 3), C3)

    # Front stainless control panel strip with 4 rotary burner knobs (rows 20..23)
    p.rect(1, 20, 46, 4, C2)
    p.hline(1, 20, 46, C3)
    for kx in (8, 16, 30, 38):
        p.rect(kx, 21, 3, 2, C0); p.px(kx, 21, C3)
    p.hline(1, 24, 46, C0)

    # Lower oven / storage door with horizontal bar handle & shaded glass window
    p.rect(1, 25, 46, 8, C3)
    p.hline(12, 26, 24, C0); p.hline(13, 26, 22, C1)  # wide steel oven handle
    p.rrect(10, 28, 28, 4, C1, C0, r=1)
    p.hline(12, 29, 8, C2)  # oven glass reflection
    p.hline(0, 32, 48, C0)
    p.rect(0, 33, 48, 2, C1)
    return p


def make_dining_table(has_meal=False):
    """Warm beveled wooden dining table (46x44) with wood grain, visible legs & optional cooked meal."""
    W, H = 46, 44
    p = Pix(W, H, 0)
    # Soft floor shadow underneath table
    p.rrect(4, 34, 38, 9, C2, None, r=2)
    p.hline(6, 38, 34, C1)

    # Tabletop (3/4 perspective, rows 4..31) with softly rounded corners
    p.rrect(2, 4, 42, 27, C2, C0, r=2)
    p.rrect(4, 6, 38, 22, C3, C2, r=1)
    # Sunlit bevel highlight top & left
    p.hline(4, 5, 38, C3)
    p.vline(3, 6, 22, C3)
    # Subtle natural horizontal wood planks across tabletop
    for ty in (12, 18, 24):
        p.hline(5, ty, 36, C2)
    p.px(11, 9, C2); p.px(32, 15, C2); p.px(18, 21, C2)

    # Front table apron thickness (rows 30..34)
    p.rect(3, 30, 40, 4, C1)
    p.hline(3, 30, 40, C0)
    p.hline(4, 31, 38, C2)
    p.hline(3, 34, 40, C0)

    # Sturdy front wooden legs (Pokemon Crystal signature detail!)
    p.rect(5, 34, 5, 7, C1); p.vline(5, 34, 7, C0); p.vline(9, 34, 7, C0); p.vline(6, 34, 6, C3); p.hline(5, 40, 5, C0)
    p.rect(36, 34, 5, 7, C1); p.vline(36, 34, 7, C0); p.vline(40, 34, 7, C0); p.vline(37, 34, 6, C3); p.hline(36, 40, 5, C0)

    # Small ceramic flower vase / centerpiece (when empty) or steaming Korean meal plate!
    if not has_meal:
        p.stamp(18, 12, [
            '..01010..',
            '.0323230.',
            '..01210..',
            '...030...',
            '..03210..',
            '..02110..',
            '...000...',
        ])
    else:
        # Round ceramic plate + fried egg / rice + pair of wooden chopsticks!
        p.ellipse(22.5, 17.5, 8.0, 6.2, C3, C0)
        p.ellipse(22.5, 17.5, 6.2, 4.4, C3, C2)
        p.ellipse(22.0, 17.0, 3.8, 2.8, C3, C1)
        p.rect(21, 16, 3, 2, C1)  # sunny yolk / kimchi garnish
        p.px(21, 16, C2)
        # Chopsticks resting cleanly to the right of plate
        p.vline(33, 12, 10, C0); p.vline(35, 12, 10, C1)
    return p


def make_stool():
    """Round 3/4 wooden kitchen stool (18x20) — directly inspired by Pokemon Crystal!"""
    p = Pix(18, 20, 0)
    p.ellipse(8.5, 15.5, 6.5, 3.0, C2)  # cast shadow
    # 4 short wooden legs
    p.rect(3, 10, 3, 6, C1); p.vline(3, 10, 6, C0); p.hline(3, 15, 3, C0)
    p.rect(12, 10, 3, 6, C1); p.vline(14, 10, 6, C0); p.hline(12, 15, 3, C0)
    p.rect(6, 12, 2, 5, C0); p.rect(10, 12, 2, 5, C0)
    # Round wooden seat cushion
    p.ellipse(8.5, 7.5, 7.2, 5.2, C2, C0)
    p.ellipse(8.5, 6.5, 5.8, 3.6, C3, C2)
    p.hline(6, 4, 5, C3)
    return p


def make_washer(loaded=False, spinning=False, frame=0):
    """Unmistakable Korean front-load drum washing machine (42x40) — rounded top bevel,
    detergent dispenser drawer, rotary cycle dial, LED dots, BIG circular recessed glass
    porthole door with chrome highlight rim & tumbling laundry animation!"""
    W, H = 42, 40
    p = Pix(W, H, 0)
    # Floor shadow
    p.rrect(2, 35, 38, 5, C2, None, r=2)
    p.hline(4, 37, 34, C1)

    # Rounded top depth lid (3/4 view!)
    p.rrect(3, 1, 36, 36, C3, C0, r=2)
    p.rect(5, 2, 32, 6, C2)
    p.hline(5, 2, 32, C3)   # sunlit top edge
    p.hline(4, 7, 34, C1)   # front panel bevel
    p.hline(4, 8, 34, C0)

    # Top control fascia strip (rows 9..15): detergent drawer (left) + cycle dial (center) + LEDs (right)
    p.rect(4, 9, 34, 7, C3)
    p.hline(4, 15, 34, C2)
    p.hline(4, 16, 34, C1)
    # Detergent pull drawer (left)
    p.rrect(6, 10, 10, 5, C2, C1, r=1)
    p.hline(8, 12, 6, C3)
    # Center round rotary wash-cycle dial!
    p.ellipse(21.0, 12.2, 2.7, 2.5, C3, C0)
    p.px(21, 11, C0)  # dial pointer notch
    # Right digital LED + start button dots
    p.rect(27, 10, 6, 3, C0)
    p.px(28, 11, C3); p.px(30, 11, C3 if (spinning and frame % 2 == 0) else C2)
    p.rect(34, 11, 2, 2, C1)

    # Side subtle shadow bevel on enamel cabinet
    p.vline(37, 9, 27, C2)

    # PIXEL-PERFECT SYMMETRIC 18x18 CIRCULAR PORTHOLE DOOR (jewel-smooth pixel art circle!)
    cx, cy = 20, 26
    p.stamp(11, 17, [
        '......000000......',
        '....0033332200....',
        '...033311112220...',
        '..03311000011220..',
        '.0331001111001220.',
        '.0310111111110120.',
        '032101111111101210',
        '031011111111110110',
        '031011111111110110',
        '031011111111110110',
        '031011111111110110',
        '022101111111101210',
        '.0210111111110110.',
        '.0221001111001110.',
        '..02211000011110..',
        '...022211111110...',
        '....0022111100....',
        '......000000......',
    ])

    # Recessed chrome door latch handle on right side of bezel
    p.rect(27, 24, 3, 4, C0); p.vline(28, 25, 2, C3)

    if spinning:
        # Swirling soapy water wave + tumbling bright laundry inside porthole!
        ang = (frame % 4) * (math.pi / 2)
        tx = int(round(cx + math.cos(ang) * 2.2))
        ty = int(round(cy + math.sin(ang) * 2.0))
        p.ellipse(tx, ty, 2.5, 2.2, C3, C2)
        tx2 = int(round(cx - math.cos(ang) * 2.0))
        ty2 = int(round(cy - math.sin(ang) * 1.8))
        p.ellipse(tx2, ty2, 2.1, 1.8, C2, C0)
        p.px(cx - 2, cy - 2, C3); p.px(cx + 2, cy + 2, C3)
    elif loaded:
        # Soft tumbled clothes mound resting inside lower drum
        p.ellipse(cx - 1.0, cy + 2.2, 4.0, 2.2, C3, C2)
        p.ellipse(cx + 1.5, cy + 1.5, 2.6, 1.8, C2, C1)
        p.hline(cx - 3, cy + 1, 5, C3)
    else:
        # Empty drum subtle stainless ribs
        p.hline(cx - 3, cy + 2, 6, C0)

    # Crisp curved specular glass shine on upper-left of porthole!
    p.px(16, 22, C3); p.px(17, 21, C3); p.px(18, 21, C3); p.px(16, 23, C2)

    # Bottom utility plinth + rubber feet
    p.hline(4, 35, 34, C2)
    p.rect(5, 37, 4, 2, C0); p.rect(33, 37, 4, 2, C0)
    return p


def make_soap_stand():
    """Small wooden laundry stool holding an unmistakable sculpted detergent jug (22x30)."""
    p = Pix(22, 30, 0)
    p.rrect(2, 25, 18, 4, C2, None, r=1)
    # Little wooden shelf / side table
    p.rrect(2, 14, 18, 12, C2, C0, r=1)
    p.hline(3, 15, 16, C3)
    p.rect(4, 18, 14, 5, C1)  # lower cubby shelf with folded towel
    p.rrect(6, 19, 10, 3, C3, C2, r=1)
    p.rect(3, 26, 3, 2, C0); p.rect(16, 26, 3, 2, C0)

    # Shaped laundry detergent bottle with spout cap & hollow side handle!
    p.stamp(5, 2, [
        '...000....',
        '...030....',
        '..0121000.',
        '.033320.00',
        '0333320..0',
        '0321120.00',
        '032332000.',
        '03211220..',
        '03222210..',
        '02222110..',
        '.000000...',
    ])
    return p


def make_drying_rack(has_cloth=False):
    """Authentic Korean collapsible X-frame laundry drying rack (44x34) with parallel rods
    and softly draped shirt + socks when clean laundry is hung!"""
    W, H = 44, 34
    p = Pix(W, H, 0)
    # Floor shadow lines under X-legs
    p.hline(6, 31, 32, C2)
    # Angled metallic X-frame support legs (left & right ends)
    for i in range(13):
        # Left X
        p.px(5 + i // 2, 17 + i, C0); p.px(6 + i // 2, 17 + i, C2)
        p.px(11 - i // 2, 17 + i, C1)
        # Right X
        p.px(38 - i // 2, 17 + i, C0); p.px(37 - i // 2, 17 + i, C2)
        p.px(32 + i // 2, 17 + i, C1)
    # Outer horizontal frame rails (3/4 view top plane!)
    p.rrect(2, 8, 40, 11, None, C0, r=2)
    p.hline(4, 9, 36, C3)
    # 3 slim parallel drying rods
    for ry in (11, 13, 15):
        p.hline(4, ry, 36, C1)
        p.hline(4, ry - 1, 36, C3)

    if has_cloth:
        # Draped clean shirt with sleeves + tiny pair of hanging socks!
        p.stamp(7, 10, [
            '.000000000000.',
            '03333333333320',
            '03323333323320',
            '03323333323320',
            '03223333322310',
            '032.033330.210',
            '010.032230.00.',
            '....032230....',
            '....022120....',
            '....011110....',
            '.....0000.....',
        ])
        # Cute pair of hanging socks on right rod
        p.stamp(26, 11, [
            '0000..0000',
            '0330..0330',
            '0320..0320',
            '0220..0220',
            '02330.02330',
            '.0000..0000',
        ])
    return p


def make_umbrella_stand(has_umbrella=True):
    """Ceramic entryway umbrella stand (20x32) with recognizable J-handle folded umbrella!"""
    p = Pix(20, 32, 0)
    p.ellipse(9.5, 28.5, 6.8, 2.6, C2)
    # Sculpted cylindrical ceramic pot (rounded bottom & open rim)
    p.rrect(4, 14, 12, 15, C3, C0, r=2)
    p.vline(5, 16, 11, C3)
    p.vline(13, 16, 11, C2); p.vline(14, 16, 11, C1)
    # Decorative ceramic band
    p.hline(5, 19, 10, C1); p.hline(5, 20, 10, C2)
    # Recessed dark rim opening
    p.ellipse(9.5, 15.0, 4.8, 2.0, C0, C1)

    if has_umbrella:
        # Clean slim wooden J-hook handle + straight tapered furled umbrella with strap band!
        p.stamp(5, 1, [
            '...000....',
            '..03210...',
            '..020010..',
            '..00..00..',
            '.....020..',
            '.....020..',
            '....03210.',
            '....03210.',
            '...032110.',
            '...000000.',
            '...032110.',
            '...022110.',
            '....0110..',
            '....0110..',
        ])
    return p


def make_nightstand():
    """Cozy wooden bedside table + glowing fabric lampshade (22x36) for bedroom warmth!"""
    p = Pix(22, 36, 0)
    p.rrect(2, 31, 18, 4, C2, None, r=1)
    # Wooden nightstand cabinet
    p.rrect(2, 16, 18, 16, C2, C0, r=1)
    p.hline(3, 17, 16, C3)
    p.rrect(4, 20, 14, 5, C3, C1, r=1); p.hline(9, 22, 4, C0)
    p.rrect(4, 26, 14, 4, C1, C0, r=1); p.hline(6, 27, 10, C2)  # shelf book
    p.rect(3, 32, 3, 2, C0); p.rect(16, 32, 3, 2, C0)
    # Sculpted bedside table lamp with trapezoidal pleated shade!
    p.stamp(4, 2, [
        '....000000....',
        '...03333320...',
        '..0332332320..',
        '.033233323210.',
        '03332333232110',
        '02222222222110',
        '.000001100000.',
        '.....0310.....',
        '.....0310.....',
        '....032110....',
        '...03221110...',
        '...00000000...',
    ])
    return p


def make_plant():
    """Lush potted indoor Monstera / Ficus houseplant (22x32) for living room coziness!"""
    p = Pix(22, 32, 0)
    p.ellipse(10.5, 28.5, 7.0, 2.8, C2)
    # Terracotta planter pot (tapered bottom!)
    p.stamp(4, 18, [
        '.000000000000.',
        '03333333222210',
        '02222222111110',
        '.000000000000.',
        '.033222221110.',
        '.032222211110.',
        '..0322221110..',
        '..0222211110..',
        '..022211110...',
        '...0111110....',
        '....00000.....',
    ])
    # Sculpted layered botanical leaves (organic silhouettes, C3 highlights + C1 depth!)
    p.stamp(1, 1, [
        '.......0000.........',
        '......033210...000..',
        '..000.032210..03310.',
        '.03310022110.032210.',
        '03322100110.032110..',
        '0222111010.022110...',
        '.011110010021100....',
        '..000100101100..000.',
        '....03321010...03310',
        '..0033221010..032210',
        '.033221100100022110.',
        '.0221110..01111100..',
        '..00110...011000....',
        '.....00...010.......',
        '......010010........',
        '.......0110.........',
        '.......0110.........',
    ])
    return p


def make_shoe_rack():
    """Neat entryway wooden shoe shelf with a pair of Korean indoor slippers & sneakers (24x30)."""
    p = Pix(24, 30, 0)
    p.rrect(2, 25, 20, 4, C2, None, r=1)
    p.rrect(2, 8, 20, 18, C2, C0, r=1)
    p.hline(3, 9, 18, C3)
    # Upper shelf recess holding sneakers
    p.rect(4, 11, 16, 6, C1)
    p.stamp(5, 12, [
        '.000....000.',
        '03320..03320',
        '03220..03220',
        '00000..00000',
    ])
    # Lower shelf recess holding boots/slippers
    p.rect(4, 19, 16, 5, C1)
    p.stamp(6, 20, [
        '02320..02320',
        '02210..02210',
        '00000..00000',
    ])
    p.rect(3, 26, 3, 2, C0); p.rect(18, 26, 3, 2, C0)
    return p


def make_slippers():
    """Cute pair of Korean indoor floor slippers beside the bed (14x10)."""
    p = Pix(14, 10, 0)
    p.stamp(0, 0, [
        '.0000....0000.',
        '033320..033320',
        '032210..032210',
        '011110..011110',
        '023320..023320',
        '023310..023310',
        '022210..022210',
        '.0110....0110.',
        '..22......22..',
    ])
    return p


def make_rug(w=96, h=48):
    """Cozy woven fringed living room rug (96x48) with soft C2/C3 geometric weave (sprites pop cleanly!)."""
    p = Pix(w, h, 0)
    # Delicate fringe tassels on left & right edges
    for fy in range(3, h - 3, 3):
        p.hline(0, fy, 3, C1); p.px(0, fy, C2)
        p.hline(w - 3, fy, 3, C1); p.px(w - 1, fy, C2)
    # Soft woven border (C1 outer, C2 inner — NEVER heavy black slabs!)
    p.rrect(3, 1, w - 6, h - 2, C3, C1, r=1)
    p.rrect(6, 4, w - 12, h - 8, C3, C2, r=1)
    # Subtle woven diamond motif across inner rug
    for ry in range(7, h - 7):
        for rx in range(9, w - 9):
            d = (abs((rx - 9) % 12 - 6) + abs((ry - 7) % 10 - 5))
            if d == 4:
                p.px(rx, ry, C2)
    return p


def make_doormat():
    """Classic Pokemon-style fringed woven entryway doormat (44x20)."""
    p = Pix(44, 20, 0)
    p.rrect(2, 2, 40, 16, C2, C1, r=1)
    p.hline(4, 3, 36, C3)
    p.rrect(5, 5, 34, 10, C2, C1, r=1)
    # Woven stripe texture
    for x in range(7, 37, 4):
        p.vline(x, 6, 8, C3)
    # Fringed top & bottom edges
    for x in range(4, 40, 3):
        p.px(x, 1, C1); p.px(x, 18, C1)
    return p


# =============================================================================
# 4. EXPRESSIVE 20x26 GAME BOY RPG CHARACTERS (Player w/ Outfits + Minji!)
#    Directly inspired by GB Studio / Pokemon Crystal 4-shade chibi craft:
#    Sculpted rounded hair w/ C3 shine, readable eyes, distinct outfits & walk frames!
# =============================================================================

def make_char_sprite(kind='player', facing='down', step=0, top=None, bottom=None):
    """
    20x26 authentic Game Boy RPG chibi sprite (directly inspired by GB Studio & Pokemon Crystal!):
    - Lush rounded chibi head silhouette with bangs, C3 hair highlight & friendly readable eyes
    - Soft sloped shoulders & integrated sleeves (NEVER stiff detached stick arms!)
    - Distinct outfits:
        player: indoor tee, crisp collared button shirt, cozy diamond-knit sweater, dark jeans
        minji: wavy shoulder-length bob w/ hair clip, cream-trimmed cardigan & pleated skirt
    - Natural 3-pose stride animation (0=idle, 1=left stride, 2=right stride)
    """
    p = Pix(20, 26, 0)
    p.ellipse(9.5, 23.6, 5.4, 1.8, C2)  # soft oval foot shadow
    bob = 1 if step in (1, 2) else 0

    # --- 1. HEAD & HAIR (rows 1..13, fuller & rounder classic RPG chibi proportions!) ---
    if kind == 'minji':
        if facing == 'down':
            p.stamp(2, 1 + bob, [
                '.....000000.....',
                '...0012222100...',
                '..012332233210..',
                '.01222111122210.',
                '.01210333301210.',
                '0121030330301210',
                '0121030330301210',
                '0121033333301210',
                '0111003333001110',
                '.01110000001110.',
                '..000......000..',
            ])
            # Bright hair clip accent on right temple
            p.px(13, 4 + bob, C3); p.px(14, 4 + bob, C3)
        elif facing == 'up':
            p.stamp(2, 1 + bob, [
                '.....000000.....',
                '...0012222100...',
                '..012332233210..',
                '.01222222222210.',
                '0122122222212210',
                '0121112222111210',
                '0111211221121110',
                '0111221111221110',
                '.01111111111110.',
                '..000000000000..',
            ])
        else:  # right (mirrored cleanly for left — smooth rounded bob profile!)
            p.stamp(3, 1 + bob, [
                '....000000....',
                '..0012222100..',
                '.012332222110.',
                '.012211112210.',
                '0122103333300.',
                '012103333030..',
                '012103333030..',
                '011103333330..',
                '01110033330...',
                '.0000.0000....',
            ])
            p.px(11, 4 + bob, C3)
    else:
        if facing == 'down':
            p.stamp(2, 1 + bob, [
                '.....000000.....',
                '...0012222100...',
                '..012332233210..',
                '.01221122112210.',
                '.01103333330110.',
                '.01033033033010.',
                '..003303303300..',
                '..033333333330..',
                '...0033333300...',
                '.....000000.....',
            ])
        elif facing == 'up':
            p.stamp(2, 1 + bob, [
                '.....000000.....',
                '...0012222100...',
                '..012332233210..',
                '.01222222222210.',
                '.01212222221210.',
                '.01111222211110.',
                '..011111111110..',
                '..001111111100..',
                '....00000000....',
            ])
        else:  # right (mirrored cleanly for left — smooth rounded head profile!)
            p.stamp(3, 1 + bob, [
                '....000000....',
                '..0012222100..',
                '.012332222110.',
                '.012211112210.',
                '.012103333300.',
                '.01103333030..',
                '..0003333030..',
                '...003333330..',
                '....0033330...',
                '.....00000....',
            ])

    # --- 2. SOFT-SHOULDERED TORSO, INTEGRATED SLEEVES & LEGS (rows 10..24) ---
    if kind == 'minji':
        if facing in ('down', 'up'):
            # Integrated rounded-shoulder cardigan + pleated skirt
            p.stamp(3, 10 + bob, [
                '...00000000...',
                '..0222332220..',
                '.022123321220.',
                '.022123321220.',
                '.030022220030.',
                '..0.011110.0..',
                '...01211210...',
                '...01211210...',
                '...00000000...',
            ])
            if facing == 'up':
                # Solid back of cardigan (no front cream opening)
                p.rect(7, 11 + bob, 6, 4, C2); p.hline(7, 13 + bob, 6, C1)
            else:
                p.px(9, 12 + bob, C1); p.px(9, 14 + bob, C1)  # cardigan buttons
            # Cute cream socks & Mary-Jane shoes
            p.stamp(5, 19, [
                '.030..030.',
                '.030..030.',
                '.010..010.',
                '.000..000.',
            ])
        else:
            p.stamp(4, 10 + bob, [
                '...000000...',
                '..02222320..',
                '.022032230..',
                '.022032230..',
                '..0002220...',
                '..01211210..',
                '..01211210..',
                '..00000000..',
            ])
            p.stamp(6, 19, [
                '..030030..',
                '..030030..',
                '..010010..',
                '..000000..',
            ])
    else:
        # Player torso & legs reflect equipped clothes seamlessly!
        t = '1' if top == 'sweater' else ('3' if top == 'shirt' else '2')
        hi = '2' if top == 'sweater' else ('2' if top == 'shirt' else '3')
        b = '0' if bottom == 'jeans' else '1'
        bs = '1' if bottom == 'jeans' else '2'

        if facing in ('down', 'up'):
            # Sloped cozy shoulders + tucked sleeves (never floating sticks!)
            l_hand = 1 if step == 1 else 0
            r_hand = 1 if step == 2 else 0
            body_lines = [
                f'...00000000...',
                f'..0{t}{hi}{hi}{hi}{hi}{hi}{hi}{t}0..',
                f'.0{t}{t}{t}{t}{t}{t}{t}{t}{t}{t}0.',
                f'.0{t}{t}{t}{t}{t}{t}{t}{t}{t}{t}0.',
                f'.030{t}{t}{t}{t}{t}{t}030.',
                f'..00{hi}{hi}{hi}{hi}{hi}{hi}00..',
                f'...0{b}{bs}{b}{b}{bs}{b}0...',
            ]
            p.stamp(3, 10 + bob, body_lines)
            if top == 'shirt' and facing == 'down':
                # Crisp collar points & button line
                p.px(8, 11 + bob, C0); p.px(11, 11 + bob, C0)
                p.vline(9, 12 + bob, 4, C2); p.px(10, 12 + bob, C0); p.px(10, 14 + bob, C0)
            elif top == 'sweater':
                # Cozy Nordic/ribbed sweater flecks
                p.px(8, 13 + bob, C3); p.px(11, 13 + bob, C3)
            # Subtle hand stride motion
            if l_hand:
                p.px(4, 15 + bob, C3); p.px(4, 16 + bob, C0)
            if r_hand:
                p.px(15, 15 + bob, C3); p.px(15, 16 + bob, C0)

            # Rounded trousers + sneakers with crisp alternating walk stride!
            ly = 17 if step == 1 else 18
            ry = 17 if step == 2 else 18
            p.rect(6, ly, 3, 4, C0 if bottom == 'jeans' else C1)
            p.vline(6, ly, 4, C0); p.vline(8, ly, 4, C0)
            p.px(7, ly + 1, C1 if bottom == 'jeans' else C2)
            p.rect(6, ly + 3, 3, 2, C0); p.px(7, ly + 3, C3)  # shoe toe highlight!

            p.rect(11, ry, 3, 4, C0 if bottom == 'jeans' else C1)
            p.vline(11, ry, 4, C0); p.vline(13, ry, 4, C0)
            p.px(12, ry + 1, C1 if bottom == 'jeans' else C2)
            p.rect(11, ry + 3, 3, 2, C0); p.px(12, ry + 3, C3)
        else:
            # Side view (right — cleanly flipped for left)
            p.stamp(4, 10 + bob, [
                '...000000...',
                '..0' + t + hi + hi + hi + t + '0..',
                '..0' + t + t + t + t + t + '0..',
                '..0' + t + t + t + t + t + '0..',
                '..0' + t + t + t + t + t + '0..',
                '..0' + hi + hi + hi + hi + hi + '0..',
                '...0' + b + bs + b + b + '0...',
            ])
            # Swinging arm on side of torso
            ax = 9 + (2 if step == 1 else (-2 if step == 2 else 0))
            p.rect(ax, 12 + bob, 3, 4, C1 if top == 'sweater' else (C3 if top == 'shirt' else C2))
            p.vline(ax, 12 + bob, 4, C0); p.vline(ax + 2, 12 + bob, 4, C0)
            p.px(ax + 1, 15 + bob, C3); p.px(ax + 1, 16 + bob, C0)
            # Striding side legs + shoes
            leg_c = C0 if bottom == 'jeans' else C1
            if step == 0:
                p.rect(8, 17, 4, 5, leg_c); p.vline(8, 17, 5, C0); p.vline(11, 17, 5, C0)
                p.rect(8, 21, 5, 2, C0); p.px(10, 21, C3)
            else:
                dx = 2 if step == 1 else -2
                p.rect(8 + dx, 17, 3, 5, leg_c); p.rect(8 + dx, 21, 4, 2, C0); p.px(10 + dx, 21, C3)
                p.rect(9 - dx, 17, 3, 4, C0); p.rect(9 - dx, 20, 3, 2, C0)

    if facing == 'left':
        return p.flip_x()
    return p


def make_emote_bubble(kind='ask'):
    """Charming Pokemon-style speech bubble above Minji (14x14)."""
    p = Pix(14, 14, 0)
    p.rrect(1, 0, 12, 10, C3, C0, r=2)
    # Bubble pointer tail
    p.px(5, 10, C0); p.px(6, 10, C3); p.px(7, 10, C0)
    p.px(6, 11, C0)
    if kind == 'ask':
        # Crisp '!' exclamation mark
        p.rect(6, 2, 2, 4, C0)
        p.rect(6, 7, 2, 2, C0)
    else:
        # Happy heart / checkmark when ready to hand in!
        p.stamp(3, 2, [
            '.00.00.',
            '0120120',
            '0111110',
            '.01110.',
            '..010..',
            '...0...',
        ])
    return p


def make_carry_icon(item):
    """Crisp 12x12 held-item icon displayed right beside player's hand."""
    p = Pix(12, 12, 0)
    if item == 'umbrella':
        p.stamp(1, 0, [
            '...0000...',
            '.00332200.',
            '0332211110',
            '0000100000',
            '....01....',
            '....01....',
            '....01....',
            '....01....',
            '..0001....',
            '..000.....',
        ])
    elif item == 'egg':
        p.stamp(2, 1, [
            '..0000..',
            '.033320.',
            '03332210',
            '03322210',
            '03222110',
            '.021110.',
            '..0000..',
        ])
    elif item == 'kimchi':
        p.stamp(1, 1, [
            '.00000000.',
            '0333333220',
            '0000000000',
            '0211211210',
            '0121121120',
            '0112112110',
            '.00000000.',
        ])
    elif item in ('fried', 'bok'):
        p.stamp(0, 2, [
            '..00000000..',
            '.0333333320.',
            '033311333210',
            '033122132210',
            '02221122210.',
            '.000000000..',
        ])
    elif item == 'wetShirt':
        p.stamp(0, 1, [
            '..000..000..',
            '.0333003320.',
            '033233332210',
            '020.03320.00',
            '....03220...',
            '....02210...',
            '....00000...',
        ])
    return p


# =============================================================================
# 5. PACK ALL SPRITES INTO ATLAS + GENERATE 4x QA INSPECTION SHEET
# =============================================================================

def build_all():
    sprites = {}
    # Floor & Architectural Walls (24x24)
    sprites['floor_wood_0'] = make_floor_wood(0)
    sprites['floor_wood_1'] = make_floor_wood(1)
    sprites['floor_tile_0'] = make_floor_tile(0)
    sprites['floor_tile_1'] = make_floor_tile(1)
    sprites['floor_entry']  = make_floor_entry()
    sprites['wall_top']     = make_wall_top()
    sprites['wall_up_wood'] = make_wall_upper('wood')
    sprites['wall_lo_wood'] = make_wall_lower('wood')
    sprites['wall_up_tile'] = make_wall_upper('tile')
    sprites['wall_lo_tile'] = make_wall_lower('tile')
    sprites['wall_mid']     = make_wall_mid_cap()

    # Windows (1-tile & 2-tile x closed/open x weather x 2 anim frames!)
    for tw in (1, 2):
        for wth in ('rain', 'clear', 'chilly'):
            for op in (0, 1):
                for fr in (0, 1):
                    sprites[f'win_{tw}_{wth}_{op}_{fr}'] = make_window(tw, bool(op), wth, fr)

    sprites['front_door']   = make_front_door()
    sprites['wall_clock']   = make_wall_clock()
    sprites['wall_frame']   = make_wall_frame()
    sprites['kit_cabinet']  = make_kitchen_cabinet()

    # Sculpted Furniture
    sprites['bed']          = make_bed()
    sprites['robe_closed']  = make_wardrobe(False)
    sprites['robe_open']    = make_wardrobe(True)
    sprites['sofa']         = make_sofa()
    sprites['tv_off']       = make_tv(False, 0)
    sprites['tv_on_0']      = make_tv(True, 0)
    sprites['tv_on_1']      = make_tv(True, 1)
    sprites['fridge']       = make_fridge()
    sprites['sink']         = make_kitchen_sink()
    sprites['cooker']       = make_kitchen_counter_cooker()
    sprites['stove_off']    = make_stove(False, 0)
    sprites['stove_on_0']   = make_stove(True, 0)
    sprites['stove_on_1']   = make_stove(True, 1)
    sprites['stove_on_2']   = make_stove(True, 2)
    sprites['table_empty']  = make_dining_table(False)
    sprites['table_meal']   = make_dining_table(True)
    sprites['stool']        = make_stool()
    sprites['washer_empty'] = make_washer(False, False, 0)
    sprites['washer_load']  = make_washer(True, False, 0)
    for fr in range(4):
        sprites[f'washer_spin_{fr}'] = make_washer(True, True, fr)
    sprites['soap']         = make_soap_stand()
    sprites['rack_empty']   = make_drying_rack(False)
    sprites['rack_full']    = make_drying_rack(True)
    sprites['umb_full']     = make_umbrella_stand(True)
    sprites['umb_empty']    = make_umbrella_stand(False)
    sprites['nightstand']   = make_nightstand()
    sprites['plant']        = make_plant()
    sprites['shoe_rack']    = make_shoe_rack()
    sprites['slippers']     = make_slippers()
    sprites['rug']          = make_rug(96, 48)
    sprites['doormat']      = make_doormat()

    # Characters (Player across all outfits + Minji)
    for top in ('none', 'shirt', 'sweater'):
        for bot in ('none', 'jeans'):
            for f in ('down', 'up', 'left', 'right'):
                for st in (0, 1, 2):
                    sprites[f'p_{top}_{bot}_{f}_{st}'] = make_char_sprite(
                        'player', f, st, None if top == 'none' else top, None if bot == 'none' else bot
                    )
    for f in ('down', 'up', 'left', 'right'):
        sprites[f'minji_{f}_0'] = make_char_sprite('minji', f, 0)
        sprites[f'minji_{f}_1'] = make_char_sprite('minji', f, 1)

    sprites['emote_ask']    = make_emote_bubble('ask')
    sprites['emote_done']   = make_emote_bubble('done')
    for it in ('umbrella', 'egg', 'kimchi', 'fried', 'bok', 'wetShirt'):
        sprites[f'carry_{it}'] = make_carry_icon(it)

    # Shelf-pack sprites cleanly into a 512px-wide atlas PNG
    ATLAS_W = 512
    pad = 2
    cx, cy, row_h = pad, pad, 0
    manifest = {}
    items_ordered = sorted(sprites.items(), key=lambda kv: (-kv[1].h, kv[0]))
    for name, sp in items_ordered:
        if cx + sp.w + pad > ATLAS_W:
            cx = pad
            cy += row_h + pad
            row_h = 0
        manifest[name] = [cx, cy, sp.w, sp.h]
        cx += sp.w + pad
        row_h = max(row_h, sp.h)
    ATLAS_H = cy + row_h + pad

    atlas = Pix(ATLAS_W, ATLAS_H, 0)
    for name, (x, y, w, h) in manifest.items():
        atlas.paste(sprites[name], x, y)

    os.makedirs('art', exist_ok=True)
    os.makedirs('verify', exist_ok=True)
    write_png_rgba('art/dmg-atlas.png', atlas)
    with open('art/dmg-atlas.json', 'w') as f:
        json.dump({'w': ATLAS_W, 'h': ATLAS_H, 'ts': 24, 'sprites': manifest}, f, separators=(',', ':'))
    print(f'Atlas saved: art/dmg-atlas.png ({ATLAS_W}x{ATLAS_H}), {len(manifest)} sprites')

    # --- BUILD 4x ZOOMED QA CONTACT SHEET OF HERO FURNITURE, ROOM PREVIEW & CHARACTERS ---
    # 1. Showcase sheet with light C3 floor paper so we inspect EVERY silhouette & shading transition!
    qa_w, qa_h = 340, 260
    qa = Pix(qa_w, qa_h, C3)
    # Faint subtle grid backdrop on top section, wood floor mockup on bottom!
    hero_list = [
        ('bed', 6, 6),
        ('robe_closed', 56, 8),
        ('robe_open', 108, 8),
        ('sofa', 160, 14),
        ('tv_off', 214, 10),
        ('tv_on_0', 266, 10),
        ('fridge', 316, 4),

        ('sink', 6, 68),
        ('stove_on_0', 30, 68),
        ('cooker', 78, 68),
        ('table_meal', 108, 64),
        ('stool', 158, 78),
        ('washer_load', 182, 66),
        ('washer_spin_0', 228, 66),
        ('soap', 274, 72),
        ('rack_full', 296, 70),

        ('win_1_rain_0_0', 6, 118),
        ('win_2_clear_0_0', 36, 118),
        ('front_door', 90, 116),
        ('nightstand', 144, 122),
        ('plant', 172, 124),
        ('umb_full', 200, 124),
        ('shoe_rack', 226, 126),
        ('slippers', 256, 138),
        ('wall_clock', 276, 126),
        ('wall_frame', 298, 124),
        ('kit_cabinet', 286, 146),
    ]
    for name, x, y in hero_list:
        qa.paste(sprites[name], x, y)

    # Row 4: Characters strip (you in indoor / shirt / sweater+jeans across directions + Minji!)
    chars = [
        'p_none_none_down_0', 'p_shirt_jeans_down_1', 'p_sweater_jeans_down_2',
        'p_sweater_jeans_right_1', 'p_sweater_jeans_left_1', 'p_sweater_jeans_up_0',
        'minji_down_0', 'minji_down_1', 'minji_left_0', 'minji_right_0',
    ]
    for i, cname in enumerate(chars):
        qa.paste(sprites[cname], 8 + i * 24, 174)
    qa.paste(sprites['emote_ask'], 154, 160)
    qa.paste(sprites['emote_done'], 178, 160)

    # Mini live-assembled room strip at bottom (bedroom wall + wardrobe + window + nightstand + bed + floor!)
    rx, ry = 8, 206
    for c in range(13):
        qa.paste(sprites['wall_up_wood'], rx + c * 24, ry - 4)
        qa.paste(sprites['wall_lo_wood'], rx + c * 24, ry + 20)
        qa.paste(sprites['floor_wood_0' if c % 2 == 0 else 'floor_wood_1'], rx + c * 24, ry + 44)
    qa.paste(sprites['wall_frame'], rx + 26, ry + 2)
    qa.paste(sprites['win_2_rain_0_0'], rx + 120, ry + 2)
    qa.paste(sprites['wall_clock'], rx + 216, ry + 4)
    qa.paste(sprites['robe_closed'], rx + 4, ry + 12)
    qa.paste(sprites['nightstand'], rx + 54, ry + 20)
    qa.paste(sprites['bed'], rx + 78, ry + 12)
    qa.paste(sprites['sofa'], rx + 146, ry + 24)
    qa.paste(sprites['plant'], rx + 200, ry + 26)
    qa.paste(sprites['tv_on_0'], rx + 230, ry + 18)

    # Upscale 3x nearest-neighbor for razor-sharp visual inspection
    scale = 3
    out_w, out_h = qa_w * scale, qa_h * scale
    raw = bytearray()
    for y in range(qa_h):
        row_bytes = bytearray()
        for x in range(qa_w):
            row_bytes.extend(IDX_RGBA[qa.g[y][x]] * scale)
        for _ in range(scale):
            raw.append(0)
            raw.extend(row_bytes)
    write_png_rgba('verify/atlas-inspect.png', raw, out_w, out_h)
    print(f'QA sheet saved: verify/atlas-inspect.png ({out_w}x{out_h})')

if __name__ == '__main__':
    build_all()
