// sim20/rgadas.h — the simulator's stand-in for v2/rgadas.h (included by rgwide.cpp in the same place and namespace).
// On the unit rgadas.h computes the camera / zone from the HMI's GPS and cameras.bin; here the page sets the result (AdasView)
// directly. Everything rgwide.cpp uses from it is here with the same names: g_aNow, HmiGps / hmiGps, g_remM / g_remMs,
// AdasView, adasViewNow (off with the switch hud_adas_off, as the real one).
u32 g_aNow;
struct HmiGps {
  bool live;
  u32 seq, fix, hdg, kmh, ign;
  int lat, lon;
  u32 seenMs, readMs;
};
HmiGps g_hg;  // seq 0: no GPS file (the engine-start reset of the driving time is the page's driveMin instead)
const HmiGps &hmiGps() { return g_hg; }
u32 g_remM, g_remMs;
struct AdasView {
  int curLimit, limitOff, over, mismatch, camFound, camLimit, secActive, secAvg, secLimit;
  u32 camDist, secRemain;
  int sliLimit;  // 1.1.10: the car's own sign reading alone (0 none), not the camera list's
};
struct SimAv {
  bool on;
  AdasView v;
};
SimAv g_simAv;
bool adasViewNow(AdasView &v) {
  if (has("hud_adas_off") || !g_simAv.on)
    return false;
  v = g_simAv.v;
  return true;
}
int g_adasDbLen = 0;  // beta.18: the status line (no camera list in the simulator)
