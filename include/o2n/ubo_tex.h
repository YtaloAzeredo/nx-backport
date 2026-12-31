#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

bool o2n_ubo_tex_handle(const uint32_t *words, uint32_t nwords, uint32_t kind, uint32_t tex,
                        uint32_t samp, uint32_t *handle);
uint32_t o2n_ubo_tex_words(uint32_t kind, uint32_t tex, uint32_t samp);
int o2n_ubo_tex_selftest(char *err, size_t errsz);
