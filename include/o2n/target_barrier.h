#ifndef O2N_TARGET_BARRIER_H
#define O2N_TARGET_BARRIER_H

#include <stdbool.h>
#include <stdint.h>

#define O2N_TB_KEY 288u

enum {
    O2N_TB_LEAN,
    O2N_TB_EVERY,
    O2N_TB_OFF,
};

typedef struct {
    uint64_t at_bind;
    uint64_t at_work;
    uint64_t at_barrier;
    uint64_t at_end;
    uint64_t same;
    uint64_t back;
    uint64_t covered;
} O2nTbStats;

typedef struct {
    uint8_t written;
    uint8_t owed;
    uint8_t owed_many;
    uint32_t len;
    uint32_t owed_len;
    uint8_t bound[O2N_TB_KEY];
    uint8_t owed_for[O2N_TB_KEY];
} O2nTb;

bool o2n_tb_bind(O2nTb *t, const void *key, uint32_t len, uint32_t mode, O2nTbStats *s);
void o2n_tb_drew(O2nTb *t);
bool o2n_tb_work(O2nTb *t, O2nTbStats *s);
bool o2n_tb_game_barrier(O2nTb *t, uint32_t bits, O2nTbStats *s);
bool o2n_tb_end(O2nTb *t, O2nTbStats *s);
uint64_t o2n_tb_added(const O2nTbStats *s);

#endif
