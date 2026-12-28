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
    ('길안내 (화살표 글로우: 남은 거리에 따라 색)', None, None, None),
    ('우회전 1.2 km: 파랑', '기본', {'dist': 1200}, None),
    ('80 m: 연두', '기본', {'dist': 80}, None),
    ('60 m: 주황', '기본', {'dist': 60}, None),
    ('45 m: 진주황', '기본', {'dist': 45}, None),
    ('30 m: 빨강', '기본', {'dist': 30}, None),
    ('글로우 끔: 기본 화살표', '기본', {'dist': 320, '@hud_glow_off': True}, None),
    ('글로우 끔 + 턴 직전 초록', '턴 직전 초록', {'@hud_glow_off': True}, None),
    ('좌회전 (1.5 km)', '기본', {'type': '1', 'dist': 1500, 'road': '강변북로(일산) 방면'}, None),
    ('오른쪽 비스듬히', '기본', {'type': '50', 'dist': 650, 'road': '의정부, 판교 방면'}, None),
    ('긴 이름: 16 px 로 흐르기 (시작)', '긴 이름', {'cam': False}, None),
    ('긴 이름 + Sport: 모드 글씨 앞에서 멈춤', '긴 이름', {'cam': False, 'mode': '1'}, None),
    ('도착', '도착', {}, None),
    ('교차로 그림 (1.1.26~): 터널·지하차도·고가·대교·톨게이트', None, None, None),
    ('터널 진입', '터널 진입', {}, None),
    ('터널 옆길 (오른쪽 진출)', '터널 옆길', {}, None),
    ('지하차도 진입', '지하차도 진입', {}, None),
    ('지하차도 옆길 (왼쪽 진출)', '지하차도 옆길', {}, None),
    ('고가차도 진입', '고가차도 진입', {}, None),
    ('고가차도 옆길', '고가차도 옆길', {}, None),
    ('대교 방면 (고가 그림, 1.1.31)', '대교 진입', {}, None),
    ('톨게이트', '톨게이트', {}, None),
    ('갈림길 (1.1.30): 갈림 화살표', None, None, None),
    ('갈림길 오른쪽', '갈림길 오른쪽', {}, None),
    ('갈림길 왼쪽', '갈림길 왼쪽', {}, None),
    ('차로', None, None, None),
    ('차로 3개', '카메라', {'cam': False}, None),
    ('차로 4개', '차로', {}, None),
    ('차로 5개 (작은 화살표도 글로우)', '차로', {'nl': 5}, None),
    ('차로 8개', '차로', {'nl': 8}, None),
    ('유턴 + 유턴 차로', '유턴', {}, None),
    ('진출 (차로 2개)', '진출', {}, None),
    ('카메라·구간단속', None, None, None),
    ('과속카메라 150 m (차로 3개: 크게)', '카메라', {}, None),
    ('과속카메라 + 과속 중', '카메라 과속', {}, None),
    ('과속카메라 + 차로 5개', '카메라', {'nl': 5}, None),
    ('구간단속: 위쪽 전체, 차선은 아래 줄', '구간단속', {}, None),
    ('구간단속 (정상)', '구간단속', {'secAvg': 74}, None),
    ('구간단속 + 차로 8개 (계기판 속도 오른쪽)', '구간단속', {'nl': 8}, None),
    ('구간단속 + 차로 없음: 아래 다음 턴', '구간단속', {'nl': 0}, None),
    ('앱 화면에서 읽은 카메라 (1.1.6): 거리 그대로, 종류는 표지 아래', None, None, None),
    ('속도 (종류 표시 없음) 30 / 261 m', '카메라', {'camLim': 30, 'camDist': 261, 'spd': 20}, None),
    ('이동식 (티맵 캠코더) 50 / 497 m', '카메라', {'camLim': 50, 'camDist': 497, 'spd': 40, 'camKind': 1}, None),
    ('박스형 50 / 233 m', '카메라', {'camLim': 50, 'camDist': 233, 'spd': 40, 'camKind': 2}, None),
    ('구간 시작 전 80 / 973 m', '카메라', {'camLim': 80, 'camDist': 973, 'spd': 70, 'camKind': 3}, None),
    ('후면 50 / 643 m', '카메라', {'camLim': 50, 'camDist': 643, 'spd': 40, 'camKind': 4}, None),
    ('신호 60 / 398 m', '카메라', {'camLim': 60, 'camDist': 398, 'spd': 50, 'camKind': 5}, None),
    ('후면 통과중', '카메라', {'camLim': 50, 'camDist': 100, 'spd': 40, 'camKind': 4, 'camPass': True}, None),
    ('박스형 + 과속 중', '카메라', {'camLim': 50, 'camDist': 233, 'spd': 62, 'camKind': 2}, None),
    ('박스형 + 차로 5개 (자리 없음: 종류 생략)', '카메라', {'camLim': 50, 'camDist': 233, 'spd': 40, 'camKind': 2, 'nl': 5}, None),
    ('구간 안: 앱의 평균속도 66 · 남은 733 m', '구간단속', {'secLim': 80, 'secAvg': 66, 'secRem': 733, 'spd': 76}, None),
    ('목적지 없이 + 박스형 233 m', '경로 없음 비우기', {'camLim': 50, 'camDist': 233, 'spd': 40, 'camKind': 2}, None),
    ('목적지 없이 + 이동식 497 m', '경로 없음 비우기', {'camLim': 50, 'camDist': 497, 'spd': 40, 'camKind': 1}, None),
    ('목적지 없이 + 구간 시작 전 973 m', '경로 없음 비우기', {'camLim': 80, 'camDist': 973, 'spd': 70, 'camKind': 3}, None),
    ('목적지 없이 + 신호 398 m', '경로 없음 비우기', {'camLim': 60, 'camDist': 398, 'spd': 50, 'camKind': 5}, None),
    ('목적지 없이 + 후면 통과중', '경로 없음 비우기', {'camLim': 50, 'camDist': 100, 'spd': 40, 'camKind': 4, 'camPass': True}, None),
    ('목적지 없이 + 구간 안 (평균 66)', '경로 없음 비우기', {'cam': False, 'sec': True, 'secLim': 80, 'secAvg': 66, 'secRem': 733, 'spd': 76}, None),
    ('안심주행 (목적지 없음): 차·테마와 앱 화면 카메라', None, None, None),
    ('안심주행 차 + 속도 30 / 261 m', '경로 없음 카메라', {'paint': '1', 'camLim': 30, 'camDist': 261, 'spd': 20}, None),
    ('안심주행 차 + 이동식 497 m', '경로 없음 카메라', {'paint': '1', 'camLim': 50, 'camDist': 497, 'spd': 40, 'camKind': 1}, None),
    ('안심주행 차 + 박스형 233 m', '경로 없음 카메라', {'paint': '1', 'camLim': 50, 'camDist': 233, 'spd': 40, 'camKind': 2}, None),
    ('안심주행 차 + 구간 시작 전 973 m', '경로 없음 카메라', {'paint': '1', 'camLim': 80, 'camDist': 973, 'spd': 70, 'camKind': 3}, None),
    ('안심주행 차 + 후면 643 m', '경로 없음 카메라', {'paint': '1', 'camLim': 50, 'camDist': 643, 'spd': 40, 'camKind': 4}, None),
    ('안심주행 차 + 신호 398 m', '경로 없음 카메라', {'paint': '1', 'camLim': 60, 'camDist': 398, 'spd': 50, 'camKind': 5}, None),
    ('안심주행 차 + 후면 통과중', '경로 없음 카메라', {'paint': '1', 'camLim': 50, 'camDist': 100, 'spd': 40, 'camKind': 4, 'camPass': True}, None),
    ('안심주행 차 + 박스형 과속 중', '경로 없음 카메라', {'paint': '1', 'camLim': 50, 'camDist': 233, 'spd': 62, 'camKind': 2}, None),
    ('안심주행 차 + 구간 안 (평균 66)', '경로 없음 구간단속', {'paint': '1', 'secLim': 80, 'secAvg': 66, 'secRem': 733, 'spd': 76}, None),
    ('안심주행 겨울 테마 + 속도 30 / 261 m', '경로 없음 카메라', {'paint': '1', 'theme': '1', 'camLim': 30, 'camDist': 261, 'spd': 20}, None),
    ('안심주행 겨울 테마 + 이동식 497 m', '경로 없음 카메라', {'paint': '1', 'theme': '1', 'camLim': 50, 'camDist': 497, 'spd': 40, 'camKind': 1}, None),
    ('안심주행 겨울 테마 + 박스형 233 m', '경로 없음 카메라', {'paint': '1', 'theme': '1', 'camLim': 50, 'camDist': 233, 'spd': 40, 'camKind': 2}, None),
    ('안심주행 겨울 테마 + 구간 시작 전 973 m', '경로 없음 카메라', {'paint': '1', 'theme': '1', 'camLim': 80, 'camDist': 973, 'spd': 70, 'camKind': 3}, None),
    ('안심주행 겨울 테마 + 후면 643 m', '경로 없음 카메라', {'paint': '1', 'theme': '1', 'camLim': 50, 'camDist': 643, 'spd': 40, 'camKind': 4}, None),
    ('안심주행 겨울 테마 + 신호 398 m', '경로 없음 카메라', {'paint': '1', 'theme': '1', 'camLim': 60, 'camDist': 398, 'spd': 50, 'camKind': 5}, None),
    ('안심주행 겨울 테마 + 후면 통과중', '경로 없음 카메라', {'paint': '1', 'theme': '1', 'camLim': 50, 'camDist': 100, 'spd': 40, 'camKind': 4, 'camPass': True}, None),
    ('안심주행 겨울 테마 + 박스형 과속 중', '경로 없음 카메라', {'paint': '1', 'theme': '1', 'camLim': 50, 'camDist': 233, 'spd': 62, 'camKind': 2}, None),
    ('안심주행 겨울 테마 + 구간 안 (평균 66)', '경로 없음 구간단속', {'paint': '1', 'theme': '1', 'secLim': 80, 'secAvg': 66, 'secRem': 733, 'spd': 76}, None),
    ('안심주행 벚꽃 테마 + 속도 30 / 261 m', '경로 없음 카메라', {'paint': '1', 'theme': '4', 'camLim': 30, 'camDist': 261, 'spd': 20}, None),
    ('안심주행 벚꽃 테마 + 이동식 497 m', '경로 없음 카메라', {'paint': '1', 'theme': '4', 'camLim': 50, 'camDist': 497, 'spd': 40, 'camKind': 1}, None),
    ('안심주행 벚꽃 테마 + 박스형 233 m', '경로 없음 카메라', {'paint': '1', 'theme': '4', 'camLim': 50, 'camDist': 233, 'spd': 40, 'camKind': 2}, None),
    ('안심주행 벚꽃 테마 + 구간 시작 전 973 m', '경로 없음 카메라', {'paint': '1', 'theme': '4', 'camLim': 80, 'camDist': 973, 'spd': 70, 'camKind': 3}, None),
    ('안심주행 벚꽃 테마 + 후면 643 m', '경로 없음 카메라', {'paint': '1', 'theme': '4', 'camLim': 50, 'camDist': 643, 'spd': 40, 'camKind': 4}, None),
    ('안심주행 벚꽃 테마 + 신호 398 m', '경로 없음 카메라', {'paint': '1', 'theme': '4', 'camLim': 60, 'camDist': 398, 'spd': 50, 'camKind': 5}, None),
    ('안심주행 벚꽃 테마 + 후면 통과중', '경로 없음 카메라', {'paint': '1', 'theme': '4', 'camLim': 50, 'camDist': 100, 'spd': 40, 'camKind': 4, 'camPass': True}, None),
    ('안심주행 벚꽃 테마 + 박스형 과속 중', '경로 없음 카메라', {'paint': '1', 'theme': '4', 'camLim': 50, 'camDist': 233, 'spd': 62, 'camKind': 2}, None),
    ('안심주행 벚꽃 테마 + 구간 안 (평균 66)', '경로 없음 구간단속', {'paint': '1', 'theme': '4', 'secLim': 80, 'secAvg': 66, 'secRem': 733, 'spd': 76}, None),
    ('회전교차로', None, None, None),
    ('회전교차로 3번째 출구', '회전교차로', {}, None),
    ('회전교차로 1번째 출구 (오른쪽)', '회전교차로', {'type': '28', 'angle': 90}, None),
    ('회전교차로 U턴', '회전교차로', {'type': '6', 'angle': 180}, None),
    ('구분선 아래 줄', None, None, None),
    ('곡이 바뀜 (5초)', '기본', {'dist': 320}, 'song'),
    ('공조 바뀜 (4초): 차에서 오는 값', '기본', {'dist': 320}, 'clim'),
    ('공조: 모든 자리', '기본', {'dist': 320}, 'clim_all'),
    ('Sport: 회전수 3,400', '기본', {'dist': 320, 'mode': '1', 'rpm': 3400}, None),
    ('Sport: 6,300 (빨강)', '기본', {'dist': 320, 'mode': '1', 'rpm': 6300}, None),
    ('Green 모드 (초록 구분선)', '기본', {'dist': 320, 'mode': '2'}, None),
    ('기어 (S·M 은 고른 동안, 나머지는 4초)', '기어 S 4단 (안내 중)', {}, None),
    ('기어 R (경로 없음)', '기어 R (4초)', {}, None),
    ('RPM 게이지 (이 화면만, 1.0.11)', None, None, None),
    ('RPM 게이지 2,100', '기본', {'mode': '1', 'rpm': 2100, '@+hud_shiftview': False}, None),
    ('RPM 게이지 5,600 (변속등)', '기본', {'mode': '1', 'rpm': 5600, '@+hud_shiftview': False}, None),
    ('RPM 게이지 6,300 (변속: 빨강)', '기본', {'mode': '1', 'rpm': 6300, '@+hud_shiftview': False}, None),
    ('변속 표시 (경로 없음, Sport 6,400)', '변속 표시 (Sport)', {'paint': '1'}, None),
    ('목적지 없이 주행', None, None, None),
    ('차 (선 그림) + 동·도로·주행시간', '경로 없음 (차)', {'paint': '0'}, None),
    ('차 (색) + 동·도로·주행시간', '경로 없음 (차)', {'paint': '1'}, None),
    ('차가 지나가는 중', '경로 없음 (차)', {'paint': '1', 'carFast': '30'}, 'move'),
    ('차 + 과속카메라 (크게)', '경로 없음 카메라', {'paint': '1'}, None),
    ('차 + 과속카메라, 과속 중', '경로 없음 카메라', {'paint': '1', 'over': True}, None),
    ('차 + 카메라 없이 과속', '경로 없음 과속', {'paint': '1'}, None),
    ('차 + 구간단속 (크게)', '경로 없음 구간단속', {'paint': '1'}, None),
    ('가운데 지금 곡', '경로 없음 노래', {}, 'song'),
    ('가운데 비우기 + 과속카메라 (크게)', '경로 없음 비우기', {}, None),
    ('가운데 비우기 + 구간단속 (크게)', '경로 없음 비우기', {'cam': False, 'sec': True, 'secAvg': 86, 'secRem': 3200}, None),
    ('가운데 비우기 + 과속 중', '경로 없음 비우기', {'over': True}, None),
    ('계절 테마 (경로 없음)', None, None, None),
    ('겨울 - 눈 덮인 마을', '경로 없음 (차)', {'paint': '1', 'theme': '1'}, None),
    ('겨울 - 웨스트민스터', '경로 없음 (차)', {'paint': '1', 'theme': '2'}, None),
    ('봄 - 벚꽃 한옥', '경로 없음 (차)', {'paint': '1', 'theme': '4'}, None),
    ('가을 - 은행나무 공원', '경로 없음 (차)', {'paint': '1', 'theme': '7'}, None),
]

GRAB = """() => { const h = document.getElementById('hud'); return h.toDataURL('image/png'); }"""


async def menu_id(pg, f):  # the menu row's checkbox for a switch file (the rows move when rows are added)
    return await pg.evaluate("""f => { const s = [...document.querySelectorAll('#menu label small')].find(e => e.textContent === f);
                                return s ? s.parentElement.htmlFor : null; }""", f)


async def setmenu(pg, f, off):  # a "..._off" row: ticked = on, so off = unticked
    i = await menu_id(pg, f)
    assert i, f
    await setv(pg, i, not off)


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
            await setv(pg, 'gear', '0')
            await setv(pg, 'shift', '3')
            await setmenu(pg, '+hud_shiftview', True)  # the RPM gauge screen off unless the shot asks
            await setv(pg, 'carFast', '1')
            await setv(pg, 'car', 'f54')
            await setmenu(pg, 'hud_car_move_off', extra != 'move')  # the car stands in the middle unless moving
            await setmenu(pg, 'hud_glow_off', False)
            await setv(pg, 'theme', '0')
            await setv(pg, 'spd', 50)
            await setv(pg, 'scr', True)  # 1.1.6: the camera as the app's screen shows it
            await setv(pg, 'camKind', 0)
            await setv(pg, 'camPass', False)
            await pg.evaluate("n => [...document.querySelectorAll('#presets button')].find(b => b.dataset.p === n).click()", preset)
            await pg.wait_for_timeout(100)
            for k, v in sets.items():
                if k[0] == '@':  # a menu switch file: True = its "_off" file present
                    await setmenu(pg, k[1:], v)
                else:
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
            await pg.wait_for_timeout(1000)  # two screen-camera reads (250 ms apart) before it shows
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
                await setmenu(pg, 'hud_car_move_off', True)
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
