// sckind.h — Wide View 1.1.38: the kind word under the screen camera (rgwide.cpp screenCamRead), on its own so it can be tested alone.
// 1.1.34 (12/28 TMAP, "the text under the camera blinks"): one warning read as 신호 / unknown / 박스 by turns (5 0 5 2 5 ...) changed the
// word each second. So, while a warning shows with the same limit: an unknown kind (0) never replaces a known one, and another kind
// shows once it is read twice in a row (an unknown read between the two does not count). 1.1.34 cleared the waiting kind on the very
// read that set it, so a second kind never showed (the word stayed what the first two reads said, 박스형 for a 신호 camera).
#ifndef WV_SCKIND_H
#define WV_SCKIND_H
// shown: the kind shown now; pend: the other kind read once (-1 none), updated; kind: this read's. Returns the kind to show.
static inline int scKindPick(int shown, int *pend, int kind) {
  if (kind == shown) {
    *pend = -1;
    return shown;
  }
  if (kind == 0)
    return shown;
  if (kind != *pend) {
    *pend = kind;
    return shown;
  }
  *pend = -1;  // read twice in a row: shown
  return kind;
}
#endif
