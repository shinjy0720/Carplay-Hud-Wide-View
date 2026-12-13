"""Renders every layout case into out/ and a gallery (docs/images/scenarios.png with --docs).

    python3 renderer/scenarios.py [--docs]

Names are the ones KakaoNavi sent in the logs (see docs/LOG_FINDINGS.md), including the ones it sends instead of a name.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hudrender import render, TXT  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def lane(dirs, rec):
    return {'dirs': dirs, 'rec': rec}


LANES3 = [lane(['left'], False), lane(['straight'], True), lane(['straight', 'right'], True)]

CASES = [
    ('1. 기본 (차로·카메라 없음)',
     dict(turn='right', dist=12, name='호수로 방면', eta='15:07', remain=4300,
          next=dict(turn='left', dist=1100, name='서부간선로 방면'))),
    ('2. 차로 있음',
     dict(turn='left', dist=165, name='강변북로(일산) 방면',
          lanes=[lane(['left'], True), lane(['straight'], False), lane(['straight'], False), lane(['straight'], False)],
          next=dict(turn='right', dist=1400, name='의정부, 판교 방면'))),
    ('3. 카메라 + 차로',
     dict(turn='right', dist=923, name='일산, 의정부 방면', camera=dict(limit=60, dist=15, speeding=False), lanes=LANES3,
          next=dict(turn='left', dist=1200, name='일산, 덕양 방면'))),
    ('4. 카메라 + 차로, 과속',
     dict(turn='right', dist=923, name='일산, 의정부 방면', camera=dict(limit=60, dist=15, speeding=True), lanes=LANES3,
          next=dict(turn='left', dist=1200, name='일산, 덕양 방면'))),
    ('5. 카메라, 차로 없음',
     dict(turn='left', dist=430, name='양평로23길 방면', camera=dict(limit=50, dist=120, speeding=False),
          eta='15:07', remain=4300, next=dict(turn='right', dist=1400, name='호수로 방면'))),
    ('6. 구간단속 (평균 이내)',
     dict(turn='straight', dist=2300, name='분기 후 합류', section=dict(limit=80, avg=74, remain=3200, length=6800),
          lanes=LANES3, next=dict(turn='right', dist=5400, name='의정부, 판교 방면'))),
    ('7. 구간단속 (평균 초과)',
     dict(turn='straight', dist=2300, name='분기 후 합류', section=dict(limit=80, avg=86, remain=1100, length=6800),
          lanes=LANES3, next=dict(turn='right', dist=5400, name='의정부, 판교 방면'))),
    ('8. 긴 이름 (첫 방면만)',
     dict(turn='right', dist=273, name='한국지역난방공사, 고양벤처타운 방면', camera=dict(limit=50, dist=90, speeding=False),
          lanes=LANES3, next=dict(turn='right', dist=304, name='일산병원, 일산동구청 방면'))),
    ('9. 이름 대신 거리가 옴 → 이름 없음',
     dict(turn='right', dist=325, name='325m', eta='15:07', remain=4300,
          next=dict(turn='left', dist=747, name='747m'))),
    ('10. 다음 안내가 도착',
     dict(turn='right', dist=350, name='호수로 방면', eta='15:09', remain=480,
          next=dict(turn='arrive', dist=130, name='14m'))),
    ('11. 현재 턴이 도착',
     dict(turn='arrive', dist=80, name='14m', eta='15:09', remain=80, next=None)),
]


def main():
    out = os.path.join(ROOT, 'out')
    os.makedirs(out, exist_ok=True)
    S, W, H = 3, 248 * 3, 116 * 3
    cols, rows = 2, (len(CASES) + 1) // 2
    sheet = Image.new('RGB', (W * cols + 12, (H + 30) * rows), (45, 45, 45))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype(TXT, 20)
    for i, (label, st) in enumerate(CASES):
        img = render(st)
        img.save(os.path.join(out, 'sc%02d.png' % (i + 1)))
        x, y = (i % cols) * (W + 12), (i // cols) * (H + 30)
        d.text((x + 4, y + 3), label, font=f, fill=(235, 235, 235))
        sheet.paste(img.resize((W, H), Image.NEAREST), (x, y + 28))
    dest = os.path.join(ROOT, 'docs', 'images', 'scenarios.png') if '--docs' in sys.argv else os.path.join(out, 'scenarios.png')
    sheet.save(dest)
    print('%d pictures in out/, gallery %s' % (len(CASES), os.path.relpath(dest, ROOT)))


if __name__ == '__main__':
    main()
