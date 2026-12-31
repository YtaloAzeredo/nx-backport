#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

bool o2n_ubo_sbuf_read(const uint32_t *words, uint32_t nwords, uint32_t idx, uint64_t *addr,
                       uint32_t *size);
bool o2n_ubo_sbuf_shader_pool(uint64_t addr, uint32_t pools, uint32_t *slot, uint64_t *off);
uint32_t o2n_ubo_sbuf_words(uint32_t idx);
int o2n_ubo_sbuf_selftest(char *err, size_t errsz);
