#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "o2n/nvn_abi.h"
#include "o2n/target_barrier.h"

#define COVERING                                                                                   \
    (NVN_BARRIER_ORDER_PRIMITIVES | NVN_BARRIER_ORDER_FRAGMENTS | NVN_BARRIER_INVALIDATE_TEXTURE)
#define SHADER_ONLY (NVN_BARRIER_ORDER_PRIMITIVES | NVN_BARRIER_INVALIDATE_SHADER)

static int failures;

static void expect(bool ok, const char *what)
{
    if (!ok) {
        printf("FAIL %s\n", what);
        failures++;
    }
}

typedef struct {
    uint32_t slot[9];
    uint32_t gen[9];
} Key;

static Key key_of(uint32_t id)
{
    Key k;
    memset(&k, 0, sizeof(k));
    if (id) {
        k.slot[1] = id;
        k.gen[1] = 100 + id;
    }
    return k;
}

typedef struct {
    O2nTb tb;
    O2nTbStats st;
    uint32_t mode;
    uint32_t emitted;
} Queue;

static void q_init(Queue *q, uint32_t mode)
{
    memset(q, 0, sizeof(*q));
    q->mode = mode;
}

static void q_bind_key(Queue *q, const Key *k)
{
    q->emitted += o2n_tb_bind(&q->tb, k, sizeof(*k), q->mode, &q->st);
}

static void q_bind(Queue *q, uint32_t id)
{
    Key k = key_of(id);
    q_bind_key(q, &k);
}

static void q_draw(Queue *q)
{
    q->emitted += o2n_tb_work(&q->tb, &q->st);
    o2n_tb_drew(&q->tb);
}

static void q_work(Queue *q)
{
    q->emitted += o2n_tb_work(&q->tb, &q->st);
}

static void q_barrier(Queue *q, uint32_t bits)
{
    q->emitted += o2n_tb_game_barrier(&q->tb, bits, &q->st);
}

static void q_end(Queue *q)
{
    q->emitted += o2n_tb_end(&q->tb, &q->st);
}

static void chunks(Queue *q, uint32_t n)
{
    for (uint32_t c = 0; c < n; c++) {
        q_bind(q, 7);
        for (int d = 0; d < 50; d++) {
            q_draw(q);
        }
        q_bind(q, 0);
    }
    q_bind(q, 8);
    q_draw(q);
    q_end(q);
}

static void test_split_pass_needs_one_barrier(void)
{
    Queue every, lean;
    q_init(&every, O2N_TB_EVERY);
    q_init(&lean, O2N_TB_LEAN);
    chunks(&every, 11);
    chunks(&lean, 11);
    expect(every.emitted == 11, "every: one barrier at each chunk's unbind");
    expect(lean.emitted == 1, "lean: one barrier before the first draw into other targets");
    expect(lean.st.back == 10, "lean: ten chunks bound the same targets again");
    expect(lean.st.at_work == 1, "lean: the one barrier went before work");
    expect(o2n_tb_added(&lean.st) == lean.emitted, "lean: added counts every barrier");
    expect(o2n_tb_added(&every.st) == every.emitted, "every: added counts every barrier");
}

static void ui_widget(Queue *q, uint32_t id)
{
    q_bind(q, id);
    q_barrier(q, NVN_BARRIER_ORDER_PRIMITIVES | NVN_BARRIER_INVALIDATE_TEXTURE |
                     NVN_BARRIER_INVALIDATE_SHADER);
    for (int d = 0; d < 6; d++) {
        q_draw(q);
    }
    q_bind(q, 0);
    q_barrier(q, COVERING);
}

static void test_game_barrier_after_unbind_covers(void)
{
    Queue every, lean;
    q_init(&every, O2N_TB_EVERY);
    q_init(&lean, O2N_TB_LEAN);
    for (uint32_t i = 1; i <= 6; i++) {
        ui_widget(&every, i);
        ui_widget(&lean, i);
    }
    q_end(&lean);
    expect(every.emitted == 6, "every: a barrier at each widget's unbind");
    expect(lean.emitted == 0, "lean: the game's barriers cover each unbind");
    expect(lean.st.covered == 6, "lean: six covered");
}

static void test_game_barrier_after_bind_covers(void)
{
    Queue q;
    q_init(&q, O2N_TB_LEAN);
    q_bind(&q, 1);
    q_draw(&q);
    q_bind(&q, 2);
    q_barrier(&q, NVN_BARRIER_ORDER_FRAGMENTS | NVN_BARRIER_INVALIDATE_TEXTURE);
    q_draw(&q);
    q_end(&q);
    expect(q.emitted == 0, "a covering barrier between the bind and the first draw");
    expect(q.st.covered == 1, "covered once");
    q_bind(&q, 3);
    q_barrier(&q, NVN_BARRIER_ORDER_INDIRECT_DATA | NVN_BARRIER_INVALIDATE_TEXTURE);
    expect(q.emitted == 0 && q.st.covered == 2,
           "indirect data order with texture invalidate covers");
}

static void test_other_barriers_do_not_cover(void)
{
    const uint32_t bits[] = {SHADER_ONLY, NVN_BARRIER_INVALIDATE_TEXTURE,
                             NVN_BARRIER_ORDER_FRAGMENTS,
                             NVN_BARRIER_ORDER_FRAGMENTS_TILED | NVN_BARRIER_INVALIDATE_TEXTURE, 0};
    for (uint32_t i = 0; i < sizeof(bits) / sizeof(bits[0]); i++) {
        Queue q;
        q_init(&q, O2N_TB_LEAN);
        q_bind(&q, 1);
        q_draw(&q);
        q_bind(&q, 2);
        q_barrier(&q, bits[i]);
        expect(q.emitted == 1, "a barrier that does not cover: the added one goes before it");
        expect(q.st.at_barrier == 1, "counted at the game's barrier");
        q_draw(&q);
        expect(q.emitted == 1, "no second barrier at the draw");
    }
}

static void test_work_after_other_targets(void)
{
    Queue q;
    q_init(&q, O2N_TB_LEAN);
    q_bind(&q, 1);
    q_draw(&q);
    q_bind(&q, 0);
    expect(q.emitted == 0, "the unbind owes the barrier");
    q_work(&q);
    expect(q.emitted == 1 && q.st.at_work == 1, "a dispatch or copy after the unbind gets it");
    q_work(&q);
    expect(q.emitted == 1, "only once");
}

static void test_end_of_submit(void)
{
    Queue q;
    q_init(&q, O2N_TB_LEAN);
    q_bind(&q, 1);
    q_draw(&q);
    q_bind(&q, 0);
    q_end(&q);
    expect(q.emitted == 1 && q.st.at_end == 1, "owed at the end of the submit: sent there");
    q_bind(&q, 1);
    q_draw(&q);
    q_end(&q);
    expect(q.emitted == 1, "targets still bound at the end owe nothing yet");
    q_bind(&q, 2);
    q_draw(&q);
    expect(q.emitted == 2, "the next submit's other targets get it before their draw");
}

static void test_same_targets_straight_away(void)
{
    Queue every, lean;
    q_init(&every, O2N_TB_EVERY);
    q_init(&lean, O2N_TB_LEAN);
    Queue *qs[2] = {&every, &lean};
    for (int i = 0; i < 2; i++) {
        q_bind(qs[i], 1);
        q_draw(qs[i]);
        q_bind(qs[i], 1);
        q_draw(qs[i]);
        q_bind(qs[i], 2);
        q_draw(qs[i]);
    }
    expect(every.emitted == 2, "every: at both binds");
    expect(lean.emitted == 1 && lean.st.same == 1, "lean: none at the same targets");
}

static void test_other_texture_in_the_slot(void)
{
    Queue q;
    q_init(&q, O2N_TB_LEAN);
    Key a = key_of(1), b = key_of(1);
    b.gen[1]++;
    q_bind_key(&q, &a);
    q_draw(&q);
    q_bind(&q, 0);
    q_bind_key(&q, &b);
    q_draw(&q);
    expect(q.emitted == 1 && q.st.back == 0, "the slot holds another texture: other targets");
}

static void test_two_owed_target_sets(void)
{
    Queue q;
    q_init(&q, O2N_TB_LEAN);
    q_bind(&q, 1);
    q_draw(&q);
    q_bind(&q, 2);
    o2n_tb_drew(&q.tb);
    q_bind(&q, 3);
    q_bind(&q, 2);
    expect(q.st.back == 0, "targets back while two sets are owed: still owed");
    q_work(&q);
    expect(q.emitted == 1, "sent at the next work");
}

static void test_key_too_long(void)
{
    Queue q;
    q_init(&q, O2N_TB_LEAN);
    uint8_t big[O2N_TB_KEY + 8];
    memset(big, 1, sizeof(big));
    q.emitted += o2n_tb_bind(&q.tb, big, sizeof(big), O2N_TB_LEAN, &q.st);
    q_draw(&q);
    q.emitted += o2n_tb_bind(&q.tb, big, sizeof(big), O2N_TB_LEAN, &q.st);
    expect(q.emitted == 1 && q.st.same == 0, "a key past the room: a barrier at once");
}

static void test_off(void)
{
    Queue q;
    q_init(&q, O2N_TB_OFF);
    chunks(&q, 4);
    ui_widget(&q, 3);
    q_end(&q);
    expect(q.emitted == 0, "off: none");
}

static uint32_t rnd_state = 12345u;

static uint32_t rnd(uint32_t n)
{
    rnd_state = rnd_state * 1103515245u + 12345u;
    return (rnd_state >> 16) % n;
}

typedef struct {
    Queue q;
    uint32_t bound;
    uint32_t unsafe;
    uint32_t bad;
} Model;

static void m_check(Model *m, const char *at)
{
    uint32_t others = m->unsafe & ~(1u << m->bound);
    if (others && m->bad < 3) {
        printf("FAIL work at %s reads targets written with no barrier since (0x%x, bound %u)\n", at,
               others, m->bound);
    }
    m->bad += others != 0;
}

static void m_emit_if(Model *m, uint32_t before)
{
    if (m->q.emitted != before) {
        m->unsafe = 0;
    }
}

static void m_step(Model *m, uint32_t ev)
{
    uint32_t before = m->q.emitted;
    switch (ev) {
    case 0:
    case 1:
    case 2: {
        uint32_t id = rnd(4);
        q_bind(&m->q, id);
        m_emit_if(m, before);
        m->bound = id;
        break;
    }
    case 3:
    case 4:
    case 5:
        q_draw(&m->q);
        m_emit_if(m, before);
        m_check(m, "draw");
        m->unsafe |= 1u << m->bound;
        break;
    case 6:
        q_work(&m->q);
        m_emit_if(m, before);
        m_check(m, "work");
        break;
    case 7:
        q_barrier(&m->q, COVERING);
        m->unsafe = 0;
        break;
    case 8:
        q_barrier(&m->q, SHADER_ONLY);
        m_emit_if(m, before);
        break;
    default:
        q_end(&m->q);
        m_emit_if(m, before);
        m_check(m, "end of submit");
        break;
    }
}

static void test_random_sequences(void)
{
    uint32_t worse = 0, bad = 0;
    uint64_t lean_total = 0, every_total = 0;
    for (int run = 0; run < 2000; run++) {
        uint32_t seed = rnd_state;
        Model lean, every;
        memset(&lean, 0, sizeof(lean));
        memset(&every, 0, sizeof(every));
        q_init(&lean.q, O2N_TB_LEAN);
        q_init(&every.q, O2N_TB_EVERY);
        uint32_t evs[400];
        for (int i = 0; i < 400; i++) {
            evs[i] = rnd(10);
        }
        uint32_t after = rnd_state;
        rnd_state = seed;
        for (int i = 0; i < 400; i++) {
            m_step(&lean, evs[i]);
        }
        rnd_state = seed;
        for (int i = 0; i < 400; i++) {
            m_step(&every, evs[i]);
        }
        rnd_state = after;
        worse += lean.q.emitted > every.q.emitted;
        bad += lean.bad + every.bad;
        lean_total += lean.q.emitted;
        every_total += every.q.emitted;
    }
    expect(bad == 0, "random: no work reads unbound targets written with no barrier since");
    expect(worse == 0, "random: lean never adds more barriers than every");
    expect(lean_total < every_total, "random: lean adds fewer barriers overall");
}

int main(void)
{
    test_split_pass_needs_one_barrier();
    test_game_barrier_after_unbind_covers();
    test_game_barrier_after_bind_covers();
    test_other_barriers_do_not_cover();
    test_work_after_other_targets();
    test_end_of_submit();
    test_same_targets_straight_away();
    test_other_texture_in_the_slot();
    test_two_owed_target_sets();
    test_key_too_long();
    test_off();
    test_random_sequences();
    if (failures) {
        return 1;
    }
    printf("ok\n");
    return 0;
}
