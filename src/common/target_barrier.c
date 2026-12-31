#include "o2n/target_barrier.h"

#include <string.h>

#include "o2n/nvn_abi.h"

#define TB_WAITS                                                                                   \
    (NVN_BARRIER_ORDER_PRIMITIVES | NVN_BARRIER_ORDER_FRAGMENTS | NVN_BARRIER_ORDER_INDIRECT_DATA)

static bool tb_same(const uint8_t *have, uint32_t have_len, const void *key, uint32_t len)
{
    return len <= O2N_TB_KEY && have_len == len && memcmp(have, key, len) == 0;
}

static void tb_settle(O2nTb *t)
{
    t->owed = 0;
    t->owed_many = 0;
    t->owed_len = 0;
}

bool o2n_tb_bind(O2nTb *t, const void *key, uint32_t len, uint32_t mode, O2nTbStats *s)
{
    bool fits = len <= O2N_TB_KEY;
    bool emit = false;
    if (mode == O2N_TB_OFF) {
        t->written = 0;
    } else if (mode == O2N_TB_EVERY || !fits) {
        emit = t->written || t->owed;
        t->written = 0;
        tb_settle(t);
        s->at_bind += emit;
    } else if (t->written) {
        if (tb_same(t->bound, t->len, key, len)) {
            s->same++;
            return false;
        }
        t->written = 0;
        t->owed_many = t->owed;
        t->owed = 1;
        memcpy(t->owed_for, t->bound, t->len);
        t->owed_len = t->len;
    } else if (t->owed && !t->owed_many && tb_same(t->owed_for, t->owed_len, key, len)) {
        tb_settle(t);
        t->written = 1;
        s->back++;
    }
    if (fits) {
        memcpy(t->bound, key, len);
        t->len = len;
    } else {
        t->len = 0;
    }
    return emit;
}

void o2n_tb_drew(O2nTb *t)
{
    t->written = 1;
}

bool o2n_tb_work(O2nTb *t, O2nTbStats *s)
{
    if (!t->owed) {
        return false;
    }
    tb_settle(t);
    s->at_work++;
    return true;
}

bool o2n_tb_game_barrier(O2nTb *t, uint32_t bits, O2nTbStats *s)
{
    if ((bits & TB_WAITS) && (bits & NVN_BARRIER_INVALIDATE_TEXTURE)) {
        t->written = 0;
        if (t->owed) {
            tb_settle(t);
            s->covered++;
        }
        return false;
    }
    if (!t->owed) {
        return false;
    }
    tb_settle(t);
    s->at_barrier++;
    return true;
}

bool o2n_tb_end(O2nTb *t, O2nTbStats *s)
{
    if (!t->owed) {
        return false;
    }
    tb_settle(t);
    s->at_end++;
    return true;
}

uint64_t o2n_tb_added(const O2nTbStats *s)
{
    return s->at_bind + s->at_work + s->at_barrier + s->at_end;
}
