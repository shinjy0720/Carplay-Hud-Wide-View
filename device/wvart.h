/* wvart.h: album art for the Wide View song line (C, freestanding: no libc, no division by a variable).
   The iPhone sends the now-playing artwork as a JPEG over the iAP2 file transfer session (file type 0x0002) when the head unit asked
   for it (MediaItem attribute 26 in StartNowPlayingUpdates). wvart_decode turns it into RGB squares (WVART_N, and WVART_BIG when asked):
   picojpeg (public domain, Rich Geldreich; baseline JPEG only, progressive files are refused) decodes it at 1/8 size (one pixel per
   8x8 block, the AC coefficients are skipped), the centre square is cut and box-averaged down. Used by rghook.c (the head unit) and
   tools/wideview-sim (the simulator), so both make the same picture. */
#ifndef WVART_H
#define WVART_H
#define WVART_N 20    /* the song line's art */
#define WVART_BIG 48  /* no route, no car: the now-playing art */
#define WVART_SRC 160  /* the 1/8 picture kept: up to 1280 px JPEGs (bigger ones: the top left 1280 px) */
/* picojpeg's own static names, prefixed: rghook.c has an init() of its own */
#define addAndClamp wvpj_addAndClamp
#define arithmeticRightShift8L wvpj_arithmeticRightShift8L
#define arithmeticRightShiftN16 wvpj_arithmeticRightShiftN16
#define checkHuffTables wvpj_checkHuffTables
#define checkQuantTables wvpj_checkQuantTables
#define clamp wvpj_clamp
#define convertCb wvpj_convertCb
#define convertCr wvpj_convertCr
#define copyY wvpj_copyY
#define createWinogradQuant wvpj_createWinogradQuant
#define decodeNextMCU wvpj_decodeNextMCU
#define fillInBuf wvpj_fillInBuf
#define findEOI wvpj_findEOI
#define fixInBuffer wvpj_fixInBuffer
#define gBitBuf wvpj_gBitBuf
#define gBitsLeft wvpj_gBitsLeft
#define gCallbackStatus wvpj_gCallbackStatus
#define gCoeffBuf wvpj_gCoeffBuf
#define gCompACTab wvpj_gCompACTab
#define gCompDCTab wvpj_gCompDCTab
#define gCompHSamp wvpj_gCompHSamp
#define gCompIdent wvpj_gCompIdent
#define gCompList wvpj_gCompList
#define gCompQuant wvpj_gCompQuant
#define gCompVSamp wvpj_gCompVSamp
#define gCompsInFrame wvpj_gCompsInFrame
#define gCompsInScan wvpj_gCompsInScan
#define gHuffTab0 wvpj_gHuffTab0
#define gHuffTab1 wvpj_gHuffTab1
#define gHuffTab2 wvpj_gHuffTab2
#define gHuffTab3 wvpj_gHuffTab3
#define gHuffVal0 wvpj_gHuffVal0
#define gHuffVal1 wvpj_gHuffVal1
#define gHuffVal2 wvpj_gHuffVal2
#define gHuffVal3 wvpj_gHuffVal3
#define gImageXSize wvpj_gImageXSize
#define gImageYSize wvpj_gImageYSize
#define gInBuf wvpj_gInBuf
#define gInBufLeft wvpj_gInBufLeft
#define gInBufOfs wvpj_gInBufOfs
#define gLastDC wvpj_gLastDC
#define gMCUBufB wvpj_gMCUBufB
#define gMCUBufG wvpj_gMCUBufG
#define gMCUBufR wvpj_gMCUBufR
#define gMCUOrg wvpj_gMCUOrg
#define gMaxBlocksPerMCU wvpj_gMaxBlocksPerMCU
#define gMaxMCUSPerCol wvpj_gMaxMCUSPerCol
#define gMaxMCUSPerRow wvpj_gMaxMCUSPerRow
#define gMaxMCUXSize wvpj_gMaxMCUXSize
#define gMaxMCUYSize wvpj_gMaxMCUYSize
#define gNextRestartNum wvpj_gNextRestartNum
#define gQuant0 wvpj_gQuant0
#define gQuant1 wvpj_gQuant1
#define gReduce wvpj_gReduce
#define gRestartInterval wvpj_gRestartInterval
#define gRestartsLeft wvpj_gRestartsLeft
#define gScanType wvpj_gScanType
#define gTemFlag wvpj_gTemFlag
#define gValidHuffTables wvpj_gValidHuffTables
#define gValidQuantTables wvpj_gValidQuantTables
#define g_pNeedBytesCallback wvpj_g_pNeedBytesCallback
#define getBit wvpj_getBit
#define getBits wvpj_getBits
#define getBits1 wvpj_getBits1
#define getBits2 wvpj_getBits2
#define getChar wvpj_getChar
#define getExtendOffset wvpj_getExtendOffset
#define getExtendTest wvpj_getExtendTest
#define getHuffTable wvpj_getHuffTable
#define getHuffVal wvpj_getHuffVal
#define getMaxHuffCodes wvpj_getMaxHuffCodes
#define getOctet wvpj_getOctet
#define huffCreate wvpj_huffCreate
#define huffDecode wvpj_huffDecode
#define huffExtend wvpj_huffExtend
#define idctCols wvpj_idctCols
#define idctRows wvpj_idctRows
#define imul_b1_b3 wvpj_imul_b1_b3
#define imul_b2 wvpj_imul_b2
#define imul_b4 wvpj_imul_b4
#define imul_b5 wvpj_imul_b5
#define init wvpj_init
#define initFrame wvpj_initFrame
#define initScan wvpj_initScan
#define locateSOFMarker wvpj_locateSOFMarker
#define locateSOIMarker wvpj_locateSOIMarker
#define locateSOSMarker wvpj_locateSOSMarker
#define nextMarker wvpj_nextMarker
#define processMarkers wvpj_processMarkers
#define processRestart wvpj_processRestart
#define readDHTMarker wvpj_readDHTMarker
#define readDQTMarker wvpj_readDQTMarker
#define readDRIMarker wvpj_readDRIMarker
#define readSOFMarker wvpj_readSOFMarker
#define readSOSMarker wvpj_readSOSMarker
#define replicateSignBit16 wvpj_replicateSignBit16
#define skipVariableMarker wvpj_skipVariableMarker
#define stuffChar wvpj_stuffChar
#define subAndClamp wvpj_subAndClamp
#define transformBlock wvpj_transformBlock
#define transformBlockReduce wvpj_transformBlockReduce
#define upsampleCb wvpj_upsampleCb
#define upsampleCbH wvpj_upsampleCbH
#define upsampleCbV wvpj_upsampleCbV
#define upsampleCr wvpj_upsampleCr
#define upsampleCrH wvpj_upsampleCrH
#define upsampleCrV wvpj_upsampleCrV
#include "third_party/picojpeg.c"
#undef addAndClamp
#undef arithmeticRightShift8L
#undef arithmeticRightShiftN16
#undef checkHuffTables
#undef checkQuantTables
#undef clamp
#undef convertCb
#undef convertCr
#undef copyY
#undef createWinogradQuant
#undef decodeNextMCU
#undef fillInBuf
#undef findEOI
#undef fixInBuffer
#undef gBitBuf
#undef gBitsLeft
#undef gCallbackStatus
#undef gCoeffBuf
#undef gCompACTab
#undef gCompDCTab
#undef gCompHSamp
#undef gCompIdent
#undef gCompList
#undef gCompQuant
#undef gCompVSamp
#undef gCompsInFrame
#undef gCompsInScan
#undef gHuffTab0
#undef gHuffTab1
#undef gHuffTab2
#undef gHuffTab3
#undef gHuffVal0
#undef gHuffVal1
#undef gHuffVal2
#undef gHuffVal3
#undef gImageXSize
#undef gImageYSize
#undef gInBuf
#undef gInBufLeft
#undef gInBufOfs
#undef gLastDC
#undef gMCUBufB
#undef gMCUBufG
#undef gMCUBufR
#undef gMCUOrg
#undef gMaxBlocksPerMCU
#undef gMaxMCUSPerCol
#undef gMaxMCUSPerRow
#undef gMaxMCUXSize
#undef gMaxMCUYSize
#undef gNextRestartNum
#undef gQuant0
#undef gQuant1
#undef gReduce
#undef gRestartInterval
#undef gRestartsLeft
#undef gScanType
#undef gTemFlag
#undef gValidHuffTables
#undef gValidQuantTables
#undef g_pNeedBytesCallback
#undef getBit
#undef getBits
#undef getBits1
#undef getBits2
#undef getChar
#undef getExtendOffset
#undef getExtendTest
#undef getHuffTable
#undef getHuffVal
#undef getMaxHuffCodes
#undef getOctet
#undef huffCreate
#undef huffDecode
#undef huffExtend
#undef idctCols
#undef idctRows
#undef imul_b1_b3
#undef imul_b2
#undef imul_b4
#undef imul_b5
#undef init
#undef initFrame
#undef initScan
#undef locateSOFMarker
#undef locateSOIMarker
#undef locateSOSMarker
#undef nextMarker
#undef processMarkers
#undef processRestart
#undef readDHTMarker
#undef readDQTMarker
#undef readDRIMarker
#undef readSOFMarker
#undef readSOSMarker
#undef replicateSignBit16
#undef skipVariableMarker
#undef stuffChar
#undef subAndClamp
#undef transformBlock
#undef transformBlockReduce
#undef upsampleCb
#undef upsampleCbH
#undef upsampleCbV
#undef upsampleCr
#undef upsampleCrH
#undef upsampleCrV

static const unsigned char *wvart_src;
static unsigned wvart_len, wvart_pos;
static unsigned char wvart_need(unsigned char *buf, unsigned char size, unsigned char *got, void *d) {
  unsigned n = wvart_len - wvart_pos;
  (void)d;
  if (n > size)
    n = size;
  for (unsigned i = 0; i < n; i++)
    buf[i] = wvart_src[wvart_pos + i];
  wvart_pos += n;
  *got = (unsigned char)n;
  return 0;
}
static const unsigned wvart_recip[257] = { 0, 65536, 32768, 21845, 16384, 13107, 10922, 9362, 8192, 7281, 6553, 5957, 5461, 5041, 4681, 4369, 4096, 3855, 3640, 3449, 3276, 3120, 2978, 2849, 2730, 2621, 2520, 2427, 2340, 2259, 2184, 2114, 2048, 1985, 1927, 1872, 1820, 1771, 1724, 1680, 1638, 1598, 1560, 1524, 1489, 1456, 1424, 1394, 1365, 1337, 1310, 1285, 1260, 1236, 1213, 1191, 1170, 1149, 1129, 1110, 1092, 1074, 1057, 1040, 1024, 1008, 992, 978, 963, 949, 936, 923, 910, 897, 885, 873, 862, 851, 840, 829, 819, 809, 799, 789, 780, 771, 762, 753, 744, 736, 728, 720, 712, 704, 697, 689, 682, 675, 668, 661, 655, 648, 642, 636, 630, 624, 618, 612, 606, 601, 595, 590, 585, 579, 574, 569, 564, 560, 555, 550, 546, 541, 537, 532, 528, 524, 520, 516, 512, 508, 504, 500, 496, 492, 489, 485, 481, 478, 474, 471, 468, 464, 461, 458, 455, 451, 448, 445, 442, 439, 436, 434, 431, 428, 425, 422, 420, 417, 414, 412, 409, 407, 404, 402, 399, 397, 394, 392, 390, 387, 385, 383, 381, 378, 376, 374, 372, 370, 368, 366, 364, 362, 360, 358, 356, 354, 352, 350, 348, 346, 344, 343, 341, 339, 337, 336, 334, 332, 330, 329, 327, 326, 324, 322, 321, 319, 318, 316, 315, 313, 312, 310, 309, 307, 306, 304, 303, 302, 300, 299, 297, 296, 295, 293, 292, 291, 289, 288, 287, 286, 284, 283, 282, 281, 280, 278, 277, 276, 275, 274, 273, 271, 270, 269, 268, 267, 266, 265, 264, 263, 262, 261, 260, 259, 258, 257, 256 };
static unsigned char wvart_small[WVART_SRC * WVART_SRC * 3];
/* the centre square of the 1/8 picture box-averaged to N x N (two sizes, each with a constant divisor) */
#define WVART_FIT(NAME, N)                                                                           \
  static void NAME(unsigned s, unsigned x0, unsigned y0, unsigned char *rgb) {                     \
    for (unsigned oy = 0; oy < (N); oy++)                                                          \
      for (unsigned ox = 0; ox < (N); ox++) {                                                      \
        unsigned sx0 = x0 + ox * s / (N), sx1 = x0 + (ox + 1) * s / (N);                          \
        unsigned sy0 = y0 + oy * s / (N), sy1 = y0 + (oy + 1) * s / (N);                          \
        if (sx1 <= sx0)                                                                            \
          sx1 = sx0 + 1;                                                                           \
        if (sy1 <= sy0)                                                                            \
          sy1 = sy0 + 1;                                                                           \
        unsigned r = 0, g = 0, b = 0, c = 0;                                                       \
        for (unsigned y = sy0; y < sy1; y++)                                                       \
          for (unsigned x = sx0; x < sx1; x++) {                                                   \
            const unsigned char *p = wvart_small + (y * WVART_SRC + x) * 3;                        \
            r += p[0], g += p[1], b += p[2], c++;                                                  \
          }                                                                                        \
        if (c > 256)                                                                               \
          c = 256;                                                                                 \
        unsigned char *d = rgb + (oy * (N) + ox) * 3;                                              \
        d[0] = (unsigned char)((r * wvart_recip[c]) >> 16);                                        \
        d[1] = (unsigned char)((g * wvart_recip[c]) >> 16);                                        \
        d[2] = (unsigned char)((b * wvart_recip[c]) >> 16);                                        \
      }                                                                                            \
  }
WVART_FIT(wvart_fit20, WVART_N)
WVART_FIT(wvart_fit48, WVART_BIG)
/* 0: rgb holds the WVART_N square (and big the WVART_BIG one, when given); else picojpeg's error (PJPG_UNSUPPORTED_MODE:
   progressive) or 200 (too small) */
static int wvart_decode(const unsigned char *jpg, unsigned len, unsigned char *rgb, unsigned char *big) {
  pjpeg_image_info_t in;
  wvart_src = jpg;
  wvart_len = len;
  wvart_pos = 0;
  unsigned char st = pjpeg_decode_init(&in, wvart_need, 0, 1);
  if (st)
    return st;
  unsigned bw = (unsigned)in.m_MCUWidth >> 3, bh = (unsigned)in.m_MCUHeight >> 3;  /* blocks per MCU */
  unsigned w = (unsigned)in.m_MCUSPerRow * bw, h = (unsigned)in.m_MCUSPerCol * bh;
  for (unsigned my = 0; my < (unsigned)in.m_MCUSPerCol; my++)
    for (unsigned mx = 0; mx < (unsigned)in.m_MCUSPerRow; mx++) {
      st = pjpeg_decode_mcu();
      if (st)
        return st == PJPG_NO_MORE_BLOCKS ? 0 : st;
      for (unsigned y = 0; y < bh; y++)
        for (unsigned x = 0; x < bw; x++) {
          unsigned px = mx * bw + x, py = my * bh + y;
          if (px >= WVART_SRC || py >= WVART_SRC)
            continue;
          unsigned o = y * 128u + x * 64u;
          unsigned char *d = wvart_small + (py * WVART_SRC + px) * 3;
          if (in.m_scanType == PJPG_GRAYSCALE)
            d[0] = d[1] = d[2] = in.m_pMCUBufR[0];
          else {
            d[0] = in.m_pMCUBufR[o];
            d[1] = in.m_pMCUBufG[o];
            d[2] = in.m_pMCUBufB[o];
          }
        }
    }
  if (w > WVART_SRC)
    w = WVART_SRC;
  if (h > WVART_SRC)
    h = WVART_SRC;
  unsigned s = w < h ? w : h, x0 = (w - s) >> 1, y0 = (h - s) >> 1;  /* the centre square */
  if (s < 2)
    return 200;
  wvart_fit20(s, x0, y0, rgb);
  if (big)
    wvart_fit48(s, x0, y0, big);
  return 0;
}
#endif
