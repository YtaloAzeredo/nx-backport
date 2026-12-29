#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include "o2n/rewrite.h"
#include "o2n/util.h"

void o2n_memset(void *dst, int value, size_t n)
{
    memset(dst, value, n);
}

int o2n_snprintf(char *dst, size_t dstsz, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(dst, dstsz, fmt, ap);
    va_end(ap);
    return n;
}

static const uint32_t k_insns[] = {
    0xf8e20003u, 0xc8e4fc05u, 0x08a17c62u, 0xc8a17fe2u, 0x48207c82u, 0x0864ffe6u,
    0xf8e183e2u, 0x78610062u, 0xb8e11062u, 0xb821005fu, 0xd53be027u, 0xd53be048u,
    0xd4000521u, 0xd4000021u, 0xf8bfc006u, 0xd65f0fffu,
};

#define TEXT_AT 0x80000000ull
#define PATCH_AT 0x80100000ull
#define PATCH_CAP 4096u

static int check(const uint32_t *insns, size_t n, bool spin, uint64_t skew, const char *name)
{
    static uint32_t text[64], patch[PATCH_CAP];
    memcpy(text, insns, n * 4);
    memset(patch, 0, sizeof(patch));
    O2nRewriteOptions opt = {.scale_ticks = true,
                             .gate_entry = 0x80200000ull,
                             .spin_entry = spin ? 0x80300000ull : 0};
    O2nRewriteStats est, st;
    o2n_rewrite_scan(text, n, &opt, &est);
    O2nRewriteTarget t = {.text = text,
                          .text_words = n,
                          .text_addr = TEXT_AT,
                          .patch = patch,
                          .patch_cap = PATCH_CAP,
                          .patch_addr = PATCH_AT + skew};
    char err[160];
    if (o2n_rewrite_apply(&t, &opt, &st, err, sizeof(err)) != 0) {
        printf("%s: %s\n", name, err);
        return 1;
    }
    uint64_t pads = est.sites[O2N_SITE_SVC] + (est.cas && spin ? 1u : 0u);
    if (est.patch_words < t.patch_used || est.patch_words > t.patch_used + pads) {
        printf("%s (spin %d, skew %u): scan said %lu patch words, the rewrite used %lu\n", name,
               spin, (unsigned)skew, (unsigned long)est.patch_words,
               (unsigned long)t.patch_used);
        return 1;
    }
    return 0;
}

int main(void)
{
    int bad = 0;
    char name[32];
    for (int spin = 0; spin < 2; spin++) {
        for (uint64_t skew = 0; skew < 8; skew += 4) {
            bad += check(k_insns, O2N_ARRAY_SIZE(k_insns), spin, skew, "all");
            for (size_t k = 0; k < O2N_ARRAY_SIZE(k_insns); k++) {
                snprintf(name, sizeof(name), "0x%08x", k_insns[k]);
                bad += check(&k_insns[k], 1, spin, skew, name);
            }
        }
    }
    if (!bad) {
        printf("ok\n");
    }
    return bad ? 1 : 0;
}
