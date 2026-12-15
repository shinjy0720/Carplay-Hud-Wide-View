# Wide View 0.2: on st1ng/nbtevo-carplay-advanced 2.0

2.0 changed how the HUD is reached: the **clusterhud service** (`libclusterhud-svc.so`) owns every output to the cluster and the
HUD, and CarPlay sends it pictures. The MINI patch chain of 1.6.5 (51 patches on its hud.h) does not apply (45 anchors gone), so
0.2 starts again from 2.0 and keeps only Wide View: the whole HUD as one 248 x 116 picture.

| | 0.1.x (1.6.5) | 0.2.x (2.0) |
|---|---|---|
| Where it draws | `hud.h` in mm-ipod, MOST calls of its own (C05, 0x13 / 0x14) | `librghook-chs.so` in mm-ipod renders, **clusterhud** sends |
| The picture | C05 by hand, frame 0x01 off / 0x10 / 0x13 on | `chs_bitmap(HUD, MAP)`: the service codes C05 and hides the guidance frame while it is up (`FRAMES_EXCL`) |
| Renderer | `device/wideview.h` | the same file, `WV_CORE_ONLY` (the 1.6 glue left out) |

Files: `rgwide.cpp` / `rgwide.h` (the 2.0 glue), `patch20.py` (rghook.c: arrival time text, next maneuver, the song; rgchs.c: the
calls; build.sh: the object; hud.h / cpm.cpp: the HMI side), `hud_rx.inc` (the HMI's MOST listener: position, GPS, climate, driving
mode, the DME's revs, the 30 s status line), `menu20.py` + `menu20_cpm.inc` (the car menu and its handlers), `usb20.sh` (USB update
and USB logs), `build20.py` (payload), `test_e2e.py` (PC: real rghook.c + worker + clusterhud's host service).

## Phases
1. **Done (0.2.0):** route picture (turn, distance, street, lanes, arrival time, remaining distance, next turn), the song for 5 s
   after a change, the no-route picture (car / song panel / Made by, driving time since CarPlay connected), the menu's switch files
   read every 5 s (`wideview_off`, `hud_eta_off`, `hud_lanes_off`, `hud_song_off`, `hud_offnavi_off`, `hud_blink_off`,
   `hud_car_move_off`, `wideview_car`). Near the turn the arrow turns green (no blink: one picture surface through the service).
2. **Done (0.2.0-beta.1):** the car menu (`v2/menu20.py`): CarPlay Advanced Settings > Wide View (HUD) with a row per switch file and
   "Middle without a route >" (`wideview_car`); the whole 2.0 menu in Korean (`src/menu_texts/ko.json`, every iDrive language).
3. **Done (0.2.0-beta.1):** position and speed cameras (`v2/rgadas.h`). The HMI plugin's MOST client (listening only, started also
   for Wide View: `wvListen`) writes `/dev/shmem/carplaymenu-pos` (52/00 27B: city, district, dong, road) and
   `/dev/shmem/carplaymenu-gps` (52/00 C17: lat, lon, heading, km/h, fix; e0 543: an engine-start counter). mm-ipod reads them:
   "동 · 도로" under the divider, the driving time from 0:00 at each engine start, and 0.1's camera query / GPS average speed zones
   over `cameras.bin` (the installer's list, copied into the menu's folder; 1 MB buffer). Switch `hud_adas_off` = cameras off.
3b. **Bootloop guard (0.2.0-beta.2):** boot.sh (2.0's guard: safe mode at 3 failed boots in a row) turns Wide View off
   at 2 (`wideview_off` + `wv_guard_off`, until the menu row is ticked again); rgwide.cpp turns it off until the next boot when
   mm-ipod started 4 times in a row, each within 90 s, without a minute of Wide View (`/dev/shmem/carplaymenu-wvstart`).
4. Album art (off since 0.1.0-beta.7).

The installer app needs its 2.0 file set (`InstallEngine.FILES_20`, MINI-Custom-App-Installer branch `wideview-2`).
5. **Done (0.2.0-beta.17..19):** climate (71/00 222 / 223: temperatures in half degrees, AUTO, fan) and driving mode (05/00 C73) from
   MOST; Sport's rev counter from the DME over the diagnostic gateway (HSFZ 6801, OBD 01 0C / UDS 22 F40C, under ID6 Apps' gauge
   lease); the menu renamed CP HUD 고급설정 and moved to ConnectedDrive; MINI car types only; USB update / logs; a maneuver TMAP puts
   back in front of the shown one is held until it comes closer; the no-route car in each model's paints (`device/wvcars.h`).
