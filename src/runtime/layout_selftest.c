#include "o2n/layout.h"

#include <stdlib.h>
#include <string.h>

#include "o2n/log.h"
#include "o2n/patch.h"
#include "o2n/util.h"

#define BRANCH_REACH 0x8000000ULL
#define SHARED_WORDS 0x800ULL
#define CAVE_WORDS (O2N_PATCH_CAVE_MAX / 4 + 4)
#define ORBITALS_TOTAL 0xc090000ULL

typedef struct {
    const char *name;
    uint32_t text;
    uint32_t ro_off, ro_size;
    uint32_t data_off, data_size;
    uint32_t bss;
    uint64_t stub_words;
    uint64_t load_offset;
    uint64_t patch_offset, patch_size, offset;
} SynthModule;

static const SynthModule k_orbitals[] = {
    {"rtld", 0x2740, 0x3000, 0x9d0, 0x4000, 0xc008, 0xfff8, 0x20, 0x0, 0x0, 0x7000, 0x7000},
    {"main", 0x70c5b20, 0x70c6000, 0xe65f8c, 0x7f2c000, 0x11433a8, 0xd60c58, 0x448620, 0x20000,
     0x27000, 0x112c000, 0x1153000},
    {"subsdk0", 0x64620, 0x65000, 0x4bd50, 0xb1000, 0xf010, 0xfff0, 0xcc0, 0x9df0000, 0xaf23000,
     0xa000, 0xaf2d000},
    {"sdk", 0x879b50, 0x87a000, 0x5b97b8, 0xe34000, 0x64a48, 0x1c75b8, 0xb400, 0x9ec0000, 0xaffd000,
     0x33000, 0xb030000},
};

static const uint32_t k_move_image[] = {0x10000, 0x20000, 0x10000};
static const uint64_t k_move_words[] = {0x10, 0x400, 0x10};
static const char *const k_move_names[] = {"move0", "move1", "move2"};

static int fail(char *err, size_t errsz, const char *what, const char *module)
{
    o2n_snprintf(err, errsz, "layout: %s (%s)", what, module);
    return -1;
}

static void add_module(O2nArenaLayout *l, const char *name, const O2nNsoHeader *h,
                       uint64_t stub_words)
{
    o2n_layout_add(l, name, h);
    l->mod[l->count - 1].stub_words = stub_words;
}

static int check_orbitals(char *err, size_t errsz)
{
    O2nArenaLayout l;
    memset(&l, 0, sizeof(l));
    const uint32_t n = sizeof(k_orbitals) / sizeof(k_orbitals[0]);
    for (uint32_t m = 0; m < n; m++) {
        const SynthModule *s = &k_orbitals[m];
        O2nNsoHeader h;
        memset(&h, 0, sizeof(h));
        h.seg[0].size = s->text;
        h.seg[1].mem_off = s->ro_off;
        h.seg[1].size = s->ro_size;
        h.seg[2].mem_off = s->data_off;
        h.seg[2].size = s->data_size;
        h.bss_size = s->bss;
        add_module(&l, s->name, &h, s->stub_words);
        if (l.mod[m].load_offset != s->load_offset) {
            return fail(err, errsz, "loaded at another offset", s->name);
        }
    }
    const uint32_t cave = o2n_layout_cave_module(&l);
    if (cave != 1) {
        return fail(err, errsz, "the cave is not in main's patch area", l.mod[cave].name);
    }
    o2n_layout_place(&l, SHARED_WORDS, cave, CAVE_WORDS);
    uint64_t end = 0;
    for (uint32_t m = 0; m < n; m++) {
        const O2nModuleLayout *ml = &l.mod[m];
        const SynthModule *s = &k_orbitals[m];
        uint64_t words = ml->stub_words + SHARED_WORDS + (m == cave ? CAVE_WORDS : 0);
        if (ml->patch_offset + ml->patch_size != ml->offset) {
            return fail(err, errsz, "patch area does not end where the module begins", ml->name);
        }
        if (ml->patch_offset != end) {
            return fail(err, errsz, "patch area does not begin where the previous module ends",
                        ml->name);
        }
        if ((ml->patch_offset | ml->patch_size | ml->offset | ml->size) & 0xfff) {
            return fail(err, errsz, "not page aligned", ml->name);
        }
        if (ml->patch_size < words * 4 + O2N_LAYOUT_PATCH_SLACK) {
            return fail(err, errsz, "patch area too small", ml->name);
        }
        if (ml->patch_size > BRANCH_REACH || ml->hdr.seg[0].size > BRANCH_REACH) {
            return fail(err, errsz, "beyond a branch's reach", ml->name);
        }
        if (ml->patch_offset != s->patch_offset || ml->patch_size != s->patch_size ||
            ml->offset != s->offset) {
            return fail(err, errsz, "not where the expected layout puts it", ml->name);
        }
        end = ml->offset + ml->size;
    }
    if (l.total_size != end || l.total_size != ORBITALS_TOTAL) {
        return fail(err, errsz, "total size is not the end of the last module", l.mod[n - 1].name);
    }
    O2N_INFO("selftest: layout main at +0x%lx, patch area 0x%lx; total 0x%lx",
             (unsigned long)l.mod[cave].offset, (unsigned long)l.mod[cave].patch_size,
             (unsigned long)l.total_size);
    return 0;
}

static int check_move(char *err, size_t errsz)
{
    O2nArenaLayout l;
    memset(&l, 0, sizeof(l));
    const uint32_t n = sizeof(k_move_image) / sizeof(k_move_image[0]);
    for (uint32_t m = 0; m < n; m++) {
        O2nNsoHeader h;
        memset(&h, 0, sizeof(h));
        h.seg[0].size = 0x100;
        h.seg[2].size = k_move_image[m];
        add_module(&l, k_move_names[m], &h, k_move_words[m]);
    }
    o2n_layout_place(&l, 0, 0, 0);
    uint8_t *buf = malloc(l.total_size);
    if (!buf) {
        return fail(err, errsz, "no memory for the move check", k_move_names[0]);
    }
    memset(buf, 0xaa, l.total_size);
    for (uint32_t m = 0; m < n; m++) {
        for (uint64_t i = 0; i < l.mod[m].size; i++) {
            buf[l.mod[m].load_offset + i] = (uint8_t)(0x40 + m + i);
        }
    }
    o2n_layout_move(&l, buf);
    int rc = 0;
    for (uint32_t m = 0; m < n && rc == 0; m++) {
        const O2nModuleLayout *ml = &l.mod[m];
        for (uint64_t i = 0; i < ml->size && rc == 0; i++) {
            if (buf[ml->offset + i] != (uint8_t)(0x40 + m + i)) {
                rc = fail(err, errsz, "a module's bytes are not where it moved", ml->name);
            }
        }
        for (uint64_t i = 0; i < ml->patch_size && rc == 0; i++) {
            if (buf[ml->patch_offset + i] != 0) {
                rc = fail(err, errsz, "a patch area is not zeroed", ml->name);
            }
        }
    }
    free(buf);
    if (rc == 0) {
        O2N_INFO("selftest: layout move of %u modules ok", n);
    }
    return rc;
}

int o2n_layout_selftest(char *err, size_t errsz)
{
    if (check_orbitals(err, errsz) != 0 || check_move(err, errsz) != 0) {
        O2N_ERR("selftest: %s", err);
        return -1;
    }
    return 0;
}
