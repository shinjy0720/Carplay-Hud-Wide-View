[한국어](README.md) · **English**

# CP Wide View (CarPlay HUD Wide View)

Draws CarPlay route guidance on the HUD of BMW / MINI NBT Evo head units as **one Korean-navigation-style picture**.

The stock HUD guidance is a small arrow box and a text box. Wide View puts a whole bitmap into the cluster's **junction-view slot (248 × 116)**, which the cluster keeps for the factory navigation, and shows the turn arrow, distance, direction, lanes, speed cameras, average-speed zones, arrival and the next turn on one screen.

- **Current version: 1.1.38** (2026-12-29) · based on st1ng [nbtevo-carplay-advanced](https://github.com/st1ng/nbtevo-carplay-advanced) 2.0.0-beta.13 + clusterhud
- Used in cars: MINI F5x (6WA analogue cluster + HUD, 6WB digital cluster + HUD)
- Android Auto edition: [AA_HUD_WIDE_VIEW](https://github.com/shinjy0720/AA_HUD_WIDE_VIEW) · EntryNav2 edition: [Entrynav2_Carplay_Hud_Wide_View](https://github.com/shinjy0720/Entrynav2_Carplay_Hud_Wide_View) · BMW F-series (X2) edition: BMW_F_Carplay_Hud_Wide_View (private)

![Every situation it draws](docs/images/wideview-0.2-situations.png)

## Installing

- With the [MINI Custom App Installer](https://github.com/shinjy0720/MINI-Custom-App-Installer) app (Android or PC) → NBT Evo → **CarPlay HUD → Wide View**.
- Or the car menu **Update from USB**: unpack the release's `mini-hud-payload-V<version>.zip` at the top of a USB stick and press the menu row.
- Removal is done from the app too (old HUD leftovers are cleaned up with it).

## What it shows

**With a route**
- Turn arrow, distance and direction, lane guidance (up to 8 lanes, with the direction TMAP highlights — straight or right in a straight-right lane), arrival time and remaining distance, the next turn
- **Junction pictures** (1.1.26+): when the direction or road names a tunnel, underpass, overpass, bridge or toll gate, its picture instead of the arrow (into it / the side road left or right); not for 90° turns
- **Fork arrows** (1.1.30+): forks and highway splits (iPhone 13/14/52/53) get a fork arrow, not a slight turn
- **Arrow glow** (1.0.31+, on by default): the outline's colour by the distance left — over 90 m blue, 71–90 yellow-green, 51–70 amber, 36–50 orange, 35 m and less red. Off: the plain arrow and the green blink before the turn
- Long direction names: never shrunk below 16 px or cut, they slide; they stop before the mode word at the divider's end
- Speed cameras (limit sign, distance, kind: mobile, box, zone, rear, signal; red when speeding), **read in the car from the warning the navigation app shows on the CarPlay screen** (1.1.9+, TMAP, KakaoNavi, Naver Map, full or split screen); larger with 3 lanes or fewer
  - kept up to 30 s with the distance counting down while no picture is read (rear camera view and so on); the kind word changes only when read twice in a row (no blinking)
- **Average-speed zones**: the whole top for a larger sign, the zone average (read from the app's screen; a picture where it is not read keeps the last one up to 5 s), the remaining zone as a bar and a distance (no arrival time or top lanes); the lanes, if any, in the next-turn row right of the cluster's speed
- Guidance started on the phone before connecting: when no route guidance comes after the connection, or it stops right after it, the iPhone is asked again (1.0.15, 1.0.27, 1.1.37)
- Gear (S and M always, others for 4 s on a change), 'artist - title' for 5 s on a new song, climate on a change, rev bar in Sport mode

**Without a route (safe driving)**
- Cameras, zones and speed signs (larger in the cleared centre, and above the car), district and road, drive time
- Centre: the song now (always / on a change), nothing, or a car (5 MINI models × factory paints, or a line drawing)
- A moving car, 9 seasonal themes (plain, 2 each for winter, spring, summer and autumn), a top line

**RPM gauge screen** (1.0.11+): when ticked, only shift lights, big revs, gear and a bar are drawn, fast, instead of the guidance. The shift point is set in the menu.

**App screen reading** (on by default since 1.1.13): CarPlay's keyframes are decoded in the car to read speed-camera and zone warnings. For the log, the pictures around a warning go to `/dev/shmem/mainscreen.h264` (when full, the older part moves to `.old`, 1.1.36+); the installer's "로그 받기" fetches and joins both. The menu row "app screen full recording (for logs)" keeps every picture. Switch `scam_off` turns the reading off.

![Car paints](docs/images/wideview-0.2-car-paints.png)

## Car menu: CP HUD advanced settings (Connected › vehicle apps)

The menu follows the iDrive language (Korean or English).

| Menu | Contents |
|---|---|
| Wide View (HUD) › | Wide View picture, RPM gauge (this screen only), mode word on the divider (mid / green / sports), cluster speed limit, cluster hidden items (current consumption …) |
| └ With a route › above / under the divider | lanes, cameras, arrival, gear, green blink / next turn, song, climate, Sport rev bar |
| └ Without a route › above / under the divider | cameras, gear, car moves, centre picture, theme, top line / street, drive time, song, climate, rev bar |
| Vehicle and HUD type › | automatic, MINI 6WA analogue cluster + HUD, MINI 6WB digital cluster + HUD |
| CarPlay full screen · reconnect CarPlay | |
| Update from USB | the payload folder at the top of the stick (highest version) or `cameras.bin`; log `mini_hud_update_<date>.log` on the stick |
| Copy logs to USB | HUD, CarPlay, MOST and install logs plus the switch list → `mini_hud_logs/carplay-hud-<time>.log.txt` |
| Restart to apply | an app restart (never a hard reboot) |

## Where the values come from

| Shown | Source |
|---|---|
| Turn, distance, direction, lanes, arrival, next turn | the iPhone's iAP2 route guidance (0x5201 / 0x5202 / 0x5204) — `librghook-chs.so` inside mm-ipod |
| Song | iAP2 NowPlaying (0x5001) |
| District and road, GPS, ignition | head unit MOST 52/00 27B, 52/00 C17, e0 543 |
| Speed cameras and zones | The warning the navigation app shows on the CarPlay screen (keyframes decoded inside Connectivity, 1.1.9+); `cameras.bin` (Korea's public speed-camera data) for the log only |
| Climate temperature, AUTO, fan | MOST 71/00 222·223 |
| Steering wheel heating | BDC diagnostics D074 (the head unit's MOST diagnosis tunnel) |
| Driving mode | MOST 05/00 C73 |
| Revs | MOST 05/00 0CD0 (else the DME over the diagnostic gateway) |
| Gear | MOST 05/00 228 |

## Recent releases

| Version | Changes |
|---|---|
| 1.1.38 | The kind word under a screen camera (box, signal, rear…) now changes when another kind is read twice in a row (1.1.34 kept the first kind) · simulator: the fork presets drew a straight arrow, a camera stayed 30 s over a new preset |
| 1.1.37 | Guidance started on the phone before connecting (KakaoNavi): when the iPhone ends the route right after the connection and sends nothing, the route updates are stopped and started again (5 s, then once more a minute later) |
| 1.1.36 | The log's screen file: when full, the older part moves to `mainscreen.h264.old` (the installer joins both) |
| 1.1.35 | Clean-up: separate budgets for the pictures kept for the log; fork and bridge presets in the simulator |
| 1.1.34 | Camera kind word no longer blinks; a warning is kept up to 30 s (distance counting down) while no picture comes (rear camera); a small map camera icon stuck to the ring is trimmed |
| 1.1.33 | Zone average kept up to 5 s while not read; pictures kept for the log only for hollow round rings |
| 1.1.32 | TMAP plain camera warnings (digits centred) read: a second digit band |
| 1.1.31 | "대교" (bridge) gets the overpass picture |
| 1.1.30 | Fork arrows for keep left / right and highway splits (iAP2 13 / 14 / 52 / 53) |
| 1.1.29 | Lanes: the direction TMAP highlights is drawn too (a straight-right lane showed straight only) |
| 1.1.26–1.1.28 | Junction pictures: tunnel, underpass, overpass, toll gate (into it / side road), also in the 1.6 glue (EntryNav2); the current road is not used to pick them |
| 1.1.18–1.1.25 | Screen cameras reach the HUD reliably, diagnostics in rghook.log, Naver zone reading, the full recording switch without a restart |
| 1.1.13–1.1.15 | Screen camera reading on by default (from the first reboot after the update); Naver Map zones |
| 1.1.9–1.1.12 | Cameras and zones only from the app's screen (no more public camera list on the HUD); Naver Map warnings read |
| 1.1.2–1.1.8 | Screen camera reading: KakaoNavi on light maps, TMAP warnings, read every second during a warning; the read camera drawn on the HUD (1.1.6) |
| 1.1.1 | Cleared centre + zone: "남은 3.2km" no longer runs into the mode word · "Copy logs to USB" shows its progress and result (why it failed) under the row |
| 1.1.0 | Same as 1.0.33, the version name only |
| 1.0.33 | Clean-up: the glow's colour with no distance yet, the glow worked out once per arrow |
| 1.0.32 | Glow on the smaller arrow too, the zone's lanes right of the cluster speed, cameras and zones larger, long names slide |
| 1.0.31 | Arrow glow by distance (menu, on by default); the green blink only without it |
| 1.0.30 | Clean-up: screen camera reading with many small red parts, the zone screen over the gear |
| 1.0.29 | Average-speed zone: the whole top, the lanes in the next-turn row |
| 1.0.28 | App screen capture test: the TMAP camera warning read in the car (log only) |
| 1.0.27 | Guidance started on the phone before the ignition (KakaoNavi, Naver): updates stopped and started again when the current maneuver never comes |
| 1.0.26 | App screen capture test: the GPS position and heading with every picture, every 2 s |
| 1.0.25 | Winter themes: larger snowflakes |
| 1.0.24 | Seasonal themes: larger petals and leaves |
| 1.0.23 | App screen capture test applied at once (an automatic app reset, no reboot by hand) |
| 1.0.22 | App screen capture test (off by default): the navigation app's CarPlay screen keyframes kept on the head unit (can its camera signs be read?) |
| 1.0.21 | No-route driving, the HUD now and then empty for long: yielding to the BMW navigation 2 min each time (never until the ignition), retried 60 s after 8 refused claims |
| 1.0.20 | HUD dark a moment now and then in the RPM gauge mode (MINI 6WB): a picture dropped unanswered goes again at once, the revs asked every 100 ms |
| 1.0.19 | Route guidance capture (`route_capture` / debug log): every message whole in rghook.log, to see whether the apps send camera warnings |
| 1.0.18 | Steering wheel heating stuck grey (F60 JCW): asked again every 30 s after refusals, any non-zero level counts as on · climate row: even margins and gaps, the wheel icon lowered |
| 1.0.17 | MINI 6WB (digital cluster) HUD no longer blinks: no clear before each picture (clusterhud 0.5.20) |
| 1.0.16 | 1.0.15's second request per connection; one test list for release, pull request and local preflight |
| 1.0.15 | Guidance started on the phone before the ignition (KakaoNavi): asks once more if no guidance arrives within 10 s, plus a connection log |
| 1.0.14 | MINI 6WA HUD tearing fix moved into the HUD service default (one reboot, also with vehicle type 'automatic') |
| 1.0.13 | MINI 6WA HUD picture tearing fixed (show the picture only once it is complete) |
| 1.0.11 · 1.0.12 | RPM gauge screen, polish |
| 1.0.8 – 1.0.10 | Seasonal themes, only one Wide View draws at a time, name 'CP Wide View' |
| 1.0.0 | First stable release (same code as 0.2.0-beta.67) |

Full history: [releases](https://github.com/shinjy0720/Carplay-Hud-Wide-View/releases) and `release-notes/` (Korean).

## Development

```sh
tools/fetch_fonts.sh                       # Pretendard, Yellowtail (not kept in the repo)
sh tools/preflight.sh                      # the release build + every test (about 9 min, needs /dev/shmem)
python3 v2/build20.py out 1.1.38 tools/adas/data/cameras.bin   # build only
sh v2/ci_tests.sh out                      # tests only
```

- The structure on 2.0: [v2/README.md](v2/README.md). Drawing rules: [docs/RULES.md](docs/RULES.md). First design (0.1.x): [docs/DESIGN-0.1.md](docs/DESIGN-0.1.md) (Korean).
- Simulator: `tools/wideview-sim/build20.py` — the head-unit code (`v2/rgwide.cpp` + `device/wideview.h`) compiled to WebAssembly in one HTML page.
- Releasing: change `RELEASE_VERSION` in a pull request → merge **once the pull-request check (build and tests, nothing published) is green** → release `v<version>`. A change here also bumps `WIDEVIEW_REF` in the AA and EntryNav2 editions.

## Licence and credits

- The base code nbtevo-carplay-advanced and clusterhud (© st1ng) is PolyForm Noncommercial 1.0.0 — not for sale. This repo's patches and pictures are shared under the same terms.
- Fonts: Pretendard, Yellowtail (SIL OFL 1.1). `device/third_party/picojpeg.*`: picojpeg v1.1 (Rich Geldreich, public domain).
- Camera data: Korea Public Data Portal, national unmanned traffic enforcement camera standard data.
- Use it on your own car at your own risk. Do not operate it while driving.
