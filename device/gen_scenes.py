#!/usr/bin/env python3
"""The junction pictures for tunnels, underpasses, overpasses and toll gates (the user's drawings, 12/27) -> device/wvscene.h
(generated; do not edit).

    python3 device/gen_scenes.py      (Pillow)

Each picture: the road scene in colour (one u16 a pixel in the HUD's 0x8000 | r5 g5 b5, 0 = nothing) and the arrow apart as a 2-bit
mask (wideview.h draws it white, or green near the turn, and puts the distance-coloured glow round it as for every arrow). The big
picture is 46 x 72 (the arrow's place, kTopX, 8), the smaller one (a camera, a section, 5 lanes and more) the same drawing 33 x 52.
진입: into it, straight up the lane's middle; 옆길: the side road beside it, to the right (the left one is the mirror image).
Drawn 8x and box-reduced. tools/wideview-sim shows them (wv20_wasm.cpp).
"""
import os
import math
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, Z = 46, 72, 8
EDGE, LANE = (185, 188, 194), (215, 215, 215)
GLOW = (60, 150, 255)


def P(x, y):
    return (x * Z, y * Z)


def spline(pts, n=24):
    ext = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        nn = max(n, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) * 6))   # dense enough on long straight parts (no scalloped edge)
        for k in range(nn):
            t = k / nn
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    out.append(pts[-1])
    return out


def shade(img, poly, top, bottom, y0, y1):
    """fill poly with a vertical gradient: colour top at y0 .. bottom at y1"""
    m = Image.new('L', img.size)
    ImageDraw.Draw(m).polygon([P(*p) for p in poly], fill=255)
    g = Image.new('RGB', img.size)
    gd = ImageDraw.Draw(g)
    for yy in range(img.size[1]):
        t = min(1, max(0, (yy / Z - y0) / max(1e-6, y1 - y0)))
        gd.line([(0, yy), (img.size[0], yy)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    img.paste(g, (0, 0), m)


def pline(d, pts, col=EDGE, w=1.4):
    dense = spline(pts) if len(pts) > 2 else pts
    for a, b in zip(dense, dense[1:]):
        d.line([P(*a), P(*b)], fill=col, width=int(w * Z))
    r = w * Z / 2
    for x, y in (dense[0], dense[-1]):
        d.ellipse([x * Z - r, y * Z - r, x * Z + r, y * Z + r], fill=col)


def dashed(d, xb, yb, xt, yt, col=LANE):
    """a lane line from (xb, yb) to (xt, yt): its dashes as thin quads exactly on that straight line (12/27, the user: the dashes
    stepped sideways where a line width rounded), shorter and narrower further on"""
    L = math.hypot(xt - xb, yt - yb)
    ux, uy = (xt - xb) / L, (yt - yb) / L
    nx, ny = -uy, ux
    t = 0.5
    while t < L - 0.5:
        f = t / L
        h = 2.0 + 4.2 * (1 - f)
        t1 = min(L, t + h)
        w0, w1 = (1.3 - 0.55 * f) / 2, (1.3 - 0.55 * (t1 / L)) / 2
        x0, y0 = xb + ux * t, yb + uy * t
        x1, y1 = xb + ux * t1, yb + uy * t1
        d.polygon([P(x0 - nx * w0, y0 - ny * w0), P(x0 + nx * w0, y0 + ny * w0), P(x1 + nx * w1, y1 + ny * w1), P(x1 - nx * w1, y1 - ny * w1)],
                  fill=col)
        t = t1 + 1.6 + 2.2 * (1 - f)


_ARROW = []  # the arrow's coverage of the picture being drawn (the generator keeps it apart from the scene)


def arrow(img, pts, w=5.6, col=(255, 255, 255)):
    m = Image.new('L', img.size)
    d = ImageDraw.Draw(m)
    dense = spline(pts)
    x2, y2 = dense[-1]
    hl, hw = w * 1.45, w * 1.35
    k = len(dense) - 1
    while k > 0 and math.hypot(dense[k][0] - x2, dense[k][1] - y2) < hl:
        k -= 1
    r = w * Z / 2
    for (x, y) in dense[:k + 1]:
        d.ellipse([x * Z - r, y * Z - r, x * Z + r, y * Z + r], fill=255)
    x1, y1 = dense[max(k - 4, 0)]
    L = math.hypot(x2 - x1, y2 - y1) or 1
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    bx, by = x2 - ux * hl, y2 - uy * hl
    d.polygon([P(bx - uy * hw, by + ux * hw), P(x2, y2), P(bx + uy * hw, by - ux * hw)], fill=255)
    sh = m.filter(ImageFilter.MaxFilter(Z + 1)).filter(ImageFilter.GaussianBlur(Z * 0.6))   # a dark rim: the arrow stands off the road
    img.paste(Image.new('RGB', img.size, (0, 0, 0)), (0, 0), sh)
    _ARROW.append(m)  # the arrow itself and its glow: wideview.h


def new():
    im = Image.new('RGB', (W * Z, H * Z), (0, 0, 0))
    return im, ImageDraw.Draw(im)


ROAD_FAR, ROAD_NEAR = (24, 25, 28), (58, 60, 66)


def mouth_glow(img, box):
    """light far inside a mouth: a soft warm glow at its back"""
    m = Image.new('L', img.size)
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, y0 + (y1 - y0) * 0.62
    ImageDraw.Draw(m).ellipse([P(cx - (x1 - x0) * 0.22, cy - 2.2), P(cx + (x1 - x0) * 0.22, cy + 2.2)], fill=180)
    m = m.filter(ImageFilter.GaussianBlur(Z * 1.6))
    img.paste(Image.new('RGB', img.size, (255, 196, 120)), (0, 0), m)


def tunnel_face(img, d, cx, top, w, foot, face_w):
    """a tunnel portal: the concrete face with its arched mouth, the arch's ring lit, a dark mouth with light inside.
    12/27 (the user: trim what sticks out beside the road): the face only as wide as the arch and its ring"""
    face_w = w + 4.4
    r = w / 2
    fx0, fx1 = cx - face_w / 2, cx + face_w / 2
    shade(img, [(fx0, top - 3), (fx1, top - 3), (fx1, foot), (fx0, foot)], (128, 128, 132), (92, 92, 96), top - 3, foot)
    d.line([P(fx0, top - 3), P(fx1, top - 3)], fill=(170, 170, 174), width=int(1.0 * Z))      # the face's top edge
    ring = Image.new('L', img.size)
    rd = ImageDraw.Draw(ring)
    rd.pieslice([P(cx - r - 1.6, top - 1.6), P(cx + r + 1.6, top + w + 1.6)], 180, 360, fill=255)
    rd.rectangle([P(cx - r - 1.6, top + r), P(cx + r + 1.6, foot)], fill=255)
    img.paste(Image.new('RGB', img.size, (176, 178, 182)), (0, 0), ring)                         # the arch's lit ring
    hole = Image.new('L', img.size)
    hd = ImageDraw.Draw(hole)
    hd.pieslice([P(cx - r, top), P(cx + r, top + w)], 180, 360, fill=255)
    hd.rectangle([P(cx - r, top + r), P(cx + r, foot)], fill=255)
    img.paste(Image.new('RGB', img.size, (4, 4, 6)), (0, 0), hole)
    mouth_glow(img, (cx - r, top, cx + r, foot))
    for k in range(3):                                                                         # lamps along the ceiling
        y = top + 3 + k * 2.6
        dx = (r - 2.5) * (1 - k * 0.22)
        for x in (cx - dx * 0.6, cx + dx * 0.6):
            d.ellipse([P(x - 0.45, y - 0.45), P(x + 0.45, y + 0.45)], fill=(255, 220, 160))


def underpass_face(img, d, cx, top, w, foot, deck_w):
    """an underpass: the deck crossing over (slab, its rail, its lit edge), the walls going down, the dark mouth with light inside.
    12/27 (the user: trim what sticks out on top): the deck only as wide as the mouth and its two walls"""
    deck_w = w + 4.4
    shade(img, [(cx - w / 2, top + 3), (cx + w / 2, top + 3), (cx + w / 2, foot), (cx - w / 2, foot)], (4, 4, 6), (10, 10, 12), top, foot)
    mouth_glow(img, (cx - w / 2, top + 3, cx + w / 2, foot))
    for x0, x1 in ((cx - w / 2 - 2.2, cx - w / 2), (cx + w / 2, cx + w / 2 + 2.2)):               # the mouth's side walls
        shade(img, [(x0, top + 3), (x1, top + 3), (x1, foot), (x0, foot)], (120, 120, 124), (86, 86, 90), top, foot)
    shade(img, [(cx - deck_w / 2, top - 1), (cx + deck_w / 2, top - 1), (cx + deck_w / 2, top + 4), (cx - deck_w / 2, top + 4)],
          (160, 160, 164), (104, 104, 108), top - 1, top + 4)                                   # the deck's slab
    d.line([P(cx - deck_w / 2, top - 2.6), P(cx + deck_w / 2, top - 2.6)], fill=(190, 190, 194), width=int(0.7 * Z))  # its rail
    x = cx - deck_w / 2
    while x <= cx + deck_w / 2 + 0.1:
        d.line([P(x, top - 2.6), P(x, top - 1)], fill=(150, 150, 154), width=max(1, int(0.5 * Z)))
        x += 2.2


def road_into(img, d, xl_b, xr_b, xl_t, xr_t, y_t, lane=True):
    shade(img, [(xl_b, H), (xr_b, H), (xr_t, y_t), (xl_t, y_t)], ROAD_FAR, ROAD_NEAR, y_t, H)
    pline(d, [(xl_b, H + 1), (xl_t, y_t)])
    pline(d, [(xr_b, H + 1), (xr_t, y_t)])
    if lane:
        dashed(d, (xl_b + xr_b) / 2, H, (xl_t + xr_t) / 2, y_t + 1)


def lane_line(xr_b, xr_t, y_t, y_end, xc=23):
    """12/27 (the user: straight, in the middle of the lane): the arrow on the right lane's centre line, a straight line in
    perspective from the bottom to y_end (the lane between the lane line at xc and the right edge xr_b at the bottom, xr_t at y_t)"""
    xb, xt = (xc + xr_b) / 2, (xc + xr_t) / 2
    x = lambda y: xb + (xt - xb) * (H - y) / (H - y_t)
    return [(x(H - 3), H - 3), (x(y_end), y_end)]


# ---- 진입: straight on into it ----------------------------------------------------------------------------------------------------
def tunnel_in():
    im, d = new()
    cx, top, w, foot = 23, 12, 22, 34
    road_into(im, d, 2, 44, cx - w / 2 + 0.5, cx + w / 2 - 0.5, foot, lane=False)  # one lane: the arrow is its middle
    tunnel_face(im, d, cx, top, w, foot, 40)
    arrow(im, [(W / 2, H - 3), (W / 2, 22)])  # 12/27 (the user): straight up the very middle
    return im


def under_in():
    im, d = new()
    cx, top, w, foot = 23, 16, 22, 34
    # 12/27 (the user): one lane, clean: just the road's two edges into the mouth (the cut's walls beside it gone)
    road_into(im, d, 2, 44, cx - w / 2 + 0.5, cx + w / 2 - 0.5, foot, lane=False)
    underpass_face(im, d, cx, top, w, foot, 44)
    arrow(im, [(W / 2, H - 3), (W / 2, 26)])
    return im


# ---- 옆길: the inner lane on into it, ours off to the side ---------------------------------------------------------------------------
SIDE_EDGE = [(25, H + 2), (25, 60), (30, 48), (38, 36), (42, 24), (43, 10)]
SIDE_ARROW = [(13, H - 3), (13, 60), (18, 50), (26, 40), (32, 28), (35, 10)]  # 12/27: from the one lane's middle


def side_road(img, d, inner_top, gore=(22.5, 46)):
    """the road surface up to the gore and the side road's surface along the arrow"""
    # the side road's surface: between the gore line and the outer edge
    left = [(x - 8.2, y) for x, y in spline(SIDE_EDGE)[12:]]
    right = spline(SIDE_EDGE)
    poly = [(1, H)] + [(25, H)] + right + list(reversed([p for p in left if p[1] < gore[1]])) + [gore, (gore[0] - 1, inner_top[1])] + [inner_top]
    shade(img, poly, ROAD_FAR, ROAD_NEAR, 10, H)
    pline(d, SIDE_EDGE)


def beside_scene(face, cx, top, w, foot, deck=None):
    """옆길 (12/27, as the overpass' 옆길: the other lanes drawn, the side road only as a short edge low on the right): the road's lanes
    run on into the mouth on the left; the arrow leaves the right lane to the right, beside the short edge"""
    im, d = new()
    edge = [(25, H + 2), (25, 60), (30, 48), (38, 36), (42, 24), (43, 10)]
    short = [p for p in spline(edge) if p[1] > 38]
    gore = (19.5, 41)                                                     # 12/27 (the user): one lane, no lane line
    shade(im, [(1, H)] + short + [gore, (cx + w / 2, foot), (cx - w / 2, foot)], ROAD_FAR, ROAD_NEAR, foot, H)
    pline(d, [(1, H + 1), (cx - w / 2 + 0.5, foot)])                      # the road's left edge, into the mouth
    pline(d, [(cx + w / 2 - 0.5, foot), gore])                           # the right edge, from the gore up to the mouth
    for a_, b_ in zip(short, short[1:]):                                 # the side road's edge: short, low on the right
        d.line([P(*a_), P(*b_)], fill=EDGE, width=int(1.4 * Z))
    face(im, d, cx, top, w, foot, deck)
    arrow(im, SIDE_ARROW)
    return im


def tunnel_beside():
    return beside_scene(tunnel_face, 11, 16, 15, 34, 21)


def under_beside():
    return beside_scene(underpass_face, 11, 20, 14, 36, 24)


# ---- 고가차도 ------------------------------------------------------------------------------------------------------------------------
def deck(img, d, x0, x1, y, piers):
    shade(img, [(x0, y - 1.5), (x1, y - 1.5), (x1, y + 2.5), (x0, y + 2.5)], (170, 170, 174), (108, 108, 112), y - 1.5, y + 2.5)
    d.line([P(x0, y - 2.8), P(x1, y - 2.8)], fill=(195, 195, 199), width=int(0.7 * Z))
    x = x0
    while x <= x1 + 0.1:
        d.line([P(x, y - 2.8), P(x, y - 1.5)], fill=(150, 150, 154), width=max(1, int(0.5 * Z)))
        x += 2.2
    for px in piers:
        shade(img, [(px - 1.3, y + 2.5), (px + 1.3, y + 2.5), (px + 1.3, y + 9), (px - 1.3, y + 9)], (120, 120, 124), (70, 70, 74), y + 2.5, y + 9)


def over_scene(onto_ramp):
    """12/27 (the user's icon: "just like this, a short line only at the bottom"): the road as lines only (its left edge, the dashed
    lane line), the ramp only as a short curve low on the right; 진입: the arrow from the road's right lane up off it to the right,
    the curve beside it; 옆길: the road's right edge on up, the arrow straight on, the curve branching off outside it"""
    im, d = new()
    ramp_r = [(25.5, H + 2), (25.5, 60), (31, 48), (39, 37), (43, 26), (44, 14)]
    short = [p for p in spline(ramp_r) if p[1] > 38]                     # the ramp's edge: only its low part (the user's icon)
    # 12/27: the road's two lanes wider (the arrow in the right lane's middle without covering its lines)
    LE = lambda y: 1 + 5 * (H - y) / (H - 6)                              # the left edge (1, H) - (6, 6)
    LN = lambda y: 8.5 + 2.5 * (H - y) / (H - 7)                          # the lane line (8.5, H) - (11, 7)
    RE = lambda y: 19.5 + 1.5 * (y - 6) / 38.0                            # the right edge (19.5, 6) - (21, 44), carried on down
    shade(im, [(1, H)] + short + [(RE(44), 44), (RE(6), 6), (LE(6), 6)], ROAD_FAR, ROAD_NEAR, 6, H)
    pline(d, [(LE(H) + 0.0, H + 1), (LE(6), 6)])
    pline(d, [(RE(44), 44), (RE(6), 6)])                                  # the right edge on up, from where the ramp leaves
    for a_, b_ in zip(short, short[1:]):
        d.line([P(*a_), P(*b_)], fill=EDGE, width=int(1.4 * Z))
    if onto_ramp:
        x0 = (LE(H - 3) + RE(H - 3)) / 2                                  # 12/27: from the one lane's middle, up onto the ramp
        arrow(im, [(x0, H - 3), (x0, 60), (18, 50), (27, 40), (33, 28), (36, 8)])
    else:
        mid = lambda y: (LE(y) + RE(y)) / 2                               # 12/27 (the user): one lane: the arrow on its exact middle
        arrow(im, [(mid(H - 3), H - 3), (mid(10), 10)])
    return im


def over_in():  # 12/27 (the user: swap them): straight on up onto the overpass
    return over_scene(False)


def over_beside():  # and the side road leaves to the right beside it
    return over_scene(True)


def tollgate():
    """12/27 (the user): one lane like the others: no lane lines, the arrow up its middle between two booths"""
    im, d = new()
    road_into(im, d, 2, 44, 10, 36, 30, lane=False)
    shade(im, [(4, 9), (42, 9), (42, 14.6), (4, 14.6)], (70, 215, 120), (24, 150, 70), 9, 14.6)   # the canopy, all green (12/27, the user)
    for x in (10, 33):                                                                         # the booths, each side
        shade(im, [(x, 14.5), (x + 3, 14.5), (x + 3, 30), (x, 30)], (150, 150, 156), (96, 96, 102), 14.5, 30)
        d.rectangle([P(x + 0.7, 18), P(x + 2.3, 21)], fill=(30, 40, 60))
    arrow(im, [(W / 2, H - 3), (W / 2, 22)], w=5.4)
    return im



SCENES = [('TUNNEL_IN', tunnel_in), ('TUNNEL_SIDE', tunnel_beside), ('UNDER_IN', under_in), ('UNDER_SIDE', under_beside),
          ('OVER_IN', over_in), ('OVER_SIDE', over_beside), ('TOLL', tollgate)]
SIZES = ((46, 72), (33, 52))  # big, and the smaller arrow's box (44 x 52: the drawing kept upright, centred)


def u16(r, g, b):
    if r < 8 and g < 8 and b < 8:
        return 0
    return 0x8000 | (r >> 3) << 10 | (g >> 3) << 5 | (b >> 3)


def q2(v):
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


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, 'wvscene.h')
    L = ['// Generated by device/gen_scenes.py (the junction pictures: tunnel, underpass, overpass, toll gate). Do not edit.',
         '#pragma once', 'struct WvScene {', '  u16 w, h;', '  const u16 *px;   // the scene: 0x8000 | r5 g5 b5, 0 = nothing',
         '  const u8 *arrow;  // the arrow: 2-bit mask, rows packed 4 pixels a byte', '};']
    table = []
    for name, fn in SCENES:
        for mirror in ((False, True) if name.endswith('SIDE') else (False,)):
            _ARROW.clear()
            im = fn()
            am = _ARROW[0]
            if mirror:
                im, am = im.transpose(Image.FLIP_LEFT_RIGHT), am.transpose(Image.FLIP_LEFT_RIGHT)
            ident = name + ('_L' if mirror else '_R' if name.endswith('SIDE') else '')
            row = []
            for si, (w, h) in enumerate(SIZES):
                s = im.resize((w, h), Image.BOX)
                a = am.resize((w, h), Image.BOX)
                px = [u16(*p) for p in s.getdata()]
                lv = [q2(v) for v in a.getdata()]
                L.append('static const u16 kWvScPx_%s_%d[%d] = {' % (ident, si, len(px)))
                for i in range(0, len(px), 24):
                    L.append('  ' + ','.join(str(v) for v in px[i:i + 24]) + ',')
                L.append('};')
                ab = pack(lv, w, h)
                L.append('static const u8 kWvScAr_%s_%d[%d] = {' % (ident, si, len(ab)))
                for i in range(0, len(ab), 32):
                    L.append('  ' + ','.join(str(v) for v in ab[i:i + 32]) + ',')
                L.append('};')
                row.append('{%d, %d, kWvScPx_%s_%d, kWvScAr_%s_%d}' % (w, h, ident, si, ident, si))
            table.append((ident, row))
    L.append('enum { %s, kWvSceneN };' % ', '.join('kWvSc_' + t[0] for t in table))
    L.append('static const WvScene kWvScenes[kWvSceneN][2] = {')
    for ident, row in table:
        L.append('  {%s},  // %s' % (', '.join(row), ident))
    L.append('};')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')
    print('%s: %d pictures' % (os.path.relpath(out), len(table)))


if __name__ == '__main__':
    main()
