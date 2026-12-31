#include "o2n/ubo_tex.h"

#include "o2n/nvn_pack.h"

static bool word_at(const uint32_t *words, uint32_t nwords, uint32_t off, uint32_t *w)
{
    if (!words || (off & 3u) || off / 4u >= nwords) {
        return false;
    }
    *w = words[off / 4u];
    return true;
}

bool o2n_ubo_tex_handle(const uint32_t *words, uint32_t nwords, uint32_t kind, uint32_t tex,
                        uint32_t samp, uint32_t *handle)
{
    *handle = 0;
    uint32_t t, s = 0;
    uint32_t k = O2N_PACK_C2_KIND(kind);
    if (!word_at(words, nwords, tex, &t)) {
        return false;
    }
    if ((k == O2N_PACK_C2_SAMPLER || k == O2N_PACK_C2_SAMP_ID) &&
        !word_at(words, nwords, samp, &s)) {
        return false;
    }
    if (k == O2N_PACK_C2_SAMPLER) {
        t |= s;
    } else if (k == O2N_PACK_C2_SAMP_ID) {
        t |= s << 20;
    } else if (k == O2N_PACK_C2_SAMP_IMM) {
        t |= samp << 20;
    }
    *handle = t;
    return true;
}

uint32_t o2n_ubo_tex_words(uint32_t kind, uint32_t tex, uint32_t samp)
{
    uint32_t k = O2N_PACK_C2_KIND(kind);
    uint32_t end = tex;
    if ((k == O2N_PACK_C2_SAMPLER || k == O2N_PACK_C2_SAMP_ID) && samp > end) {
        end = samp;
    }
    return end / 4u + 1u;
}
