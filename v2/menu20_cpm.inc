
// ---- Wide View 0.2 (MINI_CP_Wide_View v2/menu20.py): its rows, switch files that rgwide.cpp reads within 5 s ------------------
struct WvRow {
  const char *file;
  unsigned action, model;
  bool present;  // ticked = the file present (most_capture), else ticked = the "..._off" file absent
};
const WvRow kWvRows[] = {
@ROWS@
};
const char *const kWvLabels[] = { @LABELS@ };
const int kWvRowN = sizeof kWvRows / sizeof kWvRows[0];
struct WvMid {
  const char *file;
  unsigned action, model;
};
const WvMid kWvMids[] = {  // wideview_car: no file, chg, nil, f56 ...
@MIDS@
};
const int kWvMidN = sizeof kWvMids / sizeof kWvMids[0];
bool wvRowOn(int k) {  // ticked = the "..._off" file absent (most_capture: present)
  char p[160];
  snprintf(p, sizeof p, "%s/%s", kCfgDir, kWvRows[k].file);
  return flagGet(p) == kWvRows[k].present;
}
int wvMidLevel() {
  char p[160], w[8] = { 0 };
  snprintf(p, sizeof p, "%s/wideview_car", kCfgDir);
  int fd = open(p, 0);  // O_RDONLY
  if (fd < 0)
    return 0;
  long n = read(fd, w, 7);
  close(fd);
  for (int j = 1; j < kWvMidN; j++)
    if (n >= 3 && w[0] == kWvMids[j].file[0] && w[1] == kWvMids[j].file[1] && w[2] == kWvMids[j].file[2])
      return j;
  return 0;
}
// 0.2.0-beta.31: the clusterhud service's switch kombi_nav (its prefs folder, read when it starts): "0" = never set the MINI
// digital cluster's selection (E0/0 702 Set 0400, which wiped the 계기판 ticks every 30 s, 12/17) unless our row kombi_nav_auto is ticked
const char kChsKombiNav[] = "/var/opt/hmi/data/rw/clusterhud/prefs/kombi_nav";
void wvKombiSync() {
  char p[160];
  snprintf(p, sizeof p, "%s/kombi_nav_auto", kCfgDir);
  bool autoSel = flagGet(p);
  if (autoSel) {
    unlink(kChsKombiNav);
  } else if (!flagGet(kChsKombiNav)) {
    int fd = open(kChsKombiNav, O_WRONLY | O_CREAT | O_TRUNC, 0666);
    if (fd >= 0) {
      long w = write(fd, "0\n", 2);
      (void)w;
      close(fd);
    }
  }
}
bool wvRowSet(int k) {
  char p[160];
  snprintf(p, sizeof p, "%s/%s", kCfgDir, kWvRows[k].file);
  bool on = !wvRowOn(k);
  flagSet(p, on == kWvRows[k].present);
  wvKombiSync();
  {  // 1.0.22 (the user: "재부팅 2번은 알아서?"): the app screen capture applies at once: alt_screen written or put away (wvNoMap),
     // Connectivity linked with libcppinch.so (hudConn: the link is made now), then the app reset as "Restart to apply" does, so
     // Connectivity starts with it: no reboot by hand.
     // 1.1.24 (the user: "카플레이도 재시작 하지 않게"): only when the reader is off (scam_off). Otherwise it already runs in Connectivity and
     // reads the switch again every few seconds (mainscreen.h ms_rec_full): the whole recording starts or stops with no restart
    const char *f = kWvRows[k].file, *w = "screen_probe";
    while (*f && *f == *w)
      f++, w++;
    if (!*f && !*w && !wvScanOn()) {
      wvNoMap();
      snprintf(p, sizeof p, "%s/alt_screen", kCfgDir);
      g_altScreen = flagGet(p);
      hudConn();
      g_app->updateModel(kWvRows[k].model, on);
      logLine(on ? "CarPlayMenu: Wide View: app screen capture test ON: restarting the HMI and CarPlay"
                 : "CarPlayMenu: Wide View: app screen capture test OFF: restarting the HMI and CarPlay");
      static const char kNoParcel[64] = { 0 };  // onRestart does not read its parcel
      return onRestart(0, *reinterpret_cast<const bmw::Parcel *>(kNoParcel));
    }
  }
  if (k == 0 && on) {  // Wide View on again: the bootloop guard's mark goes (boot.sh wrote it with wideview_off)
    snprintf(p, sizeof p, "%s/wv_guard_off", kCfgDir);
    if (flagGet(p)) {
      unlink(p);
      logLine("CarPlayMenu: Wide View: on again after the bootloop guard turned it off");
    }
  }
  g_app->updateModel(kWvRows[k].model, on);
  char b[120];
  snprintf(b, sizeof b, "CarPlayMenu: Wide View: %s -> %s", kWvLabels[k], on ? "ON" : "OFF");
  logLine(b);
  return true;
}
bool wvMidSet(int k) {
  char p[160];
  snprintf(p, sizeof p, "%s/wideview_car", kCfgDir);
  if (!kWvMids[k].file)
    unlink(p);
  else {
    int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0666);
    if (fd >= 0) {
      long w = write(fd, kWvMids[k].file, 3);
      (void)w;
      close(fd);
    }
  }
  for (int j = 0; j < kWvMidN; j++)
    g_app->updateModel(kWvMids[j].model, j == k);
  char b[96];
  snprintf(b, sizeof b, "CarPlayMenu: Wide View: middle without a route -> %s", kWvMids[k].file ? kWvMids[k].file : "song");
  logLine(b);
  return true;
}
// one-of-several choices kept as one character in a switch file (rgwide.cpp reads it within 5 s): beta.26 "경로 없을 때 차 움직이는
// 시간" (hud_car_move_min "1".."5", no file = 5) and beta.29 "변속 표시 회전수 (스포츠)" (hud_shift "0".."4", no file = "3" 6000 rpm)
struct WvPick {
  const char *file;
  char code;
  bool dflt;  // the choice when there is no file (or an unknown character in it)
  unsigned action, model;
  const char *what;  // for the log
};
const WvPick kWvPicks[] = {
@PICKS@
};
const int kWvPickN = sizeof kWvPicks / sizeof kWvPicks[0];
bool wvSameFile(const char *a, const char *b) {  // cpm.cpp has no libc string functions
  while (*a && *a == *b)
    a++, b++;
  return *a == *b;
}
bool wvPickOn(int k) {  // the file's character is this choice's (or no file / unknown and this is the default)
  const char *f = kWvPicks[k].file;
  char p[160], w[4] = { 0 };
  snprintf(p, sizeof p, "%s/%s", kCfgDir, f);
  int fd = open(p, 0);
  if (fd >= 0) {
    long n = read(fd, w, 1);
    (void)n;
    close(fd);
  }
  bool known = false;
  for (int j = 0; j < kWvPickN; j++)
    if (wvSameFile(kWvPicks[j].file, f) && w[0] == kWvPicks[j].code)
      known = true;
  return known ? w[0] == kWvPicks[k].code : kWvPicks[k].dflt;
}
bool wvPickSet(int k) {
  const WvPick &c = kWvPicks[k];
  char p[160];
  snprintf(p, sizeof p, "%s/%s", kCfgDir, c.file);
  int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0666);
  if (fd >= 0) {
    long w = write(fd, &c.code, 1);
    (void)w;
    close(fd);
  }
  for (int j = 0; j < kWvPickN; j++)
    if (wvSameFile(kWvPicks[j].file, c.file))
      g_app->updateModel(kWvPicks[j].model, j == k);
  char b[120];
  snprintf(b, sizeof b, "CarPlayMenu: Wide View: %s -> %s", c.file, c.what);
  logLine(b);
  return true;
}
template <int K>
bool onWvPick(void *, const bmw::Parcel &) {
  return wvPickSet(K);
}
template <int K>
bool onWvRow(void *, const bmw::Parcel &) {
  return wvRowSet(K);
}
template <int K>
bool onWvMid(void *, const bmw::Parcel &) {
  return wvMidSet(K);
}
// 0.2.0-beta.18: "USB에서 업데이트" / "로그 USB에 옮기기" (MINI Custom App 1.6.39 / 1.6.48 patch/hud_usb.py, on 2.0): v2/usb20.sh (hudusb20.h)
// written to /dev/shmem/carplaymenu-usb.sh, a request (/dev/shmem/carplaymenu-usbreq "USB2 <act>") for Wide View in mm-ipod (root,
// v2/rgwide.cpp usbWatch) to start it; nobody takes it in 3 s (no CarPlay connection): started here. Result "ok ...": ticked 5 s.
#include "hudusb20.h"
// 0.2.0-beta.48: "플러그인 삭제": the release's own carplay-advanced.sh (hudcpa20.h, v2/patch20.py) written to /dev/shmem next to
// usb20.sh, whose "uninstall" runs it (as the app's uninstall: every backed-up file back), then the app reset
#include "hudcpa20.h"
namespace usbup {
const unsigned kAct = @UA@u, kModel = @UM@u, kActLogs = @LA@u, kModelLogs = @LM@u, kActRm = @RA@u, kModelRm = @RM@u;
// beta.67 (the user 12/18): the update's labels under its row (menu20.py USB_LABELS): 0 "업데이트 중입니다...", 1 "업데이트 완료.
// 재시작하여 적용을 눌러주세요.", 2 "업데이트 실패..."; status(-1) hides them all (at start)
const unsigned kLabels[3] = { @USBLBL@ };
void status(int k) {
  for (int j = 0; j < 3; j++)
    rowsShow(&kLabels[j], 1, j == k);
}
// 1.1.1 (the user 12/25): the log copy's labels under its row (menu20.py LOG_LABELS): 0 copying, 1 done, 2 no USB stick, 3 cannot
// write, 4 no logs yet, 5 another failure; -1 hides them all
const unsigned kLogLabels[6] = { @LOGLBL@ };
void logStatus(int k) {
  for (int j = 0; j < 6; j++)
    rowsShow(&kLogLabels[j], 1, j == k);
}
bool has(const char *s, const char *w) {  // no strstr here
  for (; *s; s++) {
    int i = 0;
    while (w[i] && s[i] == w[i])
      i++;
    if (!w[i])
      return true;
  }
  return false;
}
int logKind(int st, const char *line) {  // usb20.sh logs(): its result line
  if (st == 2)
    return 1;
  if (st != 3)
    return 5;
  if (has(line, "no USB stick"))
    return 2;
  if (has(line, "read-only") || has(line, "could not be written") || has(line, "cannot make"))
    return 3;
  if (has(line, "no logs yet"))
    return 4;
  return 5;
}
const char *const kCpa = "/dev/shmem/carplaymenu-cpa.sh";
const char *volatile g_act = "update";
volatile unsigned g_model = kModel;
const char *const kScript = "/dev/shmem/carplaymenu-usb.sh";
const char *const kReq = "/dev/shmem/carplaymenu-usbreq";
const char *const kRes = "/dev/shmem/carplaymenu-usb.result";
volatile int g_busy;
volatile unsigned g_runs;
int result(char *line, unsigned cap) {  // 0 none yet, 1 running, 2 ok, 3 fail
  int fd = open(kRes, 0);
  if (fd < 0)
    return 0;
  long n = read(fd, line, cap - 1);
  close(fd);
  if (n <= 0)
    return 0;
  line[n] = 0;
  for (long i = 0; i < n; i++)
    if (line[i] == '\n')
      line[i] = 0;
  return line[0] == 'r' ? 1 : line[0] == 'o' ? 2 : line[0] == 'f' ? 3 : 0;
}
bool writeFile(const char *path, const char *text, long n) {
  int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0755);
  if (fd < 0)
    return false;
  bool ok = write(fd, text, (unsigned long)n) == n;
  close(fd);
  chmod(path, 0755);
  return ok;
}
bool writeScript() {
  if (!writeFile(kScript, kUsbSh, (long)sizeof kUsbSh - 1))
    return false;
  if (g_act[0] != 'u' || g_act[1] != 'n')  // "uninstall" only: the remover next to it
    return true;
  return sizeof kCpaSh > 1 && writeFile(kCpa, kCpaSh, (long)sizeof kCpaSh - 1);
}
// 1.2.0: is the run that wrote "run ..." still there? usb20.sh keeps its pid in the lock file and removes the file when it ends.
// Without this a run that died (or was never started after its request was taken) left the menu waiting its whole 3 minutes,
// every press in that time unanswered (a tester, 12/30: "failed, then the log copy hung, then nothing reacted").
const char *const kLock = "/dev/shmem/carplaymenu-usb.lock";
bool runAlive() {
  char b[24];
  int fd = open(kLock, 0);
  if (fd < 0)
    return false;
  long n = read(fd, b, sizeof b - 1);
  close(fd);
  if (n <= 0)
    return false;
  char path[40] = "/proc/";
  int k = 6;
  for (long i = 0; i < n && b[i] >= '0' && b[i] <= '9' && k < 30; i++)
    path[k++] = b[i];
  if (k == 6)
    return false;
  path[k] = 0;
  fd = open(path, 0);  // a process has an entry there for as long as it lives
  if (fd < 0)
    return false;
  close(fd);
  return true;
}
int startHere() {
  int pid = spawnl(3 /* P_NOWAITO */, "/bin/ksh", "ksh", kScript, g_act, "hmi", (char *)0);
  char m[220];
  snprintf(m, sizeof m, "CarPlayMenu: USB: usb20.sh started here (pid %d)", pid);
  logLine(m);
  return pid;
}
void *thread(void *) {
  unsigned run = __atomic_add_fetch(&g_runs, 1, __ATOMIC_ACQ_REL);
  char m[220], line[180];
  const bool update = g_act[0] == 'u' && g_act[1] == 'p', logs = g_act[0] == 'l';
  if (update)
    status(0);  // beta.67: "업데이트 중입니다..."
  if (logs)
    logStatus(0);  // 1.1.1: "로그 옮기는 중입니다..."
  unlink(kRes);
  if (!writeScript()) {
    logLine("CarPlayMenu: USB: the script could not be written to /dev/shmem");
    if (update)
      status(2);
    if (logs)
      logStatus(5);
    g_busy = 0;
    return 0;
  }
  char r[40];
  int k = snprintf(r, sizeof r, "USB2 %s\n", g_act);
  int fd = open(kReq, O_WRONLY | O_CREAT | O_TRUNC, 0666);
  if (fd >= 0) {
    long w = write(fd, r, (unsigned long)k);
    (void)w;
    close(fd);
  }
  int st = 0;
  for (int t = 0; t < 15 && !(st = result(line, sizeof line)); t++)
    usleep(200000);
  bool mine = false;
  if (!st && unlink(kReq) == 0)  // still there: nobody took it, so it is ours to start (one unlink wins: never two runs)
    mine = true;
  else if (!st)
    for (int t = 0; t < 20 && !(st = result(line, sizeof line)); t++)  // Wide View took it just now: usb20.sh writes "run" first
      usleep(100000);
  if (!st && mine) {
    logLine("CarPlayMenu: USB: not taken by Wide View in mm-ipod (no CarPlay connection?)");
    int pid = startHere();
    if (pid == -1) {
      logLine("CarPlayMenu: USB: the menu may not start it: connect CarPlay and press it again");
      if (update)
        status(2);
      if (logs)
        logStatus(5);
      g_busy = 0;
      return 0;
    }
  } else
    logLine("CarPlayMenu: USB: usb20.sh started by Wide View in mm-ipod");
  const char *lost = 0;
  bool again = mine;  // started here already: not a second time
  int gone = 0;
  for (unsigned t = 0; t < 1800u; t++) {  // 3 minutes (an install takes about one)
    st = result(line, sizeof line);
    if (st >= 2)
      break;
    if (t % 10u == 9u) {  // once a second
      if (!st && t >= 59u && !again) {  // taken 6 s ago and not even "run": whoever took it could not start it
        again = true;
        logLine("CarPlayMenu: USB: taken but never started");
        if (startHere() == -1) {
          lost = "taken by CarPlay but not started, and the menu may not start it: connect CarPlay and press it again";
          break;
        }
      } else if (st == 1) {
        gone = runAlive() ? 0 : gone + 1;
        if (gone >= 3) {  // 3 s without its process: it ended (was ended) without a result
          st = result(line, sizeof line);  // the result written in its last moment
          if (st < 2)
            lost = "the run ended without a result (see /dev/shmem/carplaymenu-usb.log): press it again";
          break;
        }
      }
    }
    usleep(100000);
  }
  if (lost)
    st = 3;
  snprintf(m, sizeof m, "CarPlayMenu: USB: %s", lost ? lost : st >= 2 ? line : "no answer from usb20.sh in 3 min (see /dev/shmem/carplaymenu-usb.log)");
  logLine(m);
  if (update)  // beta.67: done (it stays until the restart) or failed
    status(st == 2 ? 1 : 2);
  if (logs)  // 1.1.1: done, or why not (it stays until the next press)
    logStatus(logKind(st, line));
  g_busy = 0;
  if (st == 2 && g_app) {
    unsigned md = g_model;
    g_app->updateModel(md, true);
    usleep(5000000);
    if (g_runs == run)
      g_app->updateModel(md, false);
  }
  return 0;
}
bool start(const char *act, unsigned model) {
  if (g_app)
    g_app->updateModel(model, false);
  if (__atomic_exchange_n(&g_busy, 1, __ATOMIC_ACQ_REL)) {
    logLine("CarPlayMenu: USB: busy with the last one");
    const char *a = g_act;  // 1.2.0: say so on the screen too (a press while one runs used to show nothing at all)
    if (a[0] == 'u' && a[1] == 'p')
      status(0);
    else if (a[0] == 'l')
      logStatus(0);
    return true;
  }
  g_act = act;
  g_model = model;
  logLine(act[0] == 'l' ? "CarPlayMenu: USB logs: pressed" : act[0] == 'u' && act[1] == 'n' ? "CarPlayMenu: remove the plugin: confirmed"
                                                                                 : "CarPlayMenu: USB update: pressed");
  int t;
  if (pthread_create(&t, 0, thread, 0) != 0) {
    g_busy = 0;
    logLine("CarPlayMenu: USB: thread failed");
  }
  return true;
}
bool onUpdate(void *, const bmw::Parcel &) { return start("update", kModel); }
bool onLogs(void *, const bmw::Parcel &) { return start("logs", kModelLogs); }
// beta.48: "플러그인 삭제": the first press ticks the row (armed) for 10 s, a second press within them removes the plugin
volatile int g_armed;
volatile unsigned g_armSeq;
void *disarm(void *p) {
  unsigned seq = (unsigned)(unsigned long)p;
  usleep(10000000);
  if (g_armed && g_armSeq == seq) {
    g_armed = 0;
    if (g_app)
      g_app->updateModel(kModelRm, false);
    logLine("CarPlayMenu: remove the plugin: not pressed again in 10 s, nothing done");
  }
  return 0;
}
bool onRemove(void *, const bmw::Parcel &) {
  if (!g_armed) {
    g_armed = 1;
    unsigned seq = __atomic_add_fetch(&g_armSeq, 1, __ATOMIC_ACQ_REL);
    if (g_app)
      g_app->updateModel(kModelRm, true);
    logLine("CarPlayMenu: remove the plugin: pressed once, press again within 10 s to remove it");
    int t;
    if (pthread_create(&t, 0, disarm, (void *)(unsigned long)seq) != 0)
      g_armed = 0;
    return true;
  }
  g_armed = 0;
  return start("uninstall", kModelRm);
}
}  // namespace usbup
// 0.2.0-beta.19: the paints (radios of each model's list): a pick writes wideview_car (the model) and wideview_color_<model> (the
// paint's number; the line art: no file), and ticks the model's radio in "Middle without a route"
struct WvCol {
  const char *car;
  unsigned paint, action, model;
};
const WvCol kWvCols[] = {
@COLS@
};
const int kWvColN = sizeof kWvCols / sizeof kWvCols[0];
int wvColOf(const char *car) {  // the paint chosen for a model (0: the line art)
  char p[160], w[8] = { 0 };
  snprintf(p, sizeof p, "%s/wideview_color_%s", kCfgDir, car);
  int fd = open(p, 0);
  if (fd < 0)
    return 0;
  long n = read(fd, w, 7);
  close(fd);
  int k = 0;
  for (long i = 0; i < n && w[i] >= '0' && w[i] <= '9'; i++)
    k = k * 10 + (w[i] - '0');
  return k;
}
void wvColTicks(bmw::PluginApp *self) {
  for (int i = 0; i < kWvColN; i++)
    self->updateModel(kWvCols[i].model, (int)kWvCols[i].paint == wvColOf(kWvCols[i].car));
}
bool wvColSet(int i) {
  const WvCol &c = kWvCols[i];
  char p[160];
  snprintf(p, sizeof p, "%s/wideview_color_%s", kCfgDir, c.car);
  if (!c.paint)
    unlink(p);
  else {
    char v[8];
    int n = snprintf(v, sizeof v, "%u", c.paint);
    int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0666);
    if (fd >= 0) {
      long w = write(fd, v, (unsigned long)n);
      (void)w;
      close(fd);
    }
  }
  for (int j = 0; j < kWvMidN; j++)  // the model itself (its radio in "Middle without a route")
    if (kWvMids[j].file && kWvMids[j].file[0] == c.car[0] && kWvMids[j].file[1] == c.car[1] && kWvMids[j].file[2] == c.car[2]) {
      wvMidSet(j);
      break;
    }
  wvColTicks(g_app);
  char b[96];
  snprintf(b, sizeof b, "CarPlayMenu: Wide View: %s paint -> %u", c.car, c.paint);
  logLine(b);
  return true;
}
template <int K>
bool onWvCol(void *, const bmw::Parcel &) {
  return wvColSet(K);
}
// 0.2.0-beta.54: iDrive's own car data (CDS), the way an iDrive app reads it (ronpyvn/nbtevo-hud-sport, NBT-AAD: the framework's
// PluginApp::cdsAddPropertyChangedEventHandler, found at run time; the facts only, our own code). The HMI fills CDS from its own
// MOST proxies, which our MOST client may not see, so the gear (driving.gear: 1 N 2 R 3 P 4+n as 05/00 228), the gear display for
// manual mode (driving.shiftIndicator), the drive mode, the A/C and the seat heating are watched here, read only: every change
// in the plugin log (the first 300) and, while the diagnostic probe runs, in its record ("cds <name>: <text>", the current values
// again when a run starts), so one drive shows both ways.
namespace wvcds {
typedef bmw::Delegate<bool, const bmw::BasicString<unsigned short> &, void, void, void> CdsDelegate;
typedef void (*PostFn)(bmw::PluginApp *, void *runnable, unsigned delayMs);
typedef void (*CdsFn)(bmw::PluginApp *, bmw::BasicString<char> &, unsigned, const CdsDelegate &);
// beta.59 (the user 12/18: the steering wheel heating and the gear's S / M show on the cluster): every car property of the climate,
// comfort, controls, driving, engine, sensors and vehicle groups watched (BimmerGestalt IDriveConnectKit's names), not only the ten
// of beta.54 (which stay first: the climate slots below go by their place). A busy one (speed, revs, a clock) is quiet after 30
// changes in the record; the climate slots still follow it.
const char *const kProps[] = {
  "driving.gear", "driving.shiftIndicator", "driving.mode", "climate.ACCompressor", "climate.ACMode",
  "climate.airConditionerCompressor", "climate.seatHeatDriver", "climate.seatHeatPassenger", "climate.driverSettings",
  "climate.passengerSettings",
  // beta.59
  "climate.ACSystemTemperatures", "climate.residualHeat", "climate.seatHeatDRR", "climate.seatHeatPSR", "climate.seatClimate",
  "climate.seatClimatePassenger", "climate.fondSettings", "climate.ventilation", "climate.seatAutoClimateDR",
  "climate.seatAutoClimatePS", "climate.armRestHeating",
  "comfort.ambientLight", "comfort.ambientColour", "comfort.seatMemory",
  "controls.convertibleTop", "controls.cruiseControl", "controls.defrostRear", "controls.headlights", "controls.lights",
  "controls.startStopStatus", "controls.sunroof", "controls.turnSignal", "controls.windshieldWiper", "controls.startStopLEDs",
  "controls.tcProxy",
  "driving.acceleration", "driving.acceleratorPedal", "driving.brakeContact", "driving.clutchPedal", "driving.DSCActive",
  "driving.ecoTip", "driving.keyPosition", "driving.parkingBrake", "driving.speedActual", "driving.speedDisplayed",
  "driving.steeringWheel", "driving.drivingStyle", "driving.mode35up", "driving.FDRControl", "driving.ecoRange",
  "driving.ecoRangeWon", "driving.trafficSignInfo1", "driving.trafficSignInfoVisibility", "driving.sliTextMessage",
  "driving.sliNextSpeedLimitRecognition", "driving.sliActualSpeedLimitInfo", "driving.laneChange", "driving.rsConfigStatus",
  "driving.orInfo",
  "engine.consumption", "engine.info", "engine.RPMSpeed", "engine.status", "engine.temperature", "engine.torque",
  "engine.rangeCalc",
  "sensors.battery", "sensors.doors", "sensors.fuel", "sensors.PDCStatus", "sensors.seatOccupiedPassenger",
  "sensors.seatOccupiedDriver", "sensors.seatbelt", "sensors.temperatureExterior", "sensors.temperatureInterior", "sensors.trunk",
  "sensors.lid", "sensors.tirePressureWarning", "sensors.childSafetyLock",
  "vehicle.type", "vehicle.units", "vehicle.dayNightChangeOver", "vehicle.powerStateHeadUnit", "vehicle.statePWF",
  "vehicle.fasStatus", "vehicle.interactionDetection", "vehicle.partType" };
enum { kN = sizeof kProps / sizeof kProps[0], kText = 160, kBusy = 30 };
unsigned char g_changes[kN];
char g_val[kN][kText];
unsigned g_logged, g_dumpedRun;
bool g_had[kN];  // beta.58: the first value (when signing up) is the state, not a change
// beta.58 (car 12/18): the climate row's slots these fill (hud_rx.inc wvClimSet): 2 the A/C, 5 / 6 the seat heating; -1 none
int climSlot(int i) { return i == 3 ? 2 : i == 6 ? 5 : i == 7 ? 6 : -1; }
int lastNumber(const char *t) {  // {"seatHeatDriver":3} -> 3; -1 when there is none
  int k = -1;
  for (int j = 0; t[j]; j++)
    if (t[j] == ':')
      k = j;
  if (k < 0)
    return -1;
  const char *q = t + k + 1;
  while (*q == ' ')
    q++;
  if (*q < '0' || *q > '9')
    return -1;
  int x = 0;
  while (*q >= '0' && *q <= '9')
    x = x * 10 + (*q++ - '0');
  return x;
}
bmw::PluginApp *g_self;
PostFn g_post;
void *frameworkSym(const char *name) {
  static const char *const libs[2] = { "libAppFramework.A.so", "libCoreFramework.A.so" };
  for (int i = 0; i < 2; i++) {
    void *h = dlopen(libs[i], 2);  // already loaded by the HMI: the same one
    void *s = h ? dlsym(h, name) : 0;
    if (s)
      return s;
  }
  return 0;
}
void say(int i, const char *t, const char *why) {
  char b[260];
  snprintf(b, sizeof b, "cds %s: %s%s", kProps[i], t, why);
  if (hud::g_wvDiagOn)
    hud::wvDiagWrite(b);
  if (g_logged < 300) {
    g_logged++;
    char l[300];
    snprintf(l, sizeof l, "CarPlayMenu: HUD: %s", b);
    logLine(l);
  }
}
bool seen(int i, const bmw::BasicString<unsigned short> &v) {
  char t[kText];
  int n = 0;
  for (const unsigned short *p = v.m_data; p && p[n] && n < kText - 1; n++)
    t[n] = p[n] >= 0x20 && p[n] < 0x7f ? (char)p[n] : '?';
  t[n] = 0;
  bool same = true;
  for (int k = 0; same && k <= n; k++)
    same = g_val[i][k] == t[k];
  if (same)
    return true;
  for (int k = 0; k <= n; k++)
    g_val[i][k] = t[k];
  if (g_changes[i] < kBusy)
    say(i, t, ++g_changes[i] == kBusy ? " (busy: quiet now)" : "");
  int slot = climSlot(i);
  if (slot >= 0) {  // beta.58: into the climate row (the A/C 0/1, the seats 0..3)
    int x = lastNumber(t);
    if (x >= 0 && x <= (slot == 2 ? 1 : 3))
      hud::wvClimSet(slot, x, g_had[i]);
  }
  g_had[i] = true;
  return true;
}
// one handler for all: the delegate's object is the property's place (beta.59)
bool onAny(void *o, const bmw::BasicString<unsigned short> &v) {
  long i = (long)o;
  return i >= 0 && i < kN ? seen((int)i, v) : true;
}
// bmw::Runnable: a vtable pointer only (its destructors and run() ours; the object is ours, never freed). Posted once, as the
// iDrive apps do: run() signs up for the properties on the app thread. A small thread of ours (file writes only, no framework
// calls) puts the current values into the probe's record whenever it starts a new run.
struct Runnable {
  void **vptr;
};
void *g_vtbl[5];
Runnable g_run;
void noop(void *) {}
void run(void *) {
  CdsFn cds = reinterpret_cast<CdsFn>(
      frameworkSym("_ZN3bmw9PluginApp33cdsAddPropertyChangedEventHandlerERNS_11BasicStringIcEEjRKNS_8DelegateIbRKNS1_ItEEvvvEE"));
  if (cds)
    for (int i = 0; i < kN; i++) {
      bmw::BasicString<char> name(kProps[i]);
      CdsDelegate d;
      d.object = (void *)(long)i;
      d.stub = onAny;
      cds(g_self, name, 0, d);
    }
  char m[160];
  snprintf(m, sizeof m, cds ? "CarPlayMenu: HUD: cds: %d car properties watched (read only: climate, comfort, controls, driving, engine, sensors, vehicle)"
                            : "CarPlayMenu: HUD: cds: no cdsAddPropertyChangedEventHandler in the framework: not watched (%d)", (int)kN);
  logLine(m);
}
void *dumper(void *) {
  for (;;) {
    usleep(2000000);
    if (hud::g_wvDiagOn && hud::g_wvDiagRuns != g_dumpedRun) {
      g_dumpedRun = hud::g_wvDiagRuns;
      for (int i = 0; i < kN; i++)
        if (g_val[i][0] || i < 10)  // beta.59: the ones this car has (and beta.54's ten)
          say(i, g_val[i][0] ? g_val[i] : "(nothing yet)", " (now)");
    }
  }
  return 0;
}
void start(bmw::PluginApp *self) {
  g_self = self;
  g_post = reinterpret_cast<PostFn>(frameworkSym("_ZN3bmw9PluginApp4postEPNS_8RunnableEj"));
  if (!g_post) {
    logLine("CarPlayMenu: HUD: cds: no PluginApp::post in the framework: not watched");
    return;
  }
  void **base = reinterpret_cast<void **>(frameworkSym("_ZTVN3bmw8RunnableE"));
  for (int i = 0; i < 2; i++)
    g_vtbl[i] = base ? base[i] : 0;  // offset-to-top and typeinfo
  g_vtbl[2] = reinterpret_cast<void *>(&noop);  // the destructors (the object is ours, never freed)
  g_vtbl[3] = reinterpret_cast<void *>(&noop);
  g_vtbl[4] = reinterpret_cast<void *>(&run);
  g_run.vptr = g_vtbl + 2;
  g_post(self, &g_run, 3000);  // once the menu is up
  int t;
  if (pthread_create(&t, 0, dumper, 0) != 0)
    logLine("CarPlayMenu: HUD: cds: thread failed (the probe's record gets the changes only)");
}
}  // namespace wvcds
// beta.64 (the user 12/18: the menu in 경로 안내중 / 안심 주행중, each 상단 / 하단): the no-route rows got their own files; once (the mark
// menu_v3), a row switched off before stays off in both: hud_adas_off / hud_gear_off / hud_song_off / hud_climate_off / hud_tacho_off
// also off without a route, hud_offnavi_off the drive time too (it was "street and drive time"), hud_eta_off the next turn too
void wvMigrate() {
  char p[160], q[160];
  snprintf(p, sizeof p, "%s/menu_v3", kCfgDir);
  if (flagGet(p))
    return;
  static const char *const pairs[][2] = { { "hud_adas_off", "free_adas_off" }, { "hud_gear_off", "free_gear_off" },
                                          { "hud_song_off", "free_song_off" }, { "hud_climate_off", "free_climate_off" },
                                          { "hud_tacho_off", "free_tacho_off" }, { "hud_offnavi_off", "free_drive_off" },
                                          { "hud_eta_off", "hud_next_off" } };
  for (unsigned i = 0; i < sizeof pairs / sizeof pairs[0]; i++) {
    snprintf(p, sizeof p, "%s/%s", kCfgDir, pairs[i][0]);
    snprintf(q, sizeof q, "%s/%s", kCfgDir, pairs[i][1]);
    if (flagGet(p) && !flagGet(q)) {
      flagSet(q, true);
      char b[120];
      snprintf(b, sizeof b, "CarPlayMenu: Wide View: menu v3: %s off as %s was", pairs[i][1], pairs[i][0]);
      logLine(b);
    }
  }
  snprintf(p, sizeof p, "%s/menu_v3", kCfgDir);
  flagSet(p, true);
}
void wvRegister(bmw::PluginApp *self) {
  wvcds::start(self);  // beta.54
  wvKombiSync();  // before CarPlay starts the clusterhud service (it reads kombi_nav when it starts)
  wvMigrate();  // beta.64
  {  // beta.19: the paints
    typedef bool (*Stub)(void *, const bmw::Parcel &);
    static const Stub cols[] = { @STUBS@ };
    for (int k = 0; k < kWvColN; k++) {
      bmw::ActionDelegate d;
      d.object = self;
      d.stub = cols[k];
      self->addHandler(kWvCols[k].action, d);
    }
  }
  {  // beta.18: the USB rows
    bmw::ActionDelegate u;
    u.object = self;
    u.stub = usbup::onUpdate;
    self->addHandler(usbup::kAct, u);
    u.stub = usbup::onLogs;
    self->addHandler(usbup::kActLogs, u);
    u.stub = usbup::onRemove;  // beta.48
    self->addHandler(usbup::kActRm, u);
  }
  typedef bool (*Stub)(void *, const bmw::Parcel &);
  static const Stub rows[] = { @ROWSTUBS@ }, mids[] = { @MIDSTUBS@ }, picks[] = { @PICKSTUBS@ };
  bmw::ActionDelegate d;
  d.object = self;
  for (int k = 0; k < kWvRowN; k++)
    d.stub = rows[k], self->addHandler(kWvRows[k].action, d);
  for (int k = 0; k < kWvMidN; k++)
    d.stub = mids[k], self->addHandler(kWvMids[k].action, d);
  for (int k = 0; k < kWvPickN; k++)
    d.stub = picks[k], self->addHandler(kWvPicks[k].action, d);
}
void wvTicks(bmw::PluginApp *self) {
  self->updateModel(usbup::kModel, false);  // beta.18
  usbup::status(-1);  // beta.67: the update's labels hidden until it runs
  usbup::logStatus(-1);  // 1.1.1: the log copy's too
  wvColTicks(self);  // beta.19
  self->updateModel(usbup::kModelLogs, false);
  self->updateModel(usbup::kModelRm, false);  // beta.48
  for (int k = 0; k < kWvRowN; k++)
    self->updateModel(kWvRows[k].model, wvRowOn(k));
  int lv = wvMidLevel();
  for (int j = 0; j < kWvMidN; j++)
    self->updateModel(kWvMids[j].model, j == lv);
  for (int k = 0; k < kWvPickN; k++)
    self->updateModel(kWvPicks[k].model, wvPickOn(k));
}

