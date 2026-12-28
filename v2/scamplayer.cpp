// Wide View 1.0.28: the screen camera reader, linked into libcppip.so (the PiP player's library, already installed; its own
// constructor does nothing without CPM_PIP_PORT) and run as a process of its own:
//   CPM_SCAM_PORT=<port> LD_PRELOAD=/fs/sda1/.../libcppip.so /bin/cat
// started by the screen capture in Connectivity (v2/mainscreen.h). It connects to 127.0.0.1:<port> and reads access units
// (u32 big-endian length, then one Annex-B keyframe with its parameter sets; length 0 = the end), decodes each in software
// (OpenH264, h264sw.h, the upstream build's objects), reads the speed camera warning the navigation app drew (screencam.h) and
// answers one byte. The constructor does all of it and exits; cat never runs.
//   /dev/shmem/carplay-screencam   one line, replaced whole: "scam1 <seq> <ms> <n> [<limit> <dist m> <x> <y> <w> <err> <kind> <avg>]..."
//                                  (1.1.6 kind: 0 plain, 1 이동식, 2 박스형, 3 구간, 4 후면, 5 신호; avg: a section's average km/h, -1 none)
//   /dev/shmem/cppinch.log         "scam: ..." lines: what it read (a change of the warning), decode / read times, every 30 s
// 1.1.6: the HUD draws from it (v2/rgwide.cpp fillScreenCam), the camera list only when the screen shows no warning.
extern "C" {
char *getenv(const char *);
int open(const char *, int, ...);
int close(int);
long read(int, void *, unsigned long);
long write(int, const void *, unsigned long);
long lseek(int, long, int);
int chmod(const char *, unsigned);
void *malloc(__SIZE_TYPE__);
void free(void *);
void *memcpy(void *, const void *, __SIZE_TYPE__);
void *memset(void *, int, __SIZE_TYPE__);
int snprintf(char *, __SIZE_TYPE__, const char *, ...);
void *dlopen(const char *, int);
void *dlsym(void *, const char *);
void _exit(int);
struct scam_ts {
  long sec, nsec;
};
int clock_gettime(int, struct scam_ts *);
}
#include "h264sw.h"
#include "screencam.h"

extern "C" {
__attribute__((weak, visibility("hidden"))) void __aeabi_memcpy8(void *d, const void *s, __SIZE_TYPE__ n) { memcpy(d, s, n); }
__attribute__((weak, visibility("hidden"))) void __aeabi_memcpy4(void *d, const void *s, __SIZE_TYPE__ n) { memcpy(d, s, n); }
__attribute__((weak, visibility("hidden"))) void __aeabi_memcpy(void *d, const void *s, __SIZE_TYPE__ n) { memcpy(d, s, n); }
__attribute__((weak, visibility("hidden"))) void __aeabi_memclr8(void *p, __SIZE_TYPE__ n) { memset(p, 0, n); }
__attribute__((weak, visibility("hidden"))) void __aeabi_memclr4(void *p, __SIZE_TYPE__ n) { memset(p, 0, n); }
__attribute__((weak, visibility("hidden"))) void __aeabi_memclr(void *p, __SIZE_TYPE__ n) { memset(p, 0, n); }
__attribute__((weak, visibility("hidden"))) void __aeabi_memset(void *p, __SIZE_TYPE__ n, int c) { memset(p, c, n); }
}

namespace {
const long kLogMax = 4 * 1024 * 1024;
const unsigned kAuMax = 1024 * 1024;

unsigned nowMs() {
  scam_ts t;
  if (clock_gettime(2 /* CLOCK_MONOTONIC on QNX */, &t))
    return 0;
  return (unsigned)t.sec * 1000u + (unsigned)t.nsec / 1000000u;  // a constant divisor: a multiply, no EABI helper
}
void logLine(const char *s) {  // into Connectivity's log (cppinch.log, which the installer's "로그 받기" fetches), as one more writer
  int fd = open("/dev/shmem/cppinch.log", 0x109 /* O_WRONLY | O_CREAT | O_APPEND */, 0666);
  if (fd < 0)
    return;
  if (lseek(fd, 0, 2) > kLogMax) {  // never grows it past this: Connectivity's own lines start it over
    close(fd);
    return;
  }
  unsigned long n = 0;
  while (s[n])
    n++;
  write(fd, s, n);
  write(fd, "\n", 1);
  close(fd);
}
// 1.1.18 (12/27 car: the reader read 295 warnings, the HUD never drew one): written in place, 0666, as the HMI writes the GPS file
// for mm-ipod (hud.h wvFileWrite) — no rename (QNX's RAM file system can refuse one across, EXDEV) and readable by mm-ipod's user
// whatever Connectivity's umask. A read torn by a write fails the "scam1" check or gives one odd line: the HUD wants two alike.
void putResult(const char *s) {
  static int made;
  int fd = open("/dev/shmem/carplay-screencam", 0x301 /* O_WRONLY | O_CREAT | O_TRUNC */, 0666);
  if (fd < 0)
    return;
  unsigned long n = 0;
  while (s[n])
    n++;
  write(fd, s, n);
  close(fd);
  if (!made) {
    made = 1;
    chmod("/dev/shmem/carplay-screencam", 0666);
  }
}

struct Net {
  int (*socket)(int, int, int);
  int (*connect)(int, const void *, int);
  long (*recv)(int, void *, unsigned long, int);
  long (*send)(int, const void *, unsigned long, int);
  bool load() {
    const char *const libs[3] = { "libsocket.so.3", "libsocket.so.2", "libsocket.so" };
    void *h = 0;
    for (int i = 0; i < 3 && !h; i++)
      h = dlopen(libs[i], 2);
    if (!h)
      h = dlopen(0, 2);
    if (!h)
      return false;
    socket = (int (*)(int, int, int))dlsym(h, "socket");
    connect = (int (*)(int, const void *, int))dlsym(h, "connect");
    recv = (long (*)(int, void *, unsigned long, int))dlsym(h, "recv");
    send = (long (*)(int, const void *, unsigned long, int))dlsym(h, "send");
    return socket && connect && recv && send;
  }
};
struct Sin {  // QNX's sockaddr_in (BSD: length byte first)
  unsigned char len, family;
  unsigned short port;
  unsigned addr;
  unsigned char zero[8];
};

bool readAll(Net &n, int fd, unsigned char *b, unsigned len) {
  for (unsigned at = 0; at < len;) {
    long k = n.recv(fd, b + at, len - at, 0);
    if (k <= 0)
      return false;
    at += (unsigned)k;
  }
  return true;
}

// one more " %d" field list into the result line; snprintf gives the length it wanted, so a cut field never moves past the end
int appendTo(char *b, int k, int cap, const char *s) {
  if (k >= cap - 1)
    return k;
  int n = snprintf(b + k, (__SIZE_TYPE__)(cap - k), "%s", s);
  return n < 0 ? k : (k + n >= cap ? cap - 1 : k + n);
}

void run(int port) {
  char b[512];
  Net net;
  if (!net.load()) {
    logLine("scam: no socket functions");
    return;
  }
  int fd = net.socket(2, 1, 0);
  Sin a;
  memset(&a, 0, sizeof a);
  a.len = sizeof a;
  a.family = 2;
  a.port = (unsigned short)((port & 255) << 8 | (port >> 8 & 255));
  a.addr = 0x0100007f;
  if (fd < 0 || net.connect(fd, &a, sizeof a) < 0) {
    if (fd >= 0)
      close(fd);
    logLine("scam: could not connect to the capture");
    return;
  }
  {  // below the HMI (10) and Connectivity: the reader is never in their way (setprio looked up, as the PiP player does)
    void *lc = dlopen("libc.so.3", 2);
    int (*sp)(int, int) = lc ? (int (*)(int, int))dlsym(lc, "setprio") : 0;
    if (sp)
      sp(0, 9);
  }
  unsigned char *au = (unsigned char *)malloc(kAuMax);
  sc_work *work = (sc_work *)malloc(sizeof(sc_work));
  void *dec = h264swOpen();
  if (!au || !work || !dec) {
    logLine("scam: no memory or no decoder");
    return;
  }
  logLine("scam: reader started");
  unsigned seq = 0, pics = 0, errs = 0, decSum = 0, findSum = 0, decMax = 0, findMax = 0, lastLog = nowMs();
  int lastLimit = -1, lastDist = -1, lastKind = -1, lastAvg = -1;
  putResult("scam1 0 0 0\n");
  for (;;) {
    unsigned char h[4];
    if (!readAll(net, fd, h, 4))
      break;
    unsigned n = (unsigned)h[0] << 24 | (unsigned)h[1] << 16 | (unsigned)h[2] << 8 | h[3];
    if (!n || n > kAuMax || !readAll(net, fd, au, n))
      break;
    unsigned t0 = nowMs();
    H264Pic p;
    int r = h264swDecode(dec, au, n, &p);
    unsigned t1 = nowMs();
    sc_warn w[SC_MAXWARN];
    int nw = 0;
    if (r == 1) {
      pics++;
      nw = sc_find(p.y, p.u, p.v, p.w, p.h, p.ys, p.uvs, work, w, 9000);
    } else if (r < 0)
      errs++;
    unsigned t2 = nowMs();
    unsigned dd = t1 - t0, fd2 = t2 - t1;
    decSum += dd, findSum += fd2;
    if (dd > decMax) decMax = dd;
    if (fd2 > findMax) findMax = fd2;
    seq++;
    char f[128];
    snprintf(f, sizeof f, "scam1 %u %u %d", seq, t2, nw);
    int k = appendTo(b, 0, (int)sizeof b, f);
    for (int i = 0; i < nw; i++) {
      snprintf(f, sizeof f, " %d %d %d %d %d %d %d %d", w[i].limit, w[i].dist, w[i].x, w[i].y, w[i].w, w[i].err, w[i].kind, w[i].avg);
      k = appendTo(b, k, (int)sizeof b, f);
    }
    appendTo(b, k, (int)sizeof b, "\n");
    putResult(b);
    int lim = nw ? w[0].limit : -1, dist = nw ? w[0].dist : -1, kind = nw ? w[0].kind : -1, avg = nw ? w[0].avg : -1;
    if (lim != lastLimit || (nw && (dist != lastDist || kind != lastKind || avg != lastAvg))) {
      char l[200];
      if (nw)
        snprintf(l, sizeof l, "scam: warning %d km/h %d m kind %d avg %d at %d,%d w %d (err %d, picture %dx%d, decode %u ms, read %u ms)",
                 lim, dist, kind, avg, w[0].x, w[0].y, w[0].w, w[0].err, r == 1 ? p.w : 0, r == 1 ? p.h : 0, dd, fd2);
      else
        snprintf(l, sizeof l, "scam: no warning (decode %u ms, read %u ms)", dd, fd2);
      logLine(l);
      lastLimit = lim, lastDist = dist, lastKind = kind, lastAvg = avg;
    }
    // 1.1.29 (12/28: TMAP's warnings while guiding went unread and no picture of them was kept): 2 asks Connectivity to keep this
    // keyframe in mainscreen.h264 — a warning-sized red ring not read (at most one each 5 s, 30 in all) or, apart from those, one each
    // 5 minutes (10 in all; 1.1.35: one a minute out of the same 40 had used them all up before the tester's third trip, 12/28)
    unsigned char ack = 1;
    {
      static unsigned keptN, nearN, timedN, lastNear, lastTimed;
      const char *why = 0;
      if (r == 1 && !nw) {
        if (work->near && nearN < 30 && (!lastNear || t2 - lastNear >= 5000))
          why = "a warning-sized red ring not read", lastNear = t2, nearN++;
        else if (timedN < 10 && (!lastTimed || t2 - lastTimed >= 300000))
          why = "one each 5 minutes", lastTimed = t2, timedN++;
      }
      if (why) {
        ack = 2, keptN++;
        char l[120];
        snprintf(l, sizeof l, "scam: picture %u kept for the log (%s)", keptN, why);
        logLine(l);
      }
    }
    if (net.send(fd, &ack, 1, 0) != 1)
      break;
    if (t2 - lastLog >= 30000) {
      char l[200];
      snprintf(l, sizeof l, "scam: %u keyframes, %u pictures, %u errors; decode sum %u ms max %u, read sum %u ms max %u", seq, pics,
               errs, decSum, decMax, findSum, findMax);
      logLine(l);
      lastLog = t2;
    }
  }
  snprintf(b, sizeof b, "scam: feed ended after %u keyframes (%u pictures, %u errors)", seq, pics, errs);
  logLine(b);
  putResult("scam1 0 0 0\n");
  h264swClose(dec);
}

__attribute__((constructor)) void scamMain() {
  const char *p = getenv("CPM_SCAM_PORT");
  if (!p)
    return;
  int port = 0;
  for (; *p >= '0' && *p <= '9'; p++)
    port = port * 10 + (*p - '0');
  if (port > 0 && port < 65536)
    run(port);
  _exit(0);
}
}  // namespace
