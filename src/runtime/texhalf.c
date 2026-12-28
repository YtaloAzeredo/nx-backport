#include "o2n/texhalf.h"

#include <string.h>

#include "o2n/blocklinear.h"
#include "o2n/nvn_abi.h"

static const uint16_t k_srgb_lin[256] = {
    0,     20,    40,    60,    80,    99,    119,   139,   159,   179,   199,   219,
    241,   264,   288,   313,   340,   367,   396,   427,   458,   491,   526,   562,
    599,   637,   677,   718,   761,   805,   851,   898,   947,   997,   1048,  1101,
    1156,  1212,  1270,  1330,  1391,  1453,  1517,  1583,  1651,  1720,  1790,  1863,
    1937,  2013,  2090,  2170,  2250,  2333,  2418,  2504,  2592,  2681,  2773,  2866,
    2961,  3058,  3157,  3258,  3360,  3464,  3570,  3678,  3788,  3900,  4014,  4129,
    4247,  4366,  4488,  4611,  4736,  4864,  4993,  5124,  5257,  5392,  5530,  5669,
    5810,  5953,  6099,  6246,  6395,  6547,  6700,  6856,  7014,  7174,  7335,  7500,
    7666,  7834,  8004,  8177,  8352,  8528,  8708,  8889,  9072,  9258,  9445,  9635,
    9828,  10022, 10219, 10417, 10619, 10822, 11028, 11235, 11446, 11658, 11873, 12090,
    12309, 12530, 12754, 12980, 13209, 13440, 13673, 13909, 14146, 14387, 14629, 14874,
    15122, 15371, 15623, 15878, 16135, 16394, 16656, 16920, 17187, 17456, 17727, 18001,
    18277, 18556, 18837, 19121, 19407, 19696, 19987, 20281, 20577, 20876, 21177, 21481,
    21787, 22096, 22407, 22721, 23038, 23357, 23678, 24002, 24329, 24658, 24990, 25325,
    25662, 26001, 26344, 26688, 27036, 27386, 27739, 28094, 28452, 28813, 29176, 29542,
    29911, 30282, 30656, 31033, 31412, 31794, 32179, 32567, 32957, 33350, 33745, 34143,
    34544, 34948, 35355, 35764, 36176, 36591, 37008, 37429, 37852, 38278, 38706, 39138,
    39572, 40009, 40449, 40891, 41337, 41785, 42236, 42690, 43147, 43606, 44069, 44534,
    45002, 45473, 45947, 46423, 46903, 47385, 47871, 48359, 48850, 49344, 49841, 50341,
    50844, 51349, 51858, 52369, 52884, 53401, 53921, 54445, 54971, 55500, 56032, 56567,
    57105, 57646, 58190, 58737, 59287, 59840, 60396, 60955, 61517, 62082, 62650, 63221,
    63795, 64372, 64952, 65535,
};

bool o2n_half_format(uint32_t format, bool *srgb)
{
    switch (format) {
    case 0x25:
    case 0x6D:
    case 0x99:
    case 0x9A:
        *srgb = false;
        return true;
    case 0x37:
    case 0x38:
    case 0x9B:
    case 0x9C:
        *srgb = true;
        return true;
    default:
        return false;
    }
}

bool o2n_half_pick(const O2nHalfAsk *a, O2nHalf *out)
{
    const uint32_t tex_no = NVN_TEX_DISPLAY | NVN_TEX_VIDEO_DECODE | NVN_TEX_IMAGE |
                            NVN_TEX_COMPRESSIBLE | NVN_TEX_LINEAR | NVN_TEX_SPARSE |
                            NVN_TEX_LINEAR_RENDER_TARGET;
    const uint32_t pool_no =
        NVN_POOL_CPU_NO_ACCESS | NVN_POOL_VIRTUAL | NVN_POOL_PHYSICAL | NVN_POOL_COMPRESSIBLE;
    bool srgb = false;
    uint32_t w = a->width, h = a->height, side = w > h ? w : h;
    if (a->target != NVN_TARGET_2D || a->levels > 1 || a->samples > 1 ||
        !o2n_half_format(a->format, &srgb) || (a->flags & tex_no) || !a->has_layout ||
        (a->layout1 & 0xF) || !(a->pool_flags & NVN_POOL_SHADER_CODE) ||
        (a->pool_flags & pool_no)) {
        return false;
    }
    if (side < O2N_HALF_SIDE || side > 16384 || (w % 32) || (h % 16) || a->tile_h > 5 ||
        o2n_bl_level_tile_h(a->tile_h, h) != a->tile_h) {
        return false;
    }
    out->width = w;
    out->height = h;
    out->src_tile_h = a->tile_h;
    out->dst_tile_h = o2n_bl_level_tile_h(a->tile_h, h / 2);
    out->srgb = srgb;
    out->sw2 = true;
    return true;
}

uint64_t o2n_half_src_bytes(const O2nHalf *p)
{
    return o2n_bl_size(p->width * 4, p->height, p->src_tile_h);
}

uint64_t o2n_half_dst_bytes(const O2nHalf *p)
{
    return o2n_bl_size(p->width / 2 * 4, p->height / 2, p->dst_tile_h);
}

void o2n_half_span(uint32_t at, uint32_t n, uint32_t *hat, uint32_t *hn)
{
    uint32_t lo = at >> 1, hi = (uint32_t)(((uint64_t)at + n + 1) >> 1);
    *hat = lo;
    *hn = n ? hi - lo : 0;
}

uint64_t o2n_half_whole(uint64_t addr, uint64_t size, uint64_t chunk)
{
    uint64_t lo = (addr + chunk - 1) & ~(chunk - 1), hi = (addr + size) & ~(chunk - 1);
    return hi > lo ? hi - lo : 0;
}

static uint8_t g_srgb_of[4096];

static uint32_t srgb_near(uint32_t l)
{
    uint32_t s = 0;
    while (s < 255 && 2 * l > (uint32_t)k_srgb_lin[s] + k_srgb_lin[s + 1]) {
        s++;
    }
    return s;
}

static uint32_t srgb_enc(uint32_t l)
{
    uint32_t s = g_srgb_of[l >> 4];
    uint32_t up = s < 255 ? (uint32_t)k_srgb_lin[s] + k_srgb_lin[s + 1] : 0x20000u;
    return s + (2 * l > up);
}

void o2n_half_init(void)
{
    for (uint32_t i = 0; i < 4096; i++) {
        g_srgb_of[i] = (uint8_t)srgb_near(i << 4);
    }
}

static uint32_t avg4(uint32_t a, uint32_t b, uint32_t c, uint32_t d)
{
    const uint32_t m = 0x00FF00FFu;
    uint32_t lo = (a & m) + (b & m) + (c & m) + (d & m) + 0x00020002u;
    uint32_t hi = ((a >> 8) & m) + ((b >> 8) & m) + ((c >> 8) & m) + ((d >> 8) & m) + 0x00020002u;
    return ((lo >> 2) & m) | (((hi >> 2) & m) << 8);
}

static uint32_t half_px(uint32_t a, uint32_t b, uint32_t c, uint32_t d, bool srgb)
{
    uint32_t v = avg4(a, b, c, d);
    if (!srgb) {
        return v;
    }
    uint32_t out = v & 0xFF000000u;
    for (uint32_t i = 0; i < 24; i += 8) {
        uint32_t l = (uint32_t)k_srgb_lin[(a >> i) & 0xFF] + k_srgb_lin[(b >> i) & 0xFF] +
                     k_srgb_lin[(c >> i) & 0xFF] + k_srgb_lin[(d >> i) & 0xFF];
        out |= srgb_enc((l + 2) >> 2) << i;
    }
    return out;
}

void o2n_half_texel(const uint8_t *a, const uint8_t *b, const uint8_t *c, const uint8_t *d,
                    bool srgb, uint8_t *out)
{
    uint32_t w[4], v;
    memcpy(&w[0], a, 4);
    memcpy(&w[1], b, 4);
    memcpy(&w[2], c, 4);
    memcpy(&w[3], d, 4);
    v = half_px(w[0], w[1], w[2], w[3], srgb);
    memcpy(out, &v, 4);
}

bool o2n_half_close(const uint8_t *got, const uint8_t *want)
{
    for (uint32_t i = 0; i < 4; i++) {
        int d = (int)got[i] - (int)want[i];
        if (d < -1 || d > 1) {
            return false;
        }
    }
    return true;
}

void o2n_half_fill(const uint8_t *src, uint8_t *dst, const O2nHalf *p)
{
    uint32_t swb = p->width * 4, dwb = p->width / 2 * 4;
    uint32_t gobs_x = swb / 64, gobs_y = p->height / 8;
    uint32_t tile[8][16];
    for (uint32_t gy = 0; gy < gobs_y; gy++) {
        for (uint32_t gx = 0; gx < gobs_x; gx++) {
            const uint8_t *s = src + o2n_bl_offset(gx * 64, gy * 8, swb, p->src_tile_h);
            for (uint32_t r = 0; r < 32; r++) {
                uint32_t o = r * 16;
                if (p->sw2) {
                    o = (o & ~0x60u) | (o & 0x20u) << 1 | (o & 0x40u) >> 1;
                }
                uint32_t x = ((o >> 8) & 1) << 3 | ((o >> 5) & 1) << 2;
                uint32_t y = ((o >> 6) & 3) << 1 | ((o >> 4) & 1);
                memcpy(&tile[y][x], s + r * 16, 16);
            }
            uint32_t dx = gx * 32, dy = gy * 4;
            uint8_t *d = dst + o2n_bl_offset(dx & ~63u, dy & ~7u, dwb, p->dst_tile_h);
            for (uint32_t oy = 0; oy < 4; oy++) {
                const uint32_t *t0 = tile[oy * 2], *t1 = tile[oy * 2 + 1];
                uint32_t run[8];
                for (uint32_t ox = 0; ox < 8; ox++) {
                    run[ox] = half_px(t0[ox * 2], t0[ox * 2 + 1], t1[ox * 2], t1[ox * 2 + 1],
                                      p->srgb);
                }
                memcpy(d + o2n_bl_gob_offset(dx & 63u, (dy & 7u) + oy), &run[0], 16);
                memcpy(d + o2n_bl_gob_offset((dx & 63u) + 16, (dy & 7u) + oy), &run[4], 16);
            }
        }
    }
}
