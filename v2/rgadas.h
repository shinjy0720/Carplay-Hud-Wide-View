// rgadas.h — Wide View 0.2: the speed cameras and the average speed zones (Carplay-Hud-Wide-View v2/).
// Included by rgwide.cpp inside its anonymous namespace, after cfgRead / has / say. The camera query and the zone logic are the 1.6
// MINI build's (MINI-Custom-App-Installer patch/hud_adas.py, hud_adas_gpssec.py, hud_cam_tight; tools/adas/adas_query.h) as they stood
// in 0.1, moved out of hud.h unchanged but for their inputs: the GPS comes from the HMI's MOST client (/dev/shmem/carplaymenu-gps,
// patch20.py's wvGpsSeen), the switches from cfgRead, the time from the worker's clock.
// Freestanding: no division by a variable (adas_divu), no float.
#include <stdint.h>

u32 g_aNow;  // the worker's clock (rgw_step), ms
void (*const g_log)(const char *) = say;
#define logf1(...)                                \
  do {                                            \
    char lf_[240];                                \
    snprintf(lf_, sizeof lf_, __VA_ARGS__);       \
    say(lf_);                                     \
  } while (0)

// "a b c" in a switch file -> numbers (as hud.h readNums): the count read, 0 none
int numsRead(const char *name, u32 *v, int max) {
  char b[96];
  int n = cfgRead(name, b, sizeof b);
  if (n <= 0)
    return 0;
  int k = 0;
  for (int i = 0; i < n && k < max;) {
    while (i < n && (b[i] < '0' || b[i] > '9'))
      i++;
    if (i >= n)
      break;
    u32 x = 0;
    while (i < n && b[i] >= '0' && b[i] <= '9')
      x = x * 10u + (u32)(b[i++] - '0');
    v[k++] = x;
  }
  return k;
}

// ---- the BMW navigation's GPS and position, from the HMI (/dev/shmem): read at most every 300 ms
struct HmiGps {
  bool live;           // a new line within the last 3 s
  u32 seq, fix, hdg, kmh, ign;
  int lat, lon;        // 1e-5 degrees
  u32 seenMs, readMs;  // when seq last changed / the file was last read (the worker's clock)
};
HmiGps g_hg;
int sgnNum(const char *&q) {  // one signed decimal, spaces before it skipped
  while (*q == ' ')
    q++;
  bool neg = *q == '-';
  if (neg)
    q++;
  int x = 0;
  while (*q >= '0' && *q <= '9')
    x = x * 10 + (*q++ - '0');
  return neg ? -x : x;
}
const HmiGps &hmiGps() {
  HmiGps &g = g_hg;
  if (g.readMs && g_aNow - g.readMs < 300u)
    return g;
  g.readMs = g_aNow ? g_aNow : 1;
  char b[128];
  int n = rg_file_read("/dev/shmem/carplaymenu-gps", b, sizeof b);
  if (n >= 12 && b[0] == 'g' && b[1] == 'p' && b[2] == 's' && b[3] == '1' && b[4] == ' ') {
    const char *q = b + 5;
    u32 seq = (u32)sgnNum(q);
    int lat = sgnNum(q), lon = sgnNum(q);
    u32 hdg = (u32)sgnNum(q), kmh = (u32)sgnNum(q), fix = (u32)sgnNum(q), ign = (u32)sgnNum(q);
    if (seq != g.seq) {
      g.seq = seq, g.lat = lat, g.lon = lon, g.hdg = hdg % 360u, g.kmh = kmh, g.fix = fix;
      g.seenMs = g_aNow ? g_aNow : 1;
    }
    g.ign = ign;
  }
  g.live = g.seenMs && g_aNow - g.seenMs < 3000u;
  return g;
}

// ---- the camera list (cameras.bin, put into the menu's folder by the installer): read once, 1 MB at most

/* 한국(위도 ~36°) flat-earth 스케일: e5(1e-5deg) 당 미터.  lat 1e-5deg=1.1132m, lon=cos(36°)*1.1132≈0.9007m */
#define ADAS_MM_PER_E5_LAT 1113   /* 1.1132 m * 1000 */
#define ADAS_MM_PER_E5_LON 901    /* 0.9007 m * 1000 */
#define ADAS_Q_SCALE 10000        /* 벡터 고정소수 스케일 */
/* 진행 방향 선에서 옆으로 먼 카메라는 뺀다(다른 길). 0 = 안 봄,
 * 1 = 단속카메라: 20 m + 거리의 18% (v1.6.47: 가까운 쪽을 좁힘 — 예전 40 m + 15%, 실차 2026-12-11 주차장 앞 옆길 카메라),
 * 2 = 구간단속 시작·끝점: 25 m + 거리의 5% (중간 합류로정 옆 본선 시작점은 안 잡게). */
static int g_adasLatMax = 0;
/* 건너뛸 카메라(좌표). 멀어지는 카메라를 렌더러가 여기 넣는다(v1.6.47). */
#define ADAS_SKIP_MAX 4
static int32_t g_adasSkip[ADAS_SKIP_MAX][2];
static int g_adasSkipN = 0;

/* 0..90도 sin*10000 테이블(1도 간격). */
static const int16_t adas_sin90[91] = {
0,175,349,523,698,872,1045,1219,1392,1564,1736,1908,2079,2250,2419,2588,2756,2924,3090,3256,
3420,3584,3746,3907,4067,4226,4384,4540,4695,4848,5000,5150,5299,5446,5592,5736,5878,6018,6157,6293,
6428,6561,6691,6820,6947,7071,7193,7314,7431,7547,7660,7771,7880,7986,8090,8192,8290,8387,8480,8572,
8660,8746,8829,8910,8988,9063,9135,9205,9272,9336,9397,9455,9511,9563,9613,9659,9703,9744,9781,9816,
9848,9877,9903,9925,9945,9962,9976,9986,9994,9998,10000 };

static inline int adas_sin(int deg){            /* sin(deg)*10000, deg 0..359 */
    deg %= 360; if (deg < 0) deg += 360;
    if (deg <= 90)  return  adas_sin90[deg];
    if (deg <= 180) return  adas_sin90[180 - deg];
    if (deg <= 270) return -adas_sin90[deg - 180];
    return                 -adas_sin90[360 - deg];
}
static inline int adas_cos(int deg){ return adas_sin(deg + 90); }

static inline uint64_t adas_divu(uint64_t n, uint64_t d){  /* floor(n/d), shift 기반(변수 나눗셈 __aeabi_idiv 회피) */
    if (d == 0) return 0;
    uint64_t q = 0, r = 0;
    for (int i = 63; i >= 0; i--){
        r = (r << 1) | ((n >> i) & 1u);
        if (r >= d){ r -= d; q |= (uint64_t)1 << i; }
    }
    return q;
}

static inline int32_t adas_isqrt(int64_t n){    /* floor(sqrt), 나눗셈 없이 비트방식 */
    if (n <= 0) return 0;
    int64_t x = 0, b = 1;
    while (b <= n) b <<= 2;
    while (b > 1){ b >>= 2; int64_t t = x + b; x >>= 1; if (n >= t){ n -= t; x += b; } }
    return (int32_t)x;
}

/* ---- DB 접근 (build_camera_db.py 포맷; 전부 LE 리틀엔디안 가정, ARM LE) ---- */
#define ADAS_DBQ_MAGIC 0x42444341u
typedef struct { int32_t lat_e5, lon_e5; uint8_t limit, type; uint16_t bearing, sec_len10, section_id; } adas_qcam_t;
/* 레코드 16바이트: lat(0) lon(4) limit(8) type(9) bearing(10) 구간길이/10m(12, 0=모름) section_id(14) */
#define ADAS_CAM_SEC_S 4   /* 구간단속 시작 */
#define ADAS_CAM_SEC_E 5   /* 구간단속 끝 */

static inline uint32_t adas_rd32(const uint8_t* p){ return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24); }
static inline int32_t  adas_rdi32(const uint8_t* p){ return (int32_t)adas_rd32(p); }

typedef struct {
    int found; int dist_m; uint8_t limit, type; uint16_t bearing, section_id, sec_len10; int32_t lat_e5, lon_e5;
} adas_qhit_t;

/* db=cameras.bin 전체 버퍼. (lat_e5,lon_e5)=현재위치, head_deg=진행방위(0=북,시계).
 * max_m 이내, 전방 cone(fwd_deg) + 단속방향 일치(dir_deg; bearing 65535=미상은 통과)인 최근접 카메라. */
/* want_type: 0 = 모든 종류, 아니면 그 종류만(구간단속 시작/끝 찾기). */
static inline adas_qhit_t adas_query_type_buf(const uint8_t* db, int32_t lat_e5, int32_t lon_e5,
                                              int head_deg, int max_m, int fwd_deg, int dir_deg, int want_type){
    adas_qhit_t best; best.found = 0; best.dist_m = max_m + 1;
    best.limit = best.type = 0; best.bearing = best.section_id = best.sec_len10 = 0; best.lat_e5 = best.lon_e5 = 0;
    if (!db || adas_rd32(db) != ADAS_DBQ_MAGIC) return best;
    uint32_t count = adas_rd32(db + 8);
    int32_t  min_lat = adas_rdi32(db + 12), min_lon = adas_rdi32(db + 16);
    uint32_t cell = adas_rd32(db + 20), cols = adas_rd32(db + 24), rows = adas_rd32(db + 28);
    uint32_t grid_off = adas_rd32(db + 32), cam_off = adas_rd32(db + 36);
    if (count == 0 || cell == 0 || cols == 0 || rows == 0) return best;
    const uint8_t* grid = db + grid_off;
    const uint8_t* cams = db + cam_off;

    int hx = adas_sin(head_deg), hy = adas_cos(head_deg);     /* 진행 단위벡터 *1e4 (동,북) */
    int cosfwd_q = adas_cos(fwd_deg < 0 ? 0 : fwd_deg);       /* cos(fwd)*1e4 */
    int cosdir_q = adas_cos(dir_deg < 0 ? 0 : dir_deg);       /* cos(dir)*1e4 */

    /* 1.0.6 (사용자 12/19, 제안 검토): 경도 1e-5 의 길이는 위도에 따라 다름(cos) — 고정 901 mm(약 36°)이면 제주·강원 북부에서
       1 km 에 30~40 m 어긋남 → 지금 위도의 cos 로(정수 도, 상수 나눗셈만). 범위 밖이면 예전 값 */
    int latdeg = lat_e5 > 0 ? (int)(lat_e5 / 100000) : 0;
    int mm_lon = (latdeg >= 20 && latdeg <= 60) ? (ADAS_MM_PER_E5_LAT * adas_cos(latdeg)) / 10000 : ADAS_MM_PER_E5_LON;
    /* 셀 반경: max_m 를 셀(=cell e5)당 미터로 나눠. 1.0.6: 셀은 동서로 더 짧으니(경도) 짧은 쪽으로 — 예전엔 위도 길이로 재서
       동서 방향 칸을 약 20 % 덜 봐, 알림 거리 끝의 동쪽·서쪽 카메라를 놓칠 수 있었음 */
    int cell_m = ((int)cell * mm_lon) / 1000;   /* /1000 상수 → 곱셈으로 */
    int reach = cell_m > 0 ? (int)adas_divu((uint64_t)max_m, (uint64_t)cell_m) + 1 : 1;
    /* 격자 칸 번호(내림). DB 범위 서쪽·남쪽(가장 바깥 카메라보다 바깥)이면 음수 — 예전엔 음수를 부호 없는 수로 나눠 엄청 큰 칸 번호가
       되어 아무 카메라도 못 찾았다(가장자리 카메라 바로 옆 1e-5도 바깥에서도). 음수 칸은 아래 루프가 건너뛰고 이웃 칸은 찾는다. */
    long dlon = (long)lon_e5 - min_lon, dlat = (long)lat_e5 - min_lat;
    long col0 = dlon >= 0 ? (long)adas_divu((uint64_t)dlon, (uint64_t)cell)
                          : -(long)adas_divu((uint64_t)(-dlon + (long)cell - 1), (uint64_t)cell);
    long row0 = dlat >= 0 ? (long)adas_divu((uint64_t)dlat, (uint64_t)cell)
                          : -(long)adas_divu((uint64_t)(-dlat + (long)cell - 1), (uint64_t)cell);

    for (long r = row0 - reach; r <= row0 + reach; r++){
        if (r < 0 || r >= (long)rows) continue;
        for (long c = col0 - reach; c <= col0 + reach; c++){
            if (c < 0 || c >= (long)cols) continue;
            uint32_t ci = (uint32_t)(r * (long)cols + c);
            uint32_t s = adas_rd32(grid + ci*4), e = adas_rd32(grid + (ci+1)*4);
            for (uint32_t i = s; i < e && i < count; i++){
                const uint8_t* cp = cams + i * 16u;
                if (want_type && cp[9] != (uint8_t)want_type) continue;
                int32_t clat = adas_rdi32(cp), clon = adas_rdi32(cp + 4);
                { int sk = 0; for (int k = 0; k < g_adasSkipN; k++) if (g_adasSkip[k][0] == clat && g_adasSkip[k][1] == clon) sk = 1;
                  if (sk) continue; }
                int dy_m = ((clat - lat_e5) * ADAS_MM_PER_E5_LAT) / 1000; /* 북 성분 */
                int dx_m = ((clon - lon_e5) * mm_lon) / 1000;             /* 동 성분(1.0.6: 지금 위도의 경도 길이) */
                int64_t d2 = (int64_t)dx_m*dx_m + (int64_t)dy_m*dy_m;
                int dist = adas_isqrt(d2);
                if (dist > max_m || dist >= best.dist_m) continue;
                /* 전방 cone: dot(head,to)/dist >= cos(fwd). dot = hx*dx+hy*dy (스케일 1e4) */
                int64_t dot = (int64_t)hx*dx_m + (int64_t)hy*dy_m;             /* = 1e4*dist*cos(angle) */
                if (dot <= 0) continue;                                       /* 뒤쪽 */
                if (dot < (int64_t)cosfwd_q * dist) continue;                 /* cone 밖 */
                if (g_adasLatMax) {                                           /* 옆 거리 = |head x to| (스케일 1e4) */
                    int64_t cr = (int64_t)hx*dy_m - (int64_t)hy*dx_m;
                    if (cr < 0) cr = -cr;
                    int lim = g_adasLatMax == 2 ? 25 + dist * 5 / 100 : 20 + dist * 18 / 100;
                    if (cr > (int64_t)lim * ADAS_Q_SCALE) continue;
                }
                /* 단속방향: cam bearing 벡터와 head 벡터 dot >= cos(dir)*1e8 */
                uint16_t brg = (uint16_t)(cp[10] | (cp[11] << 8));
                if (brg != 65535){
                    int bx = adas_sin(brg), by = adas_cos(brg);
                    int64_t dotb = (int64_t)hx*bx + (int64_t)hy*by;           /* 1e8*cos(angdiff) */
                    if (dotb < (int64_t)cosdir_q * ADAS_Q_SCALE) continue;
                }
                best.found = 1; best.dist_m = dist; best.lat_e5 = clat; best.lon_e5 = clon;
                best.limit = cp[8]; best.type = cp[9];
                best.bearing = brg; best.section_id = (uint16_t)(cp[14] | (cp[15] << 8));
                best.sec_len10 = (uint16_t)(cp[12] | (cp[13] << 8));
            }
        }
    }
    if (!best.found) best.dist_m = 0;
    return best;
}
static inline adas_qhit_t adas_query_buf(const uint8_t* db, int32_t lat_e5, int32_t lon_e5,
                                         int head_deg, int max_m, int fwd_deg, int dir_deg){
    return adas_query_type_buf(db, lat_e5, lon_e5, head_deg, max_m, fwd_deg, dir_deg, 0);
}

#ifndef ADAS_DB_MAX
#define ADAS_DB_MAX (1024 * 1024)  // 2026-12: 33,000 cameras, about 770 KB
#endif
u8 g_adasDb[ADAS_DB_MAX + 1];
int g_adasDbLen = -1;  // -1 not tried, 0 none / bad, > 0 bytes
void adasLoadDb(const char *name) {
  g_adasDbLen = 0;
  int n = cfgRead(name, (char *)g_adasDb, sizeof g_adasDb);
  if (n <= 0)
    return;
  if (n >= ADAS_DB_MAX) {
    say("wide view: the camera list is larger than its buffer (1 MB): not used");
    return;
  }
  // 'ACDB', and the cameras inside the bytes read (a short read must not send the queries past the end)
  if (n >= 64 && adas_rd32(g_adasDb) == 0x42444341u && adas_rd32(g_adasDb + 36) + adas_rd32(g_adasDb + 8) * 16u <= (u32)n &&
      adas_rd32(g_adasDb + 32) <= (u32)n)
    g_adasDbLen = n;
  char m[120];
  snprintf(m, sizeof m, "wide view: camera list %s: %u cameras, %d bytes%s", name, g_adasDbLen > 0 ? adas_rd32(g_adasDb + 8) : 0u, n,
           g_adasDbLen > 0 ? "" : " (not a camera list)");
  say(m);
}
// the 1.6 renderer's state for the camera query (hud.h hud_cam_tight)
u32 g_remM, g_remMs;  // the iPhone's distance to the destination (route only), and when it was read
u32 g_camSkipMs[4], g_camMin;
int g_camLat, g_camLon, g_camWhyLat, g_camWhyLon;
struct AdasView {
  int curLimit, limitOff, over, mismatch, camFound, camLimit, secActive, secAvg, secLimit;
  u32 camDist, secRemain;
  int sliLimit;  // 1.1.10: the car's own sign reading alone (0 none), not the camera list's
};

// 화면 표기용 거리 반올림: 1km 이상 0.1km, 그 아래 50m(상수 나눗셈만). 매 미터마다 다시 그리지 않게.
u32 adasRoundDist(u32 m) {
  if (m >= 1000) return (m + 50) / 100 * 100;
  return (m + 25) / 50 * 50;
}
// Wide View beta.55 (the user's video 12/18: the camera went at "50 m", before the camera): under 25 m the 50 m step made 0, and 0
// hides the camera (rgwide.cpp: camDist 0 = none), so it went about 25 m short. The camera's own distance: 10 m steps under 100 m,
// never below 10 m, until it is passed or out of the forward cone (rgadas.h above)
u32 adasCamDist(u32 m) {
  if (m >= 100) return adasRoundDist(m);
  u32 r = (m + 5) / 10 * 10;
  return r < 10 ? 10 : r;
}

// 스위치를 읽어 지금 그릴 값을 계산. 그릴 것이 없거나 꺼져 있으면 false.
// MINI: 재생 시험(hud_adas_test) — cameras-test.bin 을 대신 읽는다(adasLoadDb 에 파일 이름)
bool g_adasTestDb;
// MINI: hud_adas_gpssec — 구간단속을 GPS + 공공데이터(시점/종점·길이)로. 상태는 0.5초에 한 번만 갱신(adasView 는 한 틱에 여러 번 불림).
bool g_gsOn;
int g_gsLimit;
u32 g_gsLen, g_gsCm, g_gsMs, g_gsLast, g_gsRemain;
u32 g_gsAppDist, g_gsAppLen, g_gsAppMs, g_gsEndDist, g_gsEndMs;  // MINI: 지나친 시작/끝점 판단(1초 GPS 사이)
int g_gsAppLimit;
u32 g_gsAppFar, g_gsRejMs;  // MINI v1.6.47: 다가오며 본 가장 먼 거리(중간 합류 거르기), 무시 로그 간격
void gpsSection(AdasView &v, const u32 *gp, int ng) {
  if (g_adasDbLen <= 0 || ng < 4)
    return;
  int lat = (int)gp[0], lon = (int)gp[1], head = (int)gp[2], spd = (int)gp[3];
  u32 now = g_aNow;
  if (!g_gsLast || (u32)(now - g_gsLast) >= 500) {
    u32 dt = g_gsLast ? (u32)(now - g_gsLast) : 0;
    if (dt > 5000)
      dt = 5000;
    g_gsLast = now ? now : 1;
    u32 step = (u32)(spd > 0 && spd < 300 ? spd : 0) * dt / 3600;  // 지난 확인 뒤 달린 m
    if (!g_gsOn) {
      // 앞 40m 안에 시작점이면 진입. 또 1초 GPS 사이에 지나쳤을 때(빠르거나 확인이 늦을 때): 300m 안에서 다가오던 시작점이
      // 이제 앞에 없고(뒤로 감), 마지막 거리가 그동안 달린 거리 + 60m 안이면 진입(MINI: 실차 대비)
      // v1.6.47(실차 12/11: 구간 중간에 합류했는데 구간단속이 뜸): 시작점은 진행 방향 선 바로 위(옆 25 m + 5%)만, 그리고 그 선을 따라
      // 80 m 넘게 앞에서부터 다가온 경우에만 진입 — 옆 합류로에서 본선 시작점 곁을 지나가면(실제로 단속 안 받음) 안 잡는다.
      g_adasLatMax = 2;
      adas_qhit_t s = adas_query_type_buf(g_adasDb, lat, lon, head, 300, 60, 60, ADAS_CAM_SEC_S);
      g_adasLatMax = 0;
      bool series = g_gsAppMs && (u32)(now - g_gsAppMs) < 15000;
      bool near = s.found && s.dist_m <= 40;
      bool passed = !near && series && !(s.found && s.dist_m < g_gsAppDist + 20) && g_gsAppDist <= step + 60;
      if ((near || passed) && !(series && g_gsAppFar >= 80)) {
        if (g_log && (!g_gsRejMs || (u32)(now - g_gsRejMs) > 30000))
          logf1("CarPlayMenu: HUD: average speed zone start nearby but not approached along the road (from %u m) - ignored (joined mid-zone?)",
                series ? g_gsAppFar : 0);
        g_gsRejMs = now ? now : 1;
        near = passed = false;
        g_gsAppMs = 0;
        g_gsAppFar = 0;
      }
      if (near || passed) {  // v1.6.47: 이 시작점의 끝점이 뒤에만 있으면(반대 방향 구간) 진입 안 함
        u32 L = near ? (u32)s.sec_len10 * 10 : g_gsAppLen;
        // v1.6.65(실차 12/13 번영로 북쪽): 자료의 길이(1000 m)보다 실제 끝이 멀었음(직선 1.6 km) → 앞 끝을 L×2+1 km 까지 찾음.
        // 전에는 L+500 이라 앞 끝을 못 찾고 반대편 끝(295 m 뒤)만 보여 진짜 구간을 '반대 방향'으로 버렸다.
        int lim = L ? (int)L * 2 + 1000 : 20000;
        adas_qhit_t fe = adas_query_type_buf(g_adasDb, lat, lon, head, lim, 70, 180, ADAS_CAM_SEC_E);
        adas_qhit_t be = adas_query_type_buf(g_adasDb, lat, lon, (head + 180) % 360, lim, 90, 180, ADAS_CAM_SEC_E);
        if (!fe.found && ((be.found && be.dist_m > 60) || L == 0)) {  // v1.6.65: 길이 0 + 앞 끝 없음도(짧은 가짜 구간)
          if (g_log)
            logf1(L == 0 && !(be.found && be.dist_m > 60)
                      ? "CarPlayMenu: HUD: average speed zone start ignored: no length and no end ahead (%u)"
                      : "CarPlayMenu: HUD: average speed zone start ignored: its end is behind (%u m) - the other direction",
                  be.found ? (u32)be.dist_m : 0);
          near = passed = false;
          g_gsAppMs = 0;
          g_gsAppFar = 0;
        }
      }
      if (near || passed) {
        g_gsOn = true;
        g_gsLimit = near ? (int)s.limit : g_gsAppLimit;
        g_gsLen = near ? (u32)s.sec_len10 * 10 : g_gsAppLen;
        g_gsCm = near ? 0 : (u32)(step > g_gsAppDist ? step - g_gsAppDist : 0) * 100;
        g_gsMs = 0;
        g_gsAppMs = 0;
        g_gsAppFar = 0;
        if (g_log)
          logf1(passed ? "CarPlayMenu: HUD: average speed zone entered (limit %u, %u m, from the camera list; start passed between fixes)"
                       : "CarPlayMenu: HUD: average speed zone entered (limit %u, %u m, from the camera list)", (u32)g_gsLimit, g_gsLen);
      } else if (s.found) {
        if (!series || (u32)s.dist_m > g_gsAppFar)  // 새로 다가오기 시작했으면 그 거리부터
          g_gsAppFar = (u32)s.dist_m;
        g_gsAppDist = (u32)s.dist_m;
        g_gsAppLimit = (int)s.limit;
        g_gsAppLen = (u32)s.sec_len10 * 10;
        g_gsAppMs = now ? now : 1;
      } else {
        g_gsAppMs = 0;
        g_gsAppFar = 0;
      }
    } else {
      if (spd > 0 && spd < 300) {
        g_gsCm += (u32)spd * dt / 36;  // km/h × ms ÷ 36 = cm
        g_gsMs += dt;
      }
      u32 trav = g_gsCm / 100;
      g_adasLatMax = 2;  // v1.6.47: 끝점도 진행 방향 선 위만
      adas_qhit_t e = adas_query_type_buf(g_adasDb, lat, lon, head, 300, 60, 60, ADAS_CAM_SEC_E);
      g_adasLatMax = 0;
      bool endPassed = g_gsEndMs && (u32)(now - g_gsEndMs) < 15000 && !(e.found && e.dist_m < g_gsEndDist + 20) && g_gsEndDist <= step + 60;
      if (e.found) {
        g_gsEndDist = (u32)e.dist_m;
        g_gsEndMs = now ? now : 1;
      } else
        g_gsEndMs = 0;
      // v1.6.65: 자료 길이보다 실제 구간이 길 때(번영로: 1000 m 인데 끝은 1.6 km) 길이로 나가지 않고 앞 1.5 km 안의 끝점까지 감
      bool lenOver = g_gsLen && trav > g_gsLen + 300;
      if (lenOver && trav < g_gsLen * 3 + 1000) {
        adas_qhit_t e2 = adas_query_type_buf(g_adasDb, lat, lon, head, 1500, 60, 90, ADAS_CAM_SEC_E);
        if (e2.found)
          lenOver = false;
      }
      if ((e.found && e.dist_m <= 40) || endPassed || lenOver || g_gsMs > 3600000u) {
        g_gsOn = false;
        g_gsEndMs = 0;
        if (g_log)
          logf1("CarPlayMenu: HUD: average speed zone left (%u m in %u s)", trav, g_gsMs / 1000);
      }
    }
    if (g_gsOn) {
      u32 trav = g_gsCm / 100;
      if (g_gsLen && trav < g_gsLen)
        g_gsRemain = g_gsLen - trav;
      else {  // 길이 모름, 또는 길이를 넘음(v1.6.65): 앞 끝점까지
        adas_qhit_t e = adas_query_type_buf(g_adasDb, lat, lon, head, 20000, 60, 90, ADAS_CAM_SEC_E);
        g_gsRemain = e.found ? (u32)e.dist_m : 0;
      }
    }
  }
  {  // MINI v1.6.65: 진단 — 20초마다 위치와 가까운 구간 시작·끝(옆 거리 제한 없이 1 km)을 로그(구간이 안 잡힐 때 원인 찾기)
    static u32 s_diagMs;
    if (g_log && rg_debug_log() && (!s_diagMs || (u32)(now - s_diagMs) > 20000)) {  // Wide View 0.2: with debug_log only
      s_diagMs = now ? now : 1;
      adas_qhit_t ds = adas_query_type_buf(g_adasDb, lat, lon, head, 1000, 90, 180, ADAS_CAM_SEC_S);
      adas_qhit_t de = adas_query_type_buf(g_adasDb, lat, lon, head, 1000, 90, 180, ADAS_CAM_SEC_E);
      char m[200];
      snprintf(m, sizeof m, "CarPlayMenu: HUD: zone check at %d,%d heading %d %d km/h: start ahead %d m (limit %u, %u m), end ahead %d m, in zone %d",
               lat, lon, head, spd, ds.found ? (int)ds.dist_m : -1, ds.found ? (u32)ds.limit : 0u, ds.found ? (u32)ds.sec_len10 * 10 : 0u,
               de.found ? (int)de.dist_m : -1, g_gsOn ? 1 : 0);
      g_log(m);
    }
  }
  if (!g_gsOn)
    return;
  v.secActive = 1;
  v.secLimit = g_gsLimit;
  v.secAvg = g_gsMs >= 5000 ? (int)adas_divu((uint64_t)g_gsCm * 36u, (uint64_t)g_gsMs) : 0;  // 평균 km/h = cm × 36 ÷ ms
  v.secRemain = adasRoundDist(g_gsRemain);
}
bool adasViewNow(AdasView &v) {  // MINI: 계산(그림마다 한 번 — adasView 가 저장해 둠)
  if (has("hud_adas_off") && has("free_adas_off")) return false;  // Wide View 0.2: on unless the menu switched it off (beta.64: both,
  // with and without a route; rgwide.cpp leaves out the one switched off)
  {  // MINI: 재생 시험(hud_adas_test) 켜고 끌 때 DB 다시 읽기 + 구간 상태 초기화
    bool t = has("hud_adas_test");
    if (t != g_adasTestDb) {
      g_adasTestDb = t;
      g_adasDbLen = -1;
      g_gsOn = false;
      g_gsLast = 0;
    }
  }
  if (g_adasDbLen < 0) {
    adasLoadDb(g_adasTestDb ? "cameras-test.bin" : "cameras.bin");  // 1회 로드(없어도 SLI/구간은 그림)
  }

  u32 gp[4];
  int ng = numsRead("hud_adas_gps", gp, 4);
  {  // MINI: hud_adas_stale — 2분 넘게 그대로인 좌표(앱 데모가 남긴 값)는 무시
    static u32 s_gpH, s_gpMs;
    u32 h = (u32)ng * 2654435761u;
    for (int i = 0; i < ng && i < 4; i++)
      h = (h ^ gp[i]) * 16777619u;
    u32 t = g_aNow;
    if (h != s_gpH || !s_gpMs) {
      s_gpH = h;
      s_gpMs = t ? t : 1;
    } else if (ng > 0 && t - s_gpMs > 120000 && !has("hud_adas_hold"))
      ng = 0;
  }
  if (ng < 3 && hmiGps().live && hmiGps().fix == 4) {  // Wide View 0.2: the BMW navigation's GPS (c17), heard by the HMI
    gp[0] = (u32)hmiGps().lat;
    gp[1] = (u32)hmiGps().lon;
    gp[2] = hmiGps().hdg;
    gp[3] = hmiGps().kmh;
    ng = 4;
  }
  int curSpeed = ng >= 4 ? (int)gp[3] : -1;
  {  // 1.0.6 (사용자 12/19, 제안 검토): 10 km/h 아래(신호 대기·기어가기)에선 GPS 방향이 튀어 떠 있던 카메라가 시야각 밖으로 나간
     // 것처럼 꺼졌다 켜짐 → 저속에선 마지막으로 믿을 만했던 방향을 그대로 씀(구간단속 계산도 같은 방향)
    static int s_hdg = -1;
    if (ng >= 3) {
      if (curSpeed >= 0 && curSpeed < 10 && s_hdg >= 0)
        gp[2] = (u32)s_hdg;
      else if (curSpeed < 0 || curSpeed >= 10)
        s_hdg = (int)gp[2];
    }
  }

  // v2: KAFAS/SLI 실시간 제한속도 + 표지판 종류
  u32 sv[2];
  int nsli = numsRead("hud_adas_sli", sv, 2);
  int sliLimit = nsli >= 1 ? (int)sv[0] : 0;
  int signType = nsli >= 2 ? (int)sv[1] : 0;

  // 전방 최근접 카메라(공공데이터 DB + 위치)
  adas_qhit_t h; h.found = 0; h.limit = 0; h.type = 0; h.dist_m = 0;
  const char *hideWhy = 0;  // Wide View beta.41: why a camera that was up went (logged below)
  if (g_adasDbLen > 0 && ng >= 3) {
    // 실차(12/10): 2 km 앞까지 찾으니 서울 시내에선 경고가 거의 끊이지 않았다 → 시속 80 미만 700 m, 이상 1200 m(순정 내비와 비슷)
    u32 now = g_aNow;
    for (int k = 0; k < g_adasSkipN; k++)  // MINI: hud_cam_tight — 뺀 카메라는 2분 뒤 다시
      if ((u32)(now - g_camSkipMs[k]) > 120000) {
        g_adasSkip[k][0] = g_adasSkip[g_adasSkipN - 1][0];
        g_adasSkip[k][1] = g_adasSkip[g_adasSkipN - 1][1];
        g_camSkipMs[k] = g_camSkipMs[g_adasSkipN - 1];
        g_adasSkipN--;
        k--;
      }
    g_adasLatMax = 1;  // MINI: hud_eta_fix/hud_cam_tight — 옆으로 먼 카메라(다른 길) 빼기(20 m + 18%)
    h = adas_query_buf(g_adasDb, (int32_t)gp[0], (int32_t)gp[1], (int)gp[2], curSpeed >= 80 ? 1200 : 700, 60, 90);
    g_adasLatMax = 0;
    // Wide View beta.45 (the user 12/17: the camera warning went before the camera, on a bend): the tight side filter and the
    // 60-degree cone are for finding a new camera; one already up stays while it is still ahead in a wider cone (75 degrees, no
    // side filter, up to 1200 m), until it is passed or moves away (below). Another camera found by the tight query comes first.
    if (!h.found && g_camLat) {
      adas_qhit_t k = adas_query_buf(g_adasDb, (int32_t)gp[0], (int32_t)gp[1], (int)gp[2], 1200, 75, 90);
      if (k.found && k.lat_e5 == g_camLat && k.lon_e5 == g_camLon)
        h = k;
    }
    if (h.found) {
      const char *why = 0;
      bool same = h.lat_e5 == g_camLat && h.lon_e5 == g_camLon;
      bool remFresh = g_remM && now - g_remMs < 3000;  // 아이폰 남은 거리(길안내 중, 3초 안에 읽은 것)
      if (same && (u32)h.dist_m < g_camMin)
        g_camMin = (u32)h.dist_m;
      // beta.41 (the user 12/17: a merge lane, then the merge, then a right turn: the camera went and never came back): a ramp bends,
      // so the straight distance to a camera on the main road grows for a while; that put it on the skip list for 2 minutes. Passed
      // only once it had come within 80 m (the user: tight, no mistakes; driving past one, the closest reading is a few tens of metres);
      // moving away (50 m further than its closest, the user) from further off hides it for now and it shows again on the way closer
      bool away = false;
      if (same && (u32)h.dist_m > g_camMin + 50 && g_camMin > 80) {
        h.found = 0;  // for now (no log: every tick); not skipped, and still followed (closest kept), so it comes back closer
        away = true;
        hideWhy = "moving away while still far (hidden for now)";
      } else if (same && (u32)h.dist_m > g_camMin + 50) {
        why = "passed";
        if (g_adasSkipN == ADAS_SKIP_MAX) {  // 꽉 참: 가장 오래된 것(0)을 버리고 당김
          for (int j = 0; j + 1 < ADAS_SKIP_MAX; j++) {
            g_adasSkip[j][0] = g_adasSkip[j + 1][0];
            g_adasSkip[j][1] = g_adasSkip[j + 1][1];
            g_camSkipMs[j] = g_camSkipMs[j + 1];
          }
          g_adasSkipN--;
        }
        int k = g_adasSkipN++;
        g_adasSkip[k][0] = h.lat_e5;
        g_adasSkip[k][1] = h.lon_e5;
        g_camSkipMs[k] = now ? now : 1;
      } else if (!same && curSpeed >= 0 && curSpeed < 15)
        h.found = 0;  // 기어가는 중엔 새 안내 시작 안 함(매 틱이라 로그 없음)
      else if (remFresh && g_remM <= 100)
        why = "arriving";
      else if (remFresh && (u32)h.dist_m > g_remM + 30)
        why = "beyond the destination";
      if (why) {
        hideWhy = why;
        if (g_log && rg_debug_log() && !(g_camWhyLat == h.lat_e5 && g_camWhyLon == h.lon_e5)) {  // 같은 카메라는 한 번만 로그
          char m[160];
          snprintf(m, sizeof m, "CarPlayMenu: HUD: camera %u m (limit %u) not shown: %s (closest %u m, to go %u m)", (u32)h.dist_m,
                   (u32)h.limit, why, same ? g_camMin : (u32)h.dist_m, g_remM);
          g_log(m);
          g_camWhyLat = h.lat_e5;
          g_camWhyLon = h.lon_e5;
        }
        h.found = 0;
      }
      if (h.found && !same) {
        g_camLat = h.lat_e5;
        g_camLon = h.lon_e5;
        g_camMin = (u32)h.dist_m;
      }
      if (!h.found && same && !away)
        g_camLat = g_camLon = 0;
    } else
      g_camLat = g_camLon = 0;
  }

  // v2 교차검증: 실시간 제한(SLI) 우선, 없으면 카메라 DB 제한. 둘 다 있고 다르면 mismatch.
  v.curLimit = (sliLimit > 0) ? sliLimit : (h.found ? (int)h.limit : 0);
  v.sliLimit = sliLimit > 0 ? sliLimit : 0;
  v.mismatch = (sliLimit > 0 && h.found && h.limit > 0 && sliLimit != (int)h.limit);
  v.limitOff = (signType == 1);                         // 제한해제 표지
  v.over = (curSpeed > 0 && v.curLimit > 0 && curSpeed > v.curLimit);
  v.camFound = (h.found && h.type != 0);
  v.camLimit = (int)h.limit;
  v.camDist = v.camFound ? adasCamDist((u32)h.dist_m) : 0;  // beta.55: never 0 while it is up
  {  // 1.1.22 (12/27): the camera list's cameras are not drawn since 1.1.10 (the app's screen only), so their "camera up / gone /
    // not shown" lines only with debug_log (they read as if the HUD had shown them).
    // Wide View beta.41 (the user 12/17: the camera warning goes when the turn changes or the picture changes): when the camera that
    // was up goes, one line with why and where (40 at most): no longer in the forward cone (a turn, the heading), a reason above, or
    // the GPS gone
    static int s_upLat, s_upLon, s_upN;
    static u32 s_upDist, s_upLimit;
    bool up = v.camFound != 0 && v.camDist != 0;  // beta.55: as drawn (rgwide.cpp shows none at 0)
    if (up && (h.lat_e5 != s_upLat || h.lon_e5 != s_upLon) && g_log && rg_debug_log() && s_upN < 40) {
      s_upN++;
      char m[160];
      snprintf(m, sizeof m, "CarPlayMenu: HUD: camera up: %u m, limit %u (at %d,%d heading %d %d km/h)", (u32)h.dist_m, (u32)h.limit,
               (int)gp[0], (int)gp[1], (int)gp[2], curSpeed);
      g_log(m);
    }
    if (s_upLat && (!up || h.lat_e5 != s_upLat || h.lon_e5 != s_upLon) && g_log && rg_debug_log() && s_upN < 40) {
      s_upN++;
      char m[220];
      snprintf(m, sizeof m, "CarPlayMenu: HUD: camera gone (was %u m, limit %u): %s; at %d,%d heading %d %d km/h, to go %u m%s",
               s_upDist, s_upLimit,
               up ? "another camera now" : hideWhy ? hideWhy : ng < 3 ? "no GPS" : h.found ? "not a camera type" : "not ahead any more",
               ng >= 3 ? (int)gp[0] : 0, ng >= 3 ? (int)gp[1] : 0, ng >= 3 ? (int)gp[2] : -1, curSpeed, g_remM,
               g_adasDbLen > 0 ? "" : ", no camera list");
      g_log(m);
    }
    s_upLat = up ? h.lat_e5 : 0, s_upLon = up ? h.lon_e5 : 0;
    s_upDist = up ? (u32)h.dist_m : 0, s_upLimit = up ? (u32)h.limit : 0;
  }

  // v3: 구간단속 상태(외부 피드가 평균/남은거리 계산해 써 줌)
  u32 sc[4];
  int nsec = numsRead("hud_adas_section", sc, 4);
  v.secActive = nsec >= 1 ? (int)sc[0] : 0;
  v.secAvg    = nsec >= 2 ? (int)sc[1] : 0;
  v.secRemain = nsec >= 3 ? adasRoundDist(sc[2]) : 0;
  v.secLimit  = nsec >= 4 ? (int)sc[3] : 0;
  if (nsec < 1)  // MINI: 피드가 구간 상태를 안 써 주면 GPS + 공공데이터로(hud_adas_gpssec)
    gpsSection(v, gp, ng);

  return v.curLimit > 0 || v.limitOff || v.camFound || v.secActive;
}
// MINI: 지금 그릴 ADAS 값(이번 세대에 처음 부를 때만 계산). 그릴 것이 없거나 꺼져 있으면 false.
u32 g_adasGen = 1, g_adasViewGen;
AdasView g_adasViewV;
bool g_adasViewOk;
inline void adasNewPass() { g_adasGen++; }
bool adasView(AdasView &v) {
  if (g_adasViewGen != g_adasGen) {
    g_adasViewOk = adasViewNow(g_adasViewV);
    g_adasViewGen = g_adasGen;
  }
  v = g_adasViewV;
  return g_adasViewOk;
}
