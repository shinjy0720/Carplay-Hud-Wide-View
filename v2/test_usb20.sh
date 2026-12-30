#!/bin/sh
# PC 시험 (0.2.0-beta.18): mksh(QNX ksh 와 같은 pdksh 계열)로 v2/usb20.sh 를 가짜 USB·가짜 설치 스크립트로 돌린다.
# (MINI Custom App tools/usb/test_usb.sh 를 2.0 파일 집합으로)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' 0
K=${KSH:-mksh}
USB_WAIT=0; export USB_WAIT   # 1.2.0: the wait for a stick that is not there yet, off for the cases below (tested by itself at the end)
FILES="CarPlayMenu.manifest CarPlayMenu.xml CarPlayMenu_ALL_Texts.zip CarPlayMenu_ALL_Images.zip libCarPlayMenu.so librghook.so librghook-kombi.so librghook-chs.so libcppinch.so libcppip.so libcpreboot.so libcpprobe.so boot.sh restart.sh wifi_ssh.sh libclusterhud-svc.so clusterhud.version"
mkpay() {  # $1 dir, $2 version, $3 installer exit
  mkdir -p "$1/carplay"
  echo "$2" > "$1/carplay/VERSION.txt"
  for f in $FILES; do echo "$f $2" > "$1/carplay/$f"; done
  printf '#!/bin/sh\necho "args: $*"\nls "$3" > %s/installed_list\necho "installed %s" > %s/installed\n[ %s = 0 ] && echo "SUCCESS: install completed. Previous files: x"\nexit %s\n' "$T" "$2" "$T" "$3" "$3" > "$1/carplay/carplay-advanced.sh"
  printf 'hud_lanes_strip 1\nhud_eta_off 0\nhud_adas_colour 5 4 5\n' > "$1/carplay/carplaymenu-defaults"
}
run() {
  rm -f "$T/res" "$T/installed"
  USB_RES=$T/res USB_LOG=$T/log USB_ULOG=$T/ulog USB_LOCK=$T/lock USB_STAGE=$T/stage USB_SW=$T/sw USB_MNT=$T/mnt USB_SH=/bin/sh \
    $K "$HERE/usb20.sh" update test || true
  cat "$T/res"
}
fail() { echo "FAIL: $*"; cat "$T/log" 2>/dev/null | tail -5; exit 1; }
mkdir -p "$T/sw" "$T/mnt"
r=$(run); case "$r" in "fail no USB stick"*) ;; *) fail "no stick: $r" ;; esac
mkdir -p "$T/mnt/umass0"
r=$(run); case "$r" in "fail no payload folder"*) ;; *) fail "empty stick: $r" ;; esac
mkpay "$T/mnt/umass0/old" V0.2.0-beta.9 0
mkpay "$T/mnt/umass0/mini-hud-payload-V0.2.0-beta.18" V0.2.0-beta.18 0
mkpay "$T/mnt/umass0/zip/inner" V0.2.0-beta.10 0
mkpay "$T/mnt/umass0/zz" V0.2.0-beta.17 0   # after beta.18 in the listing: the beta number decides
echo x > "$T/sw/hud_eta_off"
r=$(run); case "$r" in "ok V0.2.0-beta.18 installed: press Restart to apply") ;; *) fail "install: $r" ;; esac
grep -q "installed V0.2.0-beta.18" "$T/installed" || fail "highest version not installed"
grep -q "args: install --payload $T/stage/CarPlayMenu --kind id6 --mode hud --yes" "$T/ulog" || fail "installer args"
[ "$(wc -l < "$T/installed_list")" -eq 17 ] || fail "staged files: $(cat "$T/installed_list")"
[ ! -d "$T/stage" ] || fail "stage not removed"
[ "$(cat "$T/sw/hud_lanes_strip")" = 1 ] && [ ! -f "$T/sw/hud_eta_off" ] && [ "$(cat "$T/sw/hud_adas_colour")" = "5 4 5" ] || fail "defaults"
[ "$(cat "$T/sw/installed_version")" = V0.2.0-beta.18 ] || fail "installed_version"
ls "$T/mnt/umass0"/mini_hud_update_*.log >/dev/null 2>&1 || fail "log on the stick"
[ ! -f "$T/lock" ] || fail "lock left"
echo small > "$T/mnt/umass0/mini-hud-payload-V0.2.0-beta.18/carplay/cameras.bin"
echo old > "$T/sw/cameras.bin"
r=$(run); case "$r" in "ok V0.2.0-beta.18 installed: press"*) ;; *) fail "small db: $r" ;; esac
[ "$(cat "$T/sw/cameras.bin")" = old ] || fail "small demo DB replaced the real one"
dd if=/dev/zero of="$T/mnt/umass0/cameras.bin" bs=1024 count=3 2>/dev/null
r=$(run); case "$r" in "ok V0.2.0-beta.18 installed, camera DB updated: press"*) ;; *) fail "db with payload: $r" ;; esac
[ "$(wc -c < "$T/sw/cameras.bin")" -eq 3072 ] || fail "db size"
rm -rf "$T/mnt/umass0"/old "$T/mnt/umass0"/mini-hud-* "$T/mnt/umass0"/zip "$T/mnt/umass0"/zz
r=$(run); case "$r" in "ok camera DB updated (no plugin folder on the stick)") ;; *) fail "db only: $r" ;; esac
mkpay "$T/mnt/umass0/bad" V0.2.0-beta.19 3
r=$(run); case "$r" in "fail V0.2.0-beta.19 not installed (exit 3): see mini_hud_update_"*) ;; *) fail "installer failure: $r" ;; esac
rm "$T/mnt/umass0/bad/carplay/libcpprobe.so"
r=$(run); case "$r" in "ok camera DB updated"*) ;; *) fail "incomplete payload must be skipped: $r" ;; esac
echo $$ > "$T/lock"
r=$(run); case "$r" in "fail another run"*) ;; *) fail "lock: $r" ;; esac
rm -f "$T/lock"
# v1.6.47 logs
runl() {
  rm -f "$T/res"
  USB_RES=$T/res USB_LOG=$T/log USB_ULOG=$T/ulog USB_LOCK=$T/lock USB_SW=$T/sw USB_MNT=$T/mnt USB_HLOG=$T/hlog USB_RGLOG=$T/rglog USB_MOSTLOG=$T/mostlog USB_CHSLOG=$T/chslog \
    $K "$HERE/usb20.sh" logs test || true
  cat "$T/res"
}
rm -f "$T/ulog" "$T/hlog" "$T/rglog"
r=$(runl); case "$r" in "fail no logs yet"*) ;; *) fail "logs none: $r" ;; esac
printf 'CarPlayMenu: HUD: picture\000 x\n' > "$T/hlog"
echo "RG 0x5201 0=1" > "$T/rglog"
echo 1 > "$T/sw/hud_lanes_strip"
r=$(runl); case "$r" in "ok 2 logs copied to mini_hud_logs/carplay-hud-"*) ;; *) fail "logs: $r" ;; esac
L=$(ls "$T/mnt/umass0/mini_hud_logs"/carplay-hud-*.log.txt | head -1)
grep -q "HUD 그리기 로그" "$L" && grep -q "RG 0x5201" "$L" && grep -q "^hud_lanes_strip 1" "$L" || fail "log content"
[ "$(tr -d -c '\000' < "$L" | wc -c)" -eq 0 ] || fail "NUL left"
echo "chs: service up" > "$T/chslog"  # beta.42: the service's log too
r=$(runl); case "$r" in "ok 3 logs copied"*) ;; *) fail "logs with the service log: $r" ;; esac
L=$(ls -t "$T/mnt/umass0/mini_hud_logs"/carplay-hud-*.log.txt | head -1)
grep -q "clusterhud 서비스 로그" "$L" && grep -q "chs: service up" "$L" && grep -q "clusterhud 서비스: 살아 있는지" "$L" || fail "service log content"
mv "$T/mnt/umass0" "$T/mnt/x"
r=$(runl); case "$r" in "fail no USB stick"*) ;; *) fail "logs no stick: $r" ;; esac
# 0.2.0-beta.48: uninstall (the menu's "플러그인 삭제"): the menu's copy of carplay-advanced.sh, then the app reset
runu() {
  rm -f "$T/res" "$T/restarted"
  USB_RES=$T/res USB_LOG=$T/log USB_ULOG=$T/ulog USB_LOCK=$T/lock USB_SW=$T/sw USB_MNT=$T/mnt USB_SH=/bin/sh USB_CPA=$T/cpa.sh \
    USB_IL=$T/il USB_RESTART="touch $T/restarted" $K "$HERE/usb20.sh" uninstall test || true
  cat "$T/res"
}
rm -f "$T/cpa.sh"
r=$(runu); case "$r" in "fail the remover"*) ;; *) fail "uninstall without the remover: $r" ;; esac
printf '#!/bin/sh\necho "args: $*"\necho "SUCCESS: uninstall completed. Previous files: x"\n' > "$T/cpa.sh"
r=$(runu); case "$r" in "ok removed: the head unit restarts now") ;; *) fail "uninstall: $r" ;; esac
grep -q "args: uninstall --yes" "$T/ulog" || fail "remover args"
[ -f "$T/restarted" ] || fail "no restart after the uninstall"
[ ! -f "$T/cpa.sh" ] || fail "remover left in /dev/shmem"
printf '#!/bin/sh\necho "Already uninstalled. No changes."\nexit 0\n' > "$T/cpa.sh"
r=$(runu); case "$r" in "fail not removed (exit 0)"*) ;; *) fail "uninstall without SUCCESS: $r" ;; esac
[ ! -f "$T/restarted" ] || fail "restarted after a failed uninstall"
printf '#!/bin/sh\necho "SUCCESS: uninstall completed."\n' > "$T/cpa.sh"
mkdir -p "$T/il"; sleep 300 & echo $! > "$T/il/pid"
r=$(runu); case "$r" in "fail another install"*) ;; *) fail "uninstall during an install: $r" ;; esac
kill $(cat "$T/il/pid") 2>/dev/null || :
rm -rf "$T/il"
echo "usb20.sh: ALL OK"
# 1.2.0: no stick at first, one appears 2 s later: the update waits for it instead of failing at once
rm -rf "$T/mnt" "$T/sw" "$T/stage"; mkdir -p "$T/mnt" "$T/sw"
( sleep 2; mkpay "$T/late" V0.2.0-beta.30 0; mkdir -p "$T/mnt/umass0"; mv "$T/late" "$T/mnt/umass0/pay" ) &
r=$(USB_WAIT=8 run); wait
case "$r" in "ok V0.2.0-beta.30 installed"*) ;; *) fail "late stick: $r" ;; esac
grep -q "USB stick there after" "$T/log" || fail "late stick: the wait is not in the log"
r=$(USB_WAIT=1 run); case "$r" in "ok "*) ;; *) fail "stick already there with a wait set: $r" ;; esac
echo "usb20 late stick: ok"
