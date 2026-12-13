# 설치 방식

새 설치 방식을 만들지 않고 **MINI-Custom-App-Installer의 NBT Evo CarPlay HUD 설치 경로를 그대로 씁니다.** 스위치로 켜고 끄지 않고, 앱의 CarPlay HUD 탭에서 **릴리스 소스를 골라서** 설치합니다.

```
설치 버전 (릴리스)
  ( ) MINI용 커스텀   ( ) bugfinderx 원본   ( ) Wide View
```

- **Wide View**를 고르면 이 레포(`shinjy0720/Carplay-Hud-Wide-View`)의 릴리스 목록이 나옵니다.
- 릴리스가 없으면 `(Wide View 릴리스 아직 없음)`이 나옵니다.
- 앱 코드: `Ota.Source.WIDEVIEW` (MINI-Custom-App-Installer `wideview-source` 브랜치)

## 릴리스 형식

MINI용 커스텀과 **같은 payload 포맷**을 씁니다. 그래야 앱의 설치·되돌리기·미리받기 코드를 그대로 씁니다.

| 자산 | 내용 |
|---|---|
| `mini-hud-payload-<버전>.zip` | `carplay/` 폴더 하나에 `carplay-advanced.sh`, `restart.sh`, 플러그인 파일(`librghook*.so`, `libCarPlayMenu-hud.so` 등)이 평평하게 들어 있음 |
| `SHA256SUMS.txt` | zip의 SHA-256. 앱이 받은 뒤 검증 |

태그는 자유롭게 정하되(예: `v0.1.0`), 이 레포에는 Wide View 릴리스만 올립니다.

## 설치 흐름 (앱의 InstallEngine, 그대로)

1. `uname`으로 노드 확인. sshd가 hu-jacinto면 `on -f hu-omap` 접두사
2. 임시 폴더에 업스트림의 검증된 `carplay-advanced.sh`와 플러그인 파일 업로드(바이트 재검증)
3. 헤드유닛에서 `carplay-advanced.sh install --payload … --kind id6 --mode hud --yes` 실행
4. 임시 폴더 삭제

HUD 모드는 HMI 코드(HmiMain3D)를 건드리지 않아서 ID5/ID6, 아날로그/디지털 계기판 구분 없이 설치되고, 앱의 **되돌리기(제거)**로 원래대로 돌아갑니다. 설치 스크립트가 `BACKUP/`에 백업을 남깁니다. 다른 소스(MINI용 커스텀)로 다시 설치하면 지금의 폴리곤 HUD로 돌아갑니다.

## 릴리스를 만들려면

1. 렌더러를 헤드유닛 코드로 옮기기: 이 레포의 PC 렌더러 규칙을 HUD 플러그인 안의 C++(freestanding, `__aeabi_*` 금지)로 옮깁니다. 글꼴은 크기별 비트맵 글꼴 표로 넣습니다.
2. 빌드: MINI용 커스텀과 같은 패치 체인(업스트림 소스 + `patch/hud_*.py`)에 Wide View 패치를 더해 빌드합니다.
3. 안전장치: frame 3을 켰다가 끝날 때나 오류가 나면 반드시 frame 1로 되돌리고, 클러스터가 ErrorAck를 주면 그 세션은 폴리곤 그림으로 돌아갑니다.
4. 위 형식으로 zip과 SHA256SUMS를 만들어 이 레포의 릴리스에 올립니다.

## 실차 시험 순서

1. 설치 없이 업스트림 `tools/hud_c05.py`로 그림 한 장 띄우기 (README의 "실차에서 먼저 확인할 것")
2. 앱에서 **Wide View** 소스의 첫 릴리스 설치
3. 문제가 있으면 앱의 되돌리기, 또는 MINI용 커스텀으로 다시 설치
