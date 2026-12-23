#!/usr/bin/env python3
"""1.0.17: the HUD service after v2/chs_swap.py, its real MOST back end on this computer (clusterhud's own fake link, tests/most):
pictures one after another, and the RemoveAll (220) calls between them counted. MINI digital cluster (6WB): one clear before the first
picture, none after (the HUD went dark at every picture, car video 12/23); bmp_noclear 0: a clear each time, as before. MINI 6WA: in turn
on 0x13 / 0x14, no clear. After a picture was taken down the next one clears again.

    CLUSTERHUD_SVC=<out>/work20/clusterhud-svc python3 v2/test_chs_noclear.py
"""
import glob
import os
import subprocess
import tempfile

T = os.environ['CLUSTERHUD_SVC']
MAIN = r'''
static void pics(const char *fam, const char *nocl, uint8_t disp, int n, int clears, int c05)
{
  static uint32_t px[248 * 116];
  struct chs_picture p; struct chs_limit lim; int k; unsigned i;
  wipe(); set_pref("family", fam); if (nocl) set_pref("bmp_noclear", nocl);
  if (disp == CHS_DISPLAY_CLUSTER) cluster(0x0101, 0); else cluster(0x0101, 0);
  CHECK(open_be() == 0); run(500); clear_log();
  memset(&p, 0, sizeof p); p.w = 248; p.h = 116; p.stride = 248 * 4; p.argb = px;
  for (k = 0; k < n; k++) {
    for (i = 0; i < 248 * 116; i++) px[i] = 0xFF000000u | (i * (k + 1));
    CHECK(B->show_bitmap(C, disp, CHS_AREA_MAP, &p, &lim) == CHS_OK); run(2500);
  }
  printf("%s noclear=%s: %d pictures, %d clears, %d c05\n", fam, nocl ? nocl : "-", n, count("220:0013") + count("220:0014"), count("c05:0013") + count("c05:0014"));
  CHECK(count("220:0013") + count("220:0014") == clears);
  CHECK(c05 < 0 || count("c05:0013") + count("c05:0014") >= c05);
  if (!strcmp(fam, "mini-digital") && !nocl) { /* taken down, then up again: shown with its frame again */
    B->clear(C, disp, CHS_AREA_MAP); run(3000); clear_log();
    CHECK(B->show_bitmap(C, disp, CHS_AREA_MAP, &p, &lim) == CHS_OK); run(2500);
    CHECK(count("220:0013") == 1 && count("204:001301") == 1 && count("20e:00140013") == 1);
  }
  close_be();
}
/* 1.0.20: a picture whose batch (switch bmp_tx 4, or a 6WA) goes unanswered 3 s (type already decided) is sent again at once, not left off until a later one */
static void dropped(void)
{
  static uint32_t px[248 * 116];
  struct chs_picture p; struct chs_limit lim; unsigned i;
  wipe(); set_pref("family", "mini-digital"); set_pref("bmp_tx", "4"); cluster(0x0101, 0);   /* pictures in the type 4 batches */
  CHECK(open_be() == 0); run(500);
  memset(&p, 0, sizeof p); p.w = 248; p.h = 116; p.stride = 248 * 4; p.argb = px;
  for (i = 0; i < 248 * 116; i++) px[i] = 0xFF000000u | i;
  CHECK(B->show_bitmap(C, CHS_DISPLAY_CLUSTER, CHS_AREA_MAP, &p, &lim) == CHS_OK); run(2500);   /* the type decided, the picture up */
  for (i = 0; i < 248 * 116; i++) px[i] = 0xFF000000u | (i * 7);
  clear_log();
  F->silent_batch = 1;
  CHECK(B->show_bitmap(C, CHS_DISPLAY_CLUSTER, CHS_AREA_MAP, &p, &lim) == CHS_OK); run(3500);   /* unanswered: dropped */
  printf("dropped: batches %d, again %u\n", count("batch"), bcount("picture dropped: sent again"));
  CHECK(bcount("picture dropped: sent again") == 1);
  CHECK(count("batch") >= 2 && count("c05:0013") >= 2);   /* the same picture went again at once, in a new batch */
  F->silent_batch = 0;
  run(2500);
  close_be();
}
int main(void)
{
  snprintf(g_home, sizeof g_home, "%s", getenv("CLUSTERHUD_HOME"));
  pics("mini-digital", 0, CHS_DISPLAY_CLUSTER, 5, 1, 5);
  pics("mini-digital", "0", CHS_DISPLAY_CLUSTER, 5, 5, 5);
  pics("mini-f5x-hud", 0, CHS_DISPLAY_HUD, 5, 0, 5);
  dropped();
  printf("%d failed\n", g_fail);
  return g_fail != 0;
}
'''
with tempfile.TemporaryDirectory() as d:
    src = open(T + '/tests/most/test_most.c', encoding='utf-8').read()
    assert src.count('int main(void)\n') == 1
    src = src.replace('int main(void)\n', 'int upstream_main(void);\nint upstream_main(void)\n') + MAIN
    t = os.path.join(d, 'test_noclear.c')
    open(t, 'w', encoding='utf-8').write(src)
    os.makedirs(d + '/home')
    inc = ['-I' + T + '/' + x for x in ('include', 'src/proto', 'src/backend', 'src/svc', 'tests/most', 'tests')]
    subprocess.check_call(['cc', '-std=gnu99', '-w', '-DCHS_HOST', *inc, '-o', d + '/t', *glob.glob(T + '/src/backend/most_hudterm/*.c'),
                           T + '/src/backend/null/null.c', *glob.glob(T + '/src/profile/*.c'), T + '/src/render/text.c',
                           T + '/tests/most/render_stub.c', t])
    subprocess.check_call([d + '/t'], env=dict(os.environ, CLUSTERHUD_HOME=d + '/home'), timeout=120)
assert open(T + '/VERSION').read().strip() == '0.5.21'
print('test_chs_noclear: ok')
