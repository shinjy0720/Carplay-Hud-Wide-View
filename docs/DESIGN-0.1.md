# Wide View 0.1.x 설계 기록 (1.6.5 바탕, 지금은 쓰지 않음)

이 문서는 README 에 있던 처음 설계(0.1.x)를 옮긴 것입니다. 지금 릴리스(1.0.x)는 [README](../README.md)를 보세요.


아래는 처음 설계(0.1.x) 기록입니다.

![상황별 화면 (0.1)](images/scenarios.png)

## 원리

| 항목 | 내용 |
|---|---|
| 그리는 곳 | HUDTerminal 교차로 뷰 그림 칸 **0x13** (frame 3). 공칭 250 × 116, F54 실측(눈) 248~255 × 116~119 |
| 그림 크기 | **248 × 116** (폭은 4의 배수) |
| 보내는 명령 | `ImageAddBitmap` (C05). F54는 16비트 ARGB1555, 런렝스 압축 |
| 화면 전환 | 그릴 때 frame 1(평소 길안내)을 숨기고 frame 3을 켬, 끝나면 frame 1로 복귀 |
| 검은색 | HUD에서 빛이 안 남 = 투명. 배경은 항상 검정 |
| 쓰지 않는 것 | **Full HUD(x = −158)**. 칸 밖까지 그리는 펌웨어 허점이라 쓰지 않습니다. 칸 안(x = 0)만 씁니다 |

## 화면 규칙

자세한 내용은 [docs/RULES.md](RULES.md)에 있습니다.

- 가로 구분선 위는 **현재 안내**, 아래는 **다음 안내**입니다.
- 위쪽 가운데: **카메라·구간단속 > 회전 거리.** 카메라가 오면 회전 거리는 화살표 밑으로 내려갑니다.
- 위쪽 오른쪽: **차로 > 도착시간·남은거리.**
- 과속이면 표지 안과 카메라까지 거리가 빨강, 구간 평균 초과면 평균·막대가 빨강입니다.
- 도착 회전은 앱이 보낸 이름과 상관없이 **"도착"**이고, 다음 안내가 없으면 아래 줄에 **"목적지에 도착합니다"**를 씁니다.
- 이름은 자리 폭에 맞춰 18 → 14px로 줄이고, 그래도 길면 **첫 방면만**, 그다음 말줄임표 순서입니다.

## 실제 로그에서 나온 것

카카오내비 주행 로그(v1.6.60~62)를 분석한 결과입니다. 자세한 내용은 [docs/LOG_FINDINGS.md](LOG_FINDINGS.md)에 있습니다.

- 회전 이름의 **3분의 2가 이름이 아니라 거리 문자열**("325m", "1.5km")입니다. 이름으로 쓰지 않습니다.
- 도착 회전(종류 10)의 이름도 "14m"였습니다. 그래서 도착은 항상 "도착"으로 씁니다.
- 현재 달리는 도로명은 오지 않았습니다.
- 거리 값은 **약 1초에 한 번, 5~8m씩** 바뀝니다.
- 지금 폴리곤 그림은 실차에서 **평균 32번 호출에 1.9초, 가장 길 때 9.2초**가 걸렸습니다(호출당 약 60ms, tx 4).

## 전송 부담 (추정)

그림 한 장은 32색 기준 **6.5~13.5KB**입니다(11가지 상황 실측).

| 경로 | 호출 수 | 예상 시간 |
|---|---|---|
| 일반 채널 (438바이트 단위) | 15~31번 | 약 0.9~1.9초 (호출당 60ms 기준) |
| MOST High (2002바이트 단위) | 4~7번 | 약 0.25~0.45초 (**실차 미확인**) |

그래서 **MOST High가 실차에서 되는지가 이 방식의 전제**입니다. 회전 거리 카운트다운은 그림 전체를 다시 보내기보다, 차 속도로 사이 값을 채우고 10m 단위로 끊어서 초당 2장 이하로 유지합니다.

## 실차에서 먼저 확인할 것

1. **MOST High 비트맵 속도**: 업스트림 `tools/hud_c05.py show out/sc03.png --f54 --colours 32 --tx 1 --seg 2002 --visible` 한 장이 몇 ms에 그려지는지
2. **더블 버퍼**: 숨긴 칸(0x14)에 그린 뒤 0x13과 바꿔서, 그려지는 과정이 안 보이게 되는지
3. **순정 글자 칸**: frame 3에서 순정 거리·도로명 글자 칸이 보이는지(보이면 거리 숫자는 그쪽으로 보내 부담을 줄일 수 있음)
4. **색**: 흰색·초록·빨강이 HUD 유리에서 실제로 어떻게 보이는지
5. **순정 속도 표시**: frame 3일 때 순정 속도가 같이 보이는지

## 설치

MINI-Custom-App-Installer의 **CarPlay HUD 탭에서 릴리스 소스로 "Wide View"를 골라** 설치합니다(MINI용 커스텀 / bugfinderx 원본 / Wide View). 설치·되돌리기 경로는 기존 그대로이고, 이 레포의 릴리스는 MINI용 커스텀과 같은 payload 포맷을 씁니다. [docs/INSTALL.md](INSTALL.md)

## 사용법 (PC)

```sh
tools/fetch_fonts.sh                 # Pretendard Bold / ExtraBold, Yellowtail을 fonts/에 받음 (npm 필요)
pip install pillow
python3 renderer/scenarios.py        # out/sc01.png ... 과 out/scenarios.png
python3 -m unittest discover -s tests

# 전송 크기 (업스트림 체크아웃 필요)
UPSTREAM=../nbtevo-carplay-advanced tools/c05_size.sh out/sc03.png
```

렌더러에 상황 값을 넣으면 그림이 나옵니다.

```python
from hudrender import render
render(dict(turn='right', dist=923, name='일산, 의정부 방면',
            camera=dict(limit=60, dist=15, speeding=False),
            lanes=[{'dirs': ['left'], 'rec': False}, {'dirs': ['straight'], 'rec': True}],
            next=dict(turn='left', dist=1200, name='일산, 덕양 방면'))).save('hud.png')
```

## 글꼴과 그리기 방식

- 글꼴은 **Pretendard**(SIL OFL 1.1). 글자는 Bold, 숫자는 ExtraBold입니다. 구분선 끝 주행 모드 글씨(mid·green·sports)는 **Yellowtail**(SIL OFL 1.1, Astigmatic). 레포에는 넣지 않고 `tools/fetch_fonts.sh`로 받습니다.
- 글자는 **실제 크기로 힌팅해서 그린 뒤 가장자리를 다듬고**, 도형(화살표·차로·표지)은 4배로 그려 줄입니다.
- 화살표는 경로 외곽선 하나로 그린 **한 덩어리 도형**입니다.
- 비교 자료: [글꼴](images/font_candidates.png) · [선명도](images/sharp_compare.png) · [숫자 굵기](images/digits_compare.png)

## 헤드유닛 코드 (`device/`)

| 파일 | 내용 |
|---|---|
| `device/gen_assets.py` | 글자(Pretendard, KS X 1001 한글 2,350자 × 4크기 + 영숫자)와 도형(화살표, 차로, 표지)을 2비트 마스크로 미리 그려 `wideview_assets.h` 생성 (약 525KB) |
| `device/wideview.h` | 헤드유닛 렌더러(PC 렌더러와 같은 규칙) + C05 압축 + 교차로 뷰 전송. 부동소수점·변수 나눗셈 없음 |
| `device/hud_wide.py` | MINI용 커스텀 소스에 붙이는 패치: `showRound` → `wideRound`, `drawClear` → frame 1 복귀 |
| `device/build_release.py` | MINI-Custom-App-Installer의 빌드 단계를 그대로 돌리고, 컴파일 직전에 `hud_wide.py`만 끼움 |
| `tools/wideview-sim/` | 시뮬레이터: `wideview.h`를 그대로 WebAssembly로 빌드한 한 장짜리 HTML(`build.py` → `out/wideview-sim.html`). 기존 MINI HUD 에뮬레이터·시뮬레이터와 별개 |
| `tools/wideview-sim/gallery_shoot20.py`, `gallery_make20.py` | 2.0 시뮬레이터로 모든 상황·차 색상을 찍어 `images/wideview-0.2-*.png` 로 |
| `device/gen_cars.py` | 차종별 색상 차 그림(`device/wvcars.h`, `device/art/cars_color/`): 차종마다 칠리 레드 차를 기준으로 차체 음영 + 나머지 회색, 색은 각 색 차에서 잼 |
| `tools/wideview-sim/build20.py` | 2.0 시뮬레이터: `v2/rgwide.cpp`(0.2, mm-ipod 코드)를 그대로 WebAssembly로 빌드한 한 장짜리 HTML(`out/wideview-sim-2.0.html`). 카메라·구간단속 값만 페이지에서 넣음(`sim20/rgadas.h`) |
| `.github/workflows/release.yml` | 태그 `v<버전>`을 올리면 빌드해서 릴리스(`mini-hud-payload-V<버전>.zip` + `SHA256SUMS.txt`) 발행 |

## 다음 단계

1. 실차 확인 1~5
2. 그려지는 과정 숨기기(0x14에 그린 뒤 바꾸기), MOST High 전송
3. 거리 카운트다운: 차 속도 보간 + 전송 상한 + 더블 버퍼
4. 같은 회전 안에서 이름 글자 크기 고정(앱이 방면을 몇 초마다 바꿔 보내도 글씨가 커졌다 작아졌다 하지 않게)

## 참고

- 교차로 뷰 칸, C05 형식, frame 전환은 [st1ng/nbtevo-carplay-advanced](https://github.com/st1ng/nbtevo-carplay-advanced)의 HUD 지도 기능과 `tools/hud_c05.py`에서 확인했습니다. 업스트림 코드는 PolyForm Noncommercial 라이선스이고, 이 레포에는 복사하지 않았습니다.
- 이 레포의 그림·코드는 MINI-Custom-App-Installer의 CarPlay HUD에 붙이기 위한 설계와 시험용입니다.


## 외부 코드
- `device/third_party/picojpeg.c`, `picojpeg.h`: picojpeg v1.1, Rich Geldreich, 퍼블릭 도메인(앨범 커버 JPEG 풀기).
