#!/usr/bin/env python3
"""Wide View: the plugin's menu in Korean for every HMI language (CarPlayMenu_ALL_Texts.zip).

Runs after the installer's patch/ko_texts.py (build_release.py): its ko-KR.txt is the base, Wide View's own rows and wording go on
top, and the result is written into every language file (the iDrive language does not matter), each keeping its own 100000 line.
    python3 ko_wide.py <plugin_dir>"""
import io
import os
import sys
import zipfile

WIDE = {
    1: 'CarPlay 고급 설정',
    5: 'HUD에 CarPlay 길안내 표시',
    18: 'HUD 화면',
    20: '턴 직전 초록 깜빡임',
    25: 'HUD 디버그 로그',
    26: '차량 및 HUD 종류',
    34: '도착시간·남은거리',
    35: '차로 안내',
    37: '경로 없을 때 동·도로·주행시간',
    39: '곡이 바뀌면 가수 - 제목 5초',
    40: '순정 카메라 경고 때 양보',
    47: '과속·구간단속 카메라',
    60: '지금 곡 (항상)',
    61: '3도어 (F56)',
    62: '5도어 (F55)',
    63: '컨버터블 (F57)',
    64: '클럽맨 (F54)',
    65: '컨트리맨 (F60)',
    66: '경로 없을 때 가운데 화면',
    67: '앨범 커버',
    68: '경로 없을 때 차 움직이기',
    69: '지금 곡 (바뀔 때만)',
    70: '비우기',
}


def parse(b):
    d = {}
    for ln in b.decode('utf-8').splitlines():
        if '=' in ln:
            k, v = ln.split('=', 1)
            if k.strip().isdigit():
                d[int(k)] = v
    return d


def main():
    path = os.path.join(sys.argv[1], 'CarPlayMenu_ALL_Texts.zip')
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        data = {n: z.read(n) for n in names}
    base = parse(data['en-US.txt']) if 'en-US.txt' in data else {}
    for n in ('ko-KR.txt', 'ko.txt'):  # the installer's Korean (patch/ko_texts.py), when it ran
        if n in data:
            base.update({k: v for k, v in parse(data[n]).items() if k != 100000})
            break
    base.update(WIDE)
    left = [k for k in base if k != 100000 and not any('가' <= c <= '힣' for c in base[k])
            and base[k] not in ('MINI', 'MINI S', 'MINI JCW', 'NOT NORMAL', 'BIG LOVE')]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in names:
            own = parse(data[n]).get(100000, '한국어')
            body = '100000=%s\n' % own + ''.join('%d=%s\n' % (k, base[k]) for k in sorted(base) if k != 100000)
            z.writestr(zipfile.ZipInfo(n, (2026, 12, 14, 0, 0, 0)), body.encode('utf-8'), zipfile.ZIP_DEFLATED)
    open(path, 'wb').write(buf.getvalue())
    print('[ko_wide] %d files, %d texts in Korean%s' % (len(names), len(base) - 1, ('; still English: %s' % left) if left else ''))


if __name__ == '__main__':
    main()
