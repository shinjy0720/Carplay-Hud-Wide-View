#!/usr/bin/env python3
"""Wide View 0.2: its own rows in the 2.0 car menu, and the whole menu in Korean. Run by patch20.py on a 2.0 tree.

    CarPlay Advanced Settings > Wide View (HUD)
        Wide View picture, Arrival time and distance, Lane guidance, Street and drive time (no route), Song title on a change,
        Green blink near the turn, Speed cameras and zones, Car moves (no route), Middle without a route >
    Middle without a route: Song now (always) / Song now (on a change) / Nothing / 3-door (F56) / 5-door (F55) / Convertible (F57) /
        Clubman (F54) / Countryman (F60)   (file wideview_car: no file / chg / nil / f56 / f55 / f57 / f54 / f60)

Every row is a switch file in the menu's folder that rgwide.cpp reads again within 5 s (the "..._off" files: present = off). Ids 800..853 and 860..979
and texts 300..330 are unused by 2.0 (its highest: id 756, text 184).

Korean: src/menu_texts/ko.json (the 2.0 rows and ours), used for every HMI language: the car's menu reads Korean whatever language
iDrive is set to (as 0.1's ko_wide.py did). The file has no Hangul font problem: the HMI draws Korean with its own fonts.
"""
import json
import os
import re

ROWS = [  # (file, label in English, label in Korean); ticked = the file absent ("+file": present)
    ('wideview_off', 'Wide View picture', 'Wide View 화면'),
    ('hud_eta_off', 'Arrival time and distance', '도착시간·남은거리'),
    ('hud_lanes_off', 'Lane guidance', '차로 안내'),
    ('hud_offnavi_off', 'Street and drive time (no route)', '경로 없을 때 동·도로·주행시간'),
    ('hud_song_off', 'Song title on a change', '곡이 바뀌면 가수 - 제목 5초'),
    ('hud_blink_off', 'Green blink near the turn', '턴 직전 초록 깜빡임'),
    ('hud_adas_off', 'Speed cameras and zones', '과속·구간단속 카메라'),
    ('hud_car_move_off', 'Car moves (no route)', '경로 없을 때 차 움직이기'),
    ('hud_climate_off', 'Climate on a change', '공조 바뀔 때 표시'),
    ('hud_tacho_off', 'Rev counter in Sport mode', 'Sport 모드에서 회전수 막대'),
    ('+most_capture', 'MOST capture (climate)', 'MOST 기록 (공조 찾기용, 재시작 후)'),  # "+": ticked = the file present
]
MIDS = [  # (word or None for no file, English, Korean)
    (None, 'Song now (always)', '지금 곡 (항상)'),
    ('chg', 'Song now (on a change)', '지금 곡 (바뀔 때만)'),
    ('nil', 'Nothing', '비우기'),
    ('f56', '3-door (F56)', '3도어 (F56)'),
    ('f55', '5-door (F55)', '5도어 (F55)'),
    ('f57', 'Convertible (F57)', '컨버터블 (F57)'),
    ('f54', 'Clubman (F54)', '클럽맨 (F54)'),
    ('f60', 'Countryman (F60)', '컨트리맨 (F60)'),
]
ACT_SUB, ST_SUB, CMP_SUB, TXM_SUB, TXT_SUB = 800, 801, 802, 803, 300
# 0.2.0-beta.19: each model's paints (device/gen_cars.py, device/art/cars_color/colors.json): "Middle without a route" gets one button a
# model ("3도어 (F56) 색상 >"), each to a list of radios: the line art, then the paints. A pick sets the model too (wideview_car) and
# the paint (wideview_color_<model>: its number, none = the line art)
CAR_KO = {'f56': '3도어 (F56)', 'f55': '5도어 (F55)', 'f57': '컨버터블 (F57)', 'f54': '클럽맨 (F54)', 'f60': '컨트리맨 (F60)'}
CAR_ORDER = ['f56', 'f55', 'f57', 'f54', 'f60']
PAINTS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'device', 'art', 'cars_color', 'colors.json'),
                        encoding='utf-8'))


def col_state(m):  # state, hmiAction, its button, text model, text
    return 1400 + m, 1410 + m, 1420 + m, 1430 + m, 380 + m


def col_ids(m, j):  # j 0 = the line art, 1.. the paints: action, component, bool model, text model, text
    k = m * 20 + j
    return 1000 + k, 1100 + k, 1200 + k, 1300 + k, 400 + k


def col_rows():  # (model index, model, j, Korean label)
    out = []
    for m, car in enumerate(CAR_ORDER):
        out.append((m, car, 0, '선 그림 (흰 선)'))
        for j, p in enumerate(PAINTS[car]['paints']):
            out.append((m, car, j + 1, '%s (%s)' % (p['ko'], p['code'])))
    return out
ACT_MID, ST_MID, CMP_MID, TXM_MID, TXT_MID = 850, 851, 852, 853, 310
TXT_SUB_HELP = 330
# 0.2.0-beta.18: "USB에서 업데이트" and "로그 USB에 옮기기" in the first screen, above "Restart to apply" (MINI Custom App 1.6.39 / 1.6.48)
USB_ROWS = [  # (action, component, bool model, text model, text, English, Korean)
    (990, 996, 992, 994, 360, 'Update from USB', 'USB에서 업데이트'),
    (991, 997, 993, 995, 361, 'Copy logs to USB', '로그 USB에 옮기기'),
]


def row_ids(k):  # action, component, bool model, text model, text
    return 900 + k, 920 + k, 940 + k, 960 + k, 340 + k  # ids 900..979, texts 340..359: up to 20 rows


def mid_ids(j):
    return 860 + j, 870 + j, 880 + j, 890 + j, 311 + j


# the 2.0 menu in Korean (src/texts.py TEXTS); tester-only explanations shortened
KO = {
    1: 'CP HUD 고급설정', 2: 'CarPlay 전체 화면', 105: '턴 화살표', 5: '클러스터·HUD 턴 화살표', 111: '화살표 모양',
    19: '턴까지 채우기', 20: '턴 직전 깜빡임', 112: '효과 색', 22: '자동', 23: '회색', 24: '검정',
    18: 'HUD·클러스터 지도 (베타)', 108: '지도 또는 턴 카드 사용', 109: '표시', 34: 'HUD에 지도', 58: '클러스터에 지도',
    60: 'HUD에 길안내', 181: '클러스터에 길안내', 106: '지도 설정', 35: '지도 크기', 36: '보통', 37: 'HUD 전체',
    42: '지도 배율', 43: '작게: 넓은 지도', 44: '중간', 45: '크게: 읽기 쉬움', 46: '지도 선명도', 47: '보통 (1x)',
    140: '1.25x', 48: '선명 (1.5x)', 141: '1.75x', 142: '길안내 설정', 143: '지도와 함께', 144: 'Apple 지도 방식', 145: 'Waze 방식',
    146: '아이폰이 그린 그대로 지도 위 턴 막대. Apple 지도와 Waze. 재시작 후 적용.',
    147: 'Apple 지도 턴 카드만: 화살표, 거리, 도로. 회색 배경은 뺌. 경로 없으면 표시 안 함. 재시작 후 적용.',
    148: 'Waze 검은 턴 막대만: 화살표와 거리. 아래 지도는 뺌. 턴이 가까워질 때만 표시. 재시작 후 적용.',
    49: '가장 선명 (2x)', 38: '지도 색 수', 39: '64색', 40: '128색', 183: '1024색', 184: '2048색', 41: '모든 색',
    50: '턴 근처에서도 지도 유지', 61: '지도 배경 검정', 51: '시험용 옵션', 52: 'MOST 방식', 27: '자동',
    53: '타입 0 (제어)', 54: '타입 1 (MOST High)', 149: '타입 4 (묶음)', 150: '크기 시험',
    151: '2~63 KB 시험 그림을 2초씩 지도 위로 보냄. 로그 참고.', 152: 'Check Control 필터',
    153: 'Check Control 팝업을 로그에 남김. cc_filter의 ID는 안 띄움. 기본 꺼짐. 재시작 후 적용.', 154: '대기 시간',
    155: '클러스터 호출 사이 시간. 응답 대기: 응답이 오면 다음 호출. 시간: 응답과 상관없이 그때. 재시작 후 적용.',
    156: '응답 대기', 157: '10 ms', 158: '20 ms', 159: '50 ms', 160: '75 ms', 161: 'FPS 표시',
    162: '지도 그림 구석에 1~100 번호를 씀. 초당 그림 수 확인용. 재시작 후 적용.', 163: '시험 영상',
    164: '아이폰 없이 15초 움직이는 시험 그림을 지도 위로 재생. 초당 그림 수는 로그에.', 165: '비면 바로 그림',
    166: '클러스터가 이전 그림을 받으면 바로 최신 지도 그림을 보냄(기본 켜짐). 지연 감소. 재시작 후 적용.',
    167: '그림 전 지우기 생략', 168: '첫 그림 뒤로는 지우기를 뺌: 그림당 호출 1번. 재시작 후 적용.', 169: '프레임 수',
    170: '아이폰이 지도로 보내는 초당 그림 수(기본 25). 많으면 지연은 줄지만 헤드유닛 부담이 큼. 재시작 후 적용.',
    171: '10 fps', 172: '15 fps', 173: '20 fps', 176: '25 fps', 177: '30 fps', 178: '40 fps', 179: '길안내 중에만 지도',
    180: '아이폰이 경로 안내 중일 때만 지도를 보여 줌. Waze는 안내 정보를 안 보낼 수 있음: 그때는 지도 없음. 바로 적용.',
    55: '모든 호출을 MOST High로', 25: 'HUD 디버그 로그', 56: 'clusterhud 상세 로그', 59: '다이얼 줌 예전 핀치 방식',
    26: '차량 및 HUD 종류', 28: 'BMW 6WA 클러스터', 29: 'BMW 6WB 클러스터', 30: 'MINI 6WB 전자식 계기판 + HUD', 33: 'BMW 6WB, HUD만',
    31: 'MINI 6WA 아날로그 계기판 + HUD', 9: 'iDrive 컨트롤러', 3: 'CarPlay에서 다이얼 기울이기', 16: '다이얼 돌려 지도 줌', 57: '줌 방향 반대로',
    10: '터치패드', 4: '터치패드 사용', 11: '탭하여 선택', 7: '두 손가락 탭으로 뒤로', 12: '터치패드 감도', 13: '낮음',
    14: '중간', 15: '높음', 32: 'CarPlay 다시 연결', 6: '재시작하여 적용',
    64: 'CarPlay를 창 대신 화면 전체로. 재시작 후 적용.',
    107: '아이폰의 다음 턴을 클러스터와 HUD에 화살표로 보여 주고 모양을 정함.',
    69: 'CarPlay 지도나 아이폰 턴 카드를 HUD 또는 클러스터에 표시.',
    70: '차의 계기판 종류. 재시작 후 적용.',
    71: 'CarPlay에서 다이얼 기울이기, 다이얼 줌, 터치패드.',
    72: 'CarPlay 연결을 끊고 다시 연결. 몇 초 걸리며 헤드유닛은 계속 동작.',
    73: '바꾼 설정이 모두 적용되도록 헤드유닛 재시작. 약 1분, 정차 중에 하세요.',
    74: '다이얼을 기울여 CarPlay에서 이동. 재시작 후 적용.', 77: '컨트롤러 터치패드를 CarPlay에서 사용하고 반응을 설정.',
    78: '터치패드를 밀어 CarPlay에서 이동. 재시작 후 적용.', 79: '터치패드를 탭하면 다이얼 누르기처럼 선택.',
    80: '두 손가락으로 탭하면 뒤로.', 81: '한 번 밀 때 선택이 움직이는 정도.',
    110: 'CarPlay가 HUD나 클러스터용 지도·턴 카드를 그리게 함. 꺼져 있으면 아래 항목은 흐리게. 재시작 후 적용.',
    66: 'HUD에 CarPlay 실시간 지도.', 67: '클러스터에 CarPlay 지도 (G30, Supra).', 68: 'HUD에 경로 안내. Apple 지도와 Waze만.',
    182: '클러스터에 경로 안내. Apple 지도와 Waze만.', 82: 'HUD 또는 MINI 클러스터 지도 칸에서 지도가 차지하는 크기. 재시작 후 적용.',
    83: '아이폰이 도로와 이름을 그리는 크기. 크면 읽기 쉽지만 보이는 범위가 좁음. 재시작 후 적용.',
    84: '아이폰이 크게 그리고 헤드유닛이 줄임: 선이 가늘지만 부담이 큼. 재시작 후 적용.',
    85: '기본은 모든 색(BMW 6WB는 4096). 색이 적으면 그림이 작아 보내기 쉬움. 재시작 후 적용.',
    86: '켜면 턴이 가까워도 지도 유지. 끄면 턴 근처에서 화살표가 지도를 덮음. 재시작 후 적용.',
    87: 'HUD 지도와 턴 카드를 항상 야간 색으로. HUD에서 검정은 빛나지 않아 도로와 화살표만 보임. 재시작 후 적용.',
    91: '시험과 버그 보고용. 요청이 없으면 그대로 두세요.', 92: '클러스터와 HUD를 스스로 찾음. 대부분 차에 맞음.',
    93: '아날로그 계기 사이 컬러 화면 (옵션 6WA).', 94: '완전 디지털 클러스터 (옵션 6WB), HUD 없음.',
    95: 'MINI 전자식(디지털) 계기판과 HUD.', 96: '완전 디지털 클러스터와 HUD: 화살표는 HUD에만.',
    97: 'MINI 아날로그 계기판(가운데 컬러 화면)과 HUD.', 98: 'BMW가 화살표를 그리는 안내 칸에 지도.', 99: 'HUD 전체에 지도. 예전 클러스터 소프트웨어에서만.',
    100: 'MOST 버스로 그림을 보내는 방식. 요청이 없으면 자동.', 101: '작은 호출도 MOST High로 보냄(보통은 타입 0).',
    102: 'HUD 메시지를 로그에 기록 (버그 보고용).', 103: 'clusterhud 서비스 로그를 자세히 (버그 보고용).',
    104: '다이얼 줌을 CarPlay 자체 줌 대신 예전 두 손가락 핀치로.', 65: '아이폰의 다음 턴을 BMW 내비처럼 화살표로.',
    89: '턴이 가까워질수록 채워짐. 재시작 후 적용.', 90: '턴 근처에서 효과 색으로 깜빡임. 재시작 후 적용.',
    113: '이 클러스터에서 밤낮으로 가장 잘 보이는 색.', 114: '클러스터 자체의 흐린 색. 안 가는 길처럼 보일 수 있음.',
    115: '채운 부분이 어두워져 화살표가 줄어드는 것처럼 보임.',
}


def once(s, a, b, tag):
    n = s.count(a)
    if n != 1:
        raise SystemExit('[menu20] %s: anchor found %d times: %r' % (tag, n, a[:70]))
    return s.replace(a, b)


def xml(s):
    acts = ['<hmiAction id="%d" target="%d"/>' % (ACT_SUB, ST_SUB), '<hmiAction id="%d" target="%d"/>' % (ACT_MID, ST_MID)]
    acts += ['<raAction id="%d"/>' % row_ids(k)[0] for k in range(len(ROWS))]
    acts += ['<raAction id="%d"/>' % mid_ids(j)[0] for j in range(len(MIDS))]
    acts += ['<raAction id="%d"/>' % r[0] for r in USB_ROWS]
    acts += ['<hmiAction id="%d" target="%d"/>' % (col_state(m)[1], col_state(m)[0]) for m in range(len(CAR_ORDER))]
    acts += ['<raAction id="%d"/>' % col_ids(m, j)[0] for m, car, j, lab in col_rows()]
    mods = ['<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (TXM_SUB, TXT_SUB),
            '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (TXM_MID, TXT_MID)]
    for k in range(len(ROWS)):
        a, c, m, t, x = row_ids(k)
        mods += ['<raBoolModel id="%d"/>' % m, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x)]
    for j in range(len(MIDS)):
        a, c, m, t, x = mid_ids(j)
        mods += ['<raBoolModel id="%d"/>' % m, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x)]
    for a, c, m, t, x, en, kr in USB_ROWS:
        mods += ['<raBoolModel id="%d"/>' % m, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x)]
    for m in range(len(CAR_ORDER)):
        st, ha, bt, tm, tx = col_state(m)
        mods += ['<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (tm, tx)]
    for m, car, j, lab in col_rows():
        a, c, bm, tm, tx = col_ids(m, j)
        mods += ['<raBoolModel id="%d"/>' % bm, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (tm, tx)]
    m = re.search(r'\n([ \t]*)<raAction id="266"/>', s)
    ind = m.group(1)
    s = once(s, '\n%s<raAction id="266"/>' % ind, '\n%s<raAction id="266"/>' % ind + ''.join('\n' + ind + a for a in acts), 'actions')
    s = once(s, '\n%s<raBoolModel id="267"/>' % ind, '\n%s<raBoolModel id="267"/>' % ind + ''.join('\n' + ind + a for a in mods), 'models')
    # the entry in the main menu, under "HUD and cluster map"
    m = re.search(r'\n([ \t]*)<button action="80" id="83" [^>]*/>', s)
    ci = m.group(1)
    s = once(s, m.group(0), m.group(0) + '\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, ACT_SUB, CMP_SUB, TXM_SUB), 'entry')
    si = ci[:-4] if len(ci) >= 4 else ''
    rows = ''.join('\n%s<checkbox action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + row_ids(k)[:4]) for k in range(len(ROWS)))
    rows += '\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, ACT_MID, CMP_MID, TXM_MID)
    radios = ''.join('\n%s<radiobutton action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + mid_ids(j)[:4])
                     for j in range(len(MIDS)))
    radios += ''.join('\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, col_state(m)[1], col_state(m)[2], col_state(m)[3])
                      for m in range(len(CAR_ORDER)))  # beta.19: the paints, a list a model
    states = ('\n%s<hmiState id="%d" text="Wide View (HUD)" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
              % (si, ST_SUB, TXM_SUB, si, rows, si, si))
    states += ('\n%s<hmiState id="%d" text="Middle without a route" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
               % (si, ST_MID, TXM_MID, si, radios, si, si))
    for m in range(len(CAR_ORDER)):  # beta.19: one list of paints a model
        st, ha, bt, tm, tx = col_state(m)
        rb = ''.join('\n%s<radiobutton action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + col_ids(m, j)[:4])
                     for mm, car, j, lab in col_rows() if mm == m)
        states += ('\n%s<hmiState id="%d" text="Paint" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
                   % (si, st, tm, si, rb, si, si))
    m = re.search(r'<hmiState id="81" .*?</hmiState>', s, re.S)
    s = s[:m.end()] + states + s[m.end():]
    # 0.2.0-beta.15: no "HUD and cluster map (beta) >" in CarPlay Advanced Settings (the CarPlay map is not in our release; Wide View's
    # entry, put right after it above, stays)
    s, n = re.subn(r'\n[ \t]*<button action="80" id="83" model="82"[^>]*/>', '', s)
    assert n == 1, 'the map entry: %d' % n
    # 0.2.0-beta.18 (the user, 12/16): no "Turn arrows >" (action 510) and no "iDrive controller >" (action 40) in the menu
    for a in ('510', '40'):
        s, n = re.subn(r'\n[ \t]*<button action="%s" [^>]*/>' % a, '', s)
        assert n == 1, 'the entry %s: %d' % (a, n)
    # beta.18: the car types of a MINI with a HUD only, as MINI Custom App had them: MINI 6WA (analogue) + HUD (action 128, hud_car
    # mini) and MINI 6WB (digital) + HUD (action 127, hud_car mini_6wb; cpm.cpp kCars and hud.h readCar in patch20.py)
    m = re.search(r'(<hmiState id="121" [^>]*>\s*<components>)(.*?)(\s*</components>)', s, re.S)
    rb = dict((a, l) for l, a in re.findall(r'(\n[ \t]*<radiobutton action="(\d+)"[^>]*/>)', m.group(2)))
    assert '128' in rb and '127' in rb, 'car type radios: %r' % list(rb)
    s = s[:m.start(2)] + rb['128'] + rb['127'] + s[m.end(2):]
    # beta.18: the entry row in ConnectedDrive (MINI Connected), after "Vehicle Apps" (state 50, focus 7514: MINI Custom App's
    # patch/menu_location.py, car-tested) instead of the Media list
    s, n = re.subn(r'(<pluginApp [^>]*)insertStateID="\d+" insertAfterFocusID="\d+"', r'\1insertStateID="50" insertAfterFocusID="7514"', s)
    assert n == 1, 'pluginApp: %d' % n
    # beta.18: the USB rows above "Restart to apply" (button action 9) in the first screen
    m = re.search(r'\n([ \t]*)<button action="9" id="25" [^>]*/>', s)
    assert m, 'Restart to apply'
    usb = ''.join('\n%s<checkbox action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((m.group(1),) + r[:4]) for r in USB_ROWS)
    s = s[:m.start()] + usb + s[m.start():]
    return s


def texts(s, ko_path):
    add = {TXT_SUB: 'Wide View (HUD)', TXT_MID: 'Middle without a route'}
    ko = dict(KO)
    ko.update({TXT_SUB: 'Wide View (HUD)', TXT_MID: '경로 없을 때 가운데 화면'})
    for k, (f, en, kr) in enumerate(ROWS):
        add[row_ids(k)[4]] = en
        ko[row_ids(k)[4]] = kr
    for j, (w, en, kr) in enumerate(MIDS):
        add[mid_ids(j)[4]] = en
        ko[mid_ids(j)[4]] = kr
    for a, c, m, t, x, en, kr in USB_ROWS:
        add[x] = en
        ko[x] = kr
    for m, car in enumerate(CAR_ORDER):
        add[col_state(m)[4]] = '%s paint' % car.upper()
        ko[col_state(m)[4]] = '%s 색상' % CAR_KO[car]
    for m, car, j, lab in col_rows():
        add[col_ids(m, j)[4]] = lab
        ko[col_ids(m, j)[4]] = lab
    body = ''.join('    %d: %r,\n' % (k, v) for k, v in sorted(add.items()))
    s = once(s, "TEXTS = {\n", "TEXTS = {\n    # Wide View 0.2 (v2/menu20.py)\n" + body, 'TEXTS')
    # Korean for every language (Wide View: the iDrive language does not matter), each file keeping its own 100000 name
    s = once(s, "def translation(lang):\n",
             "def translation(lang):  # Wide View 0.2: Korean in every language (v2/menu20.py)\n"
             "    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'menu_texts', 'ko.json')\n"
             "    with open(path, encoding='utf-8') as f:\n"
             "        t = {int(k): v for k, v in json.load(f).items()}\n"
             "    t[100000] = '한국어' if lang == 'ko-KR' else NAMES.get(FILE_OF.get(lang), 'English')\n"
             "    return t\n\n\ndef translation_upstream(lang):\n", 'translation')
    s = once(s, "LANGS = ['de',", "LANGS = ['ko-KR', 'de',", 'LANGS')
    with open(ko_path, 'w', encoding='utf-8') as f:
        json.dump({str(k): v for k, v in sorted(ko.items())}, f, ensure_ascii=False, indent=1)
    return s


def cpm(s):
    rows = ',\n'.join('  { "%s", %du, %du, %s }' % (f.lstrip('+'), row_ids(k)[0], row_ids(k)[2], 'true' if f[0] == '+' else 'false')
                      for k, (f, en, kr) in enumerate(ROWS))
    mids = ',\n'.join('  { %s, %du, %du }' % ('"%s"' % w if w else '0', mid_ids(j)[0], mid_ids(j)[2]) for j, (w, en, kr) in enumerate(MIDS))
    labels = ', '.join('"%s"' % en for f, en, kr in ROWS)
    code = r'''
// ---- Wide View 0.2 (Carplay-Hud-Wide-View v2/menu20.py): its rows, switch files that rgwide.cpp reads within 5 s ------------------
struct WvRow {
  const char *file;
  unsigned action, model;
  bool present;  // ticked = the file present (most_capture), else ticked = the "..._off" file absent
};
const WvRow kWvRows[] = {
%s
};
const char *const kWvLabels[] = { %s };
const int kWvRowN = sizeof kWvRows / sizeof kWvRows[0];
struct WvMid {
  const char *file;
  unsigned action, model;
};
const WvMid kWvMids[] = {  // wideview_car: no file, chg, nil, f56 ...
%s
};
const int kWvMidN = sizeof kWvMids / sizeof kWvMids[0];
bool wvRowOn(int k) {  // ticked = the "..._off" file absent (most_capture: present)
  char p[160];
  snprintf(p, sizeof p, "%%s/%%s", kCfgDir, kWvRows[k].file);
  return flagGet(p) == kWvRows[k].present;
}
int wvMidLevel() {
  char p[160], w[8] = { 0 };
  snprintf(p, sizeof p, "%%s/wideview_car", kCfgDir);
  int fd = open(p, 0);  // O_RDONLY
  if (fd < 0)
    return 0;
  long n = read(fd, w, 7);
  close(fd);
  for (int j = 1; j < kWvMidN; j++)
    if (n >= 3 && w[0] == kWvMids[j].file[0] && w[1] == kWvMids[j].file[1] && w[2] == kWvMids[j].file[2])
      return j;
  return 0;
}
bool wvRowSet(int k) {
  char p[160];
  snprintf(p, sizeof p, "%%s/%%s", kCfgDir, kWvRows[k].file);
  bool on = !wvRowOn(k);
  flagSet(p, on == kWvRows[k].present);
  if (k == 0 && on) {  // Wide View on again: the bootloop guard's mark goes (boot.sh wrote it with wideview_off)
    snprintf(p, sizeof p, "%%s/wv_guard_off", kCfgDir);
    if (flagGet(p)) {
      unlink(p);
      logLine("CarPlayMenu: Wide View: on again after the bootloop guard turned it off");
    }
  }
  g_app->updateModel(kWvRows[k].model, on);
  char b[120];
  snprintf(b, sizeof b, "CarPlayMenu: Wide View: %%s -> %%s", kWvLabels[k], on ? "ON" : "OFF");
  logLine(b);
  return true;
}
bool wvMidSet(int k) {
  char p[160];
  snprintf(p, sizeof p, "%%s/wideview_car", kCfgDir);
  if (!kWvMids[k].file)
    unlink(p);
  else {
    int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0666);
    if (fd >= 0) {
      long w = write(fd, kWvMids[k].file, 3);
      (void)w;
      close(fd);
    }
  }
  for (int j = 0; j < kWvMidN; j++)
    g_app->updateModel(kWvMids[j].model, j == k);
  char b[96];
  snprintf(b, sizeof b, "CarPlayMenu: Wide View: middle without a route -> %%s", kWvMids[k].file ? kWvMids[k].file : "song");
  logLine(b);
  return true;
}
template <int K>
bool onWvRow(void *, const bmw::Parcel &) {
  return wvRowSet(K);
}
template <int K>
bool onWvMid(void *, const bmw::Parcel &) {
  return wvMidSet(K);
}
// 0.2.0-beta.18: "USB에서 업데이트" / "로그 USB에 옮기기" (MINI Custom App 1.6.39 / 1.6.48 patch/hud_usb.py, on 2.0): v2/usb20.sh (hudusb20.h)
// written to /dev/shmem/carplaymenu-usb.sh, a request (/dev/shmem/carplaymenu-usbreq "USB2 <act>") for Wide View in mm-ipod (root,
// v2/rgwide.cpp usbWatch) to start it; nobody takes it in 3 s (no CarPlay connection): started here. Result "ok ...": ticked 5 s.
#include "hudusb20.h"
namespace usbup {
const unsigned kAct = @UA@u, kModel = @UM@u, kActLogs = @LA@u, kModelLogs = @LM@u;
const char *volatile g_act = "update";
volatile unsigned g_model = kModel;
const char *const kScript = "/dev/shmem/carplaymenu-usb.sh";
const char *const kReq = "/dev/shmem/carplaymenu-usbreq";
const char *const kRes = "/dev/shmem/carplaymenu-usb.result";
volatile int g_busy;
volatile unsigned g_runs;
int result(char *line, unsigned cap) {  // 0 none yet, 1 running, 2 ok, 3 fail
  int fd = open(kRes, 0);
  if (fd < 0)
    return 0;
  long n = read(fd, line, cap - 1);
  close(fd);
  if (n <= 0)
    return 0;
  line[n] = 0;
  for (long i = 0; i < n; i++)
    if (line[i] == '\n')
      line[i] = 0;
  return line[0] == 'r' ? 1 : line[0] == 'o' ? 2 : line[0] == 'f' ? 3 : 0;
}
bool writeScript() {
  int fd = open(kScript, O_WRONLY | O_CREAT | O_TRUNC, 0755);
  if (fd < 0)
    return false;
  long n = (long)sizeof kUsbSh - 1;
  bool ok = write(fd, kUsbSh, (unsigned long)n) == n;
  close(fd);
  chmod(kScript, 0755);
  return ok;
}
void *thread(void *) {
  unsigned run = __atomic_add_fetch(&g_runs, 1, __ATOMIC_ACQ_REL);
  char m[220], line[180];
  unlink(kRes);
  if (!writeScript()) {
    logLine("CarPlayMenu: USB: the script could not be written to /dev/shmem");
    g_busy = 0;
    return 0;
  }
  char r[40];
  int k = snprintf(r, sizeof r, "USB2 %%s\n", g_act);
  int fd = open(kReq, O_WRONLY | O_CREAT | O_TRUNC, 0666);
  if (fd >= 0) {
    long w = write(fd, r, (unsigned long)k);
    (void)w;
    close(fd);
  }
  int st = 0;
  for (int t = 0; t < 15 && !(st = result(line, sizeof line)); t++)
    usleep(200000);
  if (!st) {
    unlink(kReq);
    usleep(400000);  // taken just now: usb20.sh writes "run" first
    st = result(line, sizeof line);
  }
  if (!st) {
    int pid = spawnl(3 /* P_NOWAITO */, "/bin/ksh", "ksh", kScript, g_act, "hmi", (char *)0);
    snprintf(m, sizeof m, "CarPlayMenu: USB: not taken by Wide View in mm-ipod (no CarPlay connection?): usb20.sh started here (pid %%d)", pid);
    logLine(m);
    if (pid == -1) {
      logLine("CarPlayMenu: USB: the menu may not start it: connect CarPlay and press it again");
      g_busy = 0;
      return 0;
    }
  } else
    logLine("CarPlayMenu: USB: usb20.sh started by Wide View in mm-ipod");
  for (unsigned t = 0; t < 1800u; t++) {  // 3 minutes (an install takes about one)
    st = result(line, sizeof line);
    if (st >= 2)
      break;
    usleep(100000);
  }
  snprintf(m, sizeof m, "CarPlayMenu: USB: %%s", st >= 2 ? line : "no answer from usb20.sh in 3 min (see /dev/shmem/carplaymenu-usb.log)");
  logLine(m);
  g_busy = 0;
  if (st == 2 && g_app) {
    unsigned md = g_model;
    g_app->updateModel(md, true);
    usleep(5000000);
    if (g_runs == run)
      g_app->updateModel(md, false);
  }
  return 0;
}
bool start(const char *act, unsigned model) {
  if (g_app)
    g_app->updateModel(model, false);
  if (__atomic_exchange_n(&g_busy, 1, __ATOMIC_ACQ_REL)) {
    logLine("CarPlayMenu: USB: busy with the last one");
    return true;
  }
  g_act = act;
  g_model = model;
  logLine(act[0] == 'l' ? "CarPlayMenu: USB logs: pressed" : "CarPlayMenu: USB update: pressed");
  int t;
  if (pthread_create(&t, 0, thread, 0) != 0) {
    g_busy = 0;
    logLine("CarPlayMenu: USB: thread failed");
  }
  return true;
}
bool onUpdate(void *, const bmw::Parcel &) { return start("update", kModel); }
bool onLogs(void *, const bmw::Parcel &) { return start("logs", kModelLogs); }
}  // namespace usbup
// 0.2.0-beta.19: the paints (radios of each model's list): a pick writes wideview_car (the model) and wideview_color_<model> (the
// paint's number; the line art: no file), and ticks the model's radio in "Middle without a route"
struct WvCol {
  const char *car;
  unsigned paint, action, model;
};
const WvCol kWvCols[] = {
@COLS@
};
const int kWvColN = sizeof kWvCols / sizeof kWvCols[0];
int wvColOf(const char *car) {  // the paint chosen for a model (0: the line art)
  char p[160], w[8] = { 0 };
  snprintf(p, sizeof p, "%%s/wideview_color_%%s", kCfgDir, car);
  int fd = open(p, 0);
  if (fd < 0)
    return 0;
  long n = read(fd, w, 7);
  close(fd);
  int k = 0;
  for (long i = 0; i < n && w[i] >= '0' && w[i] <= '9'; i++)
    k = k * 10 + (w[i] - '0');
  return k;
}
void wvColTicks(bmw::PluginApp *self) {
  for (int i = 0; i < kWvColN; i++)
    self->updateModel(kWvCols[i].model, (int)kWvCols[i].paint == wvColOf(kWvCols[i].car));
}
bool wvColSet(int i) {
  const WvCol &c = kWvCols[i];
  char p[160];
  snprintf(p, sizeof p, "%%s/wideview_color_%%s", kCfgDir, c.car);
  if (!c.paint)
    unlink(p);
  else {
    char v[8];
    int n = snprintf(v, sizeof v, "%%u", c.paint);
    int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0666);
    if (fd >= 0) {
      long w = write(fd, v, (unsigned long)n);
      (void)w;
      close(fd);
    }
  }
  for (int j = 0; j < kWvMidN; j++)  // the model itself (its radio in "Middle without a route")
    if (kWvMids[j].file && kWvMids[j].file[0] == c.car[0] && kWvMids[j].file[1] == c.car[1] && kWvMids[j].file[2] == c.car[2]) {
      wvMidSet(j);
      break;
    }
  wvColTicks(g_app);
  char b[96];
  snprintf(b, sizeof b, "CarPlayMenu: Wide View: %%s paint -> %%u", c.car, c.paint);
  logLine(b);
  return true;
}
template <int K>
bool onWvCol(void *, const bmw::Parcel &) {
  return wvColSet(K);
}
void wvRegister(bmw::PluginApp *self) {
  {  // beta.19: the paints
    typedef bool (*Stub)(void *, const bmw::Parcel &);
    static const Stub cols[] = { @STUBS@ };
    for (int k = 0; k < kWvColN; k++) {
      bmw::ActionDelegate d;
      d.object = self;
      d.stub = cols[k];
      self->addHandler(kWvCols[k].action, d);
    }
  }
  {  // beta.18: the USB rows
    bmw::ActionDelegate u;
    u.object = self;
    u.stub = usbup::onUpdate;
    self->addHandler(usbup::kAct, u);
    u.stub = usbup::onLogs;
    self->addHandler(usbup::kActLogs, u);
  }
  typedef bool (*Stub)(void *, const bmw::Parcel &);
  static const Stub rows[12] = { onWvRow<0>, onWvRow<1>, onWvRow<2>, onWvRow<3>, onWvRow<4>,  onWvRow<5>,
                                 onWvRow<6>, onWvRow<7>, onWvRow<8>, onWvRow<9>, onWvRow<10>, onWvRow<11> };
  static const Stub mids[8] = { onWvMid<0>, onWvMid<1>, onWvMid<2>, onWvMid<3>, onWvMid<4>, onWvMid<5>, onWvMid<6>, onWvMid<7> };
  for (int k = 0; k < kWvRowN && k < 12; k++) {
    bmw::ActionDelegate d;
    d.object = self;
    d.stub = rows[k];
    self->addHandler(kWvRows[k].action, d);
  }
  for (int k = 0; k < kWvMidN && k < 8; k++) {
    bmw::ActionDelegate d;
    d.object = self;
    d.stub = mids[k];
    self->addHandler(kWvMids[k].action, d);
  }
}
void wvTicks(bmw::PluginApp *self) {
  self->updateModel(usbup::kModel, false);  // beta.18
  wvColTicks(self);  // beta.19
  self->updateModel(usbup::kModelLogs, false);
  for (int k = 0; k < kWvRowN; k++)
    self->updateModel(kWvRows[k].model, wvRowOn(k));
  int lv = wvMidLevel();
  for (int j = 0; j < kWvMidN; j++)
    self->updateModel(kWvMids[j].model, j == lv);
}

''' % (rows, labels, mids)
    cr = col_rows()
    code = code.replace('@COLS@', ',\n'.join('  { "%s", %du, %du, %du }' % (car, j, col_ids(m, j)[0], col_ids(m, j)[2]) for m, car, j, lab in cr))
    code = code.replace('@STUBS@', ', '.join('onWvCol<%d>' % i for i in range(len(cr))))
    code = code.replace('@UA@', '%d' % USB_ROWS[0][0]).replace('@UM@', '%d' % USB_ROWS[0][2])
    code = code.replace('@LA@', '%d' % USB_ROWS[1][0]).replace('@LM@', '%d' % USB_ROWS[1][2])
    assert len(ROWS) <= 12 and len(MIDS) <= 8  # 12 handler stubs
    s = once(s, '\nbool appOnInit(bmw::PluginApp *self) {\n', code + 'bool appOnInit(bmw::PluginApp *self) {\n', 'appOnInit')
    s = once(s, '  bool ok = self->onInit();  // non-virtual call = the base implementation\n',
             '  wvRegister(self);  // Wide View 0.2\n  bool ok = self->onInit();  // non-virtual call = the base implementation\n  wvTicks(self);\n',
             'onInit')
    return s


def apply(root):
    p = os.path.join(root, 'plugin', 'CarPlayMenu.xml')
    s = open(p, encoding='utf-8').read()
    open(p, 'w', encoding='utf-8').write(xml(s))
    p = os.path.join(root, 'src', 'texts.py')
    s = open(p, encoding='utf-8').read()
    open(p, 'w', encoding='utf-8').write(texts(s, os.path.join(root, 'src', 'menu_texts', 'ko.json')))
    p = os.path.join(root, 'src', 'cpm.cpp')
    s = open(p, encoding='utf-8').read()
    open(p, 'w', encoding='utf-8').write(cpm(s))


if __name__ == '__main__':
    import sys
    apply(sys.argv[1])
    print('[menu20] Wide View rows and Korean texts applied to %s' % sys.argv[1])
