// ===== Wide View 0.2 (Carplay-Hud-Wide-View v2/patch20.py): the BMW navigation's position, GPS and the ignition for mm-ipod =====
// /dev/shmem/carplaymenu-pos: "pos1\n" city \n district \n dong \n road ... ".\n" (52/00 27b op c, when one of them changes)
// /dev/shmem/carplaymenu-gps: "gps1 <seq> <lat e5> <lon e5> <heading deg> <km/h> <fix: 4 = GPS> <ignitions>\n" (52/00 c17, about 1 s)
const char *const kWvPosFile = "/dev/shmem/carplaymenu-pos", *const kWvGpsFile = "/dev/shmem/carplaymenu-gps";
u32 g_wvGpsSeq, g_wvIgnOn, g_wvPosN, g_wvGpsN, g_wvGpsFix, g_wvModeN;  // beta.18: fix, mode messages for the status line
u8 g_wvIgnWas = 0xff;
char g_wvPosLast[6 * 65 + 16];
u32 g_wvPosLastN;
void wvFileWrite(const char *path, const char *b, u32 n) {
#if defined(__arm__)
  int fd = open(path, 0x301 /* QNX: O_WRONLY | O_CREAT | O_TRUNC */, 0666);
#else
  int fd = open(path, 0x241 /* Linux, the host tests */, 0666);
#endif
  if (fd < 0)
    return;
  long w = write(fd, b, n);
  (void)w;
  close(fd);
}
void wvPosSeen(const u8 *d, u32 n) {  // 02, "city \n district \n dong \n road", 00
  if (n < 2 || d[0] != 0x02)
    return;
  char b[sizeof g_wvPosLast];
  u32 k = 0, fields = 0;
  const char *h = "pos1\n";
  while (*h)
    b[k++] = *h++;
  u32 e = 1;
  while (e < n && d[e])
    e++;
  for (u32 i = 1; i <= e && fields < 6; i++) {
    if (i == e || d[i] == 0x0a) {
      b[k++] = '\n';
      fields++;
      if (i == e)
        break;
      continue;
    }
    u8 c = d[i];
    if (c < 0x20 || k + 8 >= sizeof b)
      continue;
    b[k++] = (char)c;
  }
  b[k++] = '.';
  b[k++] = '\n';
  bool same = k == g_wvPosLastN;
  for (u32 i = 0; same && i < k; i++)
    same = b[i] == g_wvPosLast[i];
  if (same)
    return;
  for (u32 i = 0; i < k; i++)
    g_wvPosLast[i] = b[i];
  g_wvPosLastN = k;
  wvFileWrite(kWvPosFile, b, k);
  if (g_log && g_wvPosN++ < 3)
    g_log("CarPlayMenu: HUD: wide view: the BMW navigation's position (52/00 27b) handed to mm-ipod");
}
void wvGpsSeen(const u8 *d, u32 n) {  // [0-3] longitude [4-7] latitude (2^32 = 360 degrees), [8] 04 fix, [12-13] cm/s, [14-15] heading
  if (n < 16)
    return;
  int lon = (int)((u32)d[0] << 24 | (u32)d[1] << 16 | (u32)d[2] << 8 | d[3]);
  int lat = (int)((u32)d[4] << 24 | (u32)d[5] << 16 | (u32)d[6] << 8 | d[7]);
  u32 spd = (u32)(d[12] << 8 | d[13]), raw = (u32)(d[14] << 8 | d[15]);
  u32 hdg = (3600u - ((raw * 3600u) >> 16)) % 3600u / 10u;
  u32 fix = (lat == 0 && lon == 0) ? 0 : d[8];  // the first c17 after a boot: "fix 04" at 0, 0 (v1.6.40): no position
  g_wvGpsFix = fix;  // beta.18: the status line
  int la = (int)(((long long)lat * 36000000LL) >> 32), lo = (int)(((long long)lon * 36000000LL) >> 32);
  char b[120];
  int k = snprintf(b, sizeof b, "gps1 %u %d %d %u %u %u %u\n", ++g_wvGpsSeq, la, lo, hdg, spd * 36u / 1000u, fix, g_wvIgnOn);
  if (k > 0 && (u32)k < sizeof b)
    wvFileWrite(kWvGpsFile, b, (u32)k);
  if (g_log && (g_wvGpsN++ == 0 || (g_wvGpsN < 3000 && g_wvGpsN % 300 == 0))) {
    char m[160];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: GPS (52/00 c17) #%u fix %u, %u km/h, heading %u: handed to mm-ipod", g_wvGpsN, fix,
             spd * 36u / 1000u, hdg);
    g_log(m);
  }
}
// 0.2.0-beta.26 (car 12/16, digital cluster: the picture went away about a minute after start and came back with a reboot): the BMW
// navigation set the HUD up again (CreateInstance answers 0101 > its client, fkt 200 op d, for frame 3 0x10 and the junction view 0x13 /
// 0x14), which leaves our picture's instance empty and frame 3 hidden; the clusterhud service does not know. Seen here (the HMI hears
// every HUD message), counted in /dev/shmem/carplaymenu-hudsetup "hs1 <seq>": Wide View in mm-ipod then claims the HUD again.
const char *const kWvHudSetupFile = "/dev/shmem/carplaymenu-hudsetup";
u32 g_wvHsSeq, g_wvHsN;
// beta.27 (car 12/16, the second log: the picture blinked, then went): the BMW navigation's set-up is a burst (0x10 .. 0x15 created and
// put in frame 3), and the bar 0x15 went into frame 3 half a minute later; each message counts now (CreateInstance of 0x10..0x16, and
// FrameAddItem into frame 3), and Wide View claims once, after the burst (rgwide.cpp setupReclaim: 4 s without one). 12/16 (third log):
// the BMW navigation's own speed-camera warning makes the same messages (a new instance with "400 m" .. "100 m" every 50 m, its bar in
// 0x16 fkt 227), so it counts too; the user turns that warning off in iDrive (Wide View warns of the cameras itself).
void wvHudSetupSeen(u32 fkt, const u8 *d, u32 n) {  // 200: [0-1] the client's handle, [2-3] the instance; 22b: [0-1] the frame
  if (n < 4)
    return;
  u32 inst = fkt == 0x200 ? (u32)d[2] << 8 | d[3] : (u32)d[0] << 8 | d[1];
  if (fkt == 0x200 ? (inst < 0x10 || inst > 0x16) : inst != 0x10)
    return;
  char b[32];
  int k = snprintf(b, sizeof b, "hs1 %u\n", ++g_wvHsSeq);
  if (k > 0 && (u32)k < sizeof b)
    wvFileWrite(kWvHudSetupFile, b, (u32)k);
  if (g_log && g_wvHsN++ < 20) {
    char m[120];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the BMW navigation set up frame 3 (fkt %03x, %02x): Wide View claims the HUD after it", fkt, inst);
    g_log(m);
  }
}
void wvIgnSeen(const u8 *d, u32 n) {  // e0 543: [1] 01 on, 00 off
  if (n < 2)
    return;
  if (d[1] == 1 && g_wvIgnWas == 0)
    g_wvIgnOn++;  // mm-ipod starts the driving time again
  g_wvIgnWas = d[1];
}
// 0.2.0-beta.17: the climate and the driving mode, found with the MOST capture (car 12/16, MINI F5x, IHKA FBlock 71):
//   71/00 222 op c (driver) and 223 (passenger), 11 bytes: [8] fan 3 per step (03 06 09 0c), [9] AUTO 1 on / 0 off, [10] the set
//   temperature in half degrees (beta.18, the user 12/16: the car at 27 showed 25.5, and one press moved us 0.5 against the car's 1:
//   0x36 = 27); the seats and the steering wheel are not on MOST (-1). The driver's message carries the fan and AUTO. ([9] was read
//   as the A/C in beta.17: the user saw "A/C off" when AUTO came on, and the other way round.)
//   05/00 c73 op c, [0]: 03 Mid, 04 Sport, 07 Green (Green not confirmed: the capture started in it or before it).
// /dev/shmem/carplaymenu-climate "clim1 <seq> <driver t> <passenger t> <A/C> <AUTO> <fan> <seat L> <seat R> <wheel>" (tenths; seq up when
// one of them changes) and /dev/shmem/carplaymenu-drive "drv1 <seq> <mode 1 Sport 2 Green 0 Mid -1> <rpm>" (again every 500 ms: mm-ipod
// takes it as not known after 2 s; rpm 0 = not known). beta.24: the revs are on MOST after all (05/00 0cd0, wvEngineSpeedSeen below).
// beta.35: a fourth field, the gear's raw byte (05/00 228, wvGearSeen below), 0 = not known. beta.62: a fifth, S / M (1 S, 2 M, 0 neither
// or not known; wvSmThread below).
const char *const kWvClimFile = "/dev/shmem/carplaymenu-climate", *const kWvDriveFile = "/dev/shmem/carplaymenu-drive";
int g_wvCl[8] = { -1, -1, -1, -1, -1, -1, -1, -1 };
u32 g_wvClSeq, g_wvClN, g_wvDrSeq, g_wvDrMs, g_wvDrN;
volatile int g_wvMode = -1;  // the MOST thread writes it, the revs thread reads it
volatile u32 g_wvRpm, g_wvRpmMs;  // the revs from the DME (wvRpmThread below), when last read
volatile u32 g_wvGear;            // beta.35: 05/00 228's raw byte (0 not known)
volatile u32 g_wvSm, g_wvSmMs;    // beta.62: 1 S, 2 M (0 neither or not known), when last known (wvSmThread)
void wvRpmStart();
void wvGearTick();
void wvSmStart();
int wvTemp(u8 v) {  // half degrees -> tenths (0x36 -> 270); 0 and ff: LO / HI as the climate row reads them
  if (v == 0)
    return 0;
  if (v == 0xff)
    return 999;
  return (int)v * 5;
}
// beta.58: the MOST thread (temperatures, AUTO, fan) and the menu's CDS watch (A/C, the seat heating) both change the climate: one at
// a time; the file written only on a change
volatile int g_wvClLock;
void wvClimLock() {
  while (__atomic_exchange_n(&g_wvClLock, 1, __ATOMIC_ACQUIRE))
    usleep(1000);
}
void wvClimUnlock() { __atomic_store_n(&g_wvClLock, 0, __ATOMIC_RELEASE); }
void wvClimWrite() {  // (locked)
  char b[120];
  const int *c = g_wvCl;
  int k = snprintf(b, sizeof b, "clim1 %u %d %d %d %d %d %d %d %d\n", ++g_wvClSeq, c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]);
  if (k > 0 && (u32)k < sizeof b)
    wvFileWrite(kWvClimFile, b, (u32)k);
}
// beta.58 (car 12/18: iDrive's CDS has them, MOST not): one value from the menu's CDS watch, 2 the A/C (0/1), 5 / 6 the driver's /
// passenger's seat heating (0..3). show false (the value CDS gives when the watch signs up): kept, not shown as a change
void wvClimSet(int i, int v, bool show) {
  if (i < 0 || i > 7)
    return;
  wvClimLock();
  bool changed = g_wvCl[i] != v;
  g_wvCl[i] = v;
  if (changed && show)
    wvClimWrite();
  wvClimUnlock();
}
void wvClimSeen(bool passenger, const u8 *d, u32 n) {
  if (n < 11)
    return;
  wvClimLock();
  int c[8];
  for (int i = 0; i < 8; i++)
    c[i] = g_wvCl[i];
  c[passenger ? 1 : 0] = wvTemp(d[10]);
  if (!passenger) {
    // (the A/C, c[2], is not on MOST: beta.58 CDS's, kept)
    c[3] = d[9] == 1 ? 1 : d[9] == 0 ? 0 : -1;  // AUTO (beta.18)
    c[4] = d[8] <= 0x15 ? (int)d[8] / 3 : -1;   // fan 0..7
  }
  bool same = true;
  for (int i = 0; i < 8; i++)
    same = same && c[i] == g_wvCl[i];
  if (same) {
    wvClimUnlock();
    return;
  }
  for (int i = 0; i < 8; i++)
    g_wvCl[i] = c[i];
  wvClimWrite();
  wvClimUnlock();
  if (g_log && g_wvClN++ < 40) {
    char m[160];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: climate (71/00 %s): driver %d passenger %d AUTO %d fan %d", passenger ? "223" : "222",
             c[0], c[1], c[3], c[4]);
    g_log(m);
  }
}
volatile int g_wvDrLock;  // the MOST thread and the revs thread both write the drive file: one at a time (else two O_TRUNC writes mix)
void wvDriveWrite() {
  while (__atomic_exchange_n(&g_wvDrLock, 1, __ATOMIC_ACQUIRE))
    usleep(1000);  // a sleep, not sched_yield: with QNX's fixed priorities a yield loop may never let the holder run
  char b[64];
  u32 rpm = g_wvRpmMs && (int)(nowMs() - g_wvRpmMs) < 1500 ? g_wvRpm : 0;  // the DME's revs (beta.17), 0 = not known
  // (signed: the stamp has bit 0 set, so it may be 1 ms ahead of the clock)
  // beta.62: S / M (wvSmThread), 0 not known; beta.63 (car 12/18 20:12: the probe's asks held the tunnel for seconds, and the HUD showed
  // D for a moment in M): the last S / M kept 10 s without an answer
  u32 sm = g_wvSmMs && (int)(nowMs() - g_wvSmMs) < 10000 ? g_wvSm : 0;
  int k = snprintf(b, sizeof b, "drv1 %u %d %u %u %u\n", ++g_wvDrSeq, g_wvMode, rpm, (u32)g_wvGear, sm);
  if (k > 0 && (u32)k < sizeof b)
    wvFileWrite(kWvDriveFile, b, (u32)k);
  g_wvDrMs = nowMs() | 1u;
  __atomic_store_n(&g_wvDrLock, 0, __ATOMIC_RELEASE);
}
void wvModeSeen(const u8 *d, u32 n) {
  if (n < 1)
    return;
  int m = d[0] == 4 ? 1 : d[0] == 7 ? 2 : d[0] == 3 ? 0 : -1;
  g_wvModeN++;
  if (m != g_wvMode && g_log && g_wvDrN++ < 40) {
    char t[100];
    snprintf(t, sizeof t, "CarPlayMenu: HUD: wide view: driving mode (05/00 c73) %02x -> %s", d[0],
             m == 1 ? "Sport" : m == 2 ? "Green" : m == 0 ? "Mid" : "not known");
    g_log(t);
  }
  g_wvMode = m;
  wvDriveWrite();
  if (m == 1)
    wvRpmStart();  // the revs from the DME while in Sport (the thread is idle in the other modes)
}
bool g_wvClBase;
void wvDriveTick() {  // every vehicle message (05/00, many a second): the drive file again every 500 ms once the mode is known
  if (!g_wvClBase) {  // the climate's baseline (nothing known): its messages come only on a change, so the first one already shows
    g_wvClBase = true;
    char b[64];
    int k = snprintf(b, sizeof b, "clim1 %u -1 -1 -1 -1 -1 -1 -1 -1\n", ++g_wvClSeq);
    if (k > 0 && (u32)k < sizeof b)
      wvFileWrite(kWvClimFile, b, (u32)k);
  }
  wvGearTick();
  if ((g_wvMode >= 0 || g_wvGear) && nowMs() - g_wvDrMs >= 500u)
    wvDriveWrite();
}
// The revs (beta.17): not on MOST, so asked of the DME over the diagnostic gateway, as ID6 Apps' gauges do (MIT; the protocol only):
// HSFZ to the ZGW 169.254.21.3:6801, [len][0001][f4][12][01 0c] (OBD engine speed), the answer 41 0c A B, rpm = (A*256+B)/4. Only in
// Sport (the only place the rev counter shows), in short turns: the gauges' lease (a UDP port bound on 127.0.0.1:42861) taken first,
// one TCP connection for at most 400 ms, then both let go, so a running gauge app and this one take turns. Socket calls through dlsym
// (libsocket.so.3 on QNX 6.5): the plugin links nothing new, so a unit without them only goes without the revs.
// beta.18 (car 12/16: no rev counter in Sport, the reason not in the log): when 169.254.21.3 does not take the connection, the
// gateway is looked for as the gauges do (HSFZ identification, UDP 6811 broadcast on 169.254/16, the one answer tagged DIAGADR10);
// when the DME refuses or does not answer 01 0c three times, the same value is asked as UDS 22 f4 0c (ISO 15031 data identifier
// F40C = PID 0C), and back again after three more; every 30 s one status line (wvStatusTick) says how far it got.
#if defined(__arm__)
enum { WV_SOL_SOCKET = 0xffff, WV_SO_RCVTIMEO = 0x1006, WV_SO_SNDTIMEO = 0x1005, WV_SO_ERROR = 0x1007, WV_SO_BROADCAST = 0x20,
       WV_O_NONBLOCK = 0x80, WV_F_SETFL = 4 };
#else  // the host tests (Linux)
enum { WV_SOL_SOCKET = 1, WV_SO_RCVTIMEO = 20, WV_SO_SNDTIMEO = 21, WV_SO_ERROR = 4, WV_SO_BROADCAST = 6, WV_O_NONBLOCK = 04000,
       WV_F_SETFL = 4 };
#endif
typedef int (*WvSock)(int, int, int);
typedef int (*WvConn)(int, const void *, unsigned);
typedef long (*WvSend)(int, const void *, unsigned long, int);
typedef long (*WvRecv)(int, void *, unsigned long, int);
typedef int (*WvSso)(int, int, int, const void *, unsigned);
typedef int (*WvGso)(int, int, int, void *, unsigned *);
typedef long (*WvSendto)(int, const void *, unsigned long, int, const void *, unsigned);
typedef long (*WvRecvfrom)(int, void *, unsigned long, int, void *, unsigned *);
typedef int (*WvFcntl)(int, int, ...);
typedef int (*WvPoll)(void *, unsigned long, int);
struct WvNet {
  WvSock sock;
  WvConn conn, bind;
  WvSend send;
  WvRecv recv;
  WvSso sso;
  WvGso gso;
  WvSendto sendto;
  WvRecvfrom recvfrom;
  WvFcntl fcntl;
  WvPoll poll;
  bool tried, ok;
};
WvNet g_wvNet;
const char *g_wvGateway = "169.254.21.3";
u32 g_wvGwIp;  // the gateway found by the identification broadcast (0: none)
u32 g_wvRpmN, g_wvRpmFail;
bool g_wvRpmThread;
// for the status line: how far the revs got
enum { WV_RPM_IDLE, WV_RPM_NOSOCK, WV_RPM_BUSY, WV_RPM_NOGW, WV_RPM_REFUSED, WV_RPM_SILENT, WV_RPM_OK };
volatile int g_wvRpmState = WV_RPM_IDLE;
volatile u32 g_wvRpmConnOk, g_wvRpmConnNo, g_wvRpmAns, g_wvRpmNeg, g_wvRpmNrc, g_wvRpmBusy, g_wvRpmAsk;  // g_wvRpmAsk 0: 01 0c, 1: 22 f40c
bool wvNetLoad() {
  if (g_wvNet.tried)
    return g_wvNet.ok;
  g_wvNet.tried = true;
  static const char *const libs[] = { "libsocket.so.3", "libsocket.so", "libc.so.3", "libc.so.6" };
  WvNet &n = g_wvNet;
  for (int i = 0; i < 4 && !(n.sock && n.conn && n.bind && n.send && n.recv && n.sso && n.gso && n.sendto && n.recvfrom && n.fcntl && n.poll);
       i++) {
    void *h = dlopen(libs[i], 2);
    if (!h)
      continue;
#define WV_SYM(f, t, name) if (!n.f) n.f = (t)dlsym(h, name)
    WV_SYM(sock, WvSock, "socket");
    WV_SYM(conn, WvConn, "connect");
    WV_SYM(bind, WvConn, "bind");
    WV_SYM(send, WvSend, "send");
    WV_SYM(recv, WvRecv, "recv");
    WV_SYM(sso, WvSso, "setsockopt");
    WV_SYM(gso, WvGso, "getsockopt");
    WV_SYM(sendto, WvSendto, "sendto");
    WV_SYM(recvfrom, WvRecvfrom, "recvfrom");
    WV_SYM(fcntl, WvFcntl, "fcntl");
    WV_SYM(poll, WvPoll, "poll");
#undef WV_SYM
  }
  n.ok = n.sock && n.conn && n.bind && n.send && n.recv && n.sso && n.gso && n.sendto && n.recvfrom && n.fcntl && n.poll;
  if (g_log)
    g_log(n.ok ? "CarPlayMenu: HUD: wide view: the revs: socket calls found (DME over the diagnostic gateway, in Sport)"
               : "CarPlayMenu: HUD: wide view: the revs: no socket calls in the HMI: no rev counter");
  return n.ok;
}
u32 wvIp(const char *s) {  // "a.b.c.d" -> host order
  u32 ip = 0, part = 0;
  for (;; s++) {
    if (*s >= '0' && *s <= '9')
      part = part * 10 + (u32)(*s - '0');
    else {
      ip = ip << 8 | (part & 255);
      part = 0;
      if (*s != '.')
        break;
    }
  }
  return ip;
}
void wvAddr(u8 *a, u32 ip, u32 port) {  // sockaddr_in: QNX has sin_len first, Linux a 16-bit family
  for (int i = 0; i < 16; i++)
    a[i] = 0;
#if defined(__arm__)
  a[0] = 16, a[1] = 2;
#else
  a[0] = 2, a[1] = 0;
#endif
  a[2] = (u8)(port >> 8), a[3] = (u8)port;
  a[4] = (u8)(ip >> 24), a[5] = (u8)(ip >> 16), a[6] = (u8)(ip >> 8), a[7] = (u8)ip;
}
void wvTimeouts(int fd, u32 ms) {
  long tv[2] = { (long)(ms / 1000u), (long)(ms % 1000u * 1000u) };
  g_wvNet.sso(fd, WV_SOL_SOCKET, WV_SO_RCVTIMEO, tv, sizeof tv);
  g_wvNet.sso(fd, WV_SOL_SOCKET, WV_SO_SNDTIMEO, tv, sizeof tv);
}
bool wvReady(int fd, short ev, int ms) {
  struct {
    int fd;
    short ev, rev;
  } p = { fd, ev, 0 };
  return g_wvNet.poll(&p, 1, ms) == 1;
}
int wvLease() {  // the gauges' lock: a UDP port on 127.0.0.1; held = another one asks (one byte), as their reserve_gateway
  int fd = g_wvNet.sock(2, 2, 0);
  if (fd < 0)
    return -1;
  u8 a[16];
  wvAddr(a, 0x7f000001u, 42861);
  if (g_wvNet.bind(fd, a, 16) < 0) {
    const char w = 1;
    g_wvNet.sendto(fd, &w, 1, 0, a, 16);
    close(fd);
    return -1;
  }
  return fd;
}
// the gateway by HSFZ identification: 00 00 00 00 00 11 to 169.254.255.255:6811, the one sender on 169.254/16 whose answer
// (control 0011) carries "DIAGADR10" (head units answer with other tags); two different ones: none (as the gauges' discover_gateway)
// beta.22 (car 12/16, MINI digital cluster: nobody answered on 169.254/16): the identification goes to every network of the unit's
// own (ifconfig of that car: dwc0 169.254/16, vlan73 160.48.199.0/25, vlan77 .224/28, vlan80 .184/29, veom0 .252/30) and to
// 255.255.255.255; every answer of the first three searches is logged (where it came from, its tags), so the app's log shows where
// the gateway sits even when it is not one we use.
static const u32 kWvBcast[] = { 0xa9feffffu, 0xffffffffu, 0xa030c77fu, 0xa030c7efu, 0xa030c7bfu, 0xa030c7ffu };
u32 g_wvDiscN;
u32 wvDiscover() {
  int fd = g_wvNet.sock(2, 2, 0);
  if (fd < 0)
    return 0;
  int on = 1;
  u8 a[16];
  static const u8 q[6] = { 0, 0, 0, 0, 0, 0x11 };
  u32 found = 0, answers = 0;
  bool two = false, logIt = ++g_wvDiscN <= 3 && g_log;
  if (g_wvNet.sso(fd, WV_SOL_SOCKET, WV_SO_BROADCAST, &on, sizeof on) == 0 && g_wvNet.fcntl(fd, WV_F_SETFL, WV_O_NONBLOCK) == 0) {
    u32 sent = 0;
    for (u32 b = 0; b < sizeof kWvBcast / sizeof kWvBcast[0]; b++) {
      wvAddr(a, kWvBcast[b], 6811);
      if (g_wvNet.sendto(fd, q, sizeof q, 0, a, 16) == (long)sizeof q)
        sent |= 1u << b;
    }
    if (logIt) {
      char m[140];
      u32 nSent = 0;
      for (u32 b = sent; b; b >>= 1)
        nSent += b & 1u;
      snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs: gateway search %u: identification sent to %u of %u networks (mask %02x)",
               g_wvDiscN, nSent, (u32)(sizeof kWvBcast / sizeof kWvBcast[0]), sent);
      g_log(m);
    }
    u32 until = nowMs() + 800u;
    while (sent && nowMs() < until && wvReady(fd, 1 /* POLLIN */, 100)) {
      u8 r[512], from[16];
      unsigned fl = 16;
      long k = g_wvNet.recvfrom(fd, r, sizeof r, 0, from, &fl);
      if (k < 6)
        continue;
      u32 ip = (u32)from[4] << 24 | (u32)from[5] << 16 | (u32)from[6] << 8 | from[7];
      answers++;
      if (logIt) {  // who answered and what it said (the printable part: DIAGADR.., BMWMAC.., BMWVIN..)
        char m[200], t[96];
        u32 j = 0;
        for (long i = 6; i < k && j + 1 < sizeof t; i++)
          t[j++] = r[i] >= 32 && r[i] < 127 ? (char)r[i] : '.';
        t[j] = 0;
        snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs: answer from %u.%u.%u.%u (%ld bytes, type %02x%02x): %s", ip >> 24,
                 ip >> 16 & 255, ip >> 8 & 255, ip & 255, k, r[4], r[5], t);
        g_log(m);
      }
      if (r[4] != 0 || r[5] != 0x11 || (ip & 0xffu) == 0 || (ip & 0xffu) == 0xffu || ip == 0xffffffffu)
        continue;
      for (long i = 6; i + 9 <= k; i++)
        if (r[i] == 'D' && r[i + 1] == 'I' && r[i + 2] == 'A' && r[i + 3] == 'G' && r[i + 4] == 'A' && r[i + 5] == 'D' && r[i + 6] == 'R' &&
            r[i + 7] == '1' && r[i + 8] == '0' && (i + 9 >= k || r[i + 9] < '0' || r[i + 9] > '9')) {
          if (found && found != ip)
            two = true;
          found = ip;
          break;
        }
    }
  }
  close(fd);
  if (logIt) {
    char m[140];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs: gateway search %u: %u answers, gateway %u.%u.%u.%u%s", g_wvDiscN, answers,
             found >> 24, found >> 16 & 255, found >> 8 & 255, found & 255, two ? " (two gateways answered: none taken)" : "");
    g_log(m);
  }
  return two ? 0 : found;
}
int wvConnectTo(u32 ip) {  // non-blocking connect, 1 s at most, then blocking with 300 ms timeouts
  int fd = g_wvNet.sock(2, 1, 0);
  if (fd < 0)
    return -1;
  u8 a[16];
  wvAddr(a, ip, 6801);
  g_wvNet.fcntl(fd, WV_F_SETFL, WV_O_NONBLOCK);
  if (g_wvNet.conn(fd, a, 16) < 0) {
    int err = 1;
    unsigned el = sizeof err;
    if (!wvReady(fd, 4 /* POLLOUT */, 1000) || g_wvNet.gso(fd, WV_SOL_SOCKET, WV_SO_ERROR, &err, &el) < 0 || err) {
      close(fd);
      return -1;
    }
  }
  g_wvNet.fcntl(fd, WV_F_SETFL, 0);
  wvTimeouts(fd, 300);
  return fd;
}
u32 g_wvDiscMs;
int wvConnect() {
  int fd = wvConnectTo(g_wvGwIp ? g_wvGwIp : wvIp(g_wvGateway));
  if (fd >= 0 || g_wvGwIp)
    return fd;
  if (g_wvDiscMs && nowMs() - g_wvDiscMs < 30000u)
    return -1;
  g_wvDiscMs = nowMs() | 1u;
  u32 ip = wvDiscover();
  if (g_log) {
    char m[120];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs: %s does not answer; the gateway by identification: %u.%u.%u.%u",
             g_wvGateway, ip >> 24, ip >> 16 & 255, ip >> 8 & 255, ip & 255);
    g_log(m);
  }
  if (!ip)
    return -1;
  g_wvGwIp = ip;
  return wvConnectTo(ip);
}
bool wvRecvAll(int fd, u8 *b, u32 n) {
  while (n) {
    long k = g_wvNet.recv(fd, b, n, 0);
    if (k <= 0)
      return false;
    b += k, n -= (u32)k;
  }
  return true;
}
// one engine-speed request to the DME (g_wvRpmAsk: 01 0c, or 22 f4 0c): rpm, or -1 (the connection is gone), -2 (a refusal, its
// code in g_wvRpmNrc), -3 (no answer in time)
int wvAskRpm(int fd) {
  static const u8 rq0[10] = { 0, 0, 0, 4, 0, 1, 0xf4, 0x12, 0x01, 0x0c };
  static const u8 rq1[11] = { 0, 0, 0, 5, 0, 1, 0xf4, 0x12, 0x22, 0xf4, 0x0c };
  bool uds = g_wvRpmAsk == 1;
  if (uds ? g_wvNet.send(fd, rq1, sizeof rq1, 0) != (long)sizeof rq1 : g_wvNet.send(fd, rq0, sizeof rq0, 0) != (long)sizeof rq0)
    return -1;
  u32 until = nowMs() + 400u;
  while (nowMs() < until) {
    u8 h[6], b[64];
    if (!wvRecvAll(fd, h, 6))
      return -3;  // the socket's 300 ms ran out (or the gateway closed: the next send says so)
    u32 len = (u32)h[0] << 24 | (u32)h[1] << 16 | (u32)h[2] << 8 | h[3], ctrl = (u32)(h[4] << 8 | h[5]);
    if (len > sizeof b || !wvRecvAll(fd, b, len))
      return -1;
    if (ctrl == 0x12) {  // alive check
      static const u8 alive[8] = { 0, 0, 0, 2, 0, 0x13, 0, 0xf4 };
      g_wvNet.send(fd, alive, sizeof alive, 0);
      continue;
    }
    if (ctrl != 1 || len < 3 || b[0] != 0x12 || b[1] != 0xf4)
      continue;  // the gateway's acknowledgement (ctrl 2) and other answers
    if (b[2] == 0x7f) {
      if (len >= 5 && b[4] == 0x78)
        continue;  // pending
      g_wvRpmNrc = len >= 5 ? b[4] : 0;
      return -2;
    }
    if (!uds && len >= 6 && b[2] == 0x41 && b[3] == 0x0c)
      return (int)(((u32)b[4] << 8 | b[5]) >> 2);
    if (uds && len >= 7 && b[2] == 0x62 && b[3] == 0xf4 && b[4] == 0x0c)
      return (int)(((u32)b[5] << 8 | b[6]) >> 2);
  }
  return -3;
}
// 0.2.0-beta.24: the revs on MOST first. Vehicle FBlock 05/00 function 0CD0 (the HMI's CPxyVehicle::CEngineSpeed2), Status: 2 bytes
// big-endian, quarter rpm (found on a GR Supra's NBT Evo by bryanmishkin/supra-native-hud; the numbers only, no code). The HMI's client
// asks Get of the node that sends 05/00's status (the vehicle data's provider, g_wvVehSrc) every 150 ms in Sport (the car sends it by
// itself only now and then); the answer comes back to onData (wvEngineSpeedSeen). Nothing is set and no other function is asked. When
// 05/00 gives no answer for 3 s, the diagnostic gateway is tried as before (beta.17/22) and MOST again after 60 s.
bool wvMostGet(u16 dst, u8 fb, u8 inst, u16 fkt);  // after hud.h's sendIn (patch20.py): one Get, no data
bool wvMostSet(u16 dst, u8 fb, u8 inst, u16 fkt, const u8 *d, u32 n);  // beta.60: declared for the MOST tunnel (patch20.py)
volatile u32 g_wvVehSrc, g_wvMostRpmMs, g_wvMostRpmN, g_wvMostAskN, g_wvMostGiveUpMs;
void wvEngineSpeedSeen(const u8 *d, u32 n) {
  if (n < 2)
    return;
  u32 r = ((u32)d[0] << 8 | d[1]) >> 2;
  if (r > 12000)
    return;
  g_wvRpm = r, g_wvRpmMs = g_wvMostRpmMs = nowMs() | 1u;
  g_wvRpmState = WV_RPM_OK;
  if (g_log && g_wvMostRpmN == 0) {
    char m[120];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs on MOST (05/00 0cd0 from %04x): %u rpm", (u32)g_wvVehSrc, r);
    g_log(m);
  }
  g_wvMostRpmN++;
  if (g_wvMode == 1)
    wvDriveWrite();
}
// beta.35: the gear, 05/00 fkt 228 op c, one byte (Sq00ky/NBT-AAD's readme, PolyForm NC: the numbers only, no code): 1 N, 2 R, 3 P,
// 4..14 forward (5 D). Not checked on the MINI yet: S and the manual gears' values are not known, so every new value is logged with
// all its bytes and the picture shows a value it does not know as its number for 4 s. Asked with a Get every second (as the revs:
// the car may send it only to its subscribers); an answer or the car's own message both land here.
u32 g_wvGearN, g_wvGearAskMs, g_wvGearAskN, g_wvGearLast[3], g_wvGearLastN;
void wvGearSeen(const u8 *d, u32 n) {
  if (n < 1)
    return;
  u32 g = d[0];
  bool same = n == g_wvGearLastN;
  for (u32 i = 0; i < 3 && i < n; i++)
    same = same && g_wvGearLast[i] == d[i];
  if (!same && g_log && g_wvGearN++ < 200) {
    char m[160];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: gear (05/00 228 from %04x, %u bytes): %02x %02x %02x -> %s", (u32)g_wvVehSrc, n,
             d[0], n > 1 ? d[1] : 0, n > 2 ? d[2] : 0,
             g == 1 ? "N" : g == 2 ? "R" : g == 3 ? "P" : g == 5 ? "D" : "not known yet");
    g_log(m);
  }
  g_wvGearLastN = n;
  for (u32 i = 0; i < 3; i++)
    g_wvGearLast[i] = i < n ? d[i] : 0;
  if (g == 0 || g > 0xfe)
    return;
  bool chg = g != g_wvGear;
  g_wvGear = g;
  if (chg)
    wvDriveWrite();
}
void wvGearTick() {  // every vehicle message (the MOST thread): a Get of 05/00 228 every second once its provider is known
  if (!g_wvVehSrc)
    return;
  wvSmStart();  // beta.62
  u32 now = nowMs();
  if (g_wvGearAskMs && now - g_wvGearAskMs < 1000u)
    return;
  g_wvGearAskMs = now | 1u;
  bool sent = wvMostGet((u16)g_wvVehSrc, 0x05, 0, 0x228);
  if (g_log && g_wvGearAskN++ == 0) {
    char m[120];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: gear: asked (05/00 228 Get to %04x%s)", (u32)g_wvVehSrc, sent ? "" : ", not sent");
    g_log(m);
  }
}
bool wvMostRpmTurn() {  // true: MOST is the way (asked, or answering); false: use the gateway
  if (!g_wvVehSrc)
    return false;
  u32 now = nowMs();
  if (g_wvMostGiveUpMs && (int)(now - g_wvMostGiveUpMs) < 60000)
    return false;
  g_wvMostGiveUpMs = 0;
  static u32 s_askFrom;  // the first ask without an answer since
  bool sent = wvMostGet((u16)g_wvVehSrc, 0x05, 0, 0xCD0);
  g_wvMostAskN++;
  usleep(150000);
  now = nowMs();
  if (g_wvMostRpmMs && (int)(now - g_wvMostRpmMs) < 1000) {
    s_askFrom = 0;
    return true;
  }
  if (!s_askFrom)
    s_askFrom = now | 1u;
  if (!sent || (int)(now - s_askFrom) >= 3000) {
    s_askFrom = 0;
    g_wvMostGiveUpMs = now | 1u;
    if (g_log) {
      char m[140];
      snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs: no answer on MOST (05/00 0cd0 to %04x%s): the diagnostic gateway for 60 s",
               (u32)g_wvVehSrc, sent ? "" : ", not sent");
      g_log(m);
    }
    return false;
  }
  return true;
}
void *wvRpmThread(void *) {
  u32 misses = 0;
  for (;;) {
    if (g_wvMode != 1) {
      usleep(300000);
      continue;
    }
    if (wvMostRpmTurn())
      continue;
    if (!g_wvNet.ok) {
      g_wvRpmState = WV_RPM_NOSOCK;
      usleep(500000);
      continue;
    }
    int lease = wvLease();
    if (lease < 0) {
      g_wvRpmBusy++;
      g_wvRpmState = WV_RPM_BUSY;
      usleep(150000);  // a gauge app holds the gateway: its turn
      continue;
    }
    int fd = wvConnect();
    if (fd < 0) {
      close(lease);
      g_wvRpmConnNo++;
      g_wvRpmState = WV_RPM_NOGW;
      if (g_log && g_wvRpmFail++ < 3)
        g_log("CarPlayMenu: HUD: wide view: the revs: the diagnostic gateway does not answer (6801)");
      usleep(g_wvRpmFail > 5 ? 5000000 : 1000000);
      continue;
    }
    g_wvRpmConnOk++;
    u32 until = nowMs() + 400u;
    while (g_wvMode == 1 && nowMs() < until) {
      int r = wvAskRpm(fd);
      if (r == -1)
        break;
      if (r >= 0 && r < 12000) {
        misses = 0;
        g_wvRpmAns++;
        g_wvRpmState = WV_RPM_OK;
        g_wvRpm = (u32)r, g_wvRpmMs = nowMs() | 1u;
        wvDriveWrite();
        if (g_log && g_wvRpmN++ == 0) {
          char m[100];
          snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs from the DME: %d rpm (%s)", r, g_wvRpmAsk ? "22 f40c" : "01 0c");
          g_log(m);
        }
      } else if (r < 0) {
        if (r == -2)
          g_wvRpmNeg++;
        g_wvRpmState = r == -2 ? WV_RPM_REFUSED : WV_RPM_SILENT;
        if (g_log && g_wvRpmFail++ < 6) {
          char m[120];
          snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: the revs: the DME %s %s", r == -2 ? "refused" : "did not answer",
                   g_wvRpmAsk ? "22 f40c" : "01 0c");
          g_log(m);
        }
        if (++misses >= 3) {  // the other way of asking
          misses = 0;
          g_wvRpmAsk ^= 1u;
        }
        if (r == -3)
          break;  // a new connection for the next turn
      }
      usleep(80000);
    }
    close(fd);
    close(lease);
    usleep(60000);
  }
  return 0;
}
void wvRpmStart() {
  if (g_wvRpmThread)
    return;
  wvNetLoad();  // beta.24: the gateway only as the second way; MOST needs no sockets
  g_wvRpmThread = true;
  int t;
  if (pthread_create(&t, 0, wvRpmThread, 0) != 0 && g_log)
    g_log("CarPlayMenu: HUD: wide view: the revs: thread failed");
}
// beta.50: the diagnostic probe (menu row diag_probe, a test, read only). The A/C, the seat and steering wheel heating and the gear
// lever's S/M are not on this car's MOST (12/18: the HMI's own notification sign-ups for 71/00 c05 c10 c12 210 are refused), so they
// are asked of the control units over the diagnostic gateway, as the revs are (HSFZ 6801, tester f4): UDS 22 ReadDataByIdentifier
// only, nothing written. The identifiers are BMW's F-series SGBD ones (emdzej/ediabasx-docs-sgbd: bdc, szl_01, ihka_f15, GSAW02FP),
// not known to be the same in a MINI F5x, hence the probe: the list once, then the ranges around them (answers only), then the
// answered ones again in turn with every change logged, so a press of a button shows which one it is. Its own file
// /dev/shmem/carplaymenu-diag.log (the app's log and the USB logs take it), 512 KB at most; a summary in the plugin log.
struct WvDid {
  u8 ecu;
  u16 from, to;
  const char *what;
};
static const WvDid kWvDids[] = {
  { 0x40, 0xF190, 0xF190, "BDC VIN (the way works)" },
  { 0x40, 0xD731, 0xD731, "BDC seat heating driver, level on the bus" },
  { 0x40, 0xD72D, 0xD72D, "BDC seat heating passenger, level on the bus" },
  { 0x40, 0xD737, 0xD737, "BDC seat heating driver, stage" },
  { 0x40, 0xD72A, 0xD72A, "BDC seat heating passenger, stage" },
  { 0x40, 0xD771, 0xD771, "BDC seat heating driver, state" },
  { 0x40, 0xD730, 0xD730, "BDC seat heating passenger, state" },
  { 0x40, 0xD074, 0xD074, "BDC steering wheel heating" },
  { 0x40, 0xD073, 0xD073, "BDC steering wheel heating button" },
  { 0x40, 0xD906, 0xD906, "BDC A/C compressor" },
  { 0x40, 0xDA24, 0xDA24, "BDC gearshift paddles" },
  { 0x02, 0xD074, 0xD074, "SZL steering wheel heating" },
  { 0x02, 0xD073, 0xD073, "SZL steering wheel heating button" },
  { 0x02, 0xD080, 0xD080, "SZL gearshift paddles" },
  { 0x78, 0xD160, 0xD160, "IHKA seat heating LEDs left" },
  { 0x78, 0xD15F, 0xD15F, "IHKA seat heating LEDs right" },
  { 0x78, 0xD15D, 0xD15D, "IHKA seat heating button left" },
  { 0x78, 0xD15E, 0xD15E, "IHKA seat heating button right" },
  { 0x78, 0xD934, 0xD934, "IHKA A/C programme" },
  { 0x78, 0xD910, 0xD910, "IHKA A/C button" },
  { 0x18, 0x4024, 0x4024, "EGS gear engaged" },
  { 0x18, 0x401D, 0x401D, "EGS lever in the manual gate" },
  { 0x18, 0x403B, 0x403B, "EGS gear display" },
  { 0x18, 0x4052, 0x4052, "EGS target gear" },
  // beta.51: the EGS identifiers that inotbarnacle's iDriveDeck (NBTApps, xdrive_control.h) reads on real F-series cars: DA2E the
  // gear position (01 P running, 0a R/N/D, 06 P engine off), DA27 the selector position (tells P/R/N/D apart on EGS 0F14B8), DA12
  // the transmission temperature; and the DA range around them (answers only)
  { 0x18, 0xDA2E, 0xDA2E, "EGS gear position (iDriveDeck)" },
  { 0x18, 0xDA27, 0xDA27, "EGS selector position (iDriveDeck)" },
  { 0x18, 0xDA12, 0xDA12, "EGS transmission temperature (iDriveDeck, the way works)" },
  { 0x18, 0xF150, 0xF150, "EGS software (which EGS)" },
  // beta.52: the gear selector GWS (5E, F-series SGBD gws_01 / gws_f15): D5AD the lever's position (1 automatic gate, 2 M/S gate,
  // 7 M+, 8 M-, 3..6 taps forward / back), D5B0 the manual gate's lock; and the cluster's telltale state (60 2520, KOMB_G11)
  { 0x5E, 0xD5AD, 0xD5AD, "GWS lever position (1 auto gate, 2 M/S gate, 7 M+, 8 M-)" },
  { 0x5E, 0xD5B0, 0xD5B0, "GWS manual gate lock" },
  { 0x5E, 0x4510, 0x4510, "GWS lever diagnosis" },
  { 0x60, 0x2520, 0x2520, "KOMBI telltales" },
  { 0x12, 0xF40C, 0xF40C, "DME engine speed (the way works)" },
  // the ranges (answers only)
  { 0x40, 0xD700, 0xD7FF, 0 },
  { 0x40, 0xD000, 0xD0FF, 0 },
  { 0x78, 0xD100, 0xD1FF, 0 },
  { 0x78, 0xD900, 0xD9FF, 0 },
  { 0x02, 0xD000, 0xD0FF, 0 },
  { 0x18, 0x4000, 0x40FF, 0 },
  { 0x18, 0xDA00, 0xDAFF, 0 },
  { 0x5E, 0xD500, 0xD5FF, 0 },
};
const char *const kWvDiagFile = "/dev/shmem/carplaymenu-diag.log";
const char *const kWvDiagSwitch = "/var/opt/hmi/data/rw/carplaymenu/diag_probe";
const u32 kWvDiagFileMax = 512u << 10, kWvDiagRawMax = 1500, kWvDiagWatchMs = 900000, kWvDiagChangesMax = 3000, kWvDiagHoldMs = 2000;
volatile bool g_wvDiagOn, g_wvDiagThread;
volatile u32 g_wvDiagRuns;  // beta.54: counted at every run (the menu's CDS watch writes its current values into a new run)
u32 g_wvDiagBytes, g_wvDiagChkMs;
// the record: "<ms> <text>" a line; started again (emptied) with every run, 512 KB at most (beta.53: it lived on across runs in RAM)
void wvDiagWrite(const char *m, bool fresh = false) {
  if (fresh)
    g_wvDiagBytes = 0;
  if (g_wvDiagBytes > kWvDiagFileMax)
    return;
#if defined(__arm__)
  int f = open(kWvDiagFile, fresh ? 0x301 : 0x109, 0666);  // QNX: O_WRONLY | O_CREAT | (O_TRUNC 0x200 or O_APPEND 0x8)
#else
  int f = open(kWvDiagFile, fresh ? 0x241 : 0x441, 0666);
#endif
  if (f < 0)
    return;
  char b[400];
  int k = snprintf(b, sizeof b, "%u %s\n", nowMs(), m);
  if (k > 0) {
    if ((u32)k >= sizeof b)
      k = sizeof b - 1;
    write(f, b, (u32)k);
    g_wvDiagBytes += (u32)k;
  }
  close(f);
}
void wvDiagSay(const char *m) {  // the record and the plugin's log
  wvDiagWrite(m);
  if (g_log) {
    char l[260];
    snprintf(l, sizeof l, "CarPlayMenu: HUD: %s", m);
    g_log(l);
  }
}
void wvHex(char *o, u32 on, const u8 *d, u32 n) {  // "01 02 03 " (".." when it does not fit)
  u32 j = 0;
  o[0] = 0;
  for (u32 i = 0; i < n && j + 4 < on; i++)
    j += (u32)snprintf(o + j, on - j, "%02x ", d[i]);
  if (n * 3 > j && j + 3 < on)
    snprintf(o + j, on - j, "..");
}
// the raw traffic (the user 12/18: "see the communication"): with g_wvDiagRaw (the list's own identifiers) every frame sent and
// received; in the ranges only the answers; while watching none (the change lines say it). 1500 lines at most:
// "  tx|rx <control> (<n> bytes): <hex>"
bool g_wvDiagRaw, g_wvDiagWatching;
u32 g_wvDiagRawN;
void wvDiagRawLine(const char *dir, u32 ctrl, const u8 *b, u32 n, bool always) {
  if (!(g_wvDiagRaw || (always && !g_wvDiagWatching)) || g_wvDiagRawN >= kWvDiagRawMax)
    return;
  g_wvDiagRawN++;
  char m[300], hx[260];
  wvHex(hx, sizeof hx, b, n);
  snprintf(m, sizeof m, "  %s %04x (%u bytes): %s", dir, ctrl, n, hx);
  wvDiagWrite(m);
}
enum { WV_UDS_GONE = -1, WV_UDS_REFUSED = -2, WV_UDS_SILENT = -3 };
// beta.60 (the user 12/18: NBTFoundry/manager): the head unit's own MOST diagnosis tunnel, for cars whose gateway does not answer on
// 6801 (this one: nothing in the OBD port). Facts from NBTFoundry/manager docs/engine-diagnostics.md (MPL-2.0; ID6 Apps, MIT, the
// same): FBlock 06 (Diagnosis) instance F0 function 050 on the node that has it, a Set of 63 F0 31 01 0F 0B <ecu> <length u16> <UDS>
// (routine 0F0B, the head unit's source 63); the report: two bytes, then 71 01 0F 0B <ecu> <length u16> <the unit's answer>, or
// 7F 31 <code> (78: still working). Our own code; still 22 only. The node: the probe's MOST map (01/00 000 of every node).
enum { WV_TUN_FD = -100 };
volatile u32 g_wvTunNode, g_wvTunState;  // state: 0 idle, 1 waiting, 2 answer, 3 the unit refused, 4 the tunnel refused, 5 pending
u8 g_wvTunEcu, g_wvTunCode, g_wvTunAns[512];  // 1.0.11: 512 (the tunnel's longest) for coding records
u16 g_wvTunDid;
u32 g_wvTunAnsN, g_wvTunErrs;
u32 g_wvTunHeard;
volatile bool g_wvTunQuiet;  // beta.62: the gear's asks (wvSmThread): nothing in the probe's record
void wvTunSeen(u32 src, u8 op, const u8 *d, u32 n) {  // the MOST thread (wvDiagMost)
  bool quiet = g_wvTunQuiet;
  if (!quiet && g_wvDiagOn && g_wvTunHeard++ < 24) {  // beta.61: every 06.f0 050 message heard, raw (is the tunnel's report reaching us at all?)
    char m[240], hx[180];
    wvHex(hx, sizeof hx, d, n);
    snprintf(m, sizeof m, "tunnel heard %04x op %x (%u bytes): %s", src, op, n, hx);
    wvDiagWrite(m);
  }
  u32 st = __atomic_load_n(&g_wvTunState, __ATOMIC_ACQUIRE);
  if (st != 1 && st != 5)  // waiting (or told 'still working')
    return;
  if (op == 0xF) {
    if (!quiet && g_wvTunErrs++ < 8) {
      char m[200], hx[120];
      wvHex(hx, sizeof hx, d, n);
      snprintf(m, sizeof m, "tunnel %04x: error %s", src, hx);
      wvDiagWrite(m);
    }
    return;
  }
  for (u32 k = 0; k + 3 <= n && k <= 4; k++) {
    if (k + 7 <= n && d[k] == 0x71 && d[k + 1] == 0x01 && d[k + 2] == 0x0F && d[k + 3] == 0x0B) {
      if (d[k + 4] != g_wvTunEcu)
        return;  // another unit's
      u32 len = (u32)d[k + 5] << 8 | d[k + 6], an = n - k - 7 < len ? n - k - 7 : len;
      const u8 *a = d + k + 7;
      bool ok = an >= 3 && a[0] == 0x62 && a[1] == (u8)(g_wvTunDid >> 8) && a[2] == (u8)g_wvTunDid;
      if (!quiet)
        wvDiagRawLine("rx", 0x0650, d, n, ok);
      if (ok) {
        g_wvTunAnsN = an - 3 < sizeof g_wvTunAns ? an - 3 : sizeof g_wvTunAns;
        for (u32 i = 0; i < g_wvTunAnsN; i++)
          g_wvTunAns[i] = a[3 + i];
        __atomic_store_n(&g_wvTunState, 2u, __ATOMIC_RELEASE);
      } else if (an >= 3 && a[0] == 0x7F && a[1] == 0x22) {
        g_wvTunCode = a[2];
        __atomic_store_n(&g_wvTunState, a[2] == 0x78 ? 5u : 3u, __ATOMIC_RELEASE);
      }
      return;
    }
    if (d[k] == 0x7F && d[k + 1] == 0x31) {
      if (!quiet)
        wvDiagRawLine("rx", 0x0650, d, n, false);
      g_wvTunCode = d[k + 2];
      __atomic_store_n(&g_wvTunState, d[k + 2] == 0x78 ? 5u : 4u, __ATOMIC_RELEASE);
      return;
    }
  }
}
// beta.62: the probe and the gear (wvSmThread) share the tunnel: one ask at a time (its state is one); node 0: the probe's g_wvTunNode
volatile int g_wvTunLock;
int wvTunAsk22In(u32 node, u8 ecu, u16 did, u8 *d, u32 n, u8 *nrc, bool quiet);
int wvTunAsk22(u8 ecu, u16 did, u8 *d, u32 n, u8 *nrc, u32 node = 0, bool quiet = false) {
  while (__atomic_exchange_n(&g_wvTunLock, 1, __ATOMIC_ACQUIRE))
    usleep(2000);
  g_wvTunQuiet = quiet;
  int r = wvTunAsk22In(node ? node : g_wvTunNode, ecu, did, d, n, nrc, quiet);
  g_wvTunQuiet = false;
  __atomic_store_n(&g_wvTunLock, 0, __ATOMIC_RELEASE);
  return r;
}
int wvTunAsk22In(u32 node, u8 ecu, u16 did, u8 *d, u32 n, u8 *nrc, bool quiet) {  // the probe's thread or the gear's
  if (!node)
    return WV_UDS_GONE;
  u8 f[12] = { 0x63, 0xF0, 0x31, 0x01, 0x0F, 0x0B, ecu, 0, 3, 0x22, (u8)(did >> 8), (u8)did };
  g_wvTunEcu = ecu, g_wvTunDid = did;
  __atomic_store_n(&g_wvTunState, 1u, __ATOMIC_RELEASE);
  if (!quiet)
    wvDiagRawLine("tx", 0x0650, f, sizeof f, false);
  if (!wvMostSet((u16)node, 0x06, 0xF0, 0x050, f, sizeof f)) {
    __atomic_store_n(&g_wvTunState, 0u, __ATOMIC_RELEASE);
    return WV_UDS_GONE;
  }
  u32 until = nowMs() + (g_wvDiagRaw && !quiet ? 2000u : 700u), more = 0;  // the list's own: 2 s; the ranges and the gear: 0.7 s
  int r = WV_UDS_SILENT;
  for (;;) {
    u32 s = __atomic_load_n(&g_wvTunState, __ATOMIC_ACQUIRE);
    if (s == 2) {
      u32 k = g_wvTunAnsN < n ? g_wvTunAnsN : n;
      for (u32 i = 0; i < k; i++)
        d[i] = g_wvTunAns[i];
      r = (int)k;
      break;
    }
    if (s == 3 || s == 4) {
      *nrc = g_wvTunCode;
      r = WV_UDS_REFUSED;
      break;
    }
    u32 five = 5;
    if (s == 5 && __atomic_compare_exchange_n(&g_wvTunState, &five, 1u, false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) {
      // still working: 2 s more, five times at most (an answer that came meanwhile is not overwritten)
      if (more++ < 5)
        until = nowMs() + 2000u;
    }
    if ((int)(until - nowMs()) <= 0) {
      if (!quiet)
        wvDiagRawLine("rx", 0xffff, f, 0, false);  // (nothing in time)
      break;
    }
    usleep(5000);
  }
  __atomic_store_n(&g_wvTunState, 0u, __ATOMIC_RELEASE);
  return r;
}
// beta.62: S and M (the user 12/18: "S로 넣으면 S1, M은 패들이나 레버를 앞뒤로 해야 뜬다"; the car's log 19:30 through the tunnel, the
// lever in D, then S, then paddle +, paddle -): EGS 401d 80 = the lever in the S/M gate (00 in the automatic gate), and in that gate
// EGS 4025 02 = S, 00 = M (00 also in P and D; it went 02 -> 00 at paddle + and stayed 00 at paddle -, when the cluster showed M).
// Asked through the head unit's MOST tunnel (06.f0, its node from the registry, 1002 on that car) every 500 ms while a forward gear
// is in (05/00 228 4..14), quietly (not in the probe's record); the menu's hud_gear_off stops it. No answers: again after 30 s.
u32 wvRegHost(u16 key);  // beta.61, below
const char *const kWvGearOff = "/var/opt/hmi/data/rw/carplaymenu/hud_gear_off";
const char *const kWvGearOffFree = "/var/opt/hmi/data/rw/carplaymenu/free_gear_off";  // beta.64
volatile bool g_wvSmThread;
u32 g_wvSmLogN;
void wvSmSet(u32 sm, int gate, int prog) {
  if (sm != g_wvSm && g_log && g_wvSmLogN++ < 80) {
    char m[160];
    if (gate >= 0x100)  // beta.66: from the lever
      snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: S/M: GWS d5ad %02x (gear %u) -> %s", gate & 0xff, (u32)g_wvGear,
               sm == 1 ? "S" : sm == 2 ? "M" : "neither");
    else
      snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: S/M: EGS 401d %02x 4025 %02x (gear %u) -> %s", gate & 0xff, prog & 0xff,
               (u32)g_wvGear, sm == 1 ? "S" : sm == 2 ? "M" : "neither");
    g_log(m);
  }
  bool chg = sm != g_wvSm;
  g_wvSm = sm;
  g_wvSmMs = nowMs() | 1u;
  if (chg)
    wvDriveWrite();
}
// beta.63 (car 12/18 20:15: BDC d074 00 00 ff ff 01 off, 01 01 ff ff 01 on, at once both ways): the steering wheel heating, asked
// every 2 s through the same tunnel, into the climate row's wheel (g_wvCl[7]: 1 on, 0 off); the first answer is kept, not shown.
// beta.67: a car without it (12/18 22:20: 7f 22 22) is not asked again after three refusals in a row
u32 g_wvWheelN, g_wvWheelLogN, g_wvWheelNo;
void wvWheelAsk(u32 node) {
  if (g_wvWheelNo >= 3)
    return;
  u8 d[8], nrc = 0;
  int r = wvTunAsk22(0x40, 0xD074, d, sizeof d, &nrc, node, true);
  if (r == WV_UDS_REFUSED) {
    if (++g_wvWheelNo == 3 && g_log) {
      char m[120];
      snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: steering wheel heating: BDC d074 refused (%02x) three times: not asked again", nrc);
      g_log(m);
    }
    return;
  }
  if (r < 1)
    return;
  g_wvWheelNo = 0;
  int v = d[0] == 1 ? 1 : d[0] == 0 ? 0 : -1;
  bool first = g_wvWheelN++ == 0;
  if (v != g_wvCl[7] && g_log && g_wvWheelLogN++ < 40) {
    char m[120];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: steering wheel heating (BDC d074 %02x %02x): %s", d[0], r > 1 ? d[1] : 0,
             v == 1 ? "on" : v == 0 ? "off" : "not known");
    g_log(m);
  }
  wvClimSet(7, v, !first);
}
// The S / M of one round: the answer's period to the next round (ms), or 0 when nothing answered (wvSmThread counts those)
//   wvSmEgs   (beta.62, the paddle car): EGS 401d 80 the S/M gate (c0: the lever tapped in it, beta.63 = M), in it 4025 02 S / 00 M
//   wvSmLever (beta.66, 12/18 22:30, no paddles, EGS 0f 23 80 without 401d): GWS d5ad 02 the S/M gate = S; in it 07 (M+) / 08 (M-),
//             about 0.37 s long, = M until the lever leaves the gate (01 the automatic gate; 06 a tap at P -> D); every 0.2 s in the gate
// beta.67: the lever's way only after 401d was refused (31) three times in a row (one odd refusal on a paddle car would have lost
// its paddles' M for the whole drive: the paddles do not move d5ad)
bool g_wvSmLever;   // the EGS has no 401d: the lever's way, for this start
bool g_wvLeverM;    // a tap seen while in the gate
u32 g_wvNo401d;     // 401d refused (31) in a row
int wvSmLever(u32 node) {
  u8 d[8], nrc = 0;
  int r = wvTunAsk22(0x5E, 0xD5AD, d, sizeof d, &nrc, node, true);
  if (r < 1)
    return r == WV_UDS_REFUSED ? 30000 : 0;  // (a GWS without d5ad: nothing to show, again in 30 s)
  int v = r >= 2 ? d[1] : d[0];
  if (v == 7 || v == 8)
    g_wvLeverM = true;
  else if (v != 2)
    g_wvLeverM = false;
  wvSmSet(v == 2 || v == 7 || v == 8 ? (g_wvLeverM ? 2 : 1) : 0, 0x100 | v, -1);
  return v == 2 || v == 7 || v == 8 ? 200 : 500;
}
int wvSmEgs(u32 node) {
  u8 d[8], nrc = 0;
  int r = wvTunAsk22(0x18, 0x401D, d, sizeof d, &nrc, node, true);
  if (r == WV_UDS_REFUSED && nrc == 0x31) {
    if (++g_wvNo401d >= 3) {
      g_wvSmLever = true;
      if (g_log)
        g_log("CarPlayMenu: HUD: wide view: S/M: EGS 401d refused (31) three times: from the lever (GWS d5ad: 02 S, 07 / 08 M)");
      return wvSmLever(node);
    }
    return 500;
  }
  if (r < 1)
    return 0;
  g_wvNo401d = 0;
  int gate = d[0];
  if (gate == 0xC0) {
    wvSmSet(2, gate, -1);
  } else if (gate == 0x80) {
    int r2 = wvTunAsk22(0x18, 0x4025, d, sizeof d, &nrc, node, true);
    if (r2 < 1)
      return 0;
    wvSmSet(d[0] == 0x02 ? 1 : 2, gate, d[0]);
  } else {
    wvSmSet(0, gate, -1);
  }
  return 500;
}
bool wvSmOff() {  // the menu's gear switched off both with and without a route (beta.64), read every 5 s
  static u32 s_ms;
  static bool s_off;
  u32 now = nowMs();
  if (!s_ms || now - s_ms >= 5000u) {
    s_ms = now | 1u;
    int f = open(kWvGearOff, 0), f2 = open(kWvGearOffFree, 0);
    s_off = f >= 0 && f2 >= 0;
    if (f >= 0)
      close(f);
    if (f2 >= 0)
      close(f2);
  }
  return s_off;
}
void *wvSmThread(void *) {  // the S / M and the steering wheel heating, through the tunnel (its node: the registry's 06.f0)
  u32 fails = 0, wheelMs = 0;
  int period = 500;
  bool said = false;
  for (;;) {
    for (int left = period; left > 0; left -= 500)  // (usleep under a second at a time: POSIX allows no more)
      usleep((u32)(left < 500 ? left : 500) * 1000u);
    period = 500;
    u32 now = nowMs();
    u32 node = wvRegHost(0x06F0);
    if (!node)
      node = g_wvTunNode;
    if (node && (!wheelMs || now - wheelMs >= 2000u)) {  // the steering wheel heating every 2 s (any gear)
      wheelMs = now | 1u;
      wvWheelAsk(node);
    }
    u32 g = g_wvGear;
    if (wvSmOff() || !node || g < 4 || g > 14) {  // a forward gear only
      g_wvLeverM = false;
      if (g_wvSm)
        wvSmSet(0, -1, -1);
      continue;
    }
    if (!said && g_log) {
      said = true;
      char m[120];
      snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: S/M: asked through the MOST tunnel (06.f0 at %04x)", node);
      g_log(m);
    }
    int p = g_wvSmLever ? wvSmLever(node) : wvSmEgs(node);
    if (p) {
      fails = 0;
      period = p;
    } else if (++fails >= 6) {  // nothing answered six times: the last S / M has gone stale (10 s, wvDriveWrite); again in 30 s
      fails = 0;
      if (g_log && g_wvSmLogN++ < 80)
        g_log("CarPlayMenu: HUD: wide view: S/M: no answer through the tunnel: again in 30 s");
      if (g_wvSm)
        wvSmSet(0, -1, -1);
      period = 30000;
    }
  }
  return 0;
}
void wvSmStart() {  // the MOST thread
  if (g_wvSmThread)
    return;
  g_wvSmThread = true;
  int t;
  if (pthread_create(&t, 0, wvSmThread, 0) != 0 && g_log)
    g_log("CarPlayMenu: HUD: wide view: S/M: thread failed");
}
// one 22 of an identifier: the data's length (into d, at most n), or WV_UDS_GONE (the connection), WV_UDS_REFUSED (its code in
// *nrc), WV_UDS_SILENT (no answer in 400 ms; 2 s after a 'pending'). fd WV_TUN_FD: through the MOST tunnel (beta.60)
int wvAsk22(int fd, u8 ecu, u16 did, u8 *d, u32 n, u8 *nrc) {
  if (fd == WV_TUN_FD)
    return wvTunAsk22(ecu, did, d, n, nrc);
  u8 rq[11] = { 0, 0, 0, 5, 0, 1, 0xf4, ecu, 0x22, (u8)(did >> 8), (u8)did };
  wvDiagRawLine("tx", 1, rq + 6, 5, false);
  if (g_wvNet.send(fd, rq, sizeof rq, 0) != (long)sizeof rq)
    return WV_UDS_GONE;
  u32 until = nowMs() + 400u;
  while ((int)(until - nowMs()) > 0) {
    u8 h[6], b[300];
    if (!wvRecvAll(fd, h, 6)) {
      wvDiagRawLine("rx", 0xffff, h, 0, false);  // (nothing in time)
      return WV_UDS_SILENT;
    }
    u32 len = (u32)h[0] << 24 | (u32)h[1] << 16 | (u32)h[2] << 8 | h[3], ctrl = (u32)(h[4] << 8 | h[5]);
    if (len > sizeof b || !wvRecvAll(fd, b, len))
      return WV_UDS_GONE;
    bool ours = ctrl == 1 && len >= 3 && b[0] == ecu && b[1] == 0xf4;
    bool answer = ours && len >= 5 && b[2] == 0x62 && b[3] == (u8)(did >> 8) && b[4] == (u8)did;
    wvDiagRawLine("rx", ctrl, b, len, answer);
    if (ctrl == 0x12) {  // the gateway's alive check
      static const u8 alive[8] = { 0, 0, 0, 2, 0, 0x13, 0, 0xf4 };
      g_wvNet.send(fd, alive, sizeof alive, 0);
      continue;
    }
    if (answer) {
      u32 k = len - 5 < n ? len - 5 : n;
      for (u32 i = 0; i < k; i++)
        d[i] = b[5 + i];
      return (int)k;
    }
    if (ours && b[2] == 0x7f && len >= 5 && b[3] == 0x22) {  // a refusal of a 22 (beta.53: not one of another service)
      if (b[4] == 0x78) {
        until = nowMs() + 2000u;  // pending
        continue;
      }
      *nrc = b[4];
      return WV_UDS_REFUSED;
    }
  }
  return WV_UDS_SILENT;
}
// the gateway: the lease (the gauge apps' lock) and one connection, given back every 2 s so others get their turn
struct WvDiagLink {
  int lease, fd;
  u32 heldMs;
  bool said;  // "connected" in the record once a run
  bool tun;   // beta.60: the gateway does not answer: through the head unit's MOST tunnel
};
void wvDiagDrop(WvDiagLink &l) {
  if (l.fd >= 0)
    close(l.fd);
  if (l.lease >= 0)
    close(l.lease);
  l.fd = l.lease = -1;
}
// true: connected; false: the lease is busy (*gone false) or the gateway does not answer (*gone true)
bool wvDiagLink(WvDiagLink &l, bool *gone) {
  *gone = false;
  if (l.tun)
    return true;
  if (l.fd >= 0 && nowMs() - l.heldMs <= kWvDiagHoldMs)
    return true;
  if (l.fd >= 0) {
    wvDiagDrop(l);
    usleep(60000);
  }
  l.lease = wvLease();
  if (l.lease < 0)
    return false;
  l.fd = wvConnect();
  if (l.fd < 0) {
    wvDiagDrop(l);
    *gone = true;
    return false;
  }
  l.heldMs = nowMs();
  if (!l.said) {
    l.said = true;
    u32 ip = g_wvGwIp ? g_wvGwIp : wvIp(g_wvGateway);
    char m[100];
    snprintf(m, sizeof m, "diag probe: gateway %u.%u.%u.%u:6801 connected", ip >> 24, ip >> 16 & 255, ip >> 8 & 255, ip & 255);
    wvDiagWrite(m);
  }
  return true;
}
// what was answered, read again in turn while watching
enum { kWvDiagMax = 256, kWvDiagVal = 24 };  // beta.62: 256 (12/18: the 160 were all taken)
struct WvDiagSeen {
  u8 ecu, len, val[kWvDiagVal];
  u16 did;
};
WvDiagSeen g_wvDg[kWvDiagMax];
u32 g_wvDgN;
void wvDiagKeep(u8 ecu, u16 did, const u8 *d, u32 n) {
  if (g_wvDgN >= kWvDiagMax || (ecu == 0x12 && did == 0xF40C))  // (the revs change all the time)
    return;
  WvDiagSeen &w = g_wvDg[g_wvDgN++];
  w.ecu = ecu, w.did = did, w.len = (u8)(n < kWvDiagVal ? n : kWvDiagVal);
  for (u32 j = 0; j < w.len; j++)
    w.val[j] = d[j];
}
bool wvDiagNamed(u8 ecu, u32 did) {  // a range's identifier that the list already asks by name
  for (u32 x = 0; x < sizeof kWvDids / sizeof kWvDids[0]; x++)
    if (kWvDids[x].what && kWvDids[x].ecu == ecu && kWvDids[x].from == did)
      return true;
  return false;
}
// the first round: the list (every frame in the record), then the ranges (answers only). A unit that never answers is left out after
// three tries. false: the gateway does not answer (stopped)
bool wvDiagFirstRound(WvDiagLink &l) {
  u32 asked = 0, answered = 0, refused = 0, silent = 0;
  u8 dead[256] = { 0 }, miss[256] = { 0 }, seen[256] = { 0 };
  for (u32 e = 0; e < sizeof kWvDids / sizeof kWvDids[0] && g_wvDiagOn; e++) {
    const WvDid &w = kWvDids[e];
    for (u32 did = w.from; did <= w.to && g_wvDiagOn && !dead[w.ecu];) {
      if (!w.what && wvDiagNamed(w.ecu, did)) {
        did++;
        continue;
      }
      bool gone;
      if (!wvDiagLink(l, &gone)) {
        if (gone) {
          if (g_wvTunNode) {  // beta.60
            l.tun = true;
            char t[160];
            snprintf(t, sizeof t, "diag probe: the diagnostic gateway does not answer (6801): through the MOST tunnel (06.f0 at node %04x)",
                     (u32)g_wvTunNode);
            wvDiagSay(t);
            continue;
          }
          wvDiagSay("diag probe: the diagnostic gateway does not answer (6801), and no MOST tunnel was found: stopped");
          return false;
        }
        usleep(200000);  // a gauge app has the gateway: its turn, then this identifier again
        continue;
      }
      u8 d[64], nrc = 0;
      char m[300], hx[200];
      g_wvDiagRaw = w.what != 0;
      int r = wvAsk22(l.tun ? (int)WV_TUN_FD : l.fd, w.ecu, (u16)did, d, sizeof d, &nrc);
      g_wvDiagRaw = false;
      asked++;
      if (r >= 0) {
        answered++, seen[w.ecu] = 1;
        wvHex(hx, sizeof hx, d, (u32)r);
        snprintf(m, sizeof m, "ecu %02x %04x: %s%s%s", w.ecu, did, hx, w.what ? " | " : "", w.what ? w.what : "");
        wvDiagWrite(m);
        wvDiagKeep(w.ecu, (u16)did, d, (u32)r);
      } else if (r == WV_UDS_REFUSED) {
        refused++, seen[w.ecu] = 1;
        if (w.what) {
          snprintf(m, sizeof m, "ecu %02x %04x: refused %02x | %s", w.ecu, did, nrc, w.what);
          wvDiagWrite(m);
        }
      } else {  // silent or the connection gone: a new connection for the next one
        silent++;
        if (w.what) {
          snprintf(m, sizeof m, "ecu %02x %04x: no answer | %s", w.ecu, did, w.what);
          wvDiagWrite(m);
        }
        if (!seen[w.ecu] && ++miss[w.ecu] >= 3) {
          dead[w.ecu] = 1;
          snprintf(m, sizeof m, "ecu %02x: no answer three times: left out", w.ecu);
          wvDiagWrite(m);
        }
        wvDiagDrop(l);
        usleep(100000);
      }
      did++;
      usleep(5000);
    }
  }
  char m[200];
  snprintf(m, sizeof m, "diag probe: first round done: %u asked, %u answered, %u refused, %u silent; %u to watch (changes logged)", asked,
           answered, refused, silent, g_wvDgN);
  wvDiagSay(m);
  return true;
}
// then the answered ones again in turn, every change in the record (15 min or 3000 changes at most)
void wvMpRound();  // beta.59: the cluster's MOST functions (below, after the cluster selection)
void wvMpStep();
// beta.62: the gear and the steering wheel heating fast (the user 12/18: a tap of the paddle or the lever is short): these, when they
// answered, asked twice between two of the others (each about every 0.5 s), their changes marked "(fast)"
static const struct { u8 ecu; u16 did; } kWvDiagFast[] = {
  { 0x18, 0x401D }, { 0x18, 0x4025 }, { 0x18, 0x403B }, { 0x5E, 0xD5AD }, { 0x40, 0xDA24 }, { 0x40, 0xD074 }, { 0x40, 0xD073 },
  // beta.66 (car 12/18 22:30, no paddles): 4030 out (a busy measured value on that EGS); the S/M candidates of that EGS in
  { 0x18, 0x4006 }, { 0x18, 0x40C0 }, { 0x18, 0x40C1 }, { 0x18, 0x40FA },
};
void wvDiagWatch(WvDiagLink &l) {
  u32 start = nowMs(), changes = 0, i = 0, turn = 0, fi = 0;
  u32 fast[12], fn = 0;
  for (u32 x = 0; x < g_wvDgN && fn < 12; x++)
    for (u32 k = 0; k < sizeof kWvDiagFast / sizeof kWvDiagFast[0]; k++)
      if (g_wvDg[x].ecu == kWvDiagFast[k].ecu && g_wvDg[x].did == kWvDiagFast[k].did)
        fast[fn++] = x;
  {
    char m[120];
    snprintf(m, sizeof m, "diag probe: the gear and the steering wheel heating fast: %u of them, each about every 0.5 s", fn);
    wvDiagWrite(m);
  }
  g_wvDiagWatching = true;
  while (g_wvDiagOn && g_wvDgN && nowMs() - start < kWvDiagWatchMs && changes < kWvDiagChangesMax) {
    bool gone;
    if (!wvDiagLink(l, &gone)) {
      usleep(gone ? 1000000 : 200000);
      continue;
    }
    if (++turn >= 3)  // (no %: the unit's libc has no division helper)
      turn = 0;
    bool isFast = fn && turn != 2;
    if (i >= g_wvDgN)
      i = 0;
    if (fi >= fn)
      fi = 0;
    WvDiagSeen &w = isFast ? g_wvDg[fast[fi++]] : g_wvDg[i++];
    u8 d[64], nrc = 0;
    int r = wvAsk22(l.tun ? (int)WV_TUN_FD : l.fd, w.ecu, w.did, d, sizeof d, &nrc);
    if (r >= 0) {
      u32 k = (u32)(r < kWvDiagVal ? r : kWvDiagVal);
      bool same = k == w.len;
      for (u32 j = 0; same && j < k; j++)
        same = d[j] == w.val[j];
      if (!same) {
        char m[300], was[100], now[100];
        wvHex(was, sizeof was, w.val, w.len);
        wvHex(now, sizeof now, d, k);
        snprintf(m, sizeof m, "change ecu %02x %04x: %s-> %s%s", w.ecu, w.did, was, now, isFast ? " (fast)" : "");
        wvDiagWrite(m);
        changes++;
        w.len = (u8)k;
        for (u32 j = 0; j < k; j++)
          w.val[j] = d[j];
      }
    } else if (r != WV_UDS_REFUSED) {
      wvDiagDrop(l);
      usleep(100000);
      continue;
    }
    if (isFast) {
      usleep(5000);
      continue;
    }
    wvMpStep();  // beta.59: the cluster's functions in turn too
    usleep(40000);
  }
  g_wvDiagWatching = false;
}
void wvMpWatch() {  // beta.59: the gateway out (or nothing it answered): the cluster's functions alone, 15 min
  u32 start = nowMs();
  while (g_wvDiagOn && nowMs() - start < kWvDiagWatchMs) {
    wvMpStep();
    usleep(150000);
  }
}
void *wvDiagThread(void *) {
  for (;;) {
    while (!g_wvDiagOn)
      usleep(500000);
    g_wvDiagRawN = 0, g_wvDgN = 0;
    wvDiagWrite("diag probe: on (UDS 22 only, read only)", true);
    g_wvDiagRuns++;
    if (g_log)
      g_log("CarPlayMenu: HUD: diag probe: on (/dev/shmem/carplaymenu-diag.log)");
    wvMpRound();  // beta.59: the cluster's MOST functions first (Get only)
    bool watched = false;
    if (!wvNetLoad())
      wvDiagSay("diag probe: no socket calls in the HMI: nothing asked");
    else if (g_wvDiagOn) {
      WvDiagLink l = { -1, -1, 0, false, false };
      if (wvDiagFirstRound(l) && g_wvDiagOn && g_wvDgN) {
        wvDiagWatch(l);
        watched = true;
      }
      wvDiagDrop(l);
    }
    if (!watched && g_wvDiagOn)
      wvMpWatch();
    if (g_wvDiagOn)
      wvDiagWrite("diag probe: watching done (15 min): untick the row and tick it again for more");
    while (g_wvDiagOn)  // until the row is unticked (a new tick: a new run)
      usleep(500000);
    wvDiagWrite("diag probe: off");
  }
  return 0;
}
// the menu's switch, every 2 s (the MOST thread). beta.53: a switch left from before this start (the app gone without untick-
// ing it, or the unit switched off while it ran) is removed once, so the probe never holds the gateway by itself after a restart
void wvBdcTick();  // 1.0.11, below
void wvDiagTick() {
  wvBdcTick();
  u32 now = nowMs();
  if (g_wvDiagChkMs && now - g_wvDiagChkMs < 2000u)
    return;
  bool first = !g_wvDiagChkMs;
  g_wvDiagChkMs = now | 1u;
  if (first && unlink(kWvDiagSwitch) == 0 && g_log)
    g_log("CarPlayMenu: HUD: diag probe: its switch was left from before this start: removed (tick the row again for a run)");
  int f = open(kWvDiagSwitch, 0);
  bool on = f >= 0;
  if (f >= 0)
    close(f);
  g_wvDiagOn = on;
  if (on && !g_wvDiagThread) {
    g_wvDiagThread = true;
    int t;
    if (pthread_create(&t, 0, wvDiagThread, 0) != 0 && g_log)
      g_log("CarPlayMenu: HUD: diag probe: thread failed");
  }
}
// beta.32: the MINI digital cluster's KombiSelection (E0/00 702, u16 big-endian), the iDrive 계기판 ticks as bits (car 12/17, ticking
// them off and on: 0800 0010 0020 0004 0008 0080 the six items, 0400 내비게이션). The service's old Set 0400 (beta.30 and before)
// left every other bit off, also ones the menu does not show; the factory SLI went from the cluster. Menu row kombi_hidden: those
// bits (0001 0002 0040 0100 0200) on, unticked off again; the cluster's answer shows which it keeps.
bool wvMostSet(u16 dst, u8 fb, u8 inst, u16 fkt, const u8 *d, u32 n);  // after sendIn (patch20.py)
volatile u32 g_wvKsel, g_wvKselSrc;  // the last KombiSelection and its sender (0: not seen)
void wvKselSeen(u32 src, const u8 *d, u32 n) {
  if (n < 2)
    return;
  u32 v = ((u32)d[0] << 8) | d[1];
  if (g_log && (!g_wvKselSrc || v != g_wvKsel)) {
    char m[120];
    snprintf(m, sizeof m, "CarPlayMenu: HUD: cluster selection (E0/00 702 from %04x): %04x", src, v);
    g_log(m);
  }
  g_wvKsel = v, g_wvKselSrc = src;
}
// beta.35 (car 12/17: hidden items on, Set 0400 -> 0743, the cluster kept 0543, without 0200, and the factory SLI came back): its
// own row, ticked by default. beta.36 (car video 12/17: 0002 alone brought nothing, and clearing 0002 with the hidden items on left
// the SLI up, so it is 0001, 0040 or 0100): 0040, driver assistance by the user's bit table (the file kombi_sli_off absent): while ticked the bit is
// put back whenever the cluster's selection comes without it (3 tries a value: a cluster that will not keep it is left alone).
// The hidden items' row (the test): ticked sets its bits, unticked clears them; the state at the start is not a press.
struct WvKselRow {
  const char *file, *what;
  u32 bits;
  bool inverted;  // the file means unticked
  int last;
  u32 tries, triedFor;  // 1.0.5: per row (the put-back tries for one value of the cluster's selection)
};
// beta.49 (car 12/18: the menu row off cleared 0040 and the SLI went, on set it and it came back): the SLI row alone, the test row gone
// 1.0.5 (the user 12/19: a car that ran beta.30 or before lost 현재 연비 from the cluster and from the iDrive 계기판 menu, as it lost the
// SLI): the other hidden bits the cluster keeps (12/17: Set 0743 came back 0543 -> 0001 0002 0100, 0200 dropped) on their own row,
// ticked by default, put back the same way, so the items the old Set 0400 wiped come back on every such car
WvKselRow g_wvKselRows[2] = {
  { "/var/opt/hmi/data/rw/carplaymenu/kombi_sli_off", "speed limit (SLI)", 0x0040, true, -1, 0, 0xffffffffu },
  { "/var/opt/hmi/data/rw/carplaymenu/kombi_more_off", "hidden items (current consumption ...)", 0x0103, true, -1, 0, 0xffffffffu },
};
void wvKselTick() {
  static u32 ms;
  u32 now = nowMs();
  if (ms && now - ms < 1000u)
    return;
  ms = now | 1u;
  if (!g_wvKselSrc) {  // beta.33 (car 12/17: the cluster sends its selection only on a change, so none came and nothing was set):
    // ask it, the cluster's terminal 0101 (the service's KombiSelection goes there too), every 5 s, 6 times
    static u32 getMs, gets;
    if (gets < 6 && (!getMs || now - getMs >= 5000u)) {
      getMs = now | 1u;
      bool ok = wvMostGet(0x0101, 0xe0, 0, 0x702);
      if (g_log && !gets++)
        g_log(ok ? "CarPlayMenu: HUD: cluster selection: asked (E0/00 702 Get to 0101)" : "CarPlayMenu: HUD: cluster selection: Get not sent");
    }
  }
  for (u32 r = 0; r < 2; r++) {
    WvKselRow &k = g_wvKselRows[r];
    int f = open(k.file, 0);
    int on = (f >= 0) != k.inverted;
    if (f >= 0)
      close(f);
    if (!g_wvKselSrc) {  // nothing to change before the cluster has answered
      if (k.last < 0)
        k.last = on;
      continue;
    }
    bool press = k.last >= 0 && on != k.last;
    bool keep = false;
    if (k.inverted && on && (g_wvKsel & k.bits) != k.bits) {  // ticked, the cluster without the bit: put it back
      if (k.triedFor != g_wvKsel)
        k.triedFor = g_wvKsel, k.tries = 0;
      keep = k.tries++ < 3;
    }
    if (k.last < 0)
      k.last = on;
    if (!press && !keep)
      continue;
    k.last = on;
    u32 v = on ? (g_wvKsel | k.bits) : (g_wvKsel & ~k.bits);
    if (v == g_wvKsel)
      continue;
    u8 d[2] = { (u8)(v >> 8), (u8)v };
    bool ok = wvMostSet((u16)g_wvKselSrc, 0xe0, 0, 0x702, d, 2);
    if (g_log) {
      char m[160];
      snprintf(m, sizeof m, "CarPlayMenu: HUD: cluster selection: %s %s: Set %04x -> %04x (%s)", k.what, on ? "on" : "off", g_wvKsel, v,
               ok ? "sent" : "not sent");
      g_log(m);
    }
    if (ok)
      g_wvKsel = v;  // the next row's change starts from this (the cluster's answer corrects it)
  }
}
// beta.59 (the user 12/18: the steering wheel heating and the gear's S / M show on the cluster): the cluster is a MOST node (its
// selection E0/00 702 comes from it); what it offers there is asked, read only: its NetBlock's FBlock list (01/00 000) and the
// functions of its FBlocks E0/00, E0/01 and 82/00 by Get (200-2FF, 400-7FF, C00-CFF), every answer in the probe's record
// ("most <node> <fb.inst> <fkt>: <hex>"), then the answered ones asked again in turn and every change written ("change most ..."),
// so a press of the heating or a move of the lever shows which one it is (when the cluster has it on MOST at all)
struct WvMp {
  u8 fb, inst, len, changes;
  u16 fkt, node;  // beta.60: the node too (the vehicle data's and FBlock C0's functions besides the cluster's)
  u8 val[24];
};
enum { kWvMpMax = 240 };
WvMp g_wvMp[kWvMpMax];
volatile u32 g_wvMpN, g_wvMpAt;
volatile bool g_wvMpOn;
u32 wvMpNode() { return g_wvKselSrc ? g_wvKselSrc : 0x0101; }
// beta.60: functions the HMI's own firmware names (NBTFoundry/manager docs/most-functions.tsv, its proxy list: names only):
// 05/00 228 GearBox, 229 DrivingCondition, 22C ReverseGear, 626 DrivingCondition2, CC2 GearIndicator, C73 (the driving mode),
// C0 D09 GearboxProgramDisplay (in its CANDevices FBlock C0): asked of the node that has them, watched like the cluster's
static const u16 kWvMpVeh[] = { 0x228, 0x229, 0x22C, 0x626, 0xCC2, 0xC73 };
bool wvMpExtra(u8 fb, u16 fkt) {
  if (fb == 0xC0)
    return fkt == 0xD09;
  if (fb != 0x05)
    return false;
  for (u32 i = 0; i < sizeof kWvMpVeh / sizeof kWvMpVeh[0]; i++)
    if (kWvMpVeh[i] == fkt)
      return true;
  return false;
}
// beta.67: the MOST map of beta.60 (01/00 000 of every node address) is gone: no node answered it on either car (12/18), the registry
// below lists them all
volatile u32 g_wvVehNode, g_wvC0Node, g_wvC0Inst;
// beta.61: the MOST registry as the HMI's DSYSMOSTServer hands it to every client (hud.h's registry attribute): device + FBlock.inst,
// kept here (up to 160 entries, the newest per key); the probe lists it and takes 06.f0's device as the tunnel's
u16 g_wvRegDev[160], g_wvRegKey[160];
volatile u32 g_wvRegN;
void wvRegSeen(u16 dev, u16 key) {  // the MOST thread
  for (u32 i = 0; i < g_wvRegN; i++)
    if (g_wvRegKey[i] == key) {
      g_wvRegDev[i] = dev;
      return;
    }
  if (g_wvRegN < 160)
    g_wvRegDev[g_wvRegN] = dev, g_wvRegKey[g_wvRegN] = key, g_wvRegN = g_wvRegN + 1;
}
u32 wvRegHost(u16 key) {
  for (u32 i = 0; i < g_wvRegN; i++)
    if (g_wvRegKey[i] == key)
      return g_wvRegDev[i];
  return 0;
}
// beta.61: every node heard while the probe is on (12/18: the map's 01/00 000 got no answer at all, the vehicle data is at 5000)
volatile u32 g_wvHeardN;
u16 g_wvHeard[32];
void wvHeard(u32 src) {
  for (u32 i = 0; i < g_wvHeardN; i++)
    if (g_wvHeard[i] == src)
      return;
  if (g_wvHeardN < 32)
    g_wvHeard[g_wvHeardN] = (u16)src, g_wvHeardN = g_wvHeardN + 1;
}
void wvDiagMost(u32 src, u8 fb, u8 inst, u16 fkt, u8 op, const u8 *d, u32 n) {  // the MOST thread, every message
  if (g_wvDiagOn)
    wvHeard(src);
  if (fb == 0x06 && inst == 0xF0 && fkt == 0x050 && op != 0) {  // beta.60: the tunnel's reports (beta.62: the gear's too)
    wvTunSeen(src, op, d, n);
    return;
  }
  bool extra = wvMpExtra(fb, fkt);
  if (!g_wvMpOn || !g_wvDiagOn || (src != wvMpNode() && !extra) || (op != 0xC && op != 0xF))
    return;
  char m[300], hx[200];
  wvHex(hx, sizeof hx, d, n);
  if (op == 0xF) {  // an error: only for the lists (which FBlocks, which functions)
    if (fkt == 0 || fb == 0x01 || extra) {
      snprintf(m, sizeof m, "most %04x %02x.%02x %03x: error %s", src, fb, inst, fkt, hx);
      wvDiagWrite(m);
    }
    return;
  }
  u32 k = n < 24 ? n : 24;
  for (u32 i = 0; i < g_wvMpN; i++) {
    WvMp &w = g_wvMp[i];
    if (w.fb != fb || w.inst != inst || w.fkt != fkt || w.node != src)
      continue;
    bool same = w.len == k;
    for (u32 j = 0; same && j < k; j++)
      same = w.val[j] == d[j];
    if (same)
      return;
    if (w.changes < 30) {  // a busy one (a clock, a counter): quiet after 30
      char was[100];
      wvHex(was, sizeof was, w.val, w.len);
      snprintf(m, sizeof m, "change most %04x %02x.%02x %03x: %s-> %s%s", src, fb, inst, fkt, was, hx, ++w.changes == 30 ? " (busy: quiet now)" : "");
      wvDiagWrite(m);
    }
    w.len = (u8)k;
    for (u32 j = 0; j < k; j++)
      w.val[j] = d[j];
    return;
  }
  snprintf(m, sizeof m, "most %04x %02x.%02x %03x: %s", src, fb, inst, fkt, hx);
  wvDiagWrite(m);
  if (g_wvMpN < kWvMpMax && fkt != 0 && fb != 0x01) {
    WvMp &w = g_wvMp[g_wvMpN];
    w.fb = fb, w.inst = inst, w.fkt = fkt, w.node = (u16)src, w.len = (u8)k, w.changes = 0;
    for (u32 j = 0; j < k; j++)
      w.val[j] = d[j];
    g_wvMpN = g_wvMpN + 1;
  }
}
// beta.61: no node named 06.f0 in the map (12/18: no node answers 01/00 000 here): ask the tunnel itself on the likely nodes — the vehicle
// data's (5000 on that car), the cluster's, 1002 (NBTFoundry's G31), then every node heard — for the BDC's VIN (40 22 f190); the first
// node whose 06.f0 answers (an answer, or a refusal 7f 31 / 7f 22) is the tunnel
void wvTunFind() {
  u32 cand[40], cn = 0;
  u32 first[5] = { g_wvVehSrc, g_self, g_amHost, g_wvKselSrc, 0x1002 };
  for (u32 i = 0; i < 5 + g_wvHeardN && cn < 40; i++) {
    u32 c = i < 5 ? first[i] : g_wvHeard[i - 5];
    bool dup = !c;
    for (u32 k = 0; k < cn && !dup; k++)
      dup = cand[k] == c;
    if (!dup)
      cand[cn++] = c;
  }
  bool raw = g_wvDiagRaw;
  g_wvDiagRaw = true;
  for (u32 k = 0; k < cn && g_wvDiagOn; k++) {
    g_wvTunNode = cand[k];
    u8 d[32], nrc = 0;
    int r = wvTunAsk22(0x40, 0xF190, d, sizeof d, &nrc);
    char m[160];
    snprintf(m, sizeof m, "diag probe: tunnel on node %04x? %s", cand[k],
             r >= 0 ? "yes (the VIN)" : r == WV_UDS_REFUSED ? "yes (refused)" : r == WV_UDS_SILENT ? "no answer" : "not sent");
    wvDiagWrite(m);
    if (r >= 0 || r == WV_UDS_REFUSED) {
      snprintf(m, sizeof m, "diag probe: the MOST tunnel is at node %04x", cand[k]);
      wvDiagSay(m);
      g_wvDiagRaw = raw;
      return;
    }
  }
  g_wvTunNode = 0;
  g_wvDiagRaw = raw;
  wvDiagSay("diag probe: no node answers the MOST tunnel (06.f0)");
}
// 1.0.11 (the user 12/20, the ambient light): 'BDC 코딩 읽기' — the installer app's BDC read cannot reach the gateway from a phone or a
// laptop on this MINI (its HSFZ 6801 is not on the network the app sees), so it asks the head unit, as the A/C and the gear were read
// (12/18): through the MOST diagnosis tunnel (06.f0 050, routine 0F0B), UDS 22 only, nothing written. The app writes the switch
// /var/opt/hmi/data/rw/carplaymenu/bdc_read (its content: the ranges, e.g. "40 3000 3fff"; empty: the default list below), waits for
// "bdc read: done" in /dev/shmem/carplaymenu-bdc.log and takes the file. The switch is removed at the end (and at a start).
const char *const kWvBdcSwitch = "/var/opt/hmi/data/rw/carplaymenu/bdc_read";
const char *const kWvBdcFile = "/dev/shmem/carplaymenu-bdc.log";
volatile bool g_wvBdcThread;
u32 g_wvBdcChkMs;
int g_wvBdcFd = -1;
void wvBdcLine(const char *m) {
  if (g_wvBdcFd >= 0) {
    char b[1300];
    int k = snprintf(b, sizeof b, "%s\n", m);
    if (k > 0)
      write(g_wvBdcFd, b, (u32)k < sizeof b ? (u32)k : (u32)sizeof b - 1);
  }
}
struct WvBdcRange { u8 ecu; u16 from, to; };
static const WvBdcRange kWvBdcDefault[] = {
  { 0x40, 0xF190, 0xF190 }, { 0x40, 0xF150, 0xF150 }, { 0x40, 0xF18C, 0xF18C }, { 0x40, 0xF100, 0xF101 },
  { 0x40, 0x3000, 0x3FFF },   // BDC coding (the ambient colour table, by the BMW coding layout)
  { 0x40, 0xD000, 0xDFFF },   // BDC states (the colour in use?)
  { 0x63, 0xF190, 0xF190 }, { 0x63, 0xF150, 0xF150 },
  { 0x63, 0x3000, 0x3FFF },   // the head unit's coding (menu / mode links)
};
void *wvBdcThread(void *) {
#if defined(__arm__)
  g_wvBdcFd = open(kWvBdcFile, 0x301, 0644);  // QNX: O_WRONLY | O_CREAT | O_TRUNC
#else
  g_wvBdcFd = open(kWvBdcFile, 0x241, 0644);
#endif
  WvBdcRange rs[16];
  u32 rn = 0;
  int sf = open(kWvBdcSwitch, 0);
  if (sf >= 0) {  // the app's own ranges: "<ecu> <from> <to>" per line, hex
    char b[512];
    int k = (int)read(sf, b, sizeof b - 1);
    close(sf);
    b[k > 0 ? k : 0] = 0;
    for (char *p = b; *p && rn < 16;) {
      unsigned v[3], got = 0;
      for (char *q = p; got < 3 && *q && *q != '\n';) {
        while (*q == ' ' || *q == '\t')
          q++;
        unsigned x = 0, digits = 0;
        for (;; q++, digits++) {
          char c = *q;
          int h = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
          if (h < 0)
            break;
          x = x << 4 | (unsigned)h;
        }
        if (!digits)
          break;
        v[got++] = x;
      }
      unsigned e = v[0], f = v[1], t = v[2];
      if (got == 3 && e <= 0xff && f <= t && t <= 0xffff)
        rs[rn].ecu = (u8)e, rs[rn].from = (u16)f, rs[rn].to = (u16)t, rn++;
      while (*p && *p != '\n')
        p++;
      while (*p == '\n' || *p == '\r')
        p++;
    }
  }
  if (!rn)
    for (u32 i = 0; i < sizeof kWvBdcDefault / sizeof kWvBdcDefault[0]; i++)
      rs[rn++] = kWvBdcDefault[i];
  wvBdcLine("bdc read: start (MOST tunnel, UDS 22 only, read only)");
  u32 node = wvRegHost(0x06F0);
  if (!node) {  // not in the registry (yet): the nodes heard, as the probe finds it
    u32 cand[8] = { g_wvVehSrc, g_self, g_amHost, g_wvKselSrc, 0x1002, 0x5000, 0x202d, 0x1016 };
    for (u32 k = 0; k < 8 && !node; k++) {
      u8 d[32], nrc = 0;
      if (!cand[k])
        continue;
      int r = wvTunAsk22(0x40, 0xF190, d, sizeof d, &nrc, cand[k], true);
      if (r >= 0 || r == WV_UDS_REFUSED)
        node = cand[k];
    }
  }
  char m[1200];
  if (!node) {
    wvBdcLine("bdc read: no node answers the MOST tunnel (06.f0)");
  } else {
    snprintf(m, sizeof m, "bdc read: tunnel node %04x", node);
    wvBdcLine(m);
    u32 asked = 0, answered = 0, t0 = nowMs();
    for (u32 i = 0; i < rn; i++) {
      snprintf(m, sizeof m, "range %02x %04x-%04x", rs[i].ecu, rs[i].from, rs[i].to);
      wvBdcLine(m);
      u32 silent = 0;
      for (u32 did = rs[i].from; did <= rs[i].to; did++) {
        static u8 d[512];
        u8 nrc = 0;
        int r = wvTunAsk22(rs[i].ecu, (u16)did, d, sizeof d, &nrc, node, true);
        asked++;
        if (r >= 0) {
          answered++, silent = 0;
          char hx[1100];
          wvHex(hx, sizeof hx, d, (u32)r);
          snprintf(m, sizeof m, "%02x %04x (%d): %s", rs[i].ecu, did, r, hx);
          wvBdcLine(m);
        } else if (r == WV_UDS_REFUSED) {
          silent = 0;
          if (nrc != 0x31) {  // 31 = no such identifier (most of a range): not logged
            snprintf(m, sizeof m, "%02x %04x refused %02x", rs[i].ecu, did, nrc);
            wvBdcLine(m);
          }
        } else if (r == WV_UDS_SILENT) {
          if (++silent >= 12) {  // the unit does not answer: the rest of this range is skipped
            snprintf(m, sizeof m, "%02x silent from %04x: rest of the range skipped", rs[i].ecu, did - 11);
            wvBdcLine(m);
            break;
          }
        } else {
          wvBdcLine("bdc read: the tunnel is gone");
          i = rn;
          break;
        }
        if ((asked & 255) == 0) {
          snprintf(m, sizeof m, "… %u asked, %u answered, %u s", asked, answered, (nowMs() - t0) / 1000);
          wvBdcLine(m);
        }
      }
    }
    snprintf(m, sizeof m, "bdc read: %u asked, %u answered, %u s", asked, answered, (nowMs() - t0) / 1000);
    wvBdcLine(m);
  }
  wvBdcLine("bdc read: done");
  if (g_wvBdcFd >= 0)
    close(g_wvBdcFd);
  g_wvBdcFd = -1;
  unlink(kWvBdcSwitch);
  if (g_log)
    g_log("CarPlayMenu: HUD: bdc read: done (/dev/shmem/carplaymenu-bdc.log)");
  g_wvBdcThread = false;
  return 0;
}
void wvBdcTick() {  // every 2 s (the MOST thread, from wvDiagTick)
  u32 now = nowMs();
  if (g_wvBdcChkMs && now - g_wvBdcChkMs < 2000u)
    return;
  bool first = !g_wvBdcChkMs;
  g_wvBdcChkMs = now | 1u;
  if (first) {
    unlink(kWvBdcSwitch);  // left from before this start
    return;
  }
  if (g_wvBdcThread)
    return;
  int sw = open(kWvBdcSwitch, 0);
  if (sw < 0)
    return;
  close(sw);
  g_wvBdcThread = true;
  int t;
  if (pthread_create(&t, 0, wvBdcThread, 0) != 0) {
    g_wvBdcThread = false;
    unlink(kWvBdcSwitch);
  }
}
u32 wvRegFb(u8 fb, u8 *inst) {  // beta.67: the first device the registry has FBlock fb at (any instance)
  for (u32 i = 0; i < g_wvRegN; i++)
    if ((g_wvRegKey[i] >> 8) == fb) {
      if (inst)
        *inst = (u8)g_wvRegKey[i];
      return g_wvRegDev[i];
    }
  return 0;
}
void wvMpMap() {  // beta.60, the probe's thread: the registry (beta.67: no more 01/00 000 sweep), then the named vehicle functions
  g_wvTunNode = 0, g_wvTunHeard = 0;
  char m[200];
  {  // beta.61: the registry, a line per device: "registry <device>: fb.inst ..."
    u32 nreg = g_wvRegN;
    bool done[160] = {};
    for (u32 i = 0; i < nreg; i++) {
      if (done[i])
        continue;
      char h[400];
      u32 j = (u32)snprintf(h, sizeof h, "registry %04x:", (u32)g_wvRegDev[i]);
      for (u32 k = i; k < nreg && j + 8 < sizeof h; k++)
        if (!done[k] && g_wvRegDev[k] == g_wvRegDev[i])
          done[k] = true, j += (u32)snprintf(h + j, sizeof h - j, " %02x.%02x", g_wvRegKey[k] >> 8, g_wvRegKey[k] & 0xff);
      wvDiagWrite(h);
    }
    u8 c0 = 0;
    g_wvTunNode = wvRegHost(0x06F0), g_wvVehNode = wvRegHost(0x0500), g_wvC0Node = wvRegFb(0xC0, &c0), g_wvC0Inst = c0;
    snprintf(m, sizeof m, "diag probe: the registry: %u entries; 06.f0 (the diagnosis tunnel) %s%04x; vehicle data 05.00 at %04x; c0 at %04x",
             nreg, g_wvTunNode ? "at " : "not listed ", (u32)g_wvTunNode, (u32)g_wvVehNode, (u32)g_wvC0Node);
    wvDiagSay(m);
  }
  {  // beta.61: the nodes heard so far
    char h[300];
    u32 j = (u32)snprintf(h, sizeof h, "diag probe: nodes heard:");
    for (u32 i = 0; i < g_wvHeardN && j + 6 < sizeof h; i++)
      j += (u32)snprintf(h + j, sizeof h - j, " %04x", (u32)g_wvHeard[i]);
    wvDiagWrite(h);
  }
  if (!g_wvTunNode)
    wvTunFind();
  u32 veh = g_wvVehNode ? g_wvVehNode : g_wvVehSrc;
  for (u32 i = 0; veh && i < sizeof kWvMpVeh / sizeof kWvMpVeh[0] && g_wvDiagOn; i++) {
    wvMostGet((u16)veh, 0x05, 0, kWvMpVeh[i]);
    usleep(30000);
  }
  if (g_wvC0Node) {
    wvMostGet((u16)g_wvC0Node, 0xC0, (u8)g_wvC0Inst, 0x000);  // its function list
    usleep(30000);
    wvMostGet((u16)g_wvC0Node, 0xC0, (u8)g_wvC0Inst, 0xD09);
  }
  usleep(300000);
}
void wvMpRound() {  // the probe's thread
  g_wvMpN = 0, g_wvMpAt = 0;
  g_wvMpOn = true;
  wvMpMap();  // beta.60
  u16 node = (u16)wvMpNode();
  char m[160];
  snprintf(m, sizeof m, "diag probe: the cluster's MOST functions (node %04x%s), Get only", node, g_wvKselSrc ? "" : ", not seen yet: 0101");
  wvDiagWrite(m);
  wvMostGet(node, 0x01, 0, 0x000);  // NetBlock FBlockIDs
  usleep(300000);
  // E0/00 and E0/01 by range; the HUD terminal 82/00 (pictures) only its function list
  static const u8 kFbs[3][2] = { { 0xe0, 0 }, { 0xe0, 1 }, { 0x82, 0 } };
  static const u16 kRanges[3][2] = { { 0x200, 0x2ff }, { 0x400, 0x7ff }, { 0xc00, 0xcff } };
  u32 asked = 0;
  for (u32 b = 0; b < 3 && g_wvDiagOn; b++) {
    wvMostGet(node, kFbs[b][0], kFbs[b][1], 0x000);  // FktIDs
    usleep(100000);
    for (u32 r = 0; r < 3 && g_wvDiagOn && kFbs[b][0] == 0xe0; r++)
      for (u32 f = kRanges[r][0]; f <= kRanges[r][1] && g_wvDiagOn && !(kFbs[b][1] == 1 && r == 0); f++) {
        wvMostGet(node, kFbs[b][0], kFbs[b][1], (u16)f);
        asked++;
        usleep(12000);
      }
  }
  usleep(500000);
  snprintf(m, sizeof m, "diag probe: the cluster's MOST functions: %u asked, %u answered (changes logged from now)", asked, (u32)g_wvMpN);
  wvDiagSay(m);
}
void wvMpStep() {  // one answered function asked again (its answer: wvDiagMost)
  if (!g_wvMpN)
    return;
  if (g_wvMpAt >= g_wvMpN)
    g_wvMpAt = 0;
  WvMp &w = g_wvMp[g_wvMpAt];
  g_wvMpAt = g_wvMpAt + 1;
  wvMostGet(w.node, w.fb, w.inst, w.fkt);
}
// beta.37 had a read-only scan here (menu row climate_scan): gone in beta.49 (the A/C and the heating are not on MOST, 12/18)
volatile u32 g_wvClSrc;  // the node that sends 71/00's status (222)
// beta.18 (car 12/16: the debug lines had pushed the start-up lines out of the 32 KB log, so nothing said whether the position, GPS,
// climate, mode and revs came): one line every 30 s with all of it
u32 g_wvStatMs;
void wvStatusTick() {
  u32 now = nowMs();
  if (g_wvStatMs && now - g_wvStatMs < 30000u)
    return;
  g_wvStatMs = now | 1u;
  if (!g_log)
    return;
  static const char *const st[] = { "not asked (no Sport yet)", "no socket calls", "a gauge app holds the gateway", "no gateway",
                                    "the DME refuses", "the DME does not answer", "ok" };
  char m[400];
  snprintf(m, sizeof m,
           "CarPlayMenu: HUD: wide view status: position %u, GPS %u (fix %u), climate %u, mode %d (%u messages), revs: %s (MOST 05/00 "
           "0cd0 from %04x: asked %u, answers %u; gateway %s; "
           "connections %u ok / %u not, answers %u, refusals %u (last %02x), gateway busy %u, last %u rpm)",
           g_wvPosN, g_wvGpsN, g_wvGpsFix, g_wvClN, g_wvMode, g_wvModeN, st[g_wvRpmState], (u32)g_wvVehSrc, g_wvMostAskN, g_wvMostRpmN,
           g_wvRpmAsk ? "22 f40c" : "01 0c",
           g_wvRpmConnOk, g_wvRpmConnNo, g_wvRpmAns, g_wvRpmNeg, g_wvRpmNrc, g_wvRpmBusy, g_wvRpm);
  g_log(m);
}
// MOST capture (switch most_capture, menu "MOST 기록"): every message that changed, to /dev/shmem/carplaymenu-most.log, to find
// where the climate (temperatures, A/C, fan, seat and steering wheel heating) comes from. A line: "<ms> <fb>.<inst> <fkt> <op> <len>:
// <hex of the first 32 bytes>"; a repeat with the same bytes is left out (a 1024-entry table of the last bytes' FNV per message);
// the HUD's own FBlock (82) left out; 2 MB at most. beta.44: the switch is looked at every 2 s (no restart), see wvCapDecide.
// beta.22 (car 12/16: 1 MB was full in 5 minutes, 16,000 of 27,000 lines the vehicle FBlock 05's 100 ms counters, the climate presses
// 10 minutes later lost): a message that has changed 40 times is written at most every 10 s after that; a button's few changes
// (the climate, A/C, seat and steering wheel heating) still go in at once.
const char *const kWvMostFile = "/dev/shmem/carplaymenu-most.log";
int g_wvCapFd = -1;  // -1 off
u32 g_wvCapBytes, g_wvCapKey[1024], g_wvCapSum[1024], g_wvCapN[1024], g_wvCapMs[1024], g_wvCapSkip;
// beta.44 (the user 12/17: the app's 'MOST 실시간 보기', without the menu): decided every 2 s, no restart: the menu's switch
// most_capture, or the app's live file /dev/shmem/carplaymenu-most-live (the app writes a new word in it every 2 s while it watches;
// unchanged for 10 s = the app has gone). Live: at 2 MB the file starts again (the app has read it); the menu alone: it stops at 2 MB.
const char *const kWvMostLive = "/dev/shmem/carplaymenu-most-live";
u32 g_wvCapChkMs, g_wvLiveMs;
char g_wvLiveWord[24];
bool g_wvCapLive;
void wvCapOpen(bool trunc) {
#if defined(__arm__)
  g_wvCapFd = open(kWvMostFile, trunc ? 0x301 : 0x109, 0666);  // QNX: O_WRONLY | O_CREAT | (O_TRUNC 0x200 or O_APPEND 0x8)
#else
  g_wvCapFd = open(kWvMostFile, trunc ? 0x241 : 0x441, 0666);
#endif
  g_wvCapBytes = 0;  // (appending: counts from here; hud.h has no lseek. A live view starts the file again at 2 MB of its own)
  for (u32 i = 0; i < 1024; i++)  // every message's present value goes in again (a live view starts from the whole picture)
    g_wvCapKey[i] = 0;
}
void wvCapDecide(u32 now) {
  if (g_wvCapChkMs && now - g_wvCapChkMs < 1900u)  // (about every 2 s; the stamp has bit 0 set)
    return;
  g_wvCapChkMs = now | 1u;
  int f = open("/var/opt/hmi/data/rw/carplaymenu/most_capture", 0);
  bool menu = f >= 0;
  if (f >= 0)
    close(f);
  char w[24] = { 0 };
  f = open(kWvMostLive, 0);
  bool live = false;
  if (f >= 0) {
    long n = read(f, w, sizeof w - 1);
    close(f);
    w[n > 0 ? n : 0] = 0;
    bool same = true;
    for (u32 i = 0; i < sizeof w; i++)
      same = same && w[i] == g_wvLiveWord[i];
    if (!same || !g_wvLiveMs) {
      for (u32 i = 0; i < sizeof w; i++)
        g_wvLiveWord[i] = w[i];
      g_wvLiveMs = now | 1u;
    }
    live = (int)(now - g_wvLiveMs) < 10000;  // (signed: the stamp has bit 0 set, it may be 1 ms ahead)
  } else
    g_wvLiveMs = 0;
  bool want = menu || live;
  if (want && g_wvCapFd < 0) {
    wvCapOpen(live && !menu ? false : g_wvCapBytes == 0);
    if (g_log)
      g_log(g_wvCapFd < 0 ? "CarPlayMenu: HUD: MOST capture: the file could not be opened"
            : live ? "CarPlayMenu: HUD: MOST capture on for the app's live view (/dev/shmem/carplaymenu-most.log)"
                   : "CarPlayMenu: HUD: MOST capture on: /dev/shmem/carplaymenu-most.log (changed messages, busy ones every 10 s, 2 MB at most)");
  } else if (!want && g_wvCapFd >= 0) {
    close(g_wvCapFd);
    g_wvCapFd = -1;
    if (g_log)
      g_log("CarPlayMenu: HUD: MOST capture off (the menu's switch off, no live view)");
  }
  g_wvCapLive = live;
  if (g_wvCapFd >= 0 && live && g_wvCapBytes > (2u << 20)) {  // live: start the file again
    close(g_wvCapFd);
    wvCapOpen(true);
  }
}
void wvCapture(u32 fb, u32 inst, u32 fkt, u32 op, const u8 *d, u32 n) {
  wvCapDecide(nowMs());
  if (g_wvCapFd < 0 || fb == kFBlock || g_wvCapBytes > (2u << 20))
    return;
  u32 key = (fb << 24) | (inst << 16) | (fkt << 4) | (op & 0xf), sum = 2166136261u ^ n;
  for (u32 i = 0; i < n; i++)
    sum = (sum ^ d[i]) * 16777619u;
  u32 h = ((key * 2654435761u) >> 22) & 1023u;
  for (u32 k = 0; k < 8; k++, h = (h + 1) & 1023u) {  // a short probe: the table is a filter, not a record
    if (g_wvCapKey[h] == key + 1) {
      if (g_wvCapSum[h] == sum)
        return;  // the same bytes again
      break;
    }
    if (!g_wvCapKey[h])
      break;
  }
  u32 now = nowMs();
  if (g_wvCapKey[h] == key + 1 && g_wvCapN[h] >= 40 && now - g_wvCapMs[h] < 10000u) {
    g_wvCapSkip++;  // a busy message (a counter, an acceleration): the new bytes not kept, so the next write is a real change
    return;
  }
  if (g_wvCapKey[h] != key + 1)
    g_wvCapN[h] = 0;
  g_wvCapKey[h] = key + 1, g_wvCapSum[h] = sum, g_wvCapN[h]++, g_wvCapMs[h] = now;
  char b[180];
  int k = snprintf(b, sizeof b, "%u %02x.%02x %03x %x %u:", nowMs(), fb, inst, fkt, op, n);
  static const char hx[] = "0123456789abcdef";
  for (u32 i = 0; i < n && i < 32 && k + 4 < (int)sizeof b; i++) {
    b[k++] = ' ';
    b[k++] = hx[d[i] >> 4];
    b[k++] = hx[d[i] & 15];
  }
  if (n > 32 && k + 4 < (int)sizeof b)
    b[k++] = ' ', b[k++] = '.', b[k++] = '.';
  b[k++] = '\n';
  long w = write(g_wvCapFd, b, (u32)k);
  if (w > 0)
    g_wvCapBytes += (u32)w;
}
void onData(void *, void *is) {