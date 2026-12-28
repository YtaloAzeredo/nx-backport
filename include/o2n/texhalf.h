#pragma once

#include <stdbool.h>
#include <stdint.h>

#define O2N_HALF_SIDE 2048u

typedef struct {
    uint32_t target, levels, samples, format, flags;
    uint32_t width, height;
    uint32_t pool_flags;
    uint32_t tile_h;
    uint8_t has_layout, layout1;
} O2nHalfAsk;

typedef struct {
    uint32_t width, height;
    uint32_t src_tile_h, dst_tile_h;
    bool srgb, sw2;
} O2nHalf;

void o2n_half_init(void);

bool o2n_half_format(uint32_t format, bool *srgb);

bool o2n_half_pick(const O2nHalfAsk *a, O2nHalf *out);

uint64_t o2n_half_src_bytes(const O2nHalf *p);

uint64_t o2n_half_dst_bytes(const O2nHalf *p);

void o2n_half_span(uint32_t at, uint32_t n, uint32_t *hat, uint32_t *hn);

uint64_t o2n_half_whole(uint64_t addr, uint64_t size, uint64_t chunk);

void o2n_half_texel(const uint8_t *a, const uint8_t *b, const uint8_t *c, const uint8_t *d,
                    bool srgb, uint8_t *out);

bool o2n_half_close(const uint8_t *got, const uint8_t *want);

void o2n_half_fill(const uint8_t *src, uint8_t *dst, const O2nHalf *p);
