#include <stdio.h>
#include "o2n/log.h"
#include "o2n/ubo_sbuf.h"

static int fail(char *err, size_t errsz, const char *what)
{
    snprintf(err, errsz, "storage descriptors in uniform buffers: %s", what);
    O2N_ERR("selftest: %s", err);
    return -1;
}

int o2n_ubo_sbuf_selftest(char *err, size_t errsz)
{
    uint32_t w[104] = {0};
    w[0] = 0x00090000u;
    w[1] = 0x11cu;
    w[2] = 0x10000u;
    w[4] = 0x00112600u;
    w[5] = 0x11cu;
    w[6] = 0x20000u;
    w[100] = 0xdeadbee0u;
    w[101] = 0x5u;
    w[102] = 0x40u;
    uint64_t a;
    uint32_t sz;
    if (!o2n_ubo_sbuf_read(w, 104, 0, &a, &sz) || a != 0x11c00090000ull || sz != 0x10000u ||
        !o2n_ubo_sbuf_read(w, 104, 2, &a, &sz) || a != 0x11c00112600ull || sz != 0x20000u) {
        return fail(err, errsz, "descriptors at words 0 and 4 are not read whole");
    }
    if (!o2n_ubo_sbuf_read(w, 103, 50, &a, &sz) || a != 0x5deadbee0ull || sz != 0x40u ||
        o2n_ubo_sbuf_read(w, 102, 50, &a, &sz) || a || sz) {
        return fail(err, errsz, "the last descriptor that fits is not the limit");
    }
    if (o2n_ubo_sbuf_read(w, 104, 4, &a, &sz) || a || sz ||
        o2n_ubo_sbuf_read(NULL, 104, 0, &a, &sz)) {
        return fail(err, errsz, "an empty or missing descriptor binds a buffer");
    }
    uint32_t slot = 0;
    uint64_t off = 0;
    if (!o2n_ubo_sbuf_shader_pool((1ull << 40) + (28ull << 32) + 0x90000u, 512, &slot, &off) ||
        slot != 28 || off != 0x90000u ||
        !o2n_ubo_sbuf_shader_pool((1ull << 40) + (1ull << 32), 512, &slot, &off) || slot != 1 ||
        !o2n_ubo_sbuf_shader_pool((1ull << 40) + (512ull << 32) + 0xffffffffu, 512, &slot, &off) ||
        slot != 512 || off != 0xffffffffu) {
        return fail(err, errsz, "a shader code pool's address is not its pool and offset");
    }
    if (o2n_ubo_sbuf_shader_pool((1ull << 40) + 0x1000u, 512, &slot, &off) ||
        o2n_ubo_sbuf_shader_pool((1ull << 40) + (513ull << 32), 512, &slot, &off) ||
        o2n_ubo_sbuf_shader_pool(0x514dd0000ull, 512, &slot, &off)) {
        return fail(err, errsz, "an address outside the shader code pools is taken for one");
    }
    O2N_INFO("selftest: storage descriptors in uniform buffers: address at word 2n, size at "
             "2n + 2; shader code pool addresses split");
    return 0;
}
