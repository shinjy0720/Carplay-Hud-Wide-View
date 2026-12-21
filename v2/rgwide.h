/* rgwide.h — CarPlay HUD Wide View on nbtevo-carplay-advanced 2.0 (librghook-chs.so, in mm-ipod).

   2.0 sends nothing on MOST itself: the clusterhud service owns the HUD. Wide View is one 248 x 116 picture, so it goes to the
   service as a bitmap (chs_bitmap) in the HUD's MAP area: on the MINI F5x HUD that is the junction view 0x13 of frame 3, and while a
   MAP picture is up the service hides the guidance frame (its quirk FRAMES_EXCL), exactly what Wide View 0.1 did by hand on 1.6.5.

   rghook.c (patched by v2/patch20.py) hands the extras that rg_view lacks (next maneuver, arrival time, remaining distance, the song);
   rgchs.c's worker calls rgw_event() for every service event and rgw_step() every cycle; rgw_owns_hud() tells it to leave the HUD's
   GUIDANCE drawing alone while Wide View holds the HUD. */
#ifndef RGWIDE_H
#define RGWIDE_H

#ifdef __cplusplus
extern "C" {
#endif

struct rg_view;
struct chs;
struct chs_caps;
struct chs_event;

/* rghook.c: what Wide View needs beyond rg_view, under rghook's lock */
struct rg_wide {
  unsigned has_next, next_type, next_side, next_step; /* the maneuver after the current one: iAP2 type, side, its step length (m) */
  int next_angle;
  char next_road[128];
  char eta_s[40], rem_s[32];                  /* the iPhone's own texts: "오후 3:07", "4.3 km" (eta_s: field 6, often not text) */
  unsigned eta, rem_units;                    /* 0x5201 field 5 arrival (Unix seconds), field 9 the remaining distance's unit
                                                 (0 km, 1 mi, 2 m, 3 yd, 4 ft): a Korean iPhone sends field 8 as "5.7" alone */
  char title[128], artist[128];               /* NowPlayingUpdate (0x5001): the song now */
  unsigned song_seq, song_known;              /* song_seq counts changes after the first song of the session */
};
int rg_wide_get(struct rg_wide *w);

int rgw_on(void);                                   /* the menu: Wide View on (no switch file wideview_off) */
void rgw_event(const struct chs_event *ev);
/* route: a maneuver is shown (rgchs.c "show" or "keep"); have / v as rg_view_get gave them */
void rgw_step(struct chs *c, const struct chs_caps *caps, const struct rg_view *v, int have, int route, unsigned now);
int rgw_owns_hud(void);
int rgw_fast(void);                                 /* 1.0.11: the shift gauge is up: the worker runs every 40 ms */
int rgw_display(void);                              /* the display Wide View draws on: the HUD, or 0 on the MINI digital cluster */
void rgw_remove(struct chs *c);
/* 0.2.0-beta.28: the service stopped answering: the session closed and opened again (chs_open starts the service if it is gone);
   1 = a new session in *c, 0 = given up (6 times, 15 s apart) */
int rgw_reopen(struct chs **c, unsigned now);

#ifdef __cplusplus
}
#endif
#endif
