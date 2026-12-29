#!/bin/sh
# Every Wide View test after the payload is built — one list for the release workflow, its pull-request check and tools/preflight.sh
# (12/22: a test added to the workflow alone was never run before a merge).
#   sh v2/ci_tests.sh <build20 out dir>      (its work20/ holds the patched 2.0 tree and the clusterhud checkout)
set -eu
OUT=${1:?usage: v2/ci_tests.sh <build20 out dir>}
W=$OUT/work20
[ -d "$W/nbtevo-carplay-advanced" ] || { echo "ci_tests: no $W/nbtevo-carplay-advanced (run v2/build20.py first)"; exit 1; }
[ -d /dev/shmem ] && [ -w /dev/shmem ] || { echo "ci_tests: /dev/shmem must exist and be writable (sudo mkdir -p /dev/shmem && sudo chmod 1777 /dev/shmem)"; exit 1; }
UP=$W/nbtevo-carplay-advanced
UPSTREAM=$UP CLUSTERHUD_SRC=$W/clusterhud ADAS_TOOLS=tools/adas python3 v2/test_e2e.py \
  WideView.test_route_picture_is_one_bitmap_in_the_junction_view WideView.test_guidance_drawing_left_alone_while_wide_view_holds_the_hud \
  WideView.test_shift_gauge_alone_and_fast WideView.test_no_route_picture_and_the_song WideView.test_switched_off_leaves_the_plain_drawing \
  WideView.test_no_route_camera_and_road_from_the_hmi_files WideView.test_crash_loop_turns_wide_view_off \
  WideView.test_climate_change_shows_its_row WideView.test_sport_mode_rev_counter WideView.test_clean_session_end_is_not_a_crash \
  WideView.test_mini_digital_cluster_picture_on_display_0 WideView.test_service_lost_session_opened_again \
  WideView.test_sport_shift_light_flashes WideView.test_gear_pops_up_for_4_seconds WideView.test_camera_back_after_a_bending_ramp \
  WideView.test_shift_light_threshold_from_the_menu WideView.test_camera_kept_on_a_bend WideView.test_camera_stays_until_it_is_reached \
  WideView.test_navigation_restarting_gets_the_hud
CLUSTERHUD_SVC=$W/clusterhud-svc python3 v2/test_chs_noclear.py   # 1.0.17: the built HUD service: no clear before each picture (6WB)
UPSTREAM=$UP python3 v2/test_guard.py
UPSTREAM=$UP python3 v2/test_keep_settings.py   # the menu's settings kept over an update (carplay-advanced.sh)
UPSTREAM=$UP python3 v2/test_reask.py   # 1.0.15: no route message 10 s after the request: asked once more
UPSTREAM=$UP python3 v2/test_route_capture.py   # 1.0.19: route_capture: every route guidance message whole in rghook.log
UPSTREAM=$UP python3 v2/test_mainscreen.py   # 1.0.22 test: the CarPlay screen's keyframes (switch screen_probe) from a made-up stream 110
python3 v2/test_screencam.py   # 1.0.28 test: the speed camera warning read from a decoded picture (screencam.h)
python3 v2/test_screencam_tmap.py   # 1.1.38 test: real TMAP full-screen daytime frames (rear 50 read, 과속방지턱 triangle not read)
python3 v2/test_screencam_x2.py   # 1.1.44 test: BMW X2 1440x540 frames read; Naver 과속단속 vs 구간단속 labels
python3 v2/test_hmi_rx.py    # 0.2.0-beta.17: the climate and the driving mode from the captured MOST bytes
python3 v2/test_capture.py   # 0.2.0-beta.22: busy MOST messages thinned in the capture
python3 v2/test_rpm.py       # 0.2.0-beta.17: the revs from the DME over the diagnostic gateway (a fake one), Sport only
python3 v2/test_diag.py      # 0.2.0-beta.50: the diagnostic probe (read only) against a fake gateway, the raw traffic in its log
python3 v2/test_tunnel.py    # 0.2.0-beta.60: the probe through the head unit's MOST diagnosis tunnel (no gateway), the MOST map
sh v2/test_usb20.sh          # 0.2.0-beta.18: USB update and USB logs (mksh, a fake stick and installer)
python3 v2/test_restart.py   # 0.2.0-beta.16: Restart to apply = app reset, never a hard reboot
python3 v2/test_layout.py    # 0.2.0-beta.14: nothing under the cluster's speed, scrolling names, the arrival time from field 5
(cd "$UP" && python3 -m pytest -q tests/test_rghook_*.py)   # 1.0.15: the patched rghook.c still passes upstream's link tests
echo "ci_tests: all passed"
