#!/usr/bin/env python3
"""Prototype (12/25): read the speed camera warning an app draws on the CarPlay screen (screen capture, 1.0.26+).

Find a KakaoNavi-style speed camera warning (red ring + number + red distance box) anywhere in a CarPlay frame.

Kept to simple pixel rules (colour thresholds, connected components, column splits, small templates) so it can be
ported to C on the head unit."""
import sys, glob, json  # noqa: E401
import numpy as np
import cv2

GW, GH = 12, 18  # glyph template size


def red_mask(im):
    b, g, r = im[..., 0].astype(int), im[..., 1].astype(int), im[..., 2].astype(int)
    return (r >= 170) & (g <= 90) & (b <= 100) & (r - g >= 110)


def components(mask, min_px=40):
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    out = []
    for i in range(1, n):
        x, y, w, h, a = stats[i]
        if a >= min_px:
            out.append((x, y, w, h, a, i))
    return out, lab


def glyphs(binary, min_h):
    """split a binary text line into glyph boxes by empty columns; returns [(x0,x1,y0,y1)]"""
    cols = binary.any(axis=0)
    out, x = [], 0
    W = binary.shape[1]
    while x < W:
        if not cols[x]:
            x += 1
            continue
        x0 = x
        while x < W and cols[x]:
            x += 1
        sub = binary[:, x0:x]
        rows = np.where(sub.any(axis=1))[0]
        if len(rows) and rows[-1] - rows[0] + 1 >= min_h:
            out.append((x0, x, rows[0], rows[-1] + 1))
    return out


def norm(binary, box):
    x0, x1, y0, y1 = box
    g = binary[y0:y1, x0:x1].astype(np.uint8) * 255
    return cv2.resize(g, (GW, GH), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0


def find(im):
    """-> list of dicts: ring box, limit glyph images, distance glyph images"""
    red = red_mask(im)
    comps, lab = components(red)
    res = []
    for (x, y, w, h, a, i) in comps:
        if w < 30 or w > 300 or h < 0.85 * w or h > 1.5 * w:
            continue
        merged = h > 1.12 * w  # the distance box touches the ring: one component
        rh = w if merged else h
        cx = x + w // 2
        ring_px = int((lab[y:y + rh, x:x + w] == i).sum())
        fill = ring_px / float(w * rh)
        if not (0.12 <= fill <= 0.55):
            continue
        inner = im[y + rh // 4:y + 3 * rh // 4, x + w // 4:x + 3 * w // 4]
        white = (inner.min(axis=2) >= 200).mean()
        if white < 0.45:
            continue
        box = None
        if merged:
            rows = [yy for yy in range(y + int(0.7 * rh), y + h) if red[yy, x:x + w].mean() >= 0.5]
            if rows:
                ys, ye = rows[0], rows[-1] + 1
                xs = np.where(red[ys:ye, x:x + w].any(axis=0))[0]
                box = (x + int(xs[0]), ys, int(xs[-1] - xs[0] + 1), ye - ys)
        else:
            for (bx, by, bw, bh, ba, bi) in comps:
                if bi != i and abs((bx + bw / 2) - cx) < 0.25 * w and y + 0.75 * rh <= by <= y + 1.2 * rh \
                        and 0.6 * w <= bw <= 1.4 * w and 0.15 * rh <= bh <= 0.5 * rh and ba / float(bw * bh) >= 0.55:
                    box = (bx, by, bw, bh)
        h = rh
        # limit digits: dark pixels in the ring's middle band
        band = im[y + int(0.42 * h):y + int(0.82 * h), x + int(0.15 * w):x + int(0.85 * w)]
        dark = band.max(axis=2) <= 90
        lim = [norm(dark, gb) for gb in glyphs(dark, int(0.18 * h))]
        dist = []
        if box:
            bx, by, bw, bh = box
            sub = im[by:by + bh, bx:bx + bw]
            wh = sub.min(axis=2) >= 190
            dist = [norm(wh, gb) for gb in glyphs(wh, int(0.4 * bh))]
        res.append({'ring': (int(x), int(y), int(w), int(h)), 'box': box and tuple(int(v) for v in box), 'lim': lim, 'dist': dist})
    return res


TPL = None


def templates():
    global TPL
    if TPL is None:
        import os
        d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'screen_camera_digits.json')))
        TPL = np.array(d['digits'], dtype=np.float32).reshape(10, GH, GW)
    return TPL


def read_digits(gs):
    """glyph images -> (text, worst error); digits only"""
    T = templates()
    out, worst = '', 0.0
    for g in gs:
        e = ((T - g) ** 2).reshape(10, -1).mean(axis=1)
        i = int(e.argmin())
        out += str(i)
        worst = max(worst, float(e[i]))
    return out, worst


def warnings(im, max_err=0.12):
    """the camera warnings in one frame: [{'limit': int, 'dist_m': int, 'ring': (x, y, w, h)}]"""
    out = []
    for d in find(im):
        if not d['box'] or not d['lim'] or not d['dist']:
            continue
        lim, e1 = read_digits(d['lim'])
        dist, e2 = read_digits(d['dist'])
        if max(e1, e2) > max_err or lim not in ('20', '30', '40', '50', '60', '70', '80', '90', '100', '110', '120'):
            continue
        out.append({'limit': int(lim), 'dist_m': int(dist), 'ring': d['ring']})
    return out


if __name__ == '__main__':
    # python3 screen_camera.py <folder of frames (ffmpeg -i mainscreen.h264 -vsync 0 f/%04d.png)>
    for f in sorted(glob.glob(sys.argv[1] + '/*.png')):
        for w in warnings(cv2.imread(f)):
            print(f, w['limit'], w['dist_m'])

# Tried on the user's KakaoNavi capture of 12/24 21:15 (1180x480, 136 keyframes; first thought to be TMAP — its log names 카카오내비): 36 frames with a warning, all read right (limit 60 / 30,
# distance 279 m ... 10 m), no warning found in the other 100; templates from that drive's distance boxes (0-9), the same
# templates read the black limit digits. Leave-one-frame-out on the distances: 0 wrong. Not yet: TMAP (12/26 drive: nothing read), Naver Map, the
# CarPlay dashboard tile, the warning's kind (신호·속도 / 구간 / ...).
