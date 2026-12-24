# 단속카메라 DB (cameras.bin)

- 원본: 공공데이터포털 **전국무인교통단속카메라표준데이터** (data.go.kr 15028200), 데이터 수정일 2026-12-09, 44,932행.
- 만든 방법: `python3 tools/adas/build_camera_db.py --csv 전국무인교통단속카메라표준데이터.csv --out tools/adas/data/cameras.bin`
- 들어간 것: 과속(단속구분 1), 신호(2), 과속+신호(1+2), 구간단속 시점·종점(단속구간위치구분 1/2, 구간 길이 포함) — **32,818대, 771,840바이트**.
- 뺀 것: 불법주정차(4), 버스전용(3), 기타(99).
- 릴리즈 빌드가 이 파일을 payload 의 `carplay/cameras.bin` 으로 넣습니다(앱 설치·USB 업데이트 모두 스위치 폴더로 복사).
- 표준데이터는 반년마다 갱신됩니다. 새 CSV 로 위 명령을 다시 돌려 이 파일을 바꾸면 됩니다. USB 맨 위에 `cameras.bin` 만 넣어도 DB 만 업데이트됩니다.

## 방향(bearing) — OpenStreetMap
- 표준데이터에는 단속 방향이 없어 전부 65535(모름)였음. `tools/adas/osm_bearing.py` 가 카메라를 가장 가까운 OSM 도로에 맞춰, **일방통행·중앙분리 도로(상하행이 따로 그려진 길)** 에서만 그 진행 방향을 bearing 에 씀(0 = 북, 시계 방향). 일반 양방향 도로, 중앙분리대 위처럼 애매한 곳은 그대로 65535.
- 조건: 가장 가까운 차도가 일방이고 15 m 안, 반대로 갈 수 있는 길(양방향 도로·반대편 차도)이 그보다 6 m 이상 멀 때만.
- HUD 는 차 진행 방향이 bearing 과 90° 안일 때만 그 카메라를 씀(rgadas.h) → 반대편 차도 카메라만 빠짐. bearing 이 없는 카메라는 예전과 같음.
- 돌리는 법: Actions 'camera bearing (OSM)' 수동 실행 → 브랜치 camera-bearing-N(와 PR)에 새 cameras.bin + bearing-stats.txt. 새 표준데이터로 DB 를 다시 만든 뒤 매번 다시 돌림.
- 도로 자료: © OpenStreetMap contributors, ODbL. bearing 은 OSM 에서 나온 값.
