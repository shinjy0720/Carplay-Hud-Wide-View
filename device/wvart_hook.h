/* wvart_hook.h: album art for the Wide View song line, included into rghook.c (librghook-most / -both: the HUD worker runs in
   mm-ipod). Only listens: mm-ipod itself answers the iPhone's file transfer (Start / Success), as it does for its own media screen.
     wa_syn       the accessory's link SYN: which session is the file transfer session (type 1), logged (none: no artwork ever)
     wa_datagram  a file transfer datagram [id][control][data]: Setup 0x04 (size u64, file type u16; 0x0002 = now-playing artwork),
                  then First 0x80 / Data 0x00 / Last 0x40 / FirstAndOnly 0xC0. The JPEG is gathered on the reader thread (no decoding
                  there: the iPhone's whole link waits on it) and handed over under st_lock.
     rg_art       the HUD worker: the current song's art as an n x n RGB square, n 20 or 48 (decoded once per picture, wvart.h),
                  0 without. */
#include "wvart.h"
#define WA_CAP 196608u /* a 600 x 600 artwork JPEG is about 40-120 KB */
static int wa_sess = -1;
static u8 wa_rx[WA_CAP], wa_ready[WA_CAP];
static u32 wa_len, wa_id, wa_on, wa_size, wa_seq_pkt = 0x100;
static u32 wa_ready_len, wa_ready_n, wa_ready_song, wa_busy, wa_logged;
static u32 wa_done_n, wa_done_song, wa_ok;
static u8 wa_rgb[WVART_N * WVART_N * 3], wa_big[WVART_BIG * WVART_BIG * 3];
static void wa_syn(const u8 *pk, u32 ln) {
  wa_sess = -1;
  for (u32 q = 9 + 10; ln >= 20 && q + 3 <= ln - 1; q += 3) /* ln >= 20: ln - 1 never wraps */
    if (pk[q + 1] == 1 && wa_sess < 0)
      wa_sess = pk[q];
  wa_on = 0;
  st_lock();
  wa_ready_n = wa_done_n = 0;
  wa_ok = 0;
  st_unlock();
  char b[96];
  snprintf(b, sizeof b, "wide view: file transfer session %d%s\n", wa_sess, wa_sess < 0 ? " (none: no album art)" : "");
  log_text(b);
}
static void wa_datagram(u32 seq, const u8 *p, u32 n) {
  if (seq == wa_seq_pkt) /* the same link packet again (a retransmission): already taken */
    return;
  wa_seq_pkt = seq;
  if (n < 2) /* [id][control] at least: n - 2 below must not wrap */
    return;
  u32 id = p[0], c = p[1];
  if (c == 0x04) {
    if (n < 12)
      return;
    u32 hi = (u32)p[2] << 24 | (u32)p[3] << 16 | (u32)p[4] << 8 | p[5];
    u32 size = (u32)p[6] << 24 | (u32)p[7] << 16 | (u32)p[8] << 8 | p[9], type = (u32)p[10] << 8 | p[11];
    wa_on = type == 2 && !hi && size && size <= WA_CAP;
    wa_id = id;
    wa_len = 0;
    wa_size = size;
    if (wa_logged < 20) {
      wa_logged++;
      char b[160];
      snprintf(b, sizeof b, "wide view: artwork transfer %u: type %u, %u bytes%s (song attribute 26 %s, id %u)\n", id, type, size,
               wa_on ? "" : ": not taken", np_art_seen ? "seen" : "not seen", np_art_id);
      log_text(b);
    }
    return;
  }
  if (!wa_on || id != wa_id || !(c == 0x80 || c == 0x00 || c == 0x40 || c == 0xC0))
    return;
  if (c & 0x80)
    wa_len = 0;
  u32 m = n - 2;
  if (wa_len + m > WA_CAP) {
    wa_on = 0;
    return;
  }
  memcpy(wa_rx + wa_len, p + 2, m);
  wa_len += m;
  if (!(c & 0x40))
    return;
  wa_on = 0;
  st_lock();
  int took = !wa_busy;
  if (took) {
    memcpy(wa_ready, wa_rx, wa_len);
    wa_ready_len = wa_len;
    wa_ready_song = np.seq; /* the song it came with (NowPlayingUpdate first, then its artwork) */
    wa_ready_n++;
  }
  st_unlock();
  if (wa_logged < 40) {
    wa_logged++;
    char b[128];
    snprintf(b, sizeof b, "wide view: artwork %u bytes received%s\n", wa_len, took ? "" : " (the worker was decoding: dropped)");
    log_text(b);
  }
}
int rg_art(unsigned char *rgb, unsigned n, unsigned *seq) {
  if (n != WVART_N && n != WVART_BIG)
    return 0;
  st_lock();
  u32 want = wa_ready_n, len = wa_ready_len, song = wa_ready_song;
  int fresh = want && want != wa_done_n;
  if (fresh)
    wa_busy = 1;
  st_unlock();
  if (fresh) { /* decoded here, on the HUD worker, once per artwork; wa_ready is not written while wa_busy */
    int r = wvart_decode(wa_ready, len, wa_rgb, wa_big);
    st_lock();
    wa_busy = 0;
    wa_done_n = want;
    wa_done_song = song;
    wa_ok = r == 0;
    st_unlock();
    char b[96];
    snprintf(b, sizeof b, "wide view: artwork %s (%d)\n", r == 0 ? "decoded" : r == 37 ? "progressive JPEG: not shown" : "not decoded", r);
    log_text(b);
  }
  st_lock();
  int ok = wa_ok;
  *seq = wa_done_song;
  st_unlock();
  if (ok) {
    const u8 *src = n == WVART_N ? wa_rgb : wa_big;
    for (u32 i = 0; i < n * n * 3; i++)
      rgb[i] = src[i];
  }
  return ok;
}
