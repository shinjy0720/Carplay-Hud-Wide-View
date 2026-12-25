**한국어** · [English](README.en.md)

# CP Wide View (CarPlay HUD Wide View)

BMW / MINI NBT Evo 의 HUD 에 CarPlay 길안내를 **한국 내비 스타일 한 장짜리 그림**으로 그립니다.

순정 HUD 길안내는 작은 화살표 칸과 글자 칸뿐입니다. Wide View 는 계기판이 순정 내비용으로 가진 **교차로 뷰 칸(248 × 116)** 에 그림을 통째로 넣어, 회전 화살표·거리·방면·차로·과속카메라·구간단속·도착 정보·다음 턴을 한 화면에 보여 줍니다.

- **지금 버전: 1.1.0** (2026-12-25) · 바탕: st1ng [nbtevo-carplay-advanced](https://github.com/st1ng/nbtevo-carplay-advanced) 2.0.0-beta.13 + clusterhud
- 실차: MINI F5x (6WA 아날로그 계기판 + HUD, 6WB 전자식 계기판 + HUD)
- Android Auto 판: [AA_HUD_WIDE_VIEW](https://github.com/shinjy0720/AA_HUD_WIDE_VIEW) · EntryNav2 판: [Entrynav2_Carplay_Hud_Wide_View](https://github.com/shinjy0720/Entrynav2_Carplay_Hud_Wide_View) · BMW F 바디(X2) 판: BMW_F_Carplay_Hud_Wide_View(비공개)

![그리는 모든 상황](docs/images/wideview-0.2-situations.png)

## 설치

- [MINI Custom App Installer](https://github.com/shinjy0720/MINI-Custom-App-Installer) 앱(안드로이드·PC) → NBT Evo → **CarPlay HUD → Wide View**.
- 또는 차 메뉴 **USB에서 업데이트**: 릴리스의 `mini-hud-payload-V<버전>.zip` 을 USB 맨 위에 풀고 메뉴를 누릅니다.
- 되돌리기도 앱에서 합니다(예전 HUD 흔적까지 함께 정리).

## 보여 주는 것

**경로 안내중**
- 회전 화살표·거리·방면, 차로 안내, 도착시간·남은거리, 턴 직전 초록 깜빡임, 다음 턴
- 과속·구간단속 카메라(제한속도 표지, 거리, 구간 평균속도)
- 기어(S·M 은 상시, 나머지는 바뀔 때 4초), 곡이 바뀌면 '가수 - 제목' 5초, 공조가 바뀔 때, Sport 모드 회전수 막대

**안심 주행중 (경로 없음)**
- 카메라·구간단속·과속 표지, 동·도로, 주행시간
- 가운데 화면: 지금 곡(항상 / 바뀔 때만), 비우기, 또는 차 그림(MINI 5개 차종 × 공장 색상, 선 그림)
- 차 움직이기, 계절 테마 9개(기본, 겨울 2, 봄 2, 여름 2, 가을 2), 맨 위 문구

**RPM 게이지 화면** (1.0.11~): 체크하면 길안내 대신 변속 램프·큰 회전수·기어·막대만 빠르게 그립니다. 변속 표시 회전수는 메뉴에서 고릅니다.

![차종별 색상](docs/images/wideview-0.2-car-paints.png)

## 차 메뉴: CP HUD 고급설정 (Connected › 차량 앱)

| 메뉴 | 내용 |
|---|---|
| Wide View (HUD) › | Wide View 화면, RPM 게이지(이 화면만), 구분선 모드 글씨(mid·green·sports), 계기판 제한속도 표시, 계기판 숨은 항목(현재 연비 등) |
| └ 경로 안내중 › 상단 / 하단 | 차로, 카메라, 도착시간·남은거리, 기어, 턴 직전 깜빡임 / 다음 턴, 곡, 공조, Sport 회전수 막대 |
| └ 안심 주행중 › 상단 / 하단 | 카메라, 기어, 차 움직이기, 가운데 화면, 테마, 맨 위 문구 / 동·도로, 주행시간, 곡, 공조, 회전수 막대 |
| 차량 및 HUD 종류 › | 자동, MINI 6WA 아날로그 계기판 + HUD, MINI 6WB 전자식 계기판 + HUD |
| CarPlay 전체 화면 · CarPlay 다시 연결 | |
| USB에서 업데이트 | USB 맨 위의 payload 폴더(가장 높은 버전) 또는 `cameras.bin`, 기록은 USB 의 `mini_hud_update_<날짜>.log` |
| 로그 USB에 옮기기 | HUD·카플레이·MOST·설치 로그와 스위치 목록 → `mini_hud_logs/carplay-hud-<시각>.log.txt` |
| 재시작하여 적용 | 앱 재시작(하드 재부팅 안 함) |

## 어디서 값을 받나

| 표시 | 출처 |
|---|---|
| 회전·거리·방면·차로·도착시간·다음 턴 | 아이폰 iAP2 길안내(0x5201 / 0x5202 / 0x5204) — mm-ipod 안 `librghook-chs.so` |
| 곡 | iAP2 NowPlaying(0x5001) |
| 동·도로, GPS, 시동 | 헤드유닛 MOST 52/00 27B, 52/00 C17, e0 543 |
| 과속·구간단속 카메라 | GPS + `cameras.bin`(전국 무인단속 카메라 표준데이터) |
| 공조 온도·AUTO·바람 | MOST 71/00 222·223 |
| 핸들 열선 | BDC 진단 D074(헤드유닛 MOST 진단 통로) |
| 주행 모드 | MOST 05/00 C73 |
| 회전수 | MOST 05/00 0CD0(안 되면 진단 게이트웨이의 DME) |
| 기어 | MOST 05/00 228 |

## 최근 릴리스

| 버전 | 내용 |
|---|---|
| 1.0.23 | 앱 화면 캡처 시험: 체크하면 바로 적용(앱 재시작 자동, 손으로 재부팅 안 함) |
| 1.0.24 | 계절 테마: 벚꽃잎·단풍·은행잎을 크게(모양·테두리) |
| 1.1.0 | 1.0.33 과 같음, 버전 이름만 |
| 1.0.33 | 정리·버그 수정: 글로우 빈 거리 색, 글로우 계산 줄이기 |
| 1.0.32 | 글로우 작은 화살표에도, 구간 아래 차선 배치, 카메라·구간 크게, 긴 이름 슬라이드 |
| 1.0.31 | 화살표 글로우(거리별 색) 옵션, 기본 켜짐 — 켜면 초록 깜빡임 없음 |
| 1.0.30 | 정리·버그 수정: 화면 카메라 읽기(작은 빨간 조각), 구간 화면 기어 겹침 |
| 1.0.29 | 구간단속: 위쪽 전체를 구간 정보로, 차선은 다음 턴 줄에 |
| 1.0.28 | 앱 화면 캡처 시험: 차에서 화면을 풀어 티맵 카메라 경고 읽기(로그만) |
| 1.0.27 | 폰에서 미리 켠 길안내(카카오·네이버): 회전 정보 없으면 업데이트 멈춤→다시 시작 |
| 1.0.26 | 앱 화면 캡처 시험: 장면마다 GPS 위치·방향 기록, 2초 간격 |
| 1.0.25 | 겨울 테마: 눈송이 크게(2x2·십자·결정) |
| 1.0.22 | 앱 화면 캡처 시험(기본 꺼짐): 내비 앱의 CarPlay 화면 키프레임을 헤드유닛에서 받아 파일로(단속카메라 표지 읽기 가능성 확인용) |
| 1.0.21 | 안심주행(경로 없음) 중 HUD 가 가끔 오래 비던 것: 순정 내비 양보는 매번 2분만(시동 바꿀 때까지 비우던 것 없앰), 자리 요청 8번 거절 뒤에도 60초 뒤 다시 |
| 1.0.20 | RPM 게이지 모드에서 HUD 가 잠깐씩 꺼지던 것(MINI 6WB): 계기판이 답 못 해 버려진 그림을 바로 다시 보냄, 회전수 묻기 0.1초 |
| 1.0.19 | 길안내 메시지 기록(`route_capture` / 디버그 로그): 앱이 보내는 카메라 정보가 있는지 확인용 |
| 1.0.18 | 핸들열선 아이콘이 계속 회색이던 차(F60 JCW): 거절돼도 30초마다 다시 묻기, 01 말고 다른 켜짐 값도 켜짐으로 · 공조 줄 좌우 여백·간격 고르게, 핸들 아이콘 높이 맞춤 |
| 1.0.17 | MINI 6WB(디지털 계기판) HUD 깜빡임 해결 — 그림마다 지우지 않음 (clusterhud 0.5.20) |
| 1.0.16 | 1.0.15 의 다시 요청을 연결마다, 시험 목록 하나로(릴리스·PR·로컬 사전 점검) |
| 1.0.15 | 폰에서 미리 켠 길안내(카카오내비): 10초 동안 길안내가 안 오면 한 번 더 요청 + 연결 로그 |
| 1.0.14 | MINI 6WA HUD 찢어짐 방지를 HUD 서비스 기본값으로(재부팅 한 번, 차량 종류 '자동'에서도) |
| 1.0.13 | MINI 6WA HUD 그림 찢어짐 해결(다 받은 뒤 바꿔 보여 주기) |
| 1.0.11 · 1.0.12 | RPM 게이지 화면, 다듬기 |
| 1.0.8 ~ 1.0.10 | 계절 테마, 한 번에 하나만 그리기, 이름 'CP Wide View' |
| 1.0.0 | 정식(0.2.0-beta.67 과 같은 코드) |

전체 기록은 [releases](https://github.com/shinjy0720/Carplay-Hud-Wide-View/releases) 와 `release-notes/`.

## 개발

```sh
tools/fetch_fonts.sh                       # Pretendard, Yellowtail (레포에 넣지 않음)
sh tools/preflight.sh                      # 릴리스와 같은 빌드 + 모든 시험 (약 9분, /dev/shmem 필요)
python3 v2/build20.py out 1.1.0 tools/adas/data/cameras.bin   # 빌드만
sh v2/ci_tests.sh out                      # 시험만
```

- 2.0 위 구조: [v2/README.md](v2/README.md). 그리기 규칙: [docs/RULES.md](docs/RULES.md). 처음 설계(0.1.x): [docs/DESIGN-0.1.md](docs/DESIGN-0.1.md).
- 시뮬레이터: `tools/wideview-sim/build20.py` — 헤드유닛 코드(`v2/rgwide.cpp` + `device/wideview.h`)를 그대로 WebAssembly 로 돌린 HTML.
- 릴리스: `RELEASE_VERSION` 을 바꿔 PR → **PR 시험(빌드·시험만)이 초록이면** 합침 → `v<버전>` 릴리스. 이 레포를 바꾸면 AA·EntryNav2 판의 `WIDEVIEW_REF` 도 올립니다.

## 라이선스 · 크레딧

- 바탕 코드 nbtevo-carplay-advanced·clusterhud(© st1ng)는 PolyForm Noncommercial 1.0.0 — 비매품, 판매 금지. 이 레포의 패치·그림도 같은 조건으로 배포합니다.
- 글꼴: Pretendard, Yellowtail(SIL OFL 1.1). `device/third_party/picojpeg.*`: picojpeg v1.1(Rich Geldreich, 퍼블릭 도메인).
- 카메라 데이터: 공공데이터포털 전국무인교통단속카메라표준데이터.
- 본인 차에서 본인 책임으로 쓰세요. 주행 중 조작 금지.
