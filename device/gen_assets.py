#!/usr/bin/env python3
"""Pictures and glyphs for the head unit's Wide View renderer -> wideview_assets.h (generated; do not edit).

    python3 device/gen_assets.py [out.h]      (needs fonts/ from tools/fetch_fonts.sh and Pillow)

Everything is a 2-bit coverage mask (0..3), rows packed 4 pixels a byte, high bits first. The head unit only blends masks
in a colour: no font engine, no floating point there. Shapes are drawn 4x and reduced (smooth edges); text is drawn at its real
size with the font's hinting and its edge ramp steepened (sharp), as the PC renderer does (renderer/hudrender.py).
"""
import json
import math
import os
import sys

from PIL import Image, ImageFilter, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
sys.path.insert(0, os.path.join(ROOT, 'renderer'))
import hudrender as R  # noqa: E402

K = 4
TXT, NUM = R.TXT, R.NUM

# ---------------------------------------------------------------- character sets and sizes
HANGUL = [bytes([a, b]).decode('euc-kr') for a in range(0xB0, 0xC9) for b in range(0xA1, 0xFF)]  # KS X 1001: 2350
ASCII = [chr(c) for c in range(0x20, 0x7F)]
EXTRA = ['…', '·', '→', '‧']
NAME_SIZES = (18, 16, 14, 12)          # names: fit order (Latin at every size)
HANGUL_SIZES = (16, 12)                # Hangul only at these (0.1.0-beta.8: the library's size); 18 -> 16, 14 -> 12 (wideview.h glyph)
UNIT_SIZES = (15, 14, 12, 10, 9)       # units and small Latin only
NUM_SIZES = (26, 24, 17, 15, 14, 11)   # digits (ExtraBold)
GEAR_SIZES = (52, 44)                  # the gear's letter alone, and the gear's number beside S / M (beta.35)
LABELS = [  # fixed texts drawn whole: (id, text, size)
    ('ETA', '도착시간', 13), ('REM', '남은거리', 13),  # 13 (beta.40, the user: easier to read; were 12)
    ('SECAVG', '구간 평균', 9), ('SECREM', '남은', 10),
    ('ARRIVED', '목적지에 도착합니다', 16), ('KMH', 'km/h', 9),
]


def sharp(v, hard):
    lo, hi = (80, 150) if hard else (60, 170)
    return 0 if v < lo else 255 if v > hi else (v - lo) * 255 // (hi - lo)


def q2(v):  # 0..255 -> 0..3
    return 0 if v < 43 else 1 if v < 128 else 2 if v < 213 else 3


def pack(levels, w, h):
    out = bytearray()
    for y in range(h):
        row = levels[y * w:(y + 1) * w]
        for x in range(0, w, 4):
            b = 0
            for k in range(4):
                b = (b << 2) | (row[x + k] if x + k < w else 0)
            out.append(b)
    return bytes(out)


def glyph(font_path, size, ch, hard):
    f = ImageFont.truetype(font_path, size, layout_engine=ImageFont.Layout.BASIC)
    adv = f.getlength(ch)
    box = f.getbbox(ch, anchor='ls')  # relative to the baseline origin
    if not box or box[2] <= box[0] or box[3] <= box[1]:
        return dict(w=0, h=0, bx=0, by=0, adv=int(round(adv)), lv=[])
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    m = Image.new('L', (w, h))
    ImageDraw.Draw(m).text((-x0, -y0), ch, font=f, fill=255, anchor='ls')
    lv = [q2(sharp(v, hard)) for v in m.getdata()]
    return dict(w=w, h=h, bx=x0, by=y0, adv=int(round(adv)), lv=lv)


# ---------------------------------------------------------------- shapes (drawn 4x, reduced)
def shape(w, h, draw):
    big = Image.new('L', (w * K, h * K))
    d = ImageDraw.Draw(big)
    draw(d)
    m = big.resize((w, h), Image.LANCZOS)
    return [q2(v) for v in m.getdata()]


def arrow_mask(kind, w, h, small):
    def dr(d):
        R.draw_turn(_Shim(d), kind, 0, 0, w, h, small, 255)
    return shape(w, h, dr)


class _Shim:  # hudrender draws with RGB colours on an RGB canvas; here 255 on an L canvas
    def __init__(self, d):
        self.d = d

    def polygon(self, pts, fill=None):
        self.d.polygon(pts, fill=255)

    def line(self, pts, fill=None, width=1):
        self.d.line(pts, fill=255, width=width)

    def ellipse(self, box, fill=None):
        self.d.ellipse(box, fill=fill[0] if isinstance(fill, tuple) else 255)  # black cuts, the dim ring stays dim

    def rectangle(self, box, fill=None):
        self.d.rectangle(box, fill=255)


def lane_mask(dirs, lw, lh):
    def dr(d):
        s = _Shim(d)
        for pts, w, head, hl in R.lane_paths(dirs, lw / 2, lw, 0, lh):
            R.arrow(s, pts, w, head, hl, 255)
    return shape(lw, lh, dr)


def note_mask(w, h):
    """a music note for the song line: head, stem, flag."""
    def dr(d):
        d.ellipse([1 * K, 13 * K, 10 * K, 20 * K], fill=255)
        d.rectangle([7.5 * K, 2 * K, 10 * K, 17 * K], fill=255)
        d.polygon([(7.5 * K, 2 * K), (16 * K, 6 * K), (16 * K, 10 * K), (10 * K, 7 * K)], fill=255)
    return shape(w, h, dr)


def seat_mask(w, h):
    """a car seat from the side, facing left: the headrest, the backrest leaning back, the cushion (the climate row)."""
    def dr(d):
        d.rounded_rectangle([7.5 * K, 0 * K, 12 * K, 3.2 * K], radius=1.2 * K, fill=255)  # headrest
        d.polygon([(6.5 * K, 4 * K), (11.5 * K, 4 * K), (13.5 * K, 12.5 * K), (8.5 * K, 12.5 * K)], fill=255)  # backrest
        d.rounded_rectangle([0.5 * K, 11 * K, 13.5 * K, 15.5 * K], radius=2 * K, fill=255)  # cushion
    return shape(w, h, dr)


def wheel_mask(w, h):
    """a steering wheel: the rim and a three-spoke hub (the climate row)."""
    def dr(d):
        d.ellipse([0.5 * K, 0.5 * K, 17.5 * K, 17.5 * K], fill=255)
        d.ellipse([2.6 * K, 2.6 * K, 15.4 * K, 15.4 * K], fill=0)
        d.ellipse([6.5 * K, 7 * K, 11.5 * K, 12 * K], fill=255)  # the hub
        d.rectangle([2 * K, 8.4 * K, 16 * K, 10.4 * K], fill=255)  # the side spokes
        d.rectangle([8 * K, 10 * K, 10 * K, 16 * K], fill=255)  # the lower spoke
    return shape(w, h, dr)


def player_mask(w, h):
    """the music player for the song row (0.2.0-beta.13, the user's drawing device/art/icons/ipod-src.png, redrawn in 1 px lines on
    the pixel grid at this size, where a scaled-down copy turns to a blur): the body, the screen with the cover and two text lines,
    the wheel and its button."""
    big = Image.new('L', (w * K, h * K))
    d = ImageDraw.Draw(big)

    def px(x0, y0, x1, y1):  # whole pixels x0..x1, y0..y1 (inclusive), filled
        d.rectangle([x0 * K, y0 * K, (x1 + 1) * K - 1, (y1 + 1) * K - 1], fill=255)
    d.rounded_rectangle([0, 0, w * K - 1, h * K - 1], radius=3 * K, outline=255, width=K)  # the body
    sy = round(0.4 * h)
    px(2, 2, w - 3, 2), px(2, sy, w - 3, sy), px(2, 2, 2, sy), px(w - 3, 2, w - 3, sy)  # the screen's frame
    px(4, 4, 6, 6)  # the cover
    px(8, 4, w - 5, 4), px(8, 6, w - 6, 6)  # title, artist
    cx, cy, r = w * K / 2, (0.69 * h) * K, 4.6 * K
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=K)  # the wheel
    r2 = 1.5 * K
    d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], fill=255)  # its button
    m = big.resize((w, h), Image.BOX)
    return [q2(min(255, v * 4 // 3)) for v in m.getdata()]


def player_big(h):
    """the same player at h px (no route, the song in the middle without cover art): the drawing scaled down, its lines thickened
    first so they keep about one pixel."""
    im = Image.open(os.path.join(HERE, 'art', 'icons', 'ipod.png')).convert('L')  # white lines on black, cropped
    w = round(im.width * h / im.height)
    s = im.filter(ImageFilter.MaxFilter(15)).resize((w, h), Image.BOX)
    return [q2(min(255, v * 3)) for v in s.getdata()], w


CARS = ['f56', 'f55', 'f57', 'f54', 'f60']  # MINI 3-door, 5-door, convertible, Clubman, Countryman (device/art/cars, the user's line art)
CAR_H = 44


def car_height(name):
    """beta.19: the line art as tall as the model's colour picture (device/gen_cars.py: one scale for the five models), so a model has
    one size whether drawn in lines or in a paint; CAR_H without the colour table."""
    try:
        with open(os.path.join(HERE, 'art', 'cars_color', 'colors.json'), encoding='utf-8') as f:
            return json.load(f)[name]['h']
    except (OSError, KeyError, ValueError):
        return CAR_H


def car_mask(name):
    """the side view line art at the model's height: dark lines turned light, box-averaged down, brightened (thin lines stay visible)."""
    im = Image.open(os.path.join(HERE, 'art', 'cars', name + '.png')).convert('L')
    ch = car_height(name)
    w = round(im.width * ch / im.height)
    s = Image.eval(im, lambda v: 255 - v).resize((w, ch), Image.BOX)
    return [q2(min(255, v * 2)) for v in s.getdata()], w


def ring_mask(r, filled):
    n = 2 * r

    def dr(d):
        d.ellipse([0, 0, n * K - 1, n * K - 1], fill=255)
        if not filled:
            ri = r - 3.5
            d.ellipse([(r - ri) * K, (r - ri) * K, (r + ri) * K, (r + ri) * K], fill=0)
    return shape(n, n, dr)


def label_mask(text, size):
    f = ImageFont.truetype(TXT, size, layout_engine=ImageFont.Layout.BASIC)
    x0, y0, x1, y1 = f.getbbox(text, anchor='ls')
    w, h = x1 - x0, y1 - y0
    m = Image.new('L', (w, h))
    ImageDraw.Draw(m).text((-x0, -y0), text, font=f, fill=255, anchor='ls')
    return dict(w=w, h=h, bx=x0, by=y0, lv=[q2(sharp(v, False)) for v in m.getdata()])


# 0.2.0-beta.42 (the user 12/17): the driving mode's word at the divider's right end, in a script that joins the line (Yellowtail
# 17 px, lower case so the letters join); 'lead' = the first lit column at the baseline, where the line runs into the word
MODE_WORDS = [('MID', 'mid'), ('GREEN', 'green'), ('SPORT', 'sports')]
SCRIPT = os.path.join(ROOT, 'fonts', 'Yellowtail-Regular.woff')


def script_mask(text, size=17, k=4):
    f = ImageFont.truetype(SCRIPT, size * k)
    x0, y0, x1, y1 = f.getbbox(text, anchor='ls')
    pad = 2 * k
    big = Image.new('L', (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad))
    ImageDraw.Draw(big).text((pad - x0, pad - y0), text, font=f, fill=255, anchor='ls')
    w, h = big.width // k, big.height // k
    m = big.resize((w, h), Image.LANCZOS)
    bx, by = (x0 - pad) // k, (y0 - pad) // k  # the mask's corner from the left end of the baseline
    lv = [q2(sharp(v, False)) for v in m.getdata()]
    xs = [x for x in range(w) for y in range(h) if lv[y * w + x] and y + by <= 1]  # lit at or above the baseline
    # trim empty columns / rows
    cols = [x for x in range(w) if any(lv[y * w + x] for y in range(h))]
    rows = [y for y in range(h) if any(lv[y * w + x] for x in range(w))]
    cx0, cx1, cy0, cy1 = cols[0], cols[-1] + 1, rows[0], rows[-1] + 1
    lv = [lv[y * w + x] for y in range(cy0, cy1) for x in range(cx0, cx1)]
    base = [x - cx0 for x in range(cx0, cx1) for y in range(cy0, cy1) if lv[(y - cy0) * (cx1 - cx0) + (x - cx0)] and -3 <= y + by <= 0]
    return dict(w=cx1 - cx0, h=cy1 - cy0, bx=bx + cx0, by=by + cy0, lv=lv, lead=min(base) if base else 0)


KINDS = ['straight', 'left', 'right', 'slight_left', 'slight_right', 'uturn', 'arrive'] + ['rb%d' % a for a in R.RB_EXITS] + \
    ['exitarrow_left', 'exitarrow_right', 'exitroad_left', 'exitroad_right'] + \
    ['fork_left', 'fork_right']  # an exit: white arrow + grey road, two masks; 1.1.26 a fork (keep left / right): the stem jogs over


def kname(k):
    return k.upper().replace('-', 'M')
LANE_DIRS = [('left',), ('straight',), ('right',), ('left', 'straight'), ('straight', 'right'), ('left', 'right'),
             ('left', 'straight', 'right'), ('uturn',), ('uturn', 'left'), ('uturn', 'straight'),
             ('uturn', 'left', 'straight')]
LANE_X0, LANE_X1, LANE_Y0, LANE_Y1 = 158, 246, 8, 46
LANE_FREE_X0 = 56
LANE_CAM_X0 = 100
LANE_ROW_W, LANE_ROW_H = 20, 24  # 1.0.29: the lanes in the next-turn row (y 90..114)
LANE_ROW_W2 = 16                  # 1.0.32: 7 and 8 lanes there


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'wideview_assets.h')
    # slight turns for the PC renderer's turn_path: reuse 'right'/'left' with a shorter bend
    R.turn_path = _turn_path_ext(R.turn_path)
    data = bytearray()
    lines = []

    def add(levels, w, h):
        off = len(data)
        data.extend(pack(levels, w, h))
        return off

    # fonts
    fonts = []  # (name, path, size, chars, hard)
    for s in NAME_SIZES:
        fonts.append(('T%d' % s, TXT, s, ASCII + EXTRA + (HANGUL if s in HANGUL_SIZES else []), False))
    for s in UNIT_SIZES:
        if s not in NAME_SIZES:
            fonts.append(('T%d' % s, TXT, s, ASCII + EXTRA, False))
    for s in NUM_SIZES:
        fonts.append(('N%d' % s, NUM, s, [c for c in '0123456789.:,- °'] + (list('SMD') if s == 17 else []), True))
    for s in GEAR_SIZES:  # 0.2.0-beta.35: the gear's box (wideview.h gearBox): the letters and the gear's number
        fonts.append(('N%d' % s, NUM, s, list('PRNDSM0123456789-.'), True))  # 1.0.11: '-' for the shift gauge's "----"
    font_rows = []
    for name, path, size, chars, hard in fonts:
        gl = []
        for ch in sorted(set(chars), key=ord):
            g = glyph(path, size, ch, hard)
            off = add(g['lv'], g['w'], g['h']) if g['w'] else 0
            gl.append((ord(ch), g['w'], g['h'], g['bx'], g['by'], g['adv'], off))
        lines.append('static const WvGlyph kWvG_%s[] = {' % name)
        for cp, w, h, bx, by, adv, off in gl:
            assert cp < 0x10000 and off < 1 << 24
            lines.append('  {0x%x, %d, %d, %d, %d, %d, %d, %d},' % (cp, w, h, bx, by, adv, off >> 16, off & 0xffff))
        lines.append('};')
        font_rows.append((name, size, len(gl)))
    lines.append('static const WvFont kWvFonts[] = {')
    for name, size, n in font_rows:
        lines.append('  {%d, %d, %d, kWvG_%s},' % (1 if name[0] == 'N' else 0, size, n, name))
    lines.append('};')
    lines.append('const unsigned kWvFontN = %d;' % len(font_rows))

    # masks
    masks = []

    def mask(mid, levels, w, h, bx=0, by=0):
        masks.append((mid, w, h, bx, by, add(levels, w, h)))

    for i, k in enumerate(KINDS):
        mask('BIG_%s' % kname(k), arrow_mask(k, 46, 72, False), 46, 72)
        mask('CAM_%s' % kname(k), arrow_mask(k, 44, 52, False), 44, 52)
        mask('SMALL_%s' % kname(k), arrow_mask(k, 18, 22, True), 18, 22)
    lh = LANE_Y1 - LANE_Y0
    for n in range(1, 9):
        lw = int((LANE_X1 - LANE_X0) / n)
        for dirs in LANE_DIRS:
            mask('LANE%d_%s' % (n, '_'.join(d[0].upper() for d in dirs)), lane_mask(dirs, lw, lh), lw, lh)
    for n in range(4, 9):  # a camera and 4 lanes or more (its distance under the sign): the row from x LANE_CAM_X0, next to the sign
        lw = int((LANE_X1 - LANE_CAM_X0) / n)
        for dirs in LANE_DIRS:
            mask('LANEC%d_%s' % (n, '_'.join(d[0].upper() for d in dirs)), lane_mask(dirs, lw, lh), lw, lh)
    for n in range(5, 9):  # no camera, 5 lanes and more: the row from x LANE_FREE_X0, right next to the arrow
        lw = int((LANE_X1 - LANE_FREE_X0) / n)
        for dirs in LANE_DIRS:
            mask('LANEF%d_%s' % (n, '_'.join(d[0].upper() for d in dirs)), lane_mask(dirs, lw, lh), lw, lh)
    for dirs in LANE_DIRS:  # 1.0.29: a section's lanes in the next-turn row (under the divider), one size for every count
        mask('LANES_%s' % '_'.join(d[0].upper() for d in dirs), lane_mask(dirs, LANE_ROW_W, LANE_ROW_H), LANE_ROW_W, LANE_ROW_H)
    for dirs in LANE_DIRS:  # 1.0.32: the same row, 7 and 8 lanes (narrower, next to the cluster's own speed)
        mask('LANET_%s' % '_'.join(d[0].upper() for d in dirs), lane_mask(dirs, LANE_ROW_W2, LANE_ROW_H), LANE_ROW_W2, LANE_ROW_H)
    mask('NOTE', note_mask(18, 22), 18, 22)
    mask('PLAYER', player_mask(14, 24), 14, 24)  # the song row (0.2.0-beta.13)
    lv, w = player_big(48)
    mask('PLAYER_L', lv, w, 48)  # the song in the middle, no cover art
    mask('SEAT', seat_mask(14, 18), 14, 18)  # the climate row (0.2.0-beta.4): seat heating
    mask('WHEEL', wheel_mask(18, 18), 18, 18)  # and steering wheel heating
    for c in CARS:
        lv, w = car_mask(c)
        mask('CAR_%s' % c.upper(), lv, w, car_height(c))
    mask('RING', ring_mask(13, False), 26, 26)
    mask('DISC', ring_mask(13, True), 26, 26)

    def inner(d):  # the sign's white face: radius 9.5 inside the 13 px disc (hudrender.camera_sign)
        d.ellipse([0.5 * K, 0.5 * K, 19.5 * K, 19.5 * K], fill=255)
    mask('FACE', shape(20, 20, inner), 20, 20)
    for sid, r in (('L', 25), ('M', 21), ('S', 18)):  # 1.0.32: S, the 36 px sign (a camera with fewer than 4 lanes)  # the centred camera (no route, nothing in the middle): the same sign, larger
        mask('DISC_' + sid, ring_mask(r, True), 2 * r, 2 * r)
        fr = 9.5 * r / 13.0  # the face keeps the small sign's proportion
        fw = 2 * int(fr + 1)

        def face(d, fr=fr, fw=fw):
            o = fw / 2.0 - fr
            d.ellipse([o * K, o * K, (o + 2 * fr) * K, (o + 2 * fr) * K], fill=255)
        mask('FACE_' + sid, shape(fw, fw, face), fw, fw)
    for lid, text, size in LABELS:
        lm = label_mask(text, size)
        mask('L_' + lid, lm['lv'], lm['w'], lm['h'], lm['bx'], lm['by'])
    leads = []
    for mid, text in MODE_WORDS:
        sm = script_mask(text)
        mask('MODE_' + mid, sm['lv'], sm['w'], sm['h'], sm['bx'], sm['by'])
        leads.append(sm['lead'] + sm['bx'])
    lines.append('static const signed char kWvModeLead[3] = {%s};  // MID GREEN SPORT: where the line meets the word (from x)' % ', '.join(map(str, leads)))
    # the ring's centre of each roundabout arrow (hudrender.ring_centre), for the exit number written in the ring
    for sid, (w, h) in (('BIG', (46, 72)), ('CAM', (44, 52))):
        c = [R.ring_centre(a, 0, 0, w, h, False) for a in R.RB_EXITS]
        lines.append('static const signed char kWvRb%sX[8] = {%s};' % (sid.title(), ', '.join(str(int(round(x))) for x, _ in c)))
        lines.append('static const signed char kWvRb%sY = %d;' % (sid.title(), int(round(c[0][1]))))
    lines.append('enum WvMaskId {')
    for i, m in enumerate(masks):
        lines.append('  kWv_%s = %d,' % (m[0], i))
    lines.append('  kWvMaskN = %d' % len(masks))
    lines.append('};')
    lines.append('static const WvMask kWvMasks[] = {')
    for mid, w, h, bx, by, off in masks:
        lines.append('  {%d, %d, %d, %d, %d},  // %s' % (w, h, bx, by, off, mid))
    lines.append('};')

    head = ['// Generated by device/gen_assets.py (CarPlay HUD Wide View). Do not edit.',
            '// Glyphs: Pretendard (SIL Open Font License 1.1), rendered. Shapes: our own.',
            '#pragma once',
            'struct WvGlyph { unsigned short cp; unsigned char w, h; signed char bx, by; unsigned char adv, offHi; unsigned short offLo; };  // 10 bytes',
            'struct WvFont { unsigned char num, size; unsigned short n; const WvGlyph *g; };',
            'struct WvMask { unsigned short w, h; short bx, by; unsigned off; };',
            'static const unsigned char kWvData[%d] = {' % len(data)]
    body = []
    for i in range(0, len(data), 32):
        body.append('  ' + ','.join(str(b) for b in data[i:i + 32]) + ',')
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(head + body + ['};'] + lines) + '\n')
    print('%s: %d bytes of masks, %d fonts, %d masks' % (os.path.relpath(out), len(data), len(font_rows), len(masks)))


def _turn_path_ext(orig):
    def tp(kind, x, y, w, h):
        if kind in ('fork_left', 'fork_right'):  # 1.1.26 (the user: the old release's fork arrow): up, a jog to the side, up again
            dx = 1 if kind == 'fork_right' else -1
            x0 = x + w * (0.34 if dx > 0 else 0.66)
            x1 = x0 + dx * w * 0.32
            return R.rpath([(x0, y + h), (x0, y + h * 0.66), (x1, y + h * 0.40), (x1, y)], w * 0.22)
        if kind in ('slight_left', 'slight_right'):
            dx = 1 if kind == 'slight_right' else -1
            cx = x + w * (0.38 if dx > 0 else 0.62)
            return R.rpath([(cx, y + h), (cx, y + h * 0.5), (cx + dx * w * 0.5, y + h * 0.06)], w * 0.25)
        return orig(kind, x, y, w, h)
    return tp


if __name__ == '__main__':
    main()
