#include <stdio.h>
#include <string.h>

#include "o2n/nvn_pack.h"
#include "o2n/ubo_sbuf.h"
#include "o2n/ubo_tex.h"

#define WORDS 160u
#define POISON 0xDEADBEEFu

static uint32_t full[WORDS], part[WORDS];

static uint32_t mix(uint32_t x)
{
    x ^= x >> 16;
    x *= 0x7feb352du;
    x ^= x >> 15;
    x *= 0x846ca68bu;
    x ^= x >> 16;
    return x;
}

static void prefix(uint32_t n)
{
    for (uint32_t i = 0; i < WORDS; i++) {
        part[i] = i < n ? full[i] : POISON;
    }
}

static int tex_case(uint32_t kind, uint32_t tex, uint32_t samp)
{
    uint32_t k = O2N_PACK_C2_KIND(kind);
    uint32_t end = tex;
    if ((k == O2N_PACK_C2_SAMPLER || k == O2N_PACK_C2_SAMP_ID) && samp > end) {
        end = samp;
    }
    uint32_t want = end / 4u + 1u;
    uint32_t n = o2n_ubo_tex_words(kind, tex, samp);
    if (n != want) {
        printf("tex words kind 0x%x tex 0x%x samp 0x%x: %u, not %u\n", kind, tex, samp, n, want);
        return 1;
    }
    if (n > WORDS) {
        return 0;
    }
    uint32_t h0, h1;
    bool ok0 = o2n_ubo_tex_handle(full, WORDS, kind, tex, samp, &h0);
    prefix(n);
    bool ok1 = o2n_ubo_tex_handle(part, n, kind, tex, samp, &h1);
    if (ok0 != ok1 || h0 != h1) {
        printf("tex kind 0x%x tex 0x%x samp 0x%x: %d 0x%08x from its words, %d 0x%08x from all\n",
               kind, tex, samp, ok1, h1, ok0, h0);
        return 1;
    }
    bool aligned = !(tex & 3u) &&
                   !((k == O2N_PACK_C2_SAMPLER || k == O2N_PACK_C2_SAMP_ID) && (samp & 3u));
    if (aligned && !ok1) {
        printf("tex kind 0x%x tex 0x%x samp 0x%x: no handle from its words\n", kind, tex, samp);
        return 1;
    }
    if (aligned && o2n_ubo_tex_handle(part, n - 1u, kind, tex, samp, &h1)) {
        printf("tex kind 0x%x tex 0x%x samp 0x%x: a handle from one word fewer\n", kind, tex,
               samp);
        return 1;
    }
    return 0;
}

static int sbuf_case(uint32_t idx)
{
    uint32_t n = o2n_ubo_sbuf_words(idx);
    if (n != idx * 2u + 3u) {
        printf("sbuf words idx %u: %u, not %u\n", idx, n, idx * 2u + 3u);
        return 1;
    }
    if (n > WORDS) {
        return 0;
    }
    uint64_t a0, a1;
    uint32_t s0, s1;
    bool ok0 = o2n_ubo_sbuf_read(full, WORDS, idx, &a0, &s0);
    prefix(n);
    bool ok1 = o2n_ubo_sbuf_read(part, n, idx, &a1, &s1);
    if (ok0 != ok1 || a0 != a1 || s0 != s1) {
        printf("sbuf idx %u: %d 0x%lx 0x%x from its words, %d 0x%lx 0x%x from all\n", idx, ok1,
               (unsigned long)a1, s1, ok0, (unsigned long)a0, s0);
        return 1;
    }
    if (o2n_ubo_sbuf_read(part, n - 1u, idx, &a1, &s1)) {
        printf("sbuf idx %u: a descriptor from one word fewer\n", idx);
        return 1;
    }
    return 0;
}

static int stage_case(uint32_t seed)
{
    uint32_t kinds[6], texs[6], samps[6], idxs[3], need = 0;
    for (uint32_t i = 0; i < 6; i++) {
        uint32_t r = mix(seed * 31u + i);
        kinds[i] = O2N_PACK_C2_UBO | (r & 3u) | ((r >> 2) & 1u ? O2N_PACK_C2_IMAGE : 0u);
        texs[i] = (r >> 4) % 64u * 4u;
        samps[i] = (r >> 12) % 64u * 4u;
        uint32_t n = o2n_ubo_tex_words(kinds[i], texs[i], samps[i]);
        need = n > need ? n : need;
    }
    for (uint32_t i = 0; i < 3; i++) {
        idxs[i] = mix(seed * 17u + i) % 40u;
        uint32_t n = o2n_ubo_sbuf_words(idxs[i]);
        need = n > need ? n : need;
    }
    prefix(need);
    for (uint32_t i = 0; i < 6; i++) {
        uint32_t n = o2n_ubo_tex_words(kinds[i], texs[i], samps[i]), h0, h1;
        bool ok0 = o2n_ubo_tex_handle(full, n, kinds[i], texs[i], samps[i], &h0);
        bool ok1 = o2n_ubo_tex_handle(part, n, kinds[i], texs[i], samps[i], &h1);
        if (ok0 != ok1 || h0 != h1) {
            printf("stage %u handle %u: 0x%08x from the copy, 0x%08x in place\n", seed, i, h1, h0);
            return 1;
        }
    }
    for (uint32_t i = 0; i < 3; i++) {
        uint32_t n = o2n_ubo_sbuf_words(idxs[i]), s0, s1;
        uint64_t a0, a1;
        bool ok0 = o2n_ubo_sbuf_read(full, n, idxs[i], &a0, &s0);
        bool ok1 = o2n_ubo_sbuf_read(part, n, idxs[i], &a1, &s1);
        if (ok0 != ok1 || a0 != a1 || s0 != s1) {
            printf("stage %u descriptor %u: 0x%lx from the copy, 0x%lx in place\n", seed, i,
                   (unsigned long)a1, (unsigned long)a0);
            return 1;
        }
    }
    return 0;
}

int main(void)
{
    int bad = 0;
    for (uint32_t i = 0; i < WORDS; i++) {
        full[i] = mix(i + 1u);
    }
    full[7] = 0;
    full[8] = 0;
    static const uint32_t kinds[] = {O2N_PACK_C2_ALONE, O2N_PACK_C2_SAMPLER, O2N_PACK_C2_SAMP_ID,
                                     O2N_PACK_C2_SAMP_IMM};
    for (uint32_t k = 0; k < 4; k++) {
        for (uint32_t extra = 0; extra < 4; extra++) {
            uint32_t kind = O2N_PACK_C2_UBO | kinds[k] | (extra & 1u ? O2N_PACK_C2_IMAGE : 0u) |
                            (extra & 2u ? 5u << 2 : 0u);
            for (uint32_t tex = 0; tex < 0x110u && !bad; tex += 2u) {
                for (uint32_t samp = 0; samp < 0x110u && !bad; samp += 6u) {
                    bad |= tex_case(kind, tex, samp);
                }
            }
            bad |= tex_case(kind, 0xFFFCu, 0x10u);
            bad |= tex_case(kind, 0x10u, 0xFFFCu);
        }
    }
    for (uint32_t idx = 0; idx < 0x40u && !bad; idx++) {
        bad |= sbuf_case(idx);
    }
    for (uint32_t seed = 0; seed < 2000u && !bad; seed++) {
        bad |= stage_case(seed);
    }
    if (!bad) {
        printf("ok\n");
    }
    return bad;
}
