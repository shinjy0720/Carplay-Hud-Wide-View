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

# beta.64 (the user 12/18: "와이드 뷰 화면, 경로 안내중, 안심 주행중 3개의 큰 갈래로, 그 안을 상단 표시 / 하단 표시로"): every row has
# its place: 'g' Wide View's own screen (the general rows), 'rt' / 'rb' with a route above / under the divider, 'ft' / 'fb' without a
# route (안심 주행) above / under it. The route rows keep their old files; the no-route ones that used to share them have their own
# (free_*: menu20_cpm.inc wvMigrate copies an old switched-off file once, so nothing switched off comes back)
ROWS = [  # (file, label in English, label in Korean, place); ticked = the file absent ("+file": present)
    ('wideview_off', 'Wide View picture', 'Wide View 화면', 'g'),
    # 1.0.11 (the user 12/21): the whole picture the shift gauge (rgwide.cpp shiftFill), the revs asked fast (hud_rx.inc)
    ('+hud_shiftview', 'RPM gauge (this screen only)', 'RPM 게이지 (이 화면만)', 'g'),  # 1.0.12: the user's name
    ('hud_mode_word_off', 'Mode word on the divider (mid / green / sports)', '구분선 모드 글씨 (mid·green·sports)', 'g'),  # beta.42
    # 0.2.0-beta.35 (car 12/17: the hidden items brought the factory SLI back): the speed limit's bit alone (beta.36: 0040, not 0002),
    # ticked by default (hud_rx.inc wvKselTick puts the bit back while ticked)
    ('kombi_sli_off', 'Cluster speed limit', '계기판 제한속도 표시', 'g'),
    # 1.0.5 (the user 12/19: 현재 연비 gone from the cluster and its menu after the old service's Set 0400): the other hidden bits
    ('kombi_more_off', 'Cluster hidden items (current consumption ...)', '계기판 숨은 항목 (현재 연비 등)', 'g'),
    # 1.0.22 test: the navigation app's CarPlay screen read in Connectivity (v2/mainscreen.h); 1.0.23: applied at once with an app reset;
    # 1.1.13: the camera reading runs without it, this keeps every picture (and the cluster screen) for the logs
    ('+screen_probe', 'Record the whole app screen (logs; restarts at once)', '앱 화면 전체 녹화 (로그용, 누르면 바로 재시작)', 'g'),
    # with a route, above the divider
    ('hud_lanes_off', 'Lane guidance', '차로 안내', 'rt'),
    ('hud_adas_off', 'Speed cameras and zones', '과속·구간단속 카메라', 'rt'),
    ('hud_eta_off', 'Arrival time and distance', '도착시간·남은거리', 'rt'),
    ('hud_gear_off', 'Gear (S and M always, others 4 s)', '기어 (S·M 상시, 나머지 4초)', 'rt'),  # beta.35
    ('hud_blink_off', 'Green blink near the turn', '턴 직전 초록 깜빡임 (글로우 끌 때만)', 'rt'),
    ('hud_glow_off', 'Arrow glow (colour by distance)', '화살표 글로우 (거리별 색)', 'rt'),  # 1.0.31 (the user 12/25)
    # with a route, under the divider (in this order of precedence: the climate, a new song, Sport's revs, the next turn)
    ('hud_next_off', 'Next turn', '다음 턴', 'rb'),  # beta.64 (was hud_eta_off's)
    ('hud_song_off', 'Song title on a change', '곡이 바뀌면 가수 - 제목 5초', 'rb'),
    ('hud_climate_off', 'Climate on a change', '공조 바뀔 때 (핸들열선 포함)', 'rb'),
    ('hud_tacho_off', 'Rev counter in Sport mode', 'Sport 모드에서 회전수 막대', 'rb'),
    # without a route (안심 주행), above the divider
    ('free_adas_off', 'Speed cameras and zones (no route)', '과속·구간단속 카메라', 'ft'),
    ('free_gear_off', 'Gear (no route)', '기어 (S·M 상시, 나머지 4초)', 'ft'),
    ('hud_car_move_off', 'Car moves (no route)', '차 움직이기', 'ft'),
    # without a route, under the divider
    ('hud_offnavi_off', 'Street (no route)', '동·도로', 'fb'),
    ('free_drive_off', 'Drive time (no route)', '주행시간', 'fb'),  # beta.64 (was hud_offnavi_off's)
    ('free_song_off', 'Song title on a change (no route)', '곡이 바뀌면 가수 - 제목 5초', 'fb'),
    ('free_climate_off', 'Climate on a change (no route)', '공조 바뀔 때 (핸들열선 포함)', 'fb'),
    ('free_tacho_off', 'Rev counter in Sport mode (no route)', 'Sport 모드에서 회전수 막대', 'fb'),
    # gone: beta.49 the test rows, beta.63 '계기판 내비게이션 자동 선택' (kombi_nav_auto stays honoured by wvKombiSync) and
    # '진단 연결 시험' (the app's '진단 연결 시험 보기' writes diag_probe itself)
]
assert len(ROWS) <= 30, 'row_ids has room for 30 rows'
# beta.64: the submenus: (key, its button's place, hmiAction, state, button, text model, text, English, Korean)
GROUPS = [
    ('r', 'g', 1700, 1701, 1702, 1703, 600, 'With a route', '경로 안내중'),
    ('f', 'g', 1704, 1705, 1706, 1707, 601, 'Without a route (safe driving)', '안심 주행중'),
    ('rt', 'r', 1708, 1709, 1710, 1711, 602, 'Above the divider', '상단 표시'),
    ('rb', 'r', 1712, 1713, 1714, 1715, 603, 'Under the divider', '하단 표시'),
    ('ft', 'f', 1716, 1717, 1718, 1719, 604, 'Above the divider', '상단 표시'),
    ('fb', 'f', 1720, 1721, 1722, 1723, 605, 'Under the divider', '하단 표시'),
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
# 0.2.0-beta.26 (the user, 12/16): how long the car takes to cross without a route, 1..5 minutes (file hud_car_move_min "1".."5",
# no file = 5, as before). Ids 1440..1484, texts 390..395 (unused).
MOVES = [(m, '%d min' % m, '%d분' % m) for m in (1, 2, 3, 4, 5)]
ACT_MOV, ST_MOV, CMP_MOV, TXM_MOV, TXT_MOV = 1440, 1441, 1442, 1443, 390


def mov_ids(j):
    return 1450 + j, 1460 + j, 1470 + j, 1480 + j, 391 + j
# 0.2.0-beta.29 (the user, 12/16): Sport's rev counter flashes from these revs (file hud_shift "0".."4", no file = "3" 6000 rpm).
# Ids 1500..1544, texts 500..505 (unused).
SHIFTS = [(0, 'Off', '끄기'), (1, '5000 rpm', '5000 rpm'), (2, '5500 rpm', '5500 rpm'), (3, '6000 rpm', '6000 rpm'), (4, '6500 rpm', '6500 rpm')]
ACT_SFT, ST_SFT, CMP_SFT, TXM_SFT, TXT_SFT = 1500, 1501, 1502, 1503, 500


def sft_ids(j):
    return 1510 + j, 1520 + j, 1530 + j, 1540 + j, 501 + j
# 12/19 (the user): the no-route theme (file wideview_theme "0" plain / "1" winter: a snowman and snow) and the line at the top (file
# wideview_tag "0" Made by. Musthav / "1" MINI. NOT NORMAL / "2" MINI. BIG LOVE / "3" nothing), both in 안심 주행중 › 상단 표시.
# Ids 1800..1844 and 1850..1894, texts 700..702 and 710..714 (unused).
THEMES = [(0, 'Plain', '기본'), (1, 'Winter - snowy town', '겨울 - 눈 덮인 마을'), (2, 'Winter - Westminster', '겨울 - 웨스트민스터'),
          (3, 'Spring - Tokyo', '봄 - 도쿄'), (4, 'Spring - cherry blossom hanok', '봄 - 벚꽃 한옥'),
          (5, 'Summer - beach', '여름 - 해변'), (6, 'Summer - New York', '여름 - 뉴욕'),
          (7, 'Autumn - ginkgo park', '가을 - 은행나무 공원'), (8, 'Autumn - countryside', '가을 - 시골 마을')]  # 12/20: 9개(글자 701..709), 계절 목록(SEASONS) 안에 둘씩
ACT_THM, ST_THM, CMP_THM, TXM_THM, TXT_THM = 1800, 1801, 1802, 1803, 700


def thm_ids(j):
    return 1810 + j, 1820 + j, 1830 + j, 1840 + j, 701 + j
# 12/20 (the user): 테마 › 기본 + 봄/여름/가을/겨울 › 둘 중 하나. The season lists: state 2000+s, hmiAction 2005+s, button 2010+s,
# textIdModel 2015+s, text 730+s (unused). The radios are THEMES' own rows (thm_ids), placed in the season's list.
SEASONS = [('Spring', '봄', (3, 4)), ('Summer', '여름', (5, 6)), ('Autumn', '가을', (7, 8)), ('Winter', '겨울', (1, 2))]


def season_ids(s_):
    return 2000 + s_, 2005 + s_, 2010 + s_, 2015 + s_, 730 + s_
TAGS = [(3, 'Nothing', '없음'), (0, 'Made by. Musthav', 'Made by. Musthav'), (1, 'MINI. NOT NORMAL', 'MINI. NOT NORMAL'),
        (2, 'MINI. BIG LOVE', 'MINI. BIG LOVE')]
ACT_TAG, ST_TAG, CMP_TAG, TXM_TAG, TXT_TAG = 1850, 1851, 1852, 1853, 710


def tag_ids(j):
    return 1860 + j, 1870 + j, 1880 + j, 1890 + j, 711 + j
TXT_SUB_HELP = 330
# 0.2.0-beta.18: "USB에서 업데이트" and "로그 USB에 옮기기" in the first screen, above "Restart to apply" (MINI Custom App 1.6.39 / 1.6.48)
USB_ROWS = [  # (action, component, bool model, text model, text, English, Korean)
    (990, 996, 992, 994, 360, 'Update from USB', 'USB에서 업데이트'),
    (991, 997, 993, 995, 361, 'Copy logs to USB', '로그 USB에 옮기기'),
    # 0.2.0-beta.48 (the user 12/17): take the plugin out from the car's menu (as the app's uninstall), pressed twice within 10 s
    (1600, 1601, 1602, 1603, 362, 'Remove the plugin (press twice in 10 s)', '플러그인 삭제 (10초 안에 두 번 누르기)'),
]

# beta.67 (the user 12/18: "업데이트 중인지 완료가 된건지 안뜨니까 헷갈려"): what the USB update is doing, as labels under its row, hidden
# but for the one that fits (menu20_cpm.inc usbup::status, setProperty VISIBLE as cpm.cpp rowsShow): (component, text model, text, English,
# Korean)
USB_LABELS = [
    (1730, 1733, 606, 'Updating from USB...', '업데이트 중입니다...'),
    (1731, 1734, 607, 'Update done: press Restart to apply', '업데이트 완료. 재시작하여 적용을 눌러주세요.'),
    (1732, 1735, 608, 'Update failed: Copy logs to USB to see why', '업데이트 실패. 로그 USB에 옮기기로 확인하세요.'),
]
# 1.1.1 (the user 12/25: "로그저장은 눌러도 반응이 딱히 없는게 맞나"): the same under "로그 USB에 옮기기" (menu20_cpm.inc usbup::logStatus,
# from usb20.sh's result line): (component, text model, text, English, Korean)
LOG_LABELS = [
    (1736, 1742, 609, 'Copying logs to USB...', '로그 옮기는 중입니다...'),
    (1737, 1743, 610, 'Logs copied: mini_hud_logs folder on the USB stick', '로그를 옮겼습니다. USB의 mini_hud_logs 폴더를 보세요.'),
    (1738, 1744, 611, 'Failed: no USB stick found', '실패: USB를 찾지 못했습니다.'),
    (1739, 1745, 612, 'Failed: cannot write to the USB stick', '실패: USB에 쓸 수 없습니다 (쓰기 금지?).'),
    (1740, 1746, 613, 'Failed: no logs yet (connect CarPlay, drive, press again)', '실패: 아직 로그가 없습니다. 카플레이 연결 후 달린 뒤 다시.'),
    (1741, 1747, 614, 'Failed: see /dev/shmem/carplaymenu-usb.log', '실패: 이유는 HUD 로그에 있습니다.'),
]


def row_ids(k):  # action, component, bool model, text model, text
    if k >= 20:  # 1.0.5: rows 21..30 in a second block (ids 1950..1989, texts 720..729: unused)
        j = k - 20
        return 1950 + j, 1960 + j, 1970 + j, 1980 + j, 720 + j
    return 900 + k, 920 + k, 940 + k, 960 + k, 340 + k  # ids 900..979, texts 340..359: the first 20 rows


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
    26: '차량 및 HUD 종류', 27: '자동 (계기판 보고 고름)', 28: 'BMW 6WA 클러스터', 29: 'BMW 6WB 클러스터', 30: 'MINI 6WB 전자식 계기판 + HUD', 33: 'BMW 6WB, HUD만',
    31: 'MINI 6WA 아날로그 계기판 + HUD', 9: 'iDrive 컨트롤러', 3: 'CarPlay에서 다이얼 기울이기', 16: '다이얼 돌려 지도 줌', 57: '줌 방향 반대로',
    10: '터치패드', 4: '터치패드 사용', 11: '탭하여 선택', 7: '두 손가락 탭으로 뒤로', 12: '터치패드 감도', 13: '낮음',
    14: '중간', 15: '높음', 32: 'CarPlay 다시 연결', 6: '재시작하여 적용',
    64: 'CarPlay를 창 대신 화면 전체로. 재시작 후 적용.',
    107: '아이폰의 다음 턴을 클러스터와 HUD에 화살표로 보여 주고 모양을 정함.',
    69: 'CarPlay 지도나 아이폰 턴 카드를 HUD 또는 클러스터에 표시.',
    70: '차의 계기판 종류. 자동이면 계기판의 답을 보고 6WA(아날로그)·6WB(전자식)를 고름. 재시작 후 적용.',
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
    acts += ['<hmiAction id="%d" target="%d"/>' % (g[2], g[3]) for g in GROUPS]  # beta.64
    acts += ['<raAction id="%d"/>' % mid_ids(j)[0] for j in range(len(MIDS))]
    acts += ['<hmiAction id="%d" target="%d"/>' % (ACT_MOV, ST_MOV)] + ['<raAction id="%d"/>' % mov_ids(j)[0] for j in range(len(MOVES))]
    acts += ['<hmiAction id="%d" target="%d"/>' % (ACT_SFT, ST_SFT)] + ['<raAction id="%d"/>' % sft_ids(j)[0] for j in range(len(SHIFTS))]
    acts += ['<hmiAction id="%d" target="%d"/>' % (ACT_THM, ST_THM)] + ['<raAction id="%d"/>' % thm_ids(j)[0] for j in range(len(THEMES))]
    acts += ['<hmiAction id="%d" target="%d"/>' % (season_ids(k)[1], season_ids(k)[0]) for k in range(len(SEASONS))]  # 12/20
    acts += ['<hmiAction id="%d" target="%d"/>' % (ACT_TAG, ST_TAG)] + ['<raAction id="%d"/>' % tag_ids(j)[0] for j in range(len(TAGS))]
    acts += ['<raAction id="%d"/>' % r[0] for r in USB_ROWS]
    acts += ['<hmiAction id="%d" target="%d"/>' % (col_state(m)[1], col_state(m)[0]) for m in range(len(CAR_ORDER))]
    acts += ['<raAction id="%d"/>' % col_ids(m, j)[0] for m, car, j, lab in col_rows()]
    mods = ['<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (TXM_SUB, TXT_SUB),
            '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (TXM_MID, TXT_MID)]
    mods += ['<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (g[5], g[6]) for g in GROUPS]  # beta.64
    for k in range(len(ROWS)):
        a, c, m, t, x = row_ids(k)
        mods += ['<raBoolModel id="%d"/>' % m, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x)]
    for j in range(len(MIDS)):
        a, c, m, t, x = mid_ids(j)
        mods += ['<raBoolModel id="%d"/>' % m, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x)]
    for a, c, m, t, x, en, kr in USB_ROWS:
        mods += ['<raBoolModel id="%d"/>' % m, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x)]
    mods += ['<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x) for c, t, x, en, kr in USB_LABELS + LOG_LABELS]
    mods += ['<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (TXM_MOV, TXT_MOV)]
    for j in range(len(MOVES)):
        a, c, m, t, x = mov_ids(j)
        mods += ['<raBoolModel id="%d"/>' % m, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x)]
    mods += ['<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (TXM_SFT, TXT_SFT)]
    for j in range(len(SHIFTS)):
        a, c, m, t, x = sft_ids(j)
        mods += ['<raBoolModel id="%d"/>' % m, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x)]
    for txm, txt, ids, n in ((TXM_THM, TXT_THM, thm_ids, len(THEMES)), (TXM_TAG, TXT_TAG, tag_ids, len(TAGS))):  # 12/19
        mods += ['<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (txm, txt)]
        for j in range(n):
            a, c, m, t, x = ids(j)
            mods += ['<raBoolModel id="%d"/>' % m, '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (t, x)]
    mods += ['<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (season_ids(k)[3], season_ids(k)[4]) for k in range(len(SEASONS))]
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
    def place(key):  # beta.64: a place's rows, then its submenus' buttons
        out = ''.join('\n%s<checkbox action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + row_ids(k)[:4])
                      for k in range(len(ROWS)) if ROWS[k][3] == key)
        out += ''.join('\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, g[2], g[4], g[5]) for g in GROUPS if g[1] == key)
        return out
    rows = place('g')
    rows += '\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, ACT_SFT, CMP_SFT, TXM_SFT)  # beta.29
    radios = ''.join('\n%s<radiobutton action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + mid_ids(j)[:4])
                     for j in range(len(MIDS)))
    radios += ''.join('\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, col_state(m)[1], col_state(m)[2], col_state(m)[3])
                      for m in range(len(CAR_ORDER)))  # beta.19: the paints, a list a model
    states = ('\n%s<hmiState id="%d" text="Wide View (HUD)" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
              % (si, ST_SUB, TXM_SUB, si, rows, si, si))
    for g in GROUPS:  # beta.64: 경로 안내중 / 안심 주행중, each with 상단 표시 / 하단 표시
        body = place(g[0])
        if g[0] == 'ft':  # without a route, above the divider: the middle's picture and the car's crossing time too
            body += '\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, ACT_MID, CMP_MID, TXM_MID)
            body += '\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, ACT_MOV, CMP_MOV, TXM_MOV)  # beta.26
            body += '\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, ACT_THM, CMP_THM, TXM_THM)  # 12/19
            body += '\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, ACT_TAG, CMP_TAG, TXM_TAG)  # 12/19
        states += ('\n%s<hmiState id="%d" text="%s" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
                   % (si, g[3], g[7], g[5], si, body, si, si))
    states += ('\n%s<hmiState id="%d" text="Middle without a route" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
               % (si, ST_MID, TXM_MID, si, radios, si, si))
    mv = ''.join('\n%s<radiobutton action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + mov_ids(j)[:4])
                 for j in range(len(MOVES)))
    states += ('\n%s<hmiState id="%d" text="Car crossing time" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
               % (si, ST_MOV, TXM_MOV, si, mv, si, si))
    sf = ''.join('\n%s<radiobutton action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + sft_ids(j)[:4])
                 for j in range(len(SHIFTS)))
    states += ('\n%s<hmiState id="%d" text="Shift light revs" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
               % (si, ST_SFT, TXM_SFT, si, sf, si, si))
    # 12/20: 테마 = 기본(라디오) + 계절 버튼 넷, 계절마다 라디오 둘
    rb = '\n%s<radiobutton action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + thm_ids(0)[:4])
    rb += ''.join('\n%s<button action="%d" id="%d" model="%d" text=""/>' % (ci, season_ids(k)[1], season_ids(k)[2], season_ids(k)[3])
                  for k in range(len(SEASONS)))
    states += ('\n%s<hmiState id="%d" text="Theme" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
               % (si, ST_THM, TXM_THM, si, rb, si, si))
    for k, (en, kr, ths) in enumerate(SEASONS):
        rb = ''.join('\n%s<radiobutton action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + thm_ids(j)[:4]) for j in ths)
        states += ('\n%s<hmiState id="%d" text="%s" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
                   % (si, season_ids(k)[0], en, season_ids(k)[3], si, rb, si, si))
    rb = ''.join('\n%s<radiobutton action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((ci,) + tag_ids(j)[:4]) for j in range(len(TAGS)))
    states += ('\n%s<hmiState id="%d" text="Top line" textModel="%d">\n%s  <components>%s\n%s  </components>\n%s</hmiState>'
               % (si, ST_TAG, TXM_TAG, si, rb, si, si))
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
    # beta.63 (the user 12/18): no "Restart CarPlay" (action 144) either: "Restart to apply" (action 9) does it
    for a in ('510', '40', '144'):
        s, n = re.subn(r'\n[ \t]*<button action="%s" [^>]*/>' % a, '', s)
        assert n == 1, 'the entry %s: %d' % (a, n)
    # beta.18: the car types of a MINI with a HUD only, as MINI Custom App had them: MINI 6WA (analogue) + HUD (action 128, hud_car
    # mini) and MINI 6WB (digital) + HUD (action 127, hud_car mini_6wb; cpm.cpp kCars and hud.h readCar in patch20.py)
    m = re.search(r'(<hmiState id="121" [^>]*>\s*<components>)(.*?)(\s*</components>)', s, re.S)
    rb = dict((a, l) for l, a in re.findall(r'(\n[ \t]*<radiobutton action="(\d+)"[^>]*/>)', m.group(2)))
    assert '124' in rb and '128' in rb and '127' in rb, 'car type radios: %r' % list(rb)
    s = s[:m.start(2)] + rb['124'] + rb['128'] + rb['127'] + s[m.end(2):]  # beta.43: Automatic first (the default)
    # beta.18: the entry row in ConnectedDrive (MINI Connected), after "Vehicle Apps" (state 50, focus 7514: MINI Custom App's
    # patch/menu_location.py, car-tested) instead of the Media list
    s, n = re.subn(r'(<pluginApp [^>]*)insertStateID="\d+" insertAfterFocusID="\d+"', r'\1insertStateID="50" insertAfterFocusID="7514"', s)
    assert n == 1, 'pluginApp: %d' % n
    # beta.18: the USB rows above "Restart to apply" (button action 9) in the first screen
    m = re.search(r'\n([ \t]*)<button action="9" id="25" [^>]*/>', s)
    assert m, 'Restart to apply'
    usb = ''.join('\n%s<checkbox action="%d" id="%d" model="%d" text="" textModel="%d"/>' % ((m.group(1),) + r[:4]) for r in USB_ROWS)
    # beta.67: the update's labels right under its row (not selectable; wvTicks hides them at start, as cpm.cpp's own rows)
    first = '\n%s<checkbox action="%d" ' % (m.group(1), USB_ROWS[0][0])
    i = usb.index('\n', len(first))
    lbl = ''.join('\n%s<label id="%d" model="%d" text=""><properties><property id="2" value="false"/>'
                  '</properties></label>' % (m.group(1), c, t) for c, t, x, en, kr in USB_LABELS)  # (hidden at start by wvTicks)
    usb = usb[:i] + lbl + usb[i:]
    # 1.1.1: the log copy's labels right under its row, the same way
    first = '\n%s<checkbox action="%d" ' % (m.group(1), USB_ROWS[1][0])
    i = usb.index('\n', usb.index(first) + len(first))
    lbl = ''.join('\n%s<label id="%d" model="%d" text=""><properties><property id="2" value="false"/>'
                  '</properties></label>' % (m.group(1), c, t) for c, t, x, en, kr in LOG_LABELS)
    usb = usb[:i] + lbl + usb[i:]
    s = s[:m.start()] + usb + s[m.start():]
    return s


def texts(s, ko_path):
    add = {TXT_SUB: 'Wide View (HUD)', TXT_MID: 'Middle without a route'}
    ko = dict(KO)
    ko.update({TXT_SUB: 'Wide View (HUD)', TXT_MID: '가운데 화면'})  # beta.64: now under 안심 주행중 › 상단 표시
    for g in GROUPS:  # beta.64
        add[g[6]] = g[7]
        ko[g[6]] = g[8]
    for k, (f, en, kr, g) in enumerate(ROWS):
        add[row_ids(k)[4]] = en
        ko[row_ids(k)[4]] = kr
    for j, (w, en, kr) in enumerate(MIDS):
        add[mid_ids(j)[4]] = en
        ko[mid_ids(j)[4]] = kr
    for a, c, m, t, x, en, kr in USB_ROWS:
        add[x] = en
        ko[x] = kr
    for c, t, x, en, kr in USB_LABELS + LOG_LABELS:  # beta.67, 1.1.1
        add[x] = en
        ko[x] = kr
    add[TXT_MOV] = 'Car crossing time (no route)'
    ko[TXT_MOV] = '차 움직이는 시간'
    for j, (mn, en, kr) in enumerate(MOVES):
        add[mov_ids(j)[4]] = en
        ko[mov_ids(j)[4]] = kr
    add[TXT_SFT] = 'Shift light revs (Sport)'
    ko[TXT_SFT] = '변속 표시 회전수 (스포츠)'
    for j, (k, en, kr) in enumerate(SHIFTS):
        add[sft_ids(j)[4]] = en
        ko[sft_ids(j)[4]] = kr
    add[TXT_THM], ko[TXT_THM] = 'Theme (no route)', '테마'  # 12/19
    for j, (k, en, kr) in enumerate(THEMES):
        add[thm_ids(j)[4]], ko[thm_ids(j)[4]] = en, kr
    for k, (en, kr, ths) in enumerate(SEASONS):  # 12/20
        add[season_ids(k)[4]], ko[season_ids(k)[4]] = en, kr
    add[TXT_TAG], ko[TXT_TAG] = 'Top line (no route)', '맨 위 문구'
    for j, (k, en, kr) in enumerate(TAGS):
        add[tag_ids(j)[4]], ko[tag_ids(j)[4]] = en, kr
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
                      for k, (f, en, kr, g) in enumerate(ROWS))
    mids = ',\n'.join('  { %s, %du, %du }' % ('"%s"' % w if w else '0', mid_ids(j)[0], mid_ids(j)[2]) for j, (w, en, kr) in enumerate(MIDS))
    labels = ', '.join('"%s"' % en for f, en, kr, g in ROWS)
    picks = [('hud_car_move_min', str(mn), mn == 5, mov_ids(j), en) for j, (mn, en, kr) in enumerate(MOVES)]
    picks += [('hud_shift', str(k), k == 3, sft_ids(j), en) for j, (k, en, kr) in enumerate(SHIFTS)]
    picks += [('wideview_theme', str(k), k == 0, thm_ids(j), en) for j, (k, en, kr) in enumerate(THEMES)]  # 12/19
    picks += [('wideview_tag', str(k), k == 0, tag_ids(j), en) for j, (k, en, kr) in enumerate(TAGS)]
    pick_rows = ',\n'.join('  { "%s", \'%s\', %s, %du, %du, "%s" }' % (f, c, 'true' if d else 'false', ids[0], ids[2], en)
                          for f, c, d, ids, en in picks)
    # the C++ (v2/menu20_cpm.inc): plain C++ with @NAME@ slots, filled here (no Python % escapes in it)
    code = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'menu20_cpm.inc'), encoding='utf-8').read()
    code = code.replace('@ROWS@', rows).replace('@LABELS@', labels).replace('@MIDS@', mids).replace('@PICKS@', pick_rows)
    cr = col_rows()
    code = code.replace('@COLS@', ',\n'.join('  { "%s", %du, %du, %du }' % (car, j, col_ids(m, j)[0], col_ids(m, j)[2]) for m, car, j, lab in cr))
    code = code.replace('@STUBS@', ', '.join('onWvCol<%d>' % i for i in range(len(cr))))
    code = code.replace('@UA@', '%d' % USB_ROWS[0][0]).replace('@UM@', '%d' % USB_ROWS[0][2])
    code = code.replace('@LA@', '%d' % USB_ROWS[1][0]).replace('@LM@', '%d' % USB_ROWS[1][2])
    code = code.replace('@RA@', '%d' % USB_ROWS[2][0]).replace('@RM@', '%d' % USB_ROWS[2][2])
    code = code.replace('@USBLBL@', ', '.join('%du' % c for c, t, x, en, kr in USB_LABELS))  # beta.67
    code = code.replace('@LOGLBL@', ', '.join('%du' % c for c, t, x, en, kr in LOG_LABELS))  # 1.1.1
    code = code.replace('@ROWSTUBS@', ', '.join('onWvRow<%d>' % k for k in range(len(ROWS))))
    code = code.replace('@MIDSTUBS@', ', '.join('onWvMid<%d>' % k for k in range(len(MIDS))))
    code = code.replace('@PICKSTUBS@', ', '.join('onWvPick<%d>' % k for k in range(len(picks))))
    assert '@' not in re.sub(r'"[^"\n]*"', '', code), 'an @SLOT@ left in menu20_cpm.inc'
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
