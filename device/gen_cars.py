#!/usr/bin/env python3
"""The colour cars for "경로 없을 때 가운데 화면" (0.2.0-beta.19): device/art/cars_color/<model>/<paint>.png (the user's chart of the 3rd
generation's factory colours, black ones left out) -> device/wvcars.h.

One picture per model, from its Chili Red car (the paint stands out from everything else): every pixel is either paint (its shade,
the colour comes at drawing time) or the rest (a grey level: windows, wheels, lights; black stays black, unseen on the HUD). So every
colour of a model has the same size and shape, and the five models share one scale (the chart draws them to scale), the tallest
CAR_H px. Each paint's colour is the middle of its own car's paint, measured where the reference has paint.

    python3 device/gen_cars.py      (writes device/wvcars.h; v2/menu20.py and tools read device/art/cars_color/colors.json)
"""
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, 'art', 'cars_color')
CAR_H = 44  # the tallest model, px (the line-art cars are 44 px)

MODELS = ['f56', 'f55', 'f57', 'f54', 'f60']
# (file, Korean name, paint code); the order of the menu. No black (the HUD shows black as nothing)
PAINTS = {
    'f56': [('chili_red', '칠리 레드', '851'), ('british_racing_green', '브리티시 레이싱 그린', 'C3B'), ('pepper_white', '페퍼 화이트', '850'),
            ('volcanic_orange', '볼캐닉 오렌지', 'B70'), ('electric_blue', '일렉트릭 블루', 'B86'), ('moonwalk_grey', '문워크 그레이', 'B71'),
            ('thunder_grey', '썬더 그레이', 'B58'), ('white_silver', '화이트 실버', 'A62'), ('solaris_orange', '솔라리스 오렌지', 'C29'),
            ('emerald_grey', '에메랄드 그레이', 'C1C'), ('rebel_green', '레벨 그린', 'C19'), ('rooftop_grey', '루프탑 그레이', 'B47'),
            ('zesty_yellow', '제스티 옐로우', 'C5H'), ('island_blue', '아일랜드 블루', 'C2M'), ('nanuq_white', '나눅 화이트', 'C6A')],
    'f55': [('chili_red', '칠리 레드', '851'), ('british_racing_green', '브리티시 레이싱 그린', 'C3B'), ('pepper_white', '페퍼 화이트', '850'),
            ('moonwalk_grey', '문워크 그레이', 'B71'), ('electric_blue', '일렉트릭 블루', 'B86'), ('melting_silver', '멜팅 실버', 'C2K'),
            ('thunder_grey', '썬더 그레이', 'B58'), ('rooftop_grey', '루프탑 그레이', 'B47'), ('nanuq_white', '나눅 화이트', 'C6A')],
    'f57': [('caribbean_aqua', '캐리비안 아쿠아', 'C2E'), ('zesty_yellow', '제스티 옐로우', 'C5H'), ('deep_laguna', '딥 라구나', 'C4P'),
            ('chili_red', '칠리 레드', '851'), ('british_racing_green', '브리티시 레이싱 그린', 'C3B'), ('pepper_white', '페퍼 화이트', '850'),
            ('moonwalk_grey', '문워크 그레이', 'B71'), ('island_blue', '아일랜드 블루', 'C2M'), ('white_silver', '화이트 실버', 'A62')],
    'f54': [('pure_burgundy', '퓨어 버건디', 'C2C'), ('indian_summer_red', '인디언 서머 레드', 'C3X'), ('digital_blue', '디지털 블루', 'C2A'),
            ('melting_silver', '멜팅 실버', 'C2K'), ('chili_red', '칠리 레드', '851'), ('british_racing_green', '브리티시 레이싱 그린', 'C3B'),
            ('pepper_white', '페퍼 화이트', '850'), ('moonwalk_grey', '문워크 그레이', 'B71'), ('thunder_grey', '썬더 그레이', 'B58'),
            ('white_silver', '화이트 실버', 'A62')],
    'f60': [('chestnut', '체스트넛', 'C2D'), ('sage_green', '세이지 그린', 'C4L'), ('light_white', '라이트 화이트', 'B15'),
            ('island_blue', '아일랜드 블루', 'C2M'), ('momentum_grey', '모멘텀 그레이', 'C5J'), ('chili_red', '칠리 레드', '851'),
            ('thunder_grey', '썬더 그레이', 'B58'), ('moonwalk_grey', '문워크 그레이', 'B71'), ('melting_silver', '멜팅 실버', 'C2K'),
            ('rebel_green', '레벨 그린', 'C19')],
}


def load(model, name):
    return np.array(Image.open(os.path.join(ART, model, name + '.png')).convert('RGBA')).astype(np.float32)


def clean(a):
    """the car alone: the ground line under the wheels cut off, the sticker's white outline taken away."""
    alpha = a[:, :, 3] > 128
    lum = a[:, :, :3].mean(2)
    tyre = alpha & (lum < 90)
    rows = np.where(tyre.any(1))[0]
    bottom = rows.max() + 1  # the tyres' lowest row: below it only the ground line
    a = a[:bottom].copy()
    alpha = alpha[:bottom]
    lum = lum[:bottom]
    sat = a[:, :, :3].max(2) - a[:, :, :3].min(2)
    edge = ndimage.distance_transform_edt(alpha) <= 5  # the outline is about 4 px wide in the chart
    outline = alpha & edge & (lum > 200) & (sat < 30)
    a[outline, 3] = 0
    alpha = a[:, :, 3] > 128
    ys, xs = np.where(alpha)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def paint_of_red(a):
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    return (a[:, :, 3] > 128) & (r > 90) & (r > g + 45) & (r > b + 45)


def main():
    refs = {m: clean(load(m, 'chili_red')) for m in MODELS}
    scale = CAR_H / max(r.shape[0] for r in refs.values())
    out, table = [], {}
    for m in MODELS:
        ref = refs[m]
        h0, w0 = ref.shape[:2]
        w, h = max(1, round(w0 * scale)), max(1, round(h0 * scale))
        alpha = (ref[:, :, 3] > 128).astype(np.float32)
        paint = paint_of_red(ref).astype(np.float32)
        r = ref[:, :, 0]
        rp = np.percentile(r[paint > 0], 90)
        shade = np.clip(r / rp, 0, 1) * paint
        lum = ref[:, :, :3].mean(2) / 255.0 * alpha * (1 - paint)

        def down(x):
            return np.array(Image.fromarray(x.astype(np.float32), 'F').resize((w, h), Image.BOX))
        A, P, S, L = down(alpha), down(paint), down(shade), down(lum)
        px = bytearray()
        for y in range(h):
            for x in range(w):
                if A[y, x] < 0.3:
                    px.append(0)
                elif P[y, x] >= 0.5 * A[y, x]:
                    px.append(128 + min(127, max(1, round(S[y, x] / max(P[y, x], 1e-6) * 127))))
                else:
                    rest = max(A[y, x] - P[y, x], 1e-6)
                    px.append(min(127, max(1, round(L[y, x] / rest * 127))))
        # each paint's colour: the middle of its own car where the reference has paint (well inside it)
        core = ndimage.binary_erosion(paint_of_red(ref), iterations=3)
        mid_shade = float(np.median(np.clip(r / rp, 0, 1)[core]))
        cols = []
        for name, ko, code in PAINTS[m]:
            c = clean(load(m, name))
            c = np.array(Image.fromarray(c.astype(np.uint8), 'RGBA').resize((w0, h0), Image.BILINEAR)).astype(np.float32)
            sel = core & (c[:, :, 3] > 128)
            med = np.median(c[:, :, :3][sel], axis=0)
            rgb = [int(min(255, round(v / max(mid_shade, 0.3)))) for v in med]  # so the car's middle shade shows the paint itself
            cols.append({'file': name, 'ko': ko, 'code': code, 'rgb': rgb})
        table[m] = {'w': w, 'h': h, 'paints': cols}
        out.append((m, w, h, bytes(px), cols))
        print('%s: %d x %d, %d paints' % (m, w, h, len(cols)))
    with open(os.path.join(ART, 'colors.json'), 'w', encoding='utf-8') as f:
        json.dump(table, f, ensure_ascii=False, indent=1)
    L = ['// Generated by device/gen_cars.py from device/art/cars_color (the user\'s chart of the factory colours). Do not edit.',
         '// One byte a pixel: 0 none, 1..127 grey level x2 (windows, wheels, lights), 128..255 paint shade (0..127) in the chosen colour.',
         '#pragma once', 'struct WvCarPic {', '  u16 w, h;', '  const u8 *px;', '  u8 n;', '  const u8 *rgb;  // n paints, r g b', '};']
    for m, w, h, px, cols in out:
        L.append('static const u8 kWvCarPx_%s[%d] = {' % (m, len(px)))
        for i in range(0, len(px), 32):
            L.append('  ' + ','.join(str(b) for b in px[i:i + 32]) + ',')
        L.append('};')
        L.append('static const u8 kWvCarRgb_%s[%d] = { %s };  // %s' % (m, 3 * len(cols), ', '.join(
            '%d, %d, %d' % tuple(c['rgb']) for c in cols), ', '.join(c['code'] for c in cols)))
    L.append('static const WvCarPic kWvCarPics[5] = {')
    for m, w, h, px, cols in out:
        L.append('  { %d, %d, kWvCarPx_%s, %d, kWvCarRgb_%s },' % (w, h, m, len(cols), m))
    L.append('};')
    with open(os.path.join(HERE, 'wvcars.h'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
