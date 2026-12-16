
// ---- Wide View 0.2 (Carplay-Hud-Wide-View v2/menu20.py): its rows, switch files that rgwide.cpp reads within 5 s ------------------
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
bool wvRowSet(int k) {
  char p[160];
  snprintf(p, sizeof p, "%s/%s", kCfgDir, kWvRows[k].file);
  bool on = !wvRowOn(k);
  flagSet(p, on == kWvRows[k].present);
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
// 0.2.0-beta.26: "경로 없을 때 차 움직이는 시간" 1..5 minutes (hud_car_move_min, no file = 5)
struct WvMov {
  int min;
  unsigned action, model;
};
const WvMov kWvMovs[] = {
@MOVS@
};
const int kWvMovN = sizeof kWvMovs / sizeof kWvMovs[0];
int wvMovLevel() {
  char p[160], w[4] = { 0 };
  snprintf(p, sizeof p, "%s/hud_car_move_min", kCfgDir);
  int fd = open(p, 0);
  if (fd >= 0) {
    long n = read(fd, w, 3);
    (void)n;
    close(fd);
  }
  for (int j = 0; j < kWvMovN; j++)
    if (w[0] == '0' + kWvMovs[j].min)
      return j;
  return kWvMovN - 1;  // 5 minutes
}
bool wvMovSet(int k) {
  char p[160];
  snprintf(p, sizeof p, "%s/hud_car_move_min", kCfgDir);
  int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0666);
  if (fd >= 0) {
    char c = (char)('0' + kWvMovs[k].min);
    long w = write(fd, &c, 1);
    (void)w;
    close(fd);
  }
  for (int j = 0; j < kWvMovN; j++)
    g_app->updateModel(kWvMovs[j].model, j == k);
  char b[96];
  snprintf(b, sizeof b, "CarPlayMenu: Wide View: car crossing time without a route -> %d min", kWvMovs[k].min);
  logLine(b);
  return true;
}
template <int K>
bool onWvMov(void *, const bmw::Parcel &) {
  return wvMovSet(K);
}
// 0.2.0-beta.29: "변속 표시 회전수 (스포츠)" off / 5000..6500 rpm (hud_shift "0".."4", no file = "3")
struct WvSft {
  int code;
  unsigned action, model;
};
const WvSft kWvSfts[] = {
@SFTS@
};
const int kWvSftN = sizeof kWvSfts / sizeof kWvSfts[0];
int wvSftLevel() {
  char p[160], w[4] = { 0 };
  snprintf(p, sizeof p, "%s/hud_shift", kCfgDir);
  int fd = open(p, 0);
  if (fd >= 0) {
    long n = read(fd, w, 3);
    (void)n;
    close(fd);
  }
  for (int j = 0; j < kWvSftN; j++)
    if (w[0] == '0' + kWvSfts[j].code)
      return j;
  return 3;  // 6000 rpm
}
bool wvSftSet(int k) {
  char p[160];
  snprintf(p, sizeof p, "%s/hud_shift", kCfgDir);
  int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0666);
  if (fd >= 0) {
    char c = (char)('0' + kWvSfts[k].code);
    long w = write(fd, &c, 1);
    (void)w;
    close(fd);
  }
  for (int j = 0; j < kWvSftN; j++)
    g_app->updateModel(kWvSfts[j].model, j == k);
  char b[96];
  snprintf(b, sizeof b, "CarPlayMenu: Wide View: shift light -> %d", kWvSfts[k].code);
  logLine(b);
  return true;
}
template <int K>
bool onWvSft(void *, const bmw::Parcel &) {
  return wvSftSet(K);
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
namespace usbup {
const unsigned kAct = @UA@u, kModel = @UM@u, kActLogs = @LA@u, kModelLogs = @LM@u;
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
bool writeScript() {
  int fd = open(kScript, O_WRONLY | O_CREAT | O_TRUNC, 0755);
  if (fd < 0)
    return false;
  long n = (long)sizeof kUsbSh - 1;
  bool ok = write(fd, kUsbSh, (unsigned long)n) == n;
  close(fd);
  chmod(kScript, 0755);
  return ok;
}
void *thread(void *) {
  unsigned run = __atomic_add_fetch(&g_runs, 1, __ATOMIC_ACQ_REL);
  char m[220], line[180];
  unlink(kRes);
  if (!writeScript()) {
    logLine("CarPlayMenu: USB: the script could not be written to /dev/shmem");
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
    int pid = spawnl(3 /* P_NOWAITO */, "/bin/ksh", "ksh", kScript, g_act, "hmi", (char *)0);
    snprintf(m, sizeof m, "CarPlayMenu: USB: not taken by Wide View in mm-ipod (no CarPlay connection?): usb20.sh started here (pid %d)", pid);
    logLine(m);
    if (pid == -1) {
      logLine("CarPlayMenu: USB: the menu may not start it: connect CarPlay and press it again");
      g_busy = 0;
      return 0;
    }
  } else
    logLine("CarPlayMenu: USB: usb20.sh started by Wide View in mm-ipod");
  for (unsigned t = 0; t < 1800u; t++) {  // 3 minutes (an install takes about one)
    st = result(line, sizeof line);
    if (st >= 2)
      break;
    usleep(100000);
  }
  snprintf(m, sizeof m, "CarPlayMenu: USB: %s", st >= 2 ? line : "no answer from usb20.sh in 3 min (see /dev/shmem/carplaymenu-usb.log)");
  logLine(m);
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
    return true;
  }
  g_act = act;
  g_model = model;
  logLine(act[0] == 'l' ? "CarPlayMenu: USB logs: pressed" : "CarPlayMenu: USB update: pressed");
  int t;
  if (pthread_create(&t, 0, thread, 0) != 0) {
    g_busy = 0;
    logLine("CarPlayMenu: USB: thread failed");
  }
  return true;
}
bool onUpdate(void *, const bmw::Parcel &) { return start("update", kModel); }
bool onLogs(void *, const bmw::Parcel &) { return start("logs", kModelLogs); }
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
void wvRegister(bmw::PluginApp *self) {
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
  }
  typedef bool (*Stub)(void *, const bmw::Parcel &);
  static const Stub rows[12] = { onWvRow<0>, onWvRow<1>, onWvRow<2>, onWvRow<3>, onWvRow<4>,  onWvRow<5>,
                                 onWvRow<6>, onWvRow<7>, onWvRow<8>, onWvRow<9>, onWvRow<10>, onWvRow<11> };
  static const Stub mids[8] = { onWvMid<0>, onWvMid<1>, onWvMid<2>, onWvMid<3>, onWvMid<4>, onWvMid<5>, onWvMid<6>, onWvMid<7> };
  for (int k = 0; k < kWvRowN && k < 12; k++) {
    bmw::ActionDelegate d;
    d.object = self;
    d.stub = rows[k];
    self->addHandler(kWvRows[k].action, d);
  }
  for (int k = 0; k < kWvMidN && k < 8; k++) {
    bmw::ActionDelegate d;
    d.object = self;
    d.stub = mids[k];
    self->addHandler(kWvMids[k].action, d);
  }
  static const Stub movs[5] = { onWvMov<0>, onWvMov<1>, onWvMov<2>, onWvMov<3>, onWvMov<4> };  // beta.26
  for (int k = 0; k < kWvMovN && k < 5; k++) {
    bmw::ActionDelegate d;
    d.object = self;
    d.stub = movs[k];
    self->addHandler(kWvMovs[k].action, d);
  }
  static const Stub sfts[5] = { onWvSft<0>, onWvSft<1>, onWvSft<2>, onWvSft<3>, onWvSft<4> };  // beta.29
  for (int k = 0; k < kWvSftN && k < 5; k++) {
    bmw::ActionDelegate d;
    d.object = self;
    d.stub = sfts[k];
    self->addHandler(kWvSfts[k].action, d);
  }
}
void wvTicks(bmw::PluginApp *self) {
  self->updateModel(usbup::kModel, false);  // beta.18
  wvColTicks(self);  // beta.19
  self->updateModel(usbup::kModelLogs, false);
  for (int k = 0; k < kWvRowN; k++)
    self->updateModel(kWvRows[k].model, wvRowOn(k));
  int lv = wvMidLevel();
  for (int j = 0; j < kWvMidN; j++)
    self->updateModel(kWvMids[j].model, j == lv);
  int mv = wvMovLevel();  // beta.26
  for (int j = 0; j < kWvMovN; j++)
    self->updateModel(kWvMovs[j].model, j == mv);
  int sv = wvSftLevel();  // beta.29
  for (int j = 0; j < kWvSftN; j++)
    self->updateModel(kWvSfts[j].model, j == sv);
}

