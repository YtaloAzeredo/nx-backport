#include <stdio.h>
#include <string.h>

#include "o2n/layout.h"
#include "o2n/util.h"

#define HEAP_ALIGN 0x200000ull

size_t o2n_strlcpy(char *dst, const char *src, size_t dstsz)
{
    size_t n = strlen(src);
    if (dstsz) {
        size_t k = n < dstsz - 1 ? n : dstsz - 1;
        memcpy(dst, src, k);
        dst[k] = 0;
    }
    return n;
}

uint64_t o2n_nso_image_size(const O2nNsoHeader *h)
{
    return O2N_ALIGN_UP((uint64_t)h->seg[2].mem_off + h->seg[2].size + h->bss_size, 0x1000);
}

static void add(O2nArenaLayout *l, const char *name, uint32_t image)
{
    O2nNsoHeader h;
    memset(&h, 0, sizeof(h));
    h.seg[2].size = image;
    o2n_layout_add(l, name, &h);
}

static int check(const O2nArenaLayout *l, uint64_t file_max, const char *what)
{
    uint64_t at = UINT64_MAX;
    uint64_t extra = o2n_layout_load_extra(l, file_max, HEAP_ALIGN, &at);
    if (at & 0xfff) {
        printf("%s: file at 0x%llx, not page aligned\n", what, (unsigned long long)at);
        return 1;
    }
    for (uint32_t m = 0; m < l->count; m++) {
        const O2nModuleLayout *ml = &l->mod[m];
        if (at < ml->offset + ml->size) {
            printf("%s: file at 0x%llx overlaps %s (0x%llx..0x%llx)\n", what,
                   (unsigned long long)at, ml->name, (unsigned long long)ml->offset,
                   (unsigned long long)(ml->offset + ml->size));
            return 1;
        }
    }
    if (extra % HEAP_ALIGN || extra < at + file_max || extra - (at + file_max) >= HEAP_ALIGN) {
        printf("%s: extra 0x%llx for a file of 0x%llx at 0x%llx\n", what,
               (unsigned long long)extra, (unsigned long long)file_max, (unsigned long long)at);
        return 1;
    }
    return 0;
}

int main(void)
{
    O2nArenaLayout l;
    memset(&l, 0, sizeof(l));
    int bad = check(&l, 0x5000, "empty");
    add(&l, "rtld", 0x1f001);
    add(&l, "main", 0x9dcf123);
    add(&l, "sdk", 0x1d00010);
    bad |= check(&l, 80716406u, "main file");
    bad |= check(&l, 0, "no file");
    bad |= check(&l, 0x200000, "aligned file");
    uint64_t at = 0;
    uint64_t end = l.mod[2].offset + l.mod[2].size;
    if (o2n_layout_load_extra(&l, 0, HEAP_ALIGN, &at) != O2N_ALIGN_UP(end, HEAP_ALIGN)) {
        printf("no file: the extra grew past the modules\n");
        bad = 1;
    }
    if (!bad) {
        printf("ok\n");
    }
    return bad;
}
