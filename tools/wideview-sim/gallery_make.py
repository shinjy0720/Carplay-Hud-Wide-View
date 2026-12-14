#!/usr/bin/env python3
"""shots.json (gallery_shoot.py) -> one PNG of every situation: python3 gallery_make.py shots.json out.png [version]"""
import base64
import io
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
shots = json.load(open(sys.argv[1]))
ver = sys.argv[3] if len(sys.argv) > 3 else ''
F = lambda s: ImageFont.truetype(os.path.join(ROOT, 'fonts', 'Pretendard-Bold.otf'), s)
fT, fH, fL, fS = F(40), F(28), F(21), F(17)
S = 2
PW, PH, GAP, COLS, CAPH, HEADH = 248 * S, 116 * S, 24, 3, 58, 64
W = COLS * PW + (COLS + 1) * GAP
rows, cur = [], []
for s in shots:
    if 'head' in s:
        if cur:
            rows.append(('cells', cur))
            cur = []
        rows.append(('head', s['head']))
    else:
        cur.append(s)
        if len(cur) == COLS:
            rows.append(('cells', cur))
            cur = []
if cur:
    rows.append(('cells', cur))
H = 120 + sum(HEADH if k == 'head' else PH + CAPH + GAP for k, _ in rows) + GAP
img = Image.new('RGB', (W, H), (17, 19, 23))
d = ImageDraw.Draw(img)
d.text((GAP, 34), 'CarPlay HUD Wide View — 표현하는 모든 상황', font=fT, fill=(235, 238, 242))
d.text((GAP, 84), '헤드유닛 코드(device/wideview.h)를 그대로 돌린 248×116 그림, 2배 확대' + (' · ' + ver if ver else ''), font=fS,
       fill=(150, 158, 168))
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
        m = re.search(r'([\d,]+)바이트([\d]+)번', s['stats'].replace(' ', ''))
        if m:
            d.text((x, y + PH + 34), '%s바이트 · C05 %s번 호출' % (m.group(1), m.group(2)), font=fS, fill=(140, 148, 158))
    y += PH + CAPH + GAP
img.save(sys.argv[2])
print(sys.argv[2], img.size)
