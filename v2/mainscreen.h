/* mainscreen.h — Wide View 1.0.22 test (switch screen_probe, menu "앱 화면 캡처 시험"): can the head unit read what the navigation
 * app draws on the CarPlay screen (a speed camera sign, its limit)? Part of libcppinch.so (v2/patch20.py puts it at the end of
 * src/altscreen.h); nothing of it runs without the switch.
 *
 * The CarPlay screen (stream 110) comes from the iPhone as H.264 in the screen-stream messages the alternate-screen probe already reads
 * for stream 111 (a 128-byte header, the body: opcode 1 = the avcC / hvcC configuration in the clear, opcode 0 = a picture,
 * ChaCha20-Poly1305 with the stream key, the nonce a counter of the pictures, the header as AAD). The stock code reads the connection and
 * hands the pictures to the head unit's decoder; this file only looks at the same bytes on their way:
 *   - SETUP of stream 110 (the alternate-screen probe's hook): its streamConnectionID before the stock call, its dataPort after it;
 *   - PairingSessionDeriveKey (the probe's hook): the key the stock code derives for that ID ("DataStream-Salt<id>",
 *     "DataStream-Output-Encryption-Key"), kept in memory only;
 *   - accept (interposed, libsocket's): the connection accepted on that port is stream 110's;
 *   - recv (interposed, libsocket's): the bytes read on that connection are copied into our own parser.
 * Of each picture only the first 64 bytes are decrypted (one ChaCha20 block: the first NAL unit's type); a keyframe is decrypted and
 * checked whole and kept as the configuration + the picture (Annex-B) in /dev/shmem/mainscreen.h264, every keyframe after the other
 * (each one decodes on its own; past 24 MB the file starts again). Every 2 s a thread asks the iPhone for a keyframe of the main screen
 * ({type: forceKeyFrame}, as the stock receiver does), so the file holds a picture every ~2 s (3 s before 1.0.26). Every 10 s a log line (cppinch.log):
 * pictures, keyframes, their sizes, the time spent here. The menu's "로그 USB에 옮기기" copies the file (v2/usb20.sh).
 * 1.0.26: where the car was. Before each kept keyframe an SEI NAL unit (user data unregistered, UUID "WVCAP-GPS-TAG-01", text) says
 * "k <keyframe no> <ms> <gps line>", and the GPS track read every second since the keyframe before comes first as "g <ms> <gps line>"
 * tags (the gps line as the HMI writes /dev/shmem/carplaymenu-gps: gps1 seq lat-e5 lon-e5 heading km/h fix ignitions). Decoders skip
 * them; tools/adas/capture_tags.py reads them back. Keyframes are asked for every 2 s (was 3).
 * Nothing is sent to the iPhone but the keyframe requests; the stock code reads and decodes as before.
 * If the stock code reads the connection with another call than recv, the log says "no bytes seen" (the next test then). */
#ifndef MAINSCREEN_H
#define MAINSCREEN_H

#define MS_FILE "/dev/shmem/mainscreen.h264"
extern int rename(const char *, const char *);  /* 1.1.36: a full recording file becomes .old */
#define MS_CAP (12u << 20)  /* 1.1.36: each of mainscreen.h264 and .old (was 24 MB, one file) */
#define MS_MSG_MAX (1u << 20)

struct ms_state {
  u8 *acc; /* bytes of the current message (MS_MSG_MAX) */
  u32 n, skip;
  unsigned long long counter; /* the picture nonce: +1 a picture */
  u8 cfg[1024];
  u32 cfgn;
  int hevc, fd;
  u32 filen;
  u32 frames, keys, kept, bad, configs, firstpass, wholepass;
  unsigned long long bytes, keybytes;
  u32 keymax, us; /* biggest keyframe kept; microseconds spent in ms_feed since the last log */
};
static struct ms_state g_ms = { 0, 0, 0, 0, { 0 }, 0, 0, -1 };
static u8 g_ms_key[32];
static volatile int g_ms_key_ok;
static const u8 ms_start[4] = { 0, 0, 0, 1 };

static void ms_log(const char *s);
static u32 ms_now(void);                  /* ms clock (now_ms on the unit) */
static int ms_gps_line(char *b, int n);   /* the current gps line, without its newline; 0 = none */
static void ms_feed_begin(void);          /* 1.0.28: a kept keyframe for the screen camera reader (v2/scamplayer.cpp) */
static void ms_feed_add(const u8 *d, u32 n);
static void ms_feed_end(void);
static int ms_rec_full(void);            /* 1.1.13: every keyframe to mainscreen.h264 (switch screen_probe); else only around a warning */

/* the GPS track between keyframes: lines queued by the keyframe thread, written before the next keyframe (one writer, one reader) */
#define MS_TRACK 16
static char g_ms_track[MS_TRACK][96];
static volatile u32 g_ms_th, g_ms_tt; /* head (written by the queue side), tail (by ms_keep) */
static void ms_track_push(const char *t) {
  u32 h = g_ms_th;
  if (h - g_ms_tt >= MS_TRACK) /* full (no keyframe for 16 s): this line is not kept */
    return;
  char *d = g_ms_track[h % MS_TRACK];
  u32 i = 0;
  for (; t[i] && i < sizeof g_ms_track[0] - 1; i++)
    d[i] = t[i];
  d[i] = 0;
  __sync_synchronize();
  g_ms_th = h + 1;
}

static void ms_config(struct ms_state *st, const u8 *b, u32 n) { /* as the probe's as_plain_config: the parameter sets as Annex-B */
  u32 at = 4, p, out = 0, rn;
  int hevc = -1;
  const u8 *r;
  for (; at + 4 <= n; at++)
    if (b[at] == 'a' && b[at + 1] == 'v' && b[at + 2] == 'c' && b[at + 3] == 'C') {
      hevc = 0;
      break;
    } else if (b[at] == 'h' && b[at + 1] == 'v' && b[at + 2] == 'c' && b[at + 3] == 'C') {
      hevc = 1;
      break;
    }
  if (hevc >= 0) {
    r = b + at + 4;
    rn = n - at - 4;
  } else if (n > 6 && b[0] == 1) {
    hevc = 0;
    r = b;
    rn = n;
  } else
    return;
  if (!hevc) {
    if (rn < 7)
      return;
    p = 5;
    for (int pass = 0; pass < 2 && p < rn; pass++) {
      u32 cnt = pass ? r[p] : r[p] & 0x1f;
      p++;
      for (u32 i = 0; i < cnt && p + 2 <= rn; i++) {
        u32 l = (u32)r[p] << 8 | r[p + 1];
        if (p + 2 + l > rn || out + 4 + l > sizeof st->cfg)
          return;
        memcpy(st->cfg + out, ms_start, 4);
        memcpy(st->cfg + out + 4, r + p + 2, l);
        out += 4 + l;
        p += 2 + l;
      }
    }
  } else {
    if (rn < 23)
      return;
    u32 arrays = r[22];
    p = 23;
    for (u32 a = 0; a < arrays && p + 3 <= rn; a++) {
      u32 cnt = (u32)r[p + 1] << 8 | r[p + 2];
      p += 3;
      for (u32 i = 0; i < cnt && p + 2 <= rn; i++) {
        u32 l = (u32)r[p] << 8 | r[p + 1];
        if (p + 2 + l > rn || out + 4 + l > sizeof st->cfg)
          return;
        memcpy(st->cfg + out, ms_start, 4);
        memcpy(st->cfg + out + 4, r + p + 2, l);
        out += 4 + l;
        p += 2 + l;
      }
    }
  }
  st->cfgn = out;
  st->hevc = hevc;
  st->configs++;
}

static int ms_nal_key(const struct ms_state *st, u8 h) { return st->hevc ? (h >> 1 & 0x3f) >= 16 && (h >> 1 & 0x3f) <= 23 : (h & 0x1f) == 5; }
/* a slice that is not a keyframe: H.264 type 1, H.265 types 0..9 */
static int ms_nal_plain(const struct ms_state *st, u8 h) { return st->hevc ? (h >> 1 & 0x3f) <= 9 : (h & 0x1f) == 1; }

/* 1 keyframe, 0 not, -1 not known from these bytes (the first NAL unit is a parameter set, SEI or delimiter) */
static int ms_kind(const struct ms_state *st, const u8 *f, u32 n) {
  u32 at;
  if (n >= 5 && !f[0] && !f[1] && !f[2] && f[3] == 1)
    at = 4;
  else if (n >= 5)
    at = 4; /* 4-byte length, then the NAL unit */
  else
    return 0;
  return ms_nal_key(st, f[at]) ? 1 : ms_nal_plain(st, f[at]) ? 0 : -1;
}

static void ms_write(struct ms_state *st, const u8 *d, u32 n) {
  if (st->fd >= 0 && n) {
    write(st->fd, d, n);
    st->filen += n;
  }
  ms_feed_add(d, n);
}
static const u8 ms_uuid[16] = { 'W', 'V', 'C', 'A', 'P', '-', 'G', 'P', 'S', '-', 'T', 'A', 'G', '-', '0', '1' };
/* one text tag as an SEI NAL unit (H.264 type 6 / H.265 prefix SEI 39): payload type 5 (user data unregistered), our UUID, the text.
 * Printable text only, so there is no 00 00 to escape. */
static void ms_tag(struct ms_state *st, const char *t) {
  u8 b[160];
  u32 n = 0, l = 0;
  while (t[l] && l < 120)
    l++;
  memcpy(b, ms_start, 4);
  n = 4;
  if (st->hevc) {
    b[n++] = 39 << 1;
    b[n++] = 1;
  } else
    b[n++] = 6;
  b[n++] = 5;
  b[n++] = (u8)(16 + l); /* 16 + 120 < 255: one size byte */
  memcpy(b + n, ms_uuid, 16);
  n += 16;
  for (u32 i = 0; i < l; i++)
    b[n++] = (u8)t[i] >= 32 && (u8)t[i] < 127 ? (u8)t[i] : '?';
  b[n++] = 0x80; /* rbsp trailing bits */
  ms_write(st, b, n);
}

/* a whole, checked keyframe: the configuration + its NAL units as Annex-B, after the ones before (each decodes on its own) */
static void ms_keep(struct ms_state *st, const u8 *f, u32 n) {
  if (ms_rec_full()) {  /* 1.1.13: the whole recording only with the capture test switch (else ms_feed_end keeps the pictures around a warning) */
    if (st->fd >= 0 && st->filen + st->cfgn + n + 64 > MS_CAP) {
      close(st->fd);
      st->fd = -1;
      rename(MS_FILE, MS_FILE ".old");  /* 1.1.36: the older half stays (was from the start again: all gone) */
    }
    if (st->fd < 0) {
      st->fd = open(MS_FILE, 0x301 /* O_WRONLY|O_CREAT|O_TRUNC */, 0644);
      st->filen = 0;
    }
  }
  ms_feed_begin();
  ms_write(st, st->cfg, st->cfgn); /* the parameter sets first: a tag before them would not be in a decodable unit */
  {
    char g[80], t[128];
    while (g_ms_tt != g_ms_th) { /* the track since the keyframe before */
      __sync_synchronize();
      ms_tag(st, g_ms_track[g_ms_tt % MS_TRACK]);
      g_ms_tt = g_ms_tt + 1;
    }
    if (!ms_gps_line(g, sizeof g))
      g[0] = 0;
    snprintf(t, sizeof t, "k %u %u %s", st->kept + 1, ms_now(), g[0] ? g : "nogps");
    ms_tag(st, t);
  }
  if (n >= 4 && !f[0] && !f[1] && !f[2] && f[3] == 1)
    ms_write(st, f, n);
  else
    for (u32 p = 0; p + 4 < n;) {
      u32 l = (u32)f[p] << 24 | (u32)f[p + 1] << 16 | (u32)f[p + 2] << 8 | f[p + 3];
      if (!l || p + 4 + l > n)
        break;
      ms_write(st, ms_start, 4);
      ms_write(st, f + p + 4, l);
      p += 4 + l;
    }
  ms_feed_end();  /* without the capture switch it counts in g_ms.kept what it keeps (around a warning) */
  if (ms_rec_full())
    st->kept++;
  if (n > st->keymax)
    st->keymax = n;
}

/* one picture message: header h (128 bytes, the AAD), body b (the picture + the 16-byte tag) */
static void ms_picture(struct ms_state *st, const u8 *h, u8 *b, u32 body) {
  u8 nonce[12] = { 0 }, ks[64], head[64];
  u32 n = body - 16;
  cp_put32(nonce + 4, (u32)st->counter);
  cp_put32(nonce + 8, (u32)(st->counter >> 32));
  st->frames++;
  st->bytes += n;
  /* the first 64 bytes of the picture: ChaCha20 block 1 (block 0 is Poly1305's key) */
  u32 k = n < 64 ? n : 64;
  cp_block(g_ms_key, 1, nonce, ks);
  for (u32 i = 0; i < k; i++)
    head[i] = b[i] ^ ks[i];
  int kind = ms_kind(st, head, k);
  st->firstpass++;
  if (kind != 0) { /* a keyframe, or not known: the whole picture, checked */
    st->wholepass++;
    if (!cp_open(g_ms_key, nonce, h, 128, b, body)) {
      int key = 0;
      if (n >= 5 && !b[0] && !b[1] && !b[2] && b[3] == 1) {
        for (u32 i = 0; i + 4 < n && !key; i++)
          key = !b[i] && !b[i + 1] && b[i + 2] == 1 && ms_nal_key(st, b[i + 3]);
      } else
        for (u32 p = 0; p + 4 < n && !key;) {
          u32 l = (u32)b[p] << 24 | (u32)b[p + 1] << 16 | (u32)b[p + 2] << 8 | b[p + 3];
          if (!l || p + 4 + l > n)
            break;
          key = ms_nal_key(st, b[p + 4]);
          p += 4 + l;
        }
      if (key) {
        st->keys++;
        st->keybytes += n;
        if (st->cfgn)
          ms_keep(st, b, n);
      }
    } else
      st->bad++;
  }
  st->counter++; /* every picture authenticates in a working stream: the stock decoder takes them all */
}

/* bytes of stream 110 as the stock code reads them */
static void ms_feed(struct ms_state *st, const u8 *d, u32 n) {
  if (!st->acc && !(st->acc = (u8 *)malloc(MS_MSG_MAX)))
    return;
  while (n) {
    if (st->skip) {
      u32 k = n < st->skip ? n : st->skip;
      st->skip -= k;
      d += k;
      n -= k;
      continue;
    }
    u32 k = MS_MSG_MAX - st->n < n ? MS_MSG_MAX - st->n : n;
    memcpy(st->acc + st->n, d, k);
    st->n += k;
    d += k;
    n -= k;
    for (;;) {
      if (st->n < 128)
        break;
      u32 body = cp_le32(st->acc), op = st->acc[4];
      if (body > MS_MSG_MAX - 128) { /* too big to keep: dropped, and the nonce counted (the stock code decodes it) */
        st->skip = body - (st->n - 128);
        st->n = 0;
        if (op == 0)
          st->counter++;
        st->bad++;
        break;
      }
      if (st->n < 128 + body)
        break;
      if (op == 1)
        ms_config(st, st->acc + 128, body);
      else if (op == 0 && body >= 16) {
        if (g_ms_key_ok)
          ms_picture(st, st->acc, st->acc + 128, body);
        else
          st->counter++;
      }
      u32 used = 128 + body;
      for (u32 i = used; i < st->n; i++)
        st->acc[i - used] = st->acc[i];
      st->n -= used;
    }
  }
}

/* a new connection of stream 110: the parser from the start (the nonce counts from 0 on each connection) */
static void ms_reset(struct ms_state *st) {
  st->n = st->skip = 0;
  st->counter = 0;
  st->cfgn = 0;
}

#ifndef MS_HOST_CORE /* ---- the hooks (the unit test builds only the part above) ---- */

extern int memcmp(const void *, const void *, unsigned long);

/* 1.1.13 (the user 12/26): the screen camera reader runs for everyone (off with scam_off), the capture test switch only records all.
   1.1.24: read again every 3 s, so the menu row turns it on or off with no restart */
static void ms_rec_switched(int full);
static int ms_rec_full(void) {
  static int on = -1;
  static u32 at;
  u32 now = now_ms();
  if (on < 0 || now - at >= 3000u) {
    int was = on;
    on = flag_set("screen_probe");
    at = now | 1;
    if (was >= 0 && was != on)
      ms_rec_switched(on);
  }
  return on;
}
static int ms_on(void) {
  static int on = -1;
  if (on < 0)
    on = ms_rec_full() || !flag_set("scam_off");
  return on;
}
static u32 ms_now(void) { return now_ms(); }
static int ms_gps_line(char *b, int n) { /* /dev/shmem/carplaymenu-gps (the HMI's MOST client, about 1 s): its first line */
  int fd = open("/dev/shmem/carplaymenu-gps", 0 /* O_RDONLY */, 0), r;
  if (fd < 0)
    return 0;
  r = (int)read(fd, b, n - 1);
  close(fd);
  if (r <= 0)
    return 0;
  b[r] = 0;
  for (int i = 0; i < r; i++)
    if (b[i] == '\n' || b[i] == '\r') {
      b[i] = 0;
      break;
    }
  return b[0] == 'g';
}
static void ms_log(const char *s) {
  char b[260];
  snprintf(b, sizeof b, "mainscreen: %s", s);
  as_log(b);
}

/* 1.0.28: the screen camera reader. Each kept keyframe (parameter sets, tags, picture) also goes to libwvscam.so, a process of its
 * own (LD_PRELOAD=libcppip.so /bin/cat with CPM_SCAM_PORT; v2/scamplayer.cpp is linked into the PiP player's library): it decodes the picture in software (OpenH264) and reads the speed
 * camera warning the app draws (v2/screencam.h) into /dev/shmem/carplay-screencam. Never blocks this thread: the reader answers one
 * byte per picture and a picture goes only when the last one was answered (else it is skipped); the send buffer holds a whole
 * keyframe; a closed feed is started again at most every 30 s. Switch screen_probe (the capture) and not scam_off. */
#define MS_SCAM_LIB "/fs/sda1/opt/hmi/data/ID5/Plugins/CarPlayMenu/libcppip.so" /* the reader is linked into it */
#define MS_AU_MAX (1024 * 1024)
static int g_ms_feed = -1, g_ms_busy, g_ms_take;
static u8 *g_ms_fedau;  /* 1.1.29 */
static u32 g_ms_fedn;
static u32 g_ms_feed_tried, g_ms_aun, g_ms_fed, g_ms_skipped;
static u8 *g_ms_au;
static int ms_scam_start(void) {
  if (!g_net.socket && !as_net_load())
    return -1;
  int lfd = g_net.socket(2, 1, 0);
  if (lfd < 0)
    return -1;
  struct as_sin a;
  memset(&a, 0, sizeof a);
  a.len = sizeof a;
  a.family = 2;
  a.addr = 0x0100007f;
  int al = sizeof a;
  struct {
    long sec, usec;
  } tv = { 5, 0 };
  if (g_net.bind(lfd, &a, sizeof a) < 0 || g_net.listen(lfd, 1) < 0 || g_net.getsockname(lfd, &a, &al) < 0 ||
      g_net.setsockopt(lfd, 0xffff, 0x1006 /* SO_RCVTIMEO */, &tv, sizeof tv) < 0) {
    close(lfd);
    return -1;
  }
  int port = (a.port & 255) << 8 | a.port >> 8, r = -1;
  char envPort[32], b[96];
  snprintf(envPort, sizeof envPort, "CPM_SCAM_PORT=%d", port);
  u8 hid[AS_FD_HIDE_MAX];
  as_fds_hide(hid);
  void *lc = dlopen("libc.so.3", 2);
  int (*sp)(int, const char *, const char *, ...) = lc ? (int (*)(int, const char *, const char *, ...))dlsym(lc, "spawnle") : 0;
  const char *envp[] = { "LD_PRELOAD=" MS_SCAM_LIB, envPort, 0 };
  if (sp)
    r = sp(3 /* P_NOWAITO */, "/bin/cat", "cat", (char *)0, envp);
  as_fds_restore(hid);
  if (r == -1) {
    ms_log("screen camera reader: could not be started");
    close(lfd);
    return -1;
  }
  struct as_sin peer;
  int pl = sizeof peer;
  int fd = g_net.accept(lfd, &peer, &pl);
  close(lfd);
  if (fd >= 0) { /* a whole keyframe in the send buffer, so send() returns at once; QNX may cap it lower (kern.ipc.maxsockbuf) */
    static const int sizes[3] = { 1024 * 1024, 512 * 1024, 256 * 1024 };
    for (int i = 0; i < 3; i++)
      if (g_net.setsockopt(fd, 0xffff, 0x1001 /* SO_SNDBUF */, &sizes[i], sizeof sizes[i]) == 0)
        break;
  }
  snprintf(b, sizeof b, fd >= 0 ? "screen camera reader connected (port %d, pid %d)" : "screen camera reader did not connect (port %d, pid %d)",
           port, r);
  ms_log(b);
  return fd;
}

/* 1.1.13: without the capture test switch, mainscreen.h264 holds only the pictures around a camera warning the reader saw: the 3
 * keyframes before it (kept in memory), those while it shows and 3 after, and those the reader asks to keep; in /dev/shmem (RAM: gone
 * when the head unit powers off). Every other picture is dropped once read. 1.1.36 (the user: "drop the oldest when full"): at 4 MB the
 * file becomes mainscreen.h264.old (the one before goes) and a new one starts — the newest 4..8 MB always there (the installer joins
 * the two); was 8 MB, then from the start again (all gone). 1.2.2: of a long warning the first 12 pictures and every 5th. */
#define MS_RING 3
static int g_ms_collect;  /* this keyframe gathered in g_ms_au (for the reader and the warning recording) */
#define MS_WCAP (4u << 20)
static int ms_scam_seen(void);
static u8 *g_ms_ring[MS_RING];
static u32 g_ms_ringn[MS_RING], g_ms_ringcap[MS_RING], g_ms_ringh, g_ms_after, g_ms_wlen, g_ms_wrun;  /* wrun: pictures of this warning so far */
static int g_ms_wfd = -1;
/* 1.1.24: the switch turned while recording: both recordings write mainscreen.h264, so the one that stops closes its file and the
   other starts it afresh (two open files on it would interleave their writes) */
static void ms_rec_switched(int full) {
  if (g_ms.fd >= 0) {
    close(g_ms.fd);
    g_ms.fd = -1;
  }
  if (g_ms_wfd >= 0) {
    close(g_ms_wfd);
    g_ms_wfd = -1;
  }
  g_ms_after = 0, g_ms_wrun = 0;
  ms_log(full ? "screen capture: the whole recording on (switch screen_probe)" : "screen capture: the whole recording off: only around warnings");
}
static void ms_wput(const u8 *d, u32 n) {
  if (g_ms_wfd >= 0 && g_ms_wlen + n > MS_WCAP) {
    close(g_ms_wfd);
    g_ms_wfd = -1;
    rename(MS_FILE, MS_FILE ".old");  /* the older half; the one before it goes */
    ms_log("camera warning pictures: " MS_FILE " full: moved to .old, a new one started");
  }
  if (g_ms_wfd < 0) {
    g_ms_wfd = open(MS_FILE, 0x301 /* O_WRONLY|O_CREAT|O_TRUNC */, 0644);
    g_ms_wlen = 0;
    if (g_ms_wfd >= 0)
      ms_log("camera warning: its pictures kept in " MS_FILE);
  }
  if (g_ms_wfd < 0)
    return;
  write(g_ms_wfd, d, n);
  g_ms_wlen += n;
  g_ms.kept++;
}
static void ms_warn_record(void) {
  if (ms_rec_full() || !g_ms_collect || !g_ms_aun)
    return;
  int warn = ms_scam_seen();
  if (warn && !g_ms_after)  /* a warning begins: the pictures before it first, oldest first */
    for (u32 i = 0; i < MS_RING; i++) {
      u32 k = (g_ms_ringh + i) % MS_RING;
      if (g_ms_ringn[k])
        ms_wput(g_ms_ring[k], g_ms_ringn[k]);
      g_ms_ringn[k] = 0;
    }
  if (warn || g_ms_after) {
    /* 1.2.2 (car 1/1): a section's warning stayed for 87 pictures, the file turned over three times on it and its pictures were
     * gone when the log was taken. A long warning: its first 12 pictures, then every 5th (each one is a whole keyframe). */
    g_ms_wrun = warn ? g_ms_wrun + 1 : 0;  /* counted per warning: one that begins while the last one's 3 "after" pictures still run starts at 1 */
    if (!warn || g_ms_wrun <= 12 || g_ms_wrun % 5 == 0)
      ms_wput(g_ms_au, g_ms_aun);
    g_ms_after = warn ? MS_RING : g_ms_after - 1;
    return;
  }
  u32 k = g_ms_ringh;  /* no warning: this picture into the ring, the oldest dropped */
  if (g_ms_ringcap[k] < g_ms_aun) {
    free(g_ms_ring[k]);
    g_ms_ring[k] = (u8 *)malloc(g_ms_aun);
    g_ms_ringcap[k] = g_ms_ring[k] ? g_ms_aun : 0;
  }
  g_ms_ringn[k] = 0;
  if (g_ms_ring[k]) {
    memcpy(g_ms_ring[k], g_ms_au, g_ms_aun);
    g_ms_ringn[k] = g_ms_aun;
  }
  g_ms_ringh = (k + 1) % MS_RING;
}
static void ms_feed_begin(void) {
  g_ms_take = 0;
  g_ms_collect = 0;
  if (!g_ms_au)
    g_ms_au = (u8 *)malloc(MS_AU_MAX);
  if (!g_ms_au)
    return;
  g_ms_collect = 1;
  g_ms_aun = 0;
  if (flag_set("scam_off"))
    return;
  if (g_ms_feed < 0) {
    u32 now = now_ms();
    if (g_ms_feed_tried && now - g_ms_feed_tried < 30000)
      return;
    g_ms_feed_tried = now | 1;
    g_ms_feed = ms_scam_start();
    g_ms_busy = 0;
    if (g_ms_feed < 0)
      return;
  }
  if (g_ms_busy) { /* the last picture's answer: one byte, without waiting */
    u8 c;
    long k = g_net.recv(g_ms_feed, &c, 1, 0x80 /* MSG_DONTWAIT */);
    if (k == 1) {
      g_ms_busy = 0;
      if (c == 2 && !ms_rec_full() && g_ms_fedau && g_ms_fedn)  /* 1.1.29: the reader asks to keep the keyframe it read */
        ms_wput(g_ms_fedau, g_ms_fedn);
    }
    else if (k == 0) {
      ms_log("screen camera reader: feed closed");
      close(g_ms_feed);
      g_ms_feed = -1;
      return;
    }
  }
  if (g_ms_busy) {
    g_ms_skipped++;
    return;
  }
  g_ms_take = 1;
}
static void ms_feed_add(const u8 *d, u32 n) {
  if (!g_ms_collect)
    return;
  if (g_ms_aun + n > MS_AU_MAX) {
    g_ms_take = g_ms_collect = 0;
    return;
  }
  memcpy(g_ms_au + g_ms_aun, d, n);
  g_ms_aun += n;
}
static void ms_feed_end(void) {
  ms_warn_record();
  if (!g_ms_take || !g_ms_collect || g_ms_feed < 0 || !g_ms_aun)
    return;
  g_ms_take = 0;
  u8 h[4] = { (u8)(g_ms_aun >> 24), (u8)(g_ms_aun >> 16), (u8)(g_ms_aun >> 8), (u8)g_ms_aun };
  const u8 *parts[2] = { h, g_ms_au };
  u32 lens[2] = { 4, g_ms_aun };
  for (int i = 0; i < 2; i++)
    for (u32 at = 0; at < lens[i];) {
      long w = g_net.send(g_ms_feed, parts[i] + at, lens[i] - at, 0);
      if (w <= 0) {
        ms_log("screen camera reader: feed closed (send)");
        close(g_ms_feed);
        g_ms_feed = -1;
        return;
      }
      at += (u32)w;
    }
  g_ms_busy = 1;
  g_ms_fed++;
  if (!g_ms_fedau)  /* 1.1.29: a copy of the keyframe fed, for the reader's ask to keep it (its answer comes with the next one) */
    g_ms_fedau = (u8 *)malloc(MS_AU_MAX);
  if (g_ms_fedau) {
    memcpy(g_ms_fedau, g_ms_au, g_ms_aun);
    g_ms_fedn = g_ms_aun;
  }
}

/* 1.2.1: what happened to the screen stream, kept over the ignition (car 12/30, an X2: the CarPlay screen went away 18 min into a drive -
 * the iPhone stopped answering, 11 s later the session was gone (-6735) and set up anew; everything about it was in /dev/shmem and
 * would have been lost with the ignition). A few lines in the switch folder, the last ~2 KB of them: wall-clock time (UTC, as the
 * other logs), what happened. Only open / read / write / close and the clock the library already uses (clock 0 = wall clock). */
#define MS_EVENTS "/var/opt/hmi/data/rw/carplaymenu/screen_events.log"
static volatile u32 g_ms_lastpic; /* now_ms() of the last picture the key thread saw arrive (0 = none yet) */
static void ms_event(const char *what) {
  static char old[6000];
  char line[220];
  struct pinch_ts t;
  t.sec = 0;
  t.nsec = 0;
  clock_gettime(0, &t);
  u32 s = (u32)t.sec, days = s / 86400u, rem = s % 86400u;
  /* days since 1970-01-01 -> year, month, day (unsigned arithmetic only) */
  u32 z = days + 719468u, era = z / 146097u, doe = z - era * 146097u;
  u32 yoe = (doe - doe / 1460u + doe / 36524u - doe / 146096u) / 365u, doy = doe - (365u * yoe + yoe / 4u - yoe / 100u);
  u32 mp = (5u * doy + 2u) / 153u, day = doy - (153u * mp + 2u) / 5u + 1u, mon = mp < 10u ? mp + 3u : mp - 9u;
  u32 year = yoe + era * 400u + (mon <= 2u ? 1u : 0u);
  int n = snprintf(line, sizeof line, "%04u-%02u-%02u %02u:%02u:%02u UTC %s\n", year, mon, day, rem / 3600u, rem / 60u % 60u, rem % 60u, what);
  if (n <= 0)
    return;
  if (n > (int)sizeof line - 1)
    n = (int)sizeof line - 1;
  int have = 0, fd = open(MS_EVENTS, 0 /* O_RDONLY */, 0);
  if (fd >= 0) {
    have = (int)read(fd, old, sizeof old);
    close(fd);
  }
  if (have > 4000) { /* grown: the last ~2 KB of it, from a line's start */
    int from = have - 2000;
    while (from < have && old[from - 1] != '\n')
      from++;
    fd = open(MS_EVENTS, 0x301 /* O_WRONLY|O_CREAT|O_TRUNC */, 0644);
    if (fd >= 0 && have > from)
      write(fd, old + from, (unsigned long)(have - from));
  } else
    fd = open(MS_EVENTS, 0x109 /* O_WRONLY|O_CREAT|O_APPEND */, 0644);
  if (fd < 0)
    return;
  write(fd, line, (unsigned long)n);
  close(fd);
}
/* seconds since the last picture arrived, for the lines above (0 when none was seen) */
static u32 ms_since_pic(void) { return g_ms_lastpic ? (now_ms() - g_ms_lastpic) / 1000u : 0; }

/* 1.2.1: the answers to the keyframe requests are counted, so the next request waits for the last one's answer (car 12/30: the
 * iPhone had stopped answering and four more requests were queued on the session before it went away). Runs on the session's
 * event queue: it only counts and logs. */
static volatile u32 g_ms_kf_done;
static void ms_key_done(int err, const void *resp, void *ctx) {
  g_ms_kf_done++;
  as_ui_done(err, resp, ctx);
}

static volatile unsigned long long g_ms_id; /* stream 110's streamConnectionID (the SETUP in progress or the last one) */
static volatile int g_ms_port;              /* its dataPort, from the stock answer */
static volatile int g_ms_fd = -1;           /* the connection accepted on that port */
static volatile int g_ms_inside;            /* a recv of stream 110 being parsed (the log line waits) */
static volatile u32 g_ms_gen;

static long (*ms_recv_real)(int, void *, unsigned long, int);
static int (*ms_accept_real)(int, void *, int *);
static int (*ms_getsockname_real)(int, void *, int *);
long recv(int, void *, unsigned long, int);
int accept(int, void *, int *);
static void ms_net(void) {
  if (ms_recv_real && ms_accept_real)
    return;
  static const char *const libs[] = { "libsocket.so.3", "libsocket.so.2", "libsocket.so" };
  for (u32 i = 0; i < 3 && !(ms_recv_real && ms_accept_real); i++) {
    void *h = dlopen(libs[i], 2);
    if (!h)
      continue;
    ms_recv_real = (long (*)(int, void *, unsigned long, int))dlsym(h, "recv");
    ms_accept_real = (int (*)(int, void *, int *))dlsym(h, "accept");
    ms_getsockname_real = (int (*)(int, void *, int *))dlsym(h, "getsockname");
  }
  if (ms_recv_real == recv) /* never ourselves */
    ms_recv_real = 0;
  if (ms_accept_real == accept)
    ms_accept_real = 0;
}

long recv(int fd, void *buf, unsigned long n, int flags) {
  if (!ms_recv_real)
    ms_net();
  if (!ms_recv_real)
    return -1;
  long r = ms_recv_real(fd, buf, n, flags);
  if (r > 0 && fd == g_ms_fd && g_ms_fd >= 0 && !(flags & 0x2 /* MSG_PEEK: read again later */)) {
    u32 t0 = now_ms();
    g_ms_inside = 1;
    ms_feed(&g_ms, (const u8 *)buf, (u32)r);
    g_ms_inside = 0;
    g_ms.us += (now_ms() - t0) * 1000u;
  }
  return r;
}

int accept(int s, void *addr, int *len) {
  if (!ms_accept_real)
    ms_net();
  if (!ms_accept_real)
    return -1;
  int fd = ms_accept_real(s, addr, len);
  if (fd >= 0 && g_ms_port && ms_getsockname_real) {
    struct as_sin a;
    int l = sizeof a;
    memset(&a, 0, sizeof a);
    if (!ms_getsockname_real(s, &a, &l) && ((a.port & 0xff) << 8 | a.port >> 8) == g_ms_port) {
      ms_reset(&g_ms);
      g_ms_fd = fd;
      char b[120];
      snprintf(b, sizeof b, "stream 110 connected on port %d (fd %d)%s", g_ms_port, fd, g_ms_key_ok ? "" : ", no key yet");
      ms_log(b);
    }
  }
  return fd;
}

/* PairingSessionDeriveKey's hook: stream 110's key, kept in memory only */
static void ms_derived(const void *salt, unsigned long sl, const void *info, unsigned long il, unsigned long kl, const u8 *out, int r) {
  if (r || !ms_on() || kl != 32 || !g_ms_id)
    return;
  char want[48];
  int wl = snprintf(want, sizeof want, "DataStream-Salt%llu", g_ms_id);
  static const char kInfo[] = "DataStream-Output-Encryption-Key";
  if ((unsigned long)wl != sl || memcmp(salt, want, sl) || il != sizeof kInfo - 1 || memcmp(info, kInfo, il))
    return;
  memcpy(g_ms_key, out, 32);
  g_ms_key_ok = 1;
  ms_log("stream 110 key derived");
}

/* before the stock SETUP: stream 110's connection ID */
static void ms_setup_before(const void *streams) {
  if (!ms_on() || !as_is(streams, g_cf.array_type()))
    return;
  for (long i = 0; i < g_cf.count(streams); i++) {
    const void *s = g_cf.at(streams, i);
    int e = 0;
    if (as_is(s, g_cf.dict_type()) && as_get_int(s, "type", &e) == AS_TYPE_MAIN) {
      long long id = as_get_int(s, "streamConnectionID", &e);
      if (!e && id) {
        g_ms_id = (unsigned long long)id;
        g_ms_key_ok = 0;
        g_ms_fd = -1;
      }
    }
  }
}

static void *ms_key_thread(void *arg);
/* after it: stream 110's dataPort, and the keyframe requests for the session */
static void ms_setup_after(void *session, const void *response) {
  if (!ms_on() || !session || !as_is(response, g_cf.dict_type()))
    return;
  const void *rs = as_get(response, "streams");
  if (!as_is(rs, g_cf.array_type()))
    return;
  for (long i = 0; i < g_cf.count(rs); i++) {
    const void *s = g_cf.at(rs, i);
    int e = 0;
    if (as_is(s, g_cf.dict_type()) && as_get_int(s, "type", &e) == AS_TYPE_MAIN) {
      long long port = as_get_int(s, "dataPort", &e);
      if (!e && port > 0 && port < 65536) {
        g_ms_port = (int)port;
        char b[120];
        snprintf(b, sizeof b, "stream 110 set up: dataPort %d, connection %llu%s", (int)port, g_ms_id, g_ms_key_ok ? ", key known" : ", no key");
        ms_log(b);
        {
          static u32 setups;
          if (++setups > 1) { /* 1.2.1: the screen stream set up again (the first of a start is the normal one) */
            char e[120];
            snprintf(e, sizeof e, "screen stream set up again (#%u since the start), last picture %u s before", setups, ms_since_pic());
            ms_event(e);
          }
        }
        if (!g_as_send || !g_as_retain) {
          void *h = dlopen("libconn_carplay.so", 2);
          g_as_send = h ? (as_send_fn)dlsym(h, "AirPlayReceiverSessionSendCommand") : 0;
          g_as_retain = h ? (const void *(*)(const void *))dlsym(h, "CFRetain") : 0;
        }
        if (g_as_send && g_as_retain) {
          g_ms_gen++;
          g_as_retain(session);
          long long tid;
          if (pthread_create((int *)&tid, 0, ms_key_thread, session))
            g_cf.release(session);
        } else
          ms_log("AirPlayReceiverSessionSendCommand not found: no keyframe requests (the iPhone's own keyframes only)");
      }
    }
  }
}

static void ms_stats(void) {
  char b[260];
  snprintf(b, sizeof b, "%u pictures (%llu KB), %u keyframes (%llu KB, biggest %u B), %u kept in %s (%u KB), %u bad, %u configs, "
                        "%u ms here, %u whole decrypts; camera reader %s, %u fed, %u skipped (busy)",
           g_ms.frames, g_ms.bytes >> 10, g_ms.keys, g_ms.keybytes >> 10, g_ms.keymax, g_ms.kept,
           ms_rec_full() ? MS_FILE : MS_FILE " (around warnings)", (ms_rec_full() ? g_ms.filen : g_ms_wlen) >> 10, g_ms.bad,
           g_ms.configs, g_ms.us / 1000u, g_ms.wholepass, g_ms_feed >= 0 ? "on" : "off", g_ms_fed, g_ms_skipped);
  ms_log(g_ms_fd < 0 ? "no stream 110 connection seen on our accept" : g_ms.frames || g_ms.configs ? b : "no bytes seen on our recv");
  g_ms.us = 0;
}

/* 1.1.3: does the reader's last picture show a camera warning? (/dev/shmem/carplay-screencam "scam1 <seq> <ms> <n> ...", the 4th
 * field) — while one is on the screen the keyframes come every 1 s (user 12/26), so the distance on the HUD follows closer */
static int ms_scam_seen(void) {
  char b[64];
  int fd = open("/dev/shmem/carplay-screencam", 0 /* O_RDONLY */), n, f = 0, i = 0;
  if (fd < 0)
    return 0;
  n = (int)read(fd, b, sizeof b - 1);
  close(fd);
  if (n <= 0)
    return 0;
  b[n] = 0;
  while (b[i] && f < 3)   /* skip "scam1", seq, ms */
    if (b[i++] == ' ')
      f++;
  return f == 3 && b[i] >= '1' && b[i] <= '9';
}

/* every 2 s (1 s while a camera warning is on the screen, 1.1.3) a keyframe request on the session's event channel ({type: forceKeyFrame}, no uuid = the main screen); a line every 10 s;
 * every second the GPS line, queued for the next keyframe's tags when it changed */
static void *ms_key_thread(void *arg) {
  void *ses = arg;
  u32 gen = g_ms_gen, tick = 0, sent = 0, lastKey = 0, fastUntil = 0;
  u32 asked = 0, base = g_ms_kf_done, frames = g_ms.frames, waitSince = 0; /* 1.2.1 */
  int waiting = 0;
  char last[80];
  last[0] = 0; /* no = { 0 }: that is a call to __aeabi_memclr8, which the unit's libc lacks */
  ms_log("keyframe requests every 2 s, GPS tags every 1 s");
  while (gen == g_ms_gen) {
    usleep(100000);
    if (g_ms.frames != frames) { /* 1.2.1: pictures are arriving */
      frames = g_ms.frames;
      g_ms_lastpic = now_ms();
    }
    if (++tick % 100 == 0)
      ms_stats();
    if (tick % 10 == 0) {
      char g[80], t[96];
      u32 i = 0;
      int got = ms_gps_line(g, sizeof g);
      while (got && g[i] && g[i] == last[i])
        i++;
      if (got && (g[i] || last[i])) { /* changed */
        snprintf(t, sizeof t, "g %u %s", now_ms(), g);
        ms_track_push(t);
        snprintf(last, sizeof last, "%s", g);
      }
    }
    if (tick % 10 == 0 && ms_scam_seen()) {
      if (tick >= fastUntil)
        ms_log("camera warning on the screen: keyframe requests every 1 s");
      fastUntil = tick + 60;   /* 6 s after the last picture with a warning */
    }
    if (g_as_quiet || tick - lastKey < (tick < fastUntil ? 10u : 20u))
      continue;
    /* 1.2.1: the last request not answered yet -> the next one waits for it, 10 s at most (then one more is tried, so a lost
     * answer cannot stop the requests for good) */
    if ((int)(asked - (g_ms_kf_done - base)) > 0 && tick - lastKey < 100u) {
      if (!waiting) {
        waiting = 1;
        waitSince = lastKey;
        ms_log("no answer yet to the last keyframe request: the next one waits (10 s at most)");
      }
      continue;
    }
    if (waiting) {
      char w[96];
      waiting = 0;
      snprintf(w, sizeof w, "keyframe requests go on after %u.%u s without an answer", (tick - waitSince) / 10u, (tick - waitSince) % 10u);
      ms_log(w);
    }
    if ((int)(asked - (g_ms_kf_done - base)) < 0) { /* answers of an earlier session's requests came in */
      asked = 0;
      base = g_ms_kf_done;
    }
    lastKey = tick;
    void *d = g_cf.dict_new(0, 0, g_cf.key_cb, g_cf.val_cb), *t = g_cf.str(0, "forceKeyFrame", AS_UTF8);
    int r = -6728;
    if (d && t) {
      as_set(d, "type", t);
      r = as_send_now(ses, d, ms_key_done, (void *)"forceKeyFrame (main)");
      if (!r)
        asked++;
    }
    if (d)
      g_cf.release(d);
    if (t)
      g_cf.release(t);
    if (++sent <= 3 || r) {
      char b[80];
      snprintf(b, sizeof b, "forceKeyFrame -> %d (%u)", r, sent);
      ms_log(b);
    }
    if (r == -6709 || r == -6735) { /* the session is gone */
      char e[140];
      snprintf(e, sizeof e, "screen session gone (keyframe request -> %d), last picture %u s before, %d requests unanswered", r,
               ms_since_pic(), (int)(asked - (g_ms_kf_done - base)));
      ms_log(e);
      ms_event(e);
      break;
    }
  }
  g_cf.release(ses);
  return 0;
}

#endif /* MS_HOST_CORE */
#endif /* MAINSCREEN_H */
