#!/usr/bin/env python3
"""shots.json (gallery_shoot20.py) -> one PNG of every situation and one of every car paint.

    python3 gallery_make20.py shots.json situations.png paints.png [version]
"""
import base64
import io
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
F = lambda s: ImageFont.truetype(os.path.join(ROOT, 'fonts', 'Pretendard-Bold.otf'), s)
fT, fH, fL, fS = F(40), F(28), F(20), F(17)


def sheet(shots, out, title, sub, cols, scale):
    rows, cur = [], []
    for s in shots:
        if 'head' in s:
            if cur:
                rows.append(('cells', cur))
                cur = []
            rows.append(('head', s['head']))
        else:
            cur.append(s)
            if len(cur) == cols:
                rows.append(('cells', cur))
                cur = []
    if cur:
        rows.append(('cells', cur))
    w0, h0 = Image.open(io.BytesIO(base64.b64decode(next(s for s in shots if 'png' in s)['png']))).size
    PW, PH, GAP, CAPH, HEADH = w0 * scale, h0 * scale, 22, 40, 64
    W = cols * PW + (cols + 1) * GAP
    H = 120 + sum(HEADH if k == 'head' else PH + CAPH + GAP for k, _ in rows) + GAP
    img = Image.new('RGB', (W, H), (17, 19, 23))
    d = ImageDraw.Draw(img)
    d.text((GAP, 30), title, font=fT, fill=(235, 238, 242))
    d.text((GAP, 82), sub, font=fS, fill=(150, 158, 168))
    y = 120
    for k, v in rows:
        if k == 'head':
            d.text((GAP, y + 22), v, font=fH, fill=(110, 229, 40))
            d.line([(GAP, y + 58), (W - GAP, y + 58)], fill=(45, 50, 58), width=2)
            y += HEADH
            continue
        for i, s in enumerate(v):
            x = GAP + i * (PW + GAP)
            pic = Image.open(io.BytesIO(base64.b64decode(s['png']))).convert('RGB').resize((PW, PH), Image.NEAREST)
            img.paste(pic, (x, y))
            d.rectangle([x - 1, y - 1, x + PW, y + PH], outline=(60, 66, 76))
            d.text((x, y + PH + 8), s['label'], font=fL, fill=(232, 235, 239))
        y += PH + CAPH + GAP
    img.save(out)
    print(out, img.size)


shots = json.load(open(sys.argv[1]))
ver = sys.argv[4] if len(sys.argv) > 4 else ''
sub = '헤드유닛 코드(v2/rgwide.cpp + device/wideview.h)를 그대로 돌린 시뮬레이터 화면, 왼쪽 속도는 계기판 자리' + (' · ' + ver if ver else '')
cut = next((i for i, s in enumerate(shots) if 'head' in s and ': 선 그림' in s['head']), len(shots))
sheet(shots[:cut], sys.argv[2], 'CarPlay HUD Wide View — 그리는 모든 상황', sub, 3, 2)
if cut < len(shots):
    sheet(shots[cut:], sys.argv[3], 'Wide View — 경로 없을 때 차 (차종별 색상, 블랙 제외)', sub, 4, 1)
