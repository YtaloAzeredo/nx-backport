#include <stdio.h>
#include "o2n/log.h"
#include "o2n/ubo_tex.h"

static int fail(char *err, size_t errsz, const char *what)
{
    snprintf(err, errsz, "texture handles in uniform buffers: %s", what);
    O2N_ERR("selftest: %s", err);
    return -1;
}

int o2n_ubo_tex_selftest(char *err, size_t errsz)
{
    uint32_t w[84] = {0};
    w[0] = 0x31bu;
    w[2] = 0x10100000u;
    w[4] = 0x2d1u;
    w[6] = 0x101u;
    w[82] = 0x777u;
    w[83] = 0x20000000u;
    uint32_t h;
    if (!o2n_ubo_tex_handle(w, 84, 0x80u, 0, 0, &h) || h != 0x31bu ||
        !o2n_ubo_tex_handle(w, 84, 0x81u, 0, 8, &h) || h != 0x1010031bu ||
        !o2n_ubo_tex_handle(w, 84, 0x82u, 16, 24, &h) || h != 0x101002d1u ||
        !o2n_ubo_tex_handle(w, 84, 0x83u, 16, 0x101, &h) || h != 0x101002d1u) {
        return fail(err, errsz, "a texture word alone, with a sampler handle, a sampler ID or a "
                                "constant sampler is not made as in bank 2");
    }
    if (!o2n_ubo_tex_handle(w, 84, 0xC0u, 16, 0, &h) || h != 0x2d1u ||
        !o2n_ubo_tex_handle(w, 84, 0xBDu, 0, 8, &h) || h != 0x1010031bu) {
        return fail(err, errsz, "the record's image and slot bits change the handle");
    }
    if (!o2n_ubo_tex_handle(w, 84, 0x81u, 328, 332, &h) || h != 0x20000777u ||
        o2n_ubo_tex_handle(w, 83, 0x81u, 328, 332, &h) || h ||
        !o2n_ubo_tex_handle(w, 83, 0x80u, 328, 0, &h) || h != 0x777u ||
        o2n_ubo_tex_handle(w, 82, 0x80u, 328, 0, &h) || h ||
        !o2n_ubo_tex_handle(w, 1, 0x83u, 0, 0x3fff, &h) || h != (0x31bu | 0x3fffu << 20)) {
        return fail(err, errsz, "the last word that fits is not the limit");
    }
    if (o2n_ubo_tex_handle(w, 84, 0x80u, 2, 0, &h) || h ||
        o2n_ubo_tex_handle(w, 84, 0x81u, 0, 6, &h) || h ||
        o2n_ubo_tex_handle(NULL, 84, 0x80u, 0, 0, &h) || h) {
        return fail(err, errsz, "an unaligned offset or a missing buffer makes a handle");
    }
    O2N_INFO("selftest: texture handles in uniform buffers: the texture word, ORed with the "
             "sampler word, its ID << 20 or a constant ID, as in bank 2; bounds checked");
    return 0;
}
