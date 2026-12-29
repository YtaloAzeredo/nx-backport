#include "o2n/layout.h"

#include <string.h>

#include "o2n/util.h"

void o2n_layout_add(O2nArenaLayout *l, const char *name, const O2nNsoHeader *hdr)
{
    if (l->count >= O2N_MAX_MODULES) {
        return;
    }
    uint64_t off = 0;
    if (l->count) {
        const O2nModuleLayout *p = &l->mod[l->count - 1];
        off = p->offset + p->size;
    }
    O2nModuleLayout *m = &l->mod[l->count++];
    o2n_strlcpy(m->name, name, sizeof(m->name));
    m->hdr = *hdr;
    m->offset = off;
    m->size = o2n_nso_image_size(hdr);
    m->load_offset = off;
}

void o2n_layout_place(O2nArenaLayout *l, uint64_t shared_words, uint32_t cave_module,
                      uint64_t cave_words)
{
    uint64_t end = 0;
    for (uint32_t m = 0; m < l->count; m++) {
        O2nModuleLayout *ml = &l->mod[m];
        uint64_t words = ml->stub_words + shared_words + (m == cave_module ? cave_words : 0);
        ml->patch_offset = end;
        ml->patch_size = O2N_ALIGN_UP(words * 4 + O2N_LAYOUT_PATCH_SLACK, 0x1000);
        ml->offset = ml->patch_offset + ml->patch_size;
        end = ml->offset + ml->size;
    }
    l->total_size = end;
}

uint32_t o2n_layout_cave_module(const O2nArenaLayout *l)
{
    for (uint32_t m = 0; m < l->count; m++) {
        if (strcmp(l->mod[m].name, "main") == 0) {
            return m;
        }
    }
    return 0;
}

void o2n_layout_move(const O2nArenaLayout *l, uint8_t *base)
{
    for (uint32_t m = l->count; m-- > 0;) {
        const O2nModuleLayout *ml = &l->mod[m];
        memmove(base + ml->offset, base + ml->load_offset, ml->size);
    }
    for (uint32_t m = 0; m < l->count; m++) {
        const O2nModuleLayout *ml = &l->mod[m];
        memset(base + ml->patch_offset, 0, ml->patch_size);
    }
}

uint64_t o2n_layout_load_extra(const O2nArenaLayout *l, uint64_t file_max, uint64_t align,
                               uint64_t *file_offset)
{
    uint64_t end = 0;
    for (uint32_t m = 0; m < l->count; m++) {
        const O2nModuleLayout *ml = &l->mod[m];
        if (ml->offset + ml->size > end) {
            end = ml->offset + ml->size;
        }
    }
    end = O2N_ALIGN_UP(end, 0x1000);
    *file_offset = end;
    return O2N_ALIGN_UP(end + file_max, align);
}
