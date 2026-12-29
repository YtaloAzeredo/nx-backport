#pragma once

/*
 * Arena layout for the game's modules.
 *
 * Modules are placed in load order (rtld, main, subsdk*, sdk), each at a
 * page-aligned offset with the rewriter's patch area right below it. The base
 * is wherever the launcher maps the arena.
 */

#include <stddef.h>
#include <stdint.h>

#include "o2n/dump.h"
#include "o2n/nso.h"

#define O2N_LAYOUT_PATCH_SLACK 0x4000

typedef struct {
    char name[12];
    O2nNsoHeader hdr;
    uint64_t offset; /* from the arena start */
    uint64_t size;   /* image + BSS, page aligned */
    uint64_t load_offset;
    uint64_t stub_words;
    uint64_t patch_offset;
    uint64_t patch_size;
} O2nModuleLayout;

typedef struct {
    O2nModuleLayout mod[O2N_MAX_MODULES];
    uint32_t count;
    uint64_t total_size;
} O2nArenaLayout;

/* Adds a module after the previous ones. */
void o2n_layout_add(O2nArenaLayout *l, const char *name, const O2nNsoHeader *hdr);

void o2n_layout_place(O2nArenaLayout *l, uint64_t shared_words, uint32_t cave_module,
                      uint64_t cave_words);
uint32_t o2n_layout_cave_module(const O2nArenaLayout *l);
void o2n_layout_move(const O2nArenaLayout *l, uint8_t *base);
uint64_t o2n_layout_load_extra(const O2nArenaLayout *l, uint64_t file_max, uint64_t align,
                               uint64_t *file_offset);
int o2n_layout_selftest(char *err, size_t errsz);
