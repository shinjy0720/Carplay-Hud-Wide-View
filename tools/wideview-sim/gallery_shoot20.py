"""Every situation Wide View 0.2 draws, from the 2.0 simulator (tools/wideview-sim/build20.py's page), as shots.json for gallery_make.py.

    python3 gallery_shoot20.py <simulator.html> shots.json [paints.json]

Each shot is the whole HUD as the simulator shows it (the cluster's speed on the left, Wide View's 248 x 116 picture right of it).
With paints.json: also every model in every paint (the no-route car), for a sheet of its own.
"""
import asyncio
import json
import sys

from playwright.async_api import async_playwright

# (label, preset or None for a heading, {id: value}, extra)
# extra: 'song' (the song line after a change), 'clim' / 'clim_all' (the climate row), 'move' (the car coming in), 'green'
S = [
    ('길안내', None, None, None),
    ('우회전 + 아래 다음 좌회전', '기본', {'dist': 320}, None),
    ('좌회전 (1.5 km)', '기본', {'type': '1', 'dist': 1500, 'road': '강변북로(일산) 방면'}, None),
    ('오른쪽 비스듬히', '기본', {'type': '50', 'dist': 650, 'road': '의정부, 판교 방면'}, None),
    ('긴 이름 (흐르기 시작)', '긴 이름', {'cam': False}, None),
    ('턴 직전 50 m: 초록', '턴 직전 초록', {}, None),
    ('도착', '도착', {}, None),
    ('차로', None, None, None),
    ('차로 3개', '카메라', {'cam': False}, None),
    ('차로 4개', '차로', {}, None),
    ('차로 5개', '차로', {'nl': 5}, None),
    ('차로 8개', '차로', {'nl': 8}, None),
    ('유턴 + 유턴 차로', '유턴', {}, None),
    ('진출 (차로 2개)', '진출', {}, None),
    ('카메라·구간단속', None, None, None),
    ('과속카메라 150 m', '카메라', {}, None),
    ('과속카메라 + 과속 중', '카메라 과속', {}, None),
    ('구간단속 (평균 과속)', '구간단속', {}, None),
    ('구간단속 (정상)', '구간단속', {'secAvg': 74}, None),
    ('회전교차로', None, None, None),
    ('회전교차로 3번째 출구', '회전교차로', {}, None),
    ('회전교차로 1번째 출구 (오른쪽)', '회전교차로', {'type': '28', 'angle': 90}, None),
    ('회전교차로 U턴', '회전교차로', {'type': '6', 'angle': 180}, None),
    ('구분선 아래 줄', None, None, None),
    ('곡이 바뀜 (5초)', '기본', {'dist': 320}, 'song'),
    ('공조 바뀜 (4초): 차에서 오는 값', '기본', {'dist': 320}, 'clim'),
    ('공조: 모든 자리 (열선·A/C 는 아직 못 받음)', '기본', {'dist': 320}, 'clim_all'),
    ('Sport: 회전수 3,400', '기본', {'dist': 320, 'mode': '1', 'rpm': 3400}, None),
    ('Sport: 6,300 (빨강)', '기본', {'dist': 320, 'mode': '1', 'rpm': 6300}, None),
    ('Sport: DME 답 없음 (--)', '기본', {'dist': 320, 'mode': '1', 'rpm': 0}, None),
    ('Green 모드 (초록 구분선)', '기본', {'dist': 320, 'mode': '2'}, None),
    ('목적지 없이 주행', None, None, None),
    ('차 (선 그림) + 동·도로·주행시간', '경로 없음 (차)', {'paint': '0'}, None),
    ('차 (색) + 동·도로·주행시간', '경로 없음 (차)', {'paint': '1'}, None),
    ('차가 지나가는 중', '경로 없음 (차)', {'paint': '1', 'carFast': '30'}, 'move'),
    ('과속카메라', '경로 없음 카메라', {'paint': '1'}, None),
    ('카메라 없이 과속', '경로 없음 과속', {'paint': '1'}, None),
    ('구간단속', '경로 없음 구간단속', {'paint': '1'}, None),
    ('가운데 지금 곡', '경로 없음 노래', {}, 'song'),
    ('가운데 비우기 + 과속카메라', '경로 없음 비우기', {}, None),
    ('경로 없음 + 곡이 바뀜', '경로 없음 (차)', {'paint': '1'}, 'song'),
]

GRAB = """() => { const h = document.getElementById('hud'); return h.toDataURL('image/png'); }"""


async def setv(pg, k, v):
    t = await pg.evaluate("id => document.getElementById(id).type", k)
    if t == 'checkbox':
        await pg.evaluate("([id, v]) => { const e = document.getElementById(id); e.checked = v; e.dispatchEvent(new Event('input', {bubbles: true})); }",
                          [k, bool(v)])
    else:
        await pg.evaluate("([id, v]) => { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('input', {bubbles: true})); }",
                          [k, str(v)])


async def main():
    page, out_path = sys.argv[1], sys.argv[2]
    paints = json.load(open(sys.argv[3], encoding='utf-8')) if len(sys.argv) > 3 else None
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 1400, 'height': 1000})
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto('file://' + page)
        await pg.wait_for_timeout(1500)
        out = []
        for label, preset, sets, extra in S:
            if preset is None:
                out.append({'head': label})
                continue
            await setv(pg, 'mode', '0')
            await setv(pg, 'carFast', '1')
            await setv(pg, 'car', 'f54')
            await setv(pg, 'm15', extra == 'move')  # m15 (1.0.11's row count): the menu's "경로 없을 때 차 움직이기": the car stands in the middle unless moving
            await pg.evaluate("n => [...document.querySelectorAll('#presets button')].find(b => b.dataset.p === n).click()", preset)
            await pg.wait_for_timeout(100)
            for k, v in sets.items():
                await setv(pg, k, v)
            if extra == 'song':
                await pg.click('#songGo')
            if extra in ('clim', 'clim_all'):
                await setv(pg, 'cl_dT', 27)
                await setv(pg, 'cl_pT', 23)
                await setv(pg, 'cl_fan', 4)
                await setv(pg, 'cl_auto', True)
                full = extra == 'clim_all'  # else as the car sends it now: temperatures, AUTO, the fan (the rest not known, -1)
                await setv(pg, 'cl_seatL', 2 if full else -1)
                await setv(pg, 'cl_seatR', 1 if full else -1)
                await setv(pg, 'cl_ac', 1 if full else -1)
                await setv(pg, 'cl_wheel', 1 if full else -1)
                await pg.click('#climGo')
            if extra == 'move':  # until the car comes in from the right
                for _ in range(300):
                    x = await pg.evaluate("""() => { const d = document.getElementById('hud').getContext('2d').getImageData(158, 43, 248, 44).data;
                       for (let x = 0; x < 248; x++) for (let y = 0; y < 44; y++) { const i = (y * 248 + x) * 4; if (d[i] + d[i + 1] + d[i + 2] > 240) return x; } return -1; }""")
                    if 150 <= x <= 175:
                        break
                    await pg.wait_for_timeout(50)
            await pg.wait_for_timeout(250)
            data = await pg.evaluate(GRAB)
            out.append({'label': label, 'png': data.split(',')[1]})
            if extra in ('song', 'clim', 'clim_all'):
                await pg.wait_for_timeout(5300)  # the row goes away before the next shot
        if paints:
            ko = {'f56': '3도어 (F56)', 'f55': '5도어 (F55)', 'f57': '컨버터블 (F57)', 'f54': '클럽맨 (F54)', 'f60': '컨트리맨 (F60)'}
            for m, v in paints.items():
                out.append({'head': '%s: 선 그림 + %d가지 색' % (ko[m], len(v['paints']))})
                await pg.evaluate("n => [...document.querySelectorAll('#presets button')].find(b => b.dataset.p === n).click()", '경로 없음 (차)')
                await setv(pg, 'carFast', '1')
                await setv(pg, 'm15', False)
                await setv(pg, 'car', m)
                for k in range(len(v['paints']) + 1):
                    await setv(pg, 'paint', str(k))
                    await pg.wait_for_timeout(120)
                    data = await pg.evaluate(GRAB)
                    lab = '선 그림 (흰 선)' if not k else '%s (%s)' % (v['paints'][k - 1]['ko'], v['paints'][k - 1]['code'])
                    out.append({'label': lab, 'png': data.split(',')[1], 'paint': True})
        json.dump(out, open(out_path, 'w'))
        print('errors:', errs, 'shots:', sum(1 for o in out if 'png' in o))
        await b.close()


asyncio.run(main())
