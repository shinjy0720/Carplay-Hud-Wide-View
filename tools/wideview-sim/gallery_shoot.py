"""Every situation the Wide View draws, from the simulator (out/wideview-sim.html): python3 gallery_shoot.py shots.json"""
import asyncio, base64, json, sys
from playwright.async_api import async_playwright

# (label, preset, {id: value}, extra)  extra: 'song', 'song_noart', 'green', 'nolanes'
S = [
 ('길안내', None, None, None),
 ('기본: 우회전 + 다음 좌회전', '기본', {'dist': 320}, None),
 ('좌회전', '기본', {'type': '1', 'dist': 650, 'road': '강변북로(일산) 방면'}, None),
 ('오른쪽 비스듬히', '기본', {'type': '50', 'dist': 1500, 'road': '의정부, 판교 방면'}, None),
 ('긴 이름 (자동 크기)', '긴 이름', {'cam': False}, None),
 ('이름 대신 거리 (이름 안 그림)', '이름 대신 거리', {}, None),
 ('도착 직전 (다음: 도착)', '도착 직전', {}, None),
 ('도착', '도착', {}, None),
 ('차로', None, None, None),
 ('차로 3개', '차로', {'nl': 3}, None),
 ('차로 4개', '차로', {'nl': 4}, None),
 ('차로 5개 (거리를 화살표 아래로)', '차로', {'nl': 5}, None),
 ('차로 8개', '차로', {'nl': 8}, None),
 ('유턴 + 유턴 차로', '유턴', {}, None),
 ('카메라·구간단속', None, None, None),
 ('과속카메라', '카메라', {'nl': 0}, None),
 ('과속카메라 + 과속 중', '카메라 과속', {'nl': 0}, None),
 ('카메라 + 차로 3개', '카메라', {'nl': 3}, None),
 ('카메라 + 차로 6개 (거리를 표지 아래로)', '카메라', {'nl': 6}, None),
 ('구간단속 (평균 과속)', '구간단속', {}, None),
 ('구간단속 (정상)', '구간단속', {'secAvg': 74}, None),
 ('특수 안내', None, None, None),
 ('회전교차로 3번째 출구', '회전교차로', {}, None),
 ('회전교차로 1번째 출구 (오른쪽)', '회전교차로', {'type': '28', 'angle': 90}, None),
 ('회전교차로 U턴', '회전교차로', {'type': '6', 'angle': 180}, None),
 ('오른쪽 진출', '진출', {}, None),
 ('왼쪽 진출 + 카메라', '진출', {'type': '22', 'cam': True, 'nl': 0}, None),
 ('턴 직전 깜빡임 (흰)', '턴 직전 깜빡임', {}, None),
 ('턴 직전 깜빡임 (초록)', '턴 직전 깜빡임', {}, 'green'),
 ('노래', None, None, None),
 ('곡이 바뀜: 앨범 커버', '차로', {'nl': 0}, 'song'),
 ('곡이 바뀜: 커버 없음 (♪)', '차로', {'nl': 0}, 'song_noart'),
 ('목적지 없이 주행', None, None, None),
 ('경로 없음: 기본 (Made by, 차)', '경로 없음', {}, None),
 ('경로 없음: 과속카메라', '경로 없음 카메라', {}, None),
 ('경로 없음: 구간단속', '경로 없음 구간단속', {}, None),
 ('경로 없음: 카메라 없이 과속', '경로 없음', {'over': True}, None),
 ('경로 없음: 곡이 바뀜', '경로 없음', {}, 'song'),
 ('경로 없음: 차가 지나가는 중', '경로 없음', {'carFast': '30'}, 'move'),
 ('가운데 지금 곡 (항상): 커버', '경로 없음 노래', {}, 'art_keep'),
 ('가운데 지금 곡 (항상): 커버 없음', '경로 없음 노래', {}, 'art_none'),
 ('가운데 지금 곡 + 아래 칸 끔', '경로 없음 노래', {'addr': False}, None),
 ('가운데 지금 곡 (바뀔 때만): 바뀐 직후', '경로 없음', {'car': 'chg'}, 'song'),
 ('가운데 비우기: 경고 없음', '경로 없음', {'car': 'nil'}, None),
 ('가운데 비우기: 과속카메라', '경로 없음 비우기', {}, None),
 ('가운데 비우기: 과속카메라 (과속)', '경로 없음 비우기', {'over': True}, None),
 ('가운데 비우기: 구간단속', '경로 없음 구간단속', {'car': 'nil', 'secAvg': 76}, None),
 ('가운데 비우기: 구간단속 (과속)', '경로 없음 구간단속', {'car': 'nil', 'over': True}, None),
 ('가운데 비우기: 카메라 없이 과속', '경로 없음', {'car': 'nil', 'over': True}, None),
 ('차 그림', None, None, None),
 ('3도어 (F56)', '경로 없음', {'car': 'f56'}, None),
 ('5도어 (F55)', '경로 없음', {'car': 'f55'}, None),
 ('컨버터블 (F57)', '경로 없음', {'car': 'f57'}, None),
 ('클럽맨 (F54)', '경로 없음', {'car': 'f54'}, None),
 ('컨트리맨 (F60)', '경로 없음', {'car': 'f60'}, None),
]

GRAB = """() => { const h = document.getElementById('hud'), d = h.getContext('2d').getImageData(158, 0, 248, 116);
  const c = document.createElement('canvas'); c.width = 248; c.height = 116; c.getContext('2d').putImageData(d, 0, 0);
  let green = 0; for (let i = 0; i < d.data.length; i += 4) if (d.data[i + 1] > 200 && d.data[i] < 150 && d.data[i + 2] < 100) green++;
  const st = document.getElementById('stats').textContent;
  return [c.toDataURL('image/png'), st, green]; }"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width': 1300, 'height': 900})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('file:///home/claude/cpwv/out/wideview-sim.html'); await pg.wait_for_timeout(1500)
        out = []
        for label, preset, sets, extra in S:
            if preset is None:
                out.append({'head': label}); continue
            await pg.select_option('#carFast', '0'); await pg.select_option('#car', 'f54')  # before the preset: it may choose its own car
            await pg.evaluate("n => [...document.querySelectorAll('#presets button')].find(b => b.dataset.p === n).click()", preset)
            for k, v in sets.items():
                t = await pg.evaluate("id => document.getElementById(id).type", k)
                if t == 'checkbox':
                    await (pg.check if v else pg.uncheck)('#' + k)
                elif t == 'select-one':
                    await pg.select_option('#' + k, str(v))
                else:
                    await pg.fill('#' + k, str(v)); await pg.dispatch_event('#' + k, 'input')
            if extra == 'art_none':
                await pg.select_option('#artSel', 'none'); await pg.wait_for_timeout(100); await pg.click('#songGo'); await pg.wait_for_timeout(5300)
            if extra == 'art_keep':
                await pg.select_option('#artSel', 'sample'); await pg.wait_for_timeout(200); await pg.click('#songGo'); await pg.wait_for_timeout(5300)
            if extra in ('song', 'song_noart'):
                await pg.select_option('#artSel', 'none' if extra == 'song_noart' else 'sample'); await pg.wait_for_timeout(200)
                await pg.click('#songGo'); await pg.wait_for_timeout(100)
            if extra == 'move':  # wait until the car is coming in from the right edge
                for _ in range(200):
                    x = await pg.evaluate("""() => { const d=document.getElementById('hud').getContext('2d').getImageData(158,43,248,44).data;
                       for (let x=0;x<248;x++) for (let y=0;y<44;y++) if (d[(y*248+x)*4]>120) return x; return -1; }""")
                    if 140 <= x <= 170: break
                    await pg.wait_for_timeout(60)
            await pg.wait_for_timeout(60)
            data, st, green = await pg.evaluate(GRAB)
            if extra == 'green':
                for _ in range(8):
                    if green > 30: break
                    await pg.wait_for_timeout(130); data, st, green = await pg.evaluate(GRAB)
            elif label.startswith('턴 직전'):
                for _ in range(8):
                    if green < 30: break
                    await pg.wait_for_timeout(130); data, st, green = await pg.evaluate(GRAB)
            out.append({'label': label, 'png': data.split(',')[1], 'stats': st})
            if extra in ('song', 'song_noart'):
                await pg.wait_for_timeout(5200)  # the song line goes away
        json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else '/tmp/gal/shots.json', 'w'))
        print(errs, len(out))
        await b.close()
asyncio.run(main())
