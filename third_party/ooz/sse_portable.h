#pragma once

#include <stdint.h>
#include <string.h>

typedef union {
  uint8_t u8[16];
  int8_t i8[16];
  uint16_t u16[8];
  int16_t i16[8];
  uint32_t u32[4];
  uint64_t u64[2];
} __m128i;

typedef __m128i __m128;

typedef struct {
  uint8_t u8[8];
} __m64;

#define _MM_HINT_T0 0

#define _mm_prefetch(p, hint) __builtin_prefetch((const void *)(p))

static inline __m128i _mm_loadu_si128(const __m128i *p) {
  __m128i r;
  memcpy(&r, p, 16);
  return r;
}

static inline __m128i _mm_loadl_epi64(const __m128i *p) {
  __m128i r;
  memset(&r, 0, 16);
  memcpy(&r, p, 8);
  return r;
}

static inline void _mm_storeu_si128(__m128i *p, __m128i a) {
  memcpy(p, &a, 16);
}

static inline void _mm_storel_epi64(__m128i *p, __m128i a) {
  memcpy(p, &a, 8);
}

static inline void _mm_storeh_pi(__m64 *p, __m128 a) {
  memcpy(p, a.u8 + 8, 8);
}

static inline __m128 _mm_castsi128_ps(__m128i a) {
  return a;
}

static inline __m128i _mm_set1_epi8(char v) {
  __m128i r;
  memset(&r, (uint8_t)v, 16);
  return r;
}

static inline __m128i _mm_set1_epi16(short v) {
  __m128i r;
  for (int i = 0; i < 8; i++)
    r.i16[i] = v;
  return r;
}

static inline __m128i _mm_set1_epi32(int v) {
  __m128i r;
  for (int i = 0; i < 4; i++)
    r.u32[i] = (uint32_t)v;
  return r;
}

static inline __m128i _mm_set_epi16(short e7, short e6, short e5, short e4, short e3, short e2, short e1, short e0) {
  __m128i r;
  r.i16[0] = e0;
  r.i16[1] = e1;
  r.i16[2] = e2;
  r.i16[3] = e3;
  r.i16[4] = e4;
  r.i16[5] = e5;
  r.i16[6] = e6;
  r.i16[7] = e7;
  return r;
}

static inline __m128i _mm_cvtsi32_si128(int v) {
  __m128i r;
  memset(&r, 0, 16);
  r.u32[0] = (uint32_t)v;
  return r;
}

static inline __m128i _mm_add_epi8(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 16; i++)
    r.u8[i] = (uint8_t)(a.u8[i] + b.u8[i]);
  return r;
}

static inline __m128i _mm_sub_epi8(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 16; i++)
    r.u8[i] = (uint8_t)(a.u8[i] - b.u8[i]);
  return r;
}

static inline __m128i _mm_add_epi16(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 8; i++)
    r.u16[i] = (uint16_t)(a.u16[i] + b.u16[i]);
  return r;
}

static inline __m128i _mm_sub_epi16(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 8; i++)
    r.u16[i] = (uint16_t)(a.u16[i] - b.u16[i]);
  return r;
}

static inline __m128i _mm_and_si128(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 2; i++)
    r.u64[i] = a.u64[i] & b.u64[i];
  return r;
}

static inline __m128i _mm_xor_si128(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 2; i++)
    r.u64[i] = a.u64[i] ^ b.u64[i];
  return r;
}

static inline __m128i _mm_srli_epi16(__m128i a, int n) {
  __m128i r;
  for (int i = 0; i < 8; i++)
    r.u16[i] = n > 15 ? 0 : (uint16_t)(a.u16[i] >> n);
  return r;
}

static inline __m128i _mm_srai_epi16(__m128i a, int n) {
  __m128i r;
  int s = n > 15 ? 15 : n;
  for (int i = 0; i < 8; i++)
    r.i16[i] = (int16_t)(a.i16[i] >> s);
  return r;
}

static inline __m128i _mm_slli_si128(__m128i a, int n) {
  __m128i r;
  for (int i = 0; i < 16; i++)
    r.u8[i] = i >= n ? a.u8[i - n] : 0;
  return r;
}

static inline __m128i _mm_unpacklo_epi8(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 8; i++) {
    r.u8[2 * i] = a.u8[i];
    r.u8[2 * i + 1] = b.u8[i];
  }
  return r;
}

static inline __m128i _mm_unpackhi_epi8(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 8; i++) {
    r.u8[2 * i] = a.u8[8 + i];
    r.u8[2 * i + 1] = b.u8[8 + i];
  }
  return r;
}

static inline __m128i _mm_unpacklo_epi16(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 4; i++) {
    r.u16[2 * i] = a.u16[i];
    r.u16[2 * i + 1] = b.u16[i];
  }
  return r;
}

static inline __m128i _mm_shuffle_epi32(__m128i a, int imm) {
  __m128i r;
  for (int i = 0; i < 4; i++)
    r.u32[i] = a.u32[(imm >> (2 * i)) & 3];
  return r;
}

static inline __m128i _mm_max_epu8(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 16; i++)
    r.u8[i] = a.u8[i] > b.u8[i] ? a.u8[i] : b.u8[i];
  return r;
}

static inline __m128i _mm_cmpeq_epi8(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 16; i++)
    r.u8[i] = a.u8[i] == b.u8[i] ? 0xFF : 0;
  return r;
}

static inline __m128i _mm_cmpgt_epi16(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 8; i++)
    r.u16[i] = a.i16[i] > b.i16[i] ? 0xFFFF : 0;
  return r;
}

static inline int _mm_movemask_epi8(__m128i a) {
  int m = 0;
  for (int i = 0; i < 16; i++)
    m |= (a.u8[i] >> 7) << i;
  return m;
}

static inline int8_t o2n_saturate_i8(int16_t v) {
  return (int8_t)(v > 127 ? 127 : v < -128 ? -128 : v);
}

static inline __m128i _mm_packs_epi16(__m128i a, __m128i b) {
  __m128i r;
  for (int i = 0; i < 8; i++) {
    r.i8[i] = o2n_saturate_i8(a.i16[i]);
    r.i8[8 + i] = o2n_saturate_i8(b.i16[i]);
  }
  return r;
}
