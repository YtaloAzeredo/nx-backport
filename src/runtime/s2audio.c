#include "o2n/s2audio.h"

#include <switch/types.h>
#include <switch/arm/counter.h>

#include "o2n/log.h"
#include "o2n/s2only.h"
#include "o2n/util.h"

#define FOLD 0.70710678f
#define SLOT_BYTES (O2N_S2AUDIO_SLOT_FRAMES * 4u)
#define OUT_SIZE 0x400u
#define HDR_SIZE 0x40u
#define MARK 0x4f324e53u
#define EVENT_STATE 40u
#define RC_UNAVAILABLE O2N_S2_AUDIO_DEVMGR_UNAVAILABLE
#define REPORT_NS 10000000000ull
#define ONSETS_SHOWN 32u

#define ONCE(...)                                                                                  \
    do {                                                                                           \
        static bool once_;                                                                         \
        if (!__atomic_exchange_n(&once_, true, __ATOMIC_RELAXED)) {                                \
            O2N_INFO(__VA_ARGS__);                                                                 \
        }                                                                                          \
    } while (0)

bool o2n_s2audio_format_ok(uint32_t format, uint32_t channels, uint32_t rate)
{
    return (format == O2N_S2AUDIO_FMT_S16 || format == O2N_S2AUDIO_FMT_FLOAT) && channels >= 1 &&
           channels <= O2N_S2AUDIO_CHANNELS_MAX && rate == O2N_S2AUDIO_RATE;
}

static float sample(const void *in, uint32_t i, uint32_t format)
{
    if (format == O2N_S2AUDIO_FMT_S16) {
        return (float)((const int16_t *)in)[i] * (1.0f / 32768.0f);
    }
    return ((const float *)in)[i];
}

static int16_t to16(float v)
{
    float x = v * 32768.0f;
    if (x != x) {
        return 0;
    }
    if (x >= 32767.0f) {
        return 32767;
    }
    if (x <= -32768.0f) {
        return -32768;
    }
    return (int16_t)(x >= 0.0f ? x + 0.5f : x - 0.5f);
}

void o2n_s2audio_to_s16(int16_t *out, const void *in, uint32_t frames, uint32_t channels,
                        uint32_t format, float gain)
{
    for (uint32_t f = 0; f < frames; f++) {
        uint32_t b = f * channels;
        float l = sample(in, b, format), r = l;
        if (channels >= 2) {
            r = sample(in, b + 1, format);
        }
        if (channels == 6 || channels == 8) {
            float c = FOLD * sample(in, b + 2, format);
            l += c + FOLD * sample(in, b + 4, format);
            r += c + FOLD * sample(in, b + 5, format);
            if (channels == 8) {
                l += FOLD * sample(in, b + 6, format);
                r += FOLD * sample(in, b + 7, format);
            }
        }
        out[2 * f] = to16(l * gain);
        out[2 * f + 1] = to16(r * gain);
    }
}

enum {
    SDK_OPEN_EVENT,
    SDK_OPEN,
    SDK_PARAM,
    SDK_START,
    SDK_STOP,
    SDK_CLOSE,
    SDK_APPEND,
    SDK_RELEASED,
    SDK_INFO,
    SDK_FORMAT,
    SDK_CHANNELS,
    SDK_RATE,
    SDK_DESTROY_EVENT,
};

const char *const g_o2n_s2audio_sdk_names[O2N_S2AUDIO_SDK_COUNT] = {
    ("_ZN2nn5audio19OpenDefaultAudioOutEPNS0_8AudioOutEPNS_2os11SystemEventERKNS0_"
     "17AudioOutParameterE"),
    "_ZN2nn5audio19OpenDefaultAudioOutEPNS0_8AudioOutERKNS0_17AudioOutParameterE",
    "_ZN2nn5audio27InitializeAudioOutParameterEPNS0_17AudioOutParameterE",
    "_ZN2nn5audio13StartAudioOutEPNS0_8AudioOutE",
    "_ZN2nn5audio12StopAudioOutEPNS0_8AudioOutE",
    "_ZN2nn5audio13CloseAudioOutEPNS0_8AudioOutE",
    "_ZN2nn5audio20AppendAudioOutBufferEPNS0_8AudioOutEPNS0_14AudioOutBufferE",
    "_ZN2nn5audio25GetReleasedAudioOutBufferEPNS0_8AudioOutE",
    "_ZN2nn5audio21SetAudioOutBufferInfoEPNS0_14AudioOutBufferEPvmm",
    "_ZN2nn5audio23GetAudioOutSampleFormatEPKNS0_8AudioOutE",
    "_ZN2nn5audio23GetAudioOutChannelCountEPKNS0_8AudioOutE",
    "_ZN2nn5audio21GetAudioOutSampleRateEPKNS0_8AudioOutE",
    "_ZN2nn2os18DestroySystemEventEPNS0_15SystemEventTypeE",
};

typedef uint32_t (*OpenEventFn)(void *out, void *event, const void *param);
typedef uint32_t (*OpenFn)(void *out, const void *param);
typedef void (*ParamFn)(void *param);
typedef uint32_t (*StartFn)(void *out);
typedef void (*OutFn)(void *out);
typedef bool (*AppendFn)(void *out, void *buffer);
typedef void *(*ReleasedFn)(void *out);
typedef void (*InfoFn)(void *buffer, void *data, size_t size, size_t used);
typedef uint32_t (*GetFn)(const void *out);
typedef void (*EventFn)(void *event);

static uint64_t g_sdk[O2N_S2AUDIO_SDK_COUNT];
static bool g_sdk_ok;

#define SDK(T, k) ((T)(uintptr_t)g_sdk[k])

void o2n_s2audio_set_sdk(const uint64_t *fns)
{
    g_sdk_ok = true;
    for (uint32_t k = 0; k < O2N_S2AUDIO_SDK_COUNT; k++) {
        g_sdk[k] = fns[k];
        if (!fns[k]) {
            g_sdk_ok = false;
            O2N_INFO("nn::audio output streams: the game's SDK has no %s; streams do not open",
                     g_o2n_s2audio_sdk_names[k]);
        }
    }
}

typedef struct {
    uint8_t out[OUT_SIZE] __attribute__((aligned(16)));
    uint8_t hdr[O2N_S2AUDIO_SLOTS_MAX][HDR_SIZE] __attribute__((aligned(16)));
    void *owner;
    O2nS2Ring ring;
    uint32_t state;
    uint32_t channels;
    uint32_t format;
    float gain;
    uint64_t frames_in;
    uint64_t slots_out;
    uint64_t slots_back;
    uint32_t append_failed;
    uint64_t t0;
    uint64_t back0;
    O2nS2Clock clock;
    O2nS2Onset onset;
    uint32_t onsets;
    uint64_t w_tick;
    uint64_t w_frames;
    uint64_t w_played;
    uint64_t w_silent;
    uint64_t w_waited;
    uint64_t w_sent;
    uint32_t w_empty;
    uint32_t w_qmin;
    uint32_t w_qmax;
} Stream;

static Stream g_st[O2N_S2AUDIO_STREAMS];
static int16_t g_pcm[O2N_S2AUDIO_STREAMS][O2N_S2AUDIO_SLOTS_MAX][O2N_S2AUDIO_SLOT_FRAMES * 2]
    __attribute__((aligned(0x1000)));

static Stream *find(const void *s)
{
    if (!s) {
        return NULL;
    }
    uint64_t m = *(const volatile uint64_t *)s;
    uint32_t i = (uint32_t)m;
    if ((uint32_t)(m >> 32) != MARK || i >= O2N_S2AUDIO_STREAMS || g_st[i].owner != s) {
        return NULL;
    }
    return &g_st[i];
}

static uint64_t ticks_to_frames(uint64_t ticks)
{
    return ticks / (armGetSystemTickFreq() / O2N_S2AUDIO_RATE);
}

static uint64_t wall(const Stream *st, uint64_t now)
{
    return ticks_to_frames(now - st->t0);
}

static void reap(Stream *st, uint64_t now)
{
    for (uint32_t k = 0; k < O2N_S2AUDIO_SLOTS_MAX; k++) {
        if (!SDK(ReleasedFn, SDK_RELEASED)(st->out)) {
            break;
        }
        o2n_s2audio_ring_release(&st->ring);
        st->slots_back++;
    }
    if (st->state == O2N_S2AUDIO_STARTED) {
        o2n_s2audio_clock_look(&st->clock, wall(st, now), st->ring.queued);
    }
}

static uint64_t played(const Stream *st)
{
    return (st->slots_back - st->back0) * O2N_S2AUDIO_SLOT_FRAMES;
}

static void window_start(Stream *st, uint64_t now)
{
    st->w_tick = now;
    st->w_frames = st->frames_in;
    st->w_played = played(st);
    st->w_silent = st->clock.silent;
    st->w_waited = st->clock.waited;
    st->w_sent = st->clock.sent;
    st->w_empty = 0;
    st->w_qmin = O2N_S2AUDIO_SLOTS_MAX;
    st->w_qmax = 0;
}

static void note_write(Stream *st)
{
    uint32_t q = st->ring.queued;
    if (!q && st->slots_out) {
        st->w_empty++;
    }
    if (q < st->w_qmin) {
        st->w_qmin = q;
    }
    if (q > st->w_qmax) {
        st->w_qmax = q;
    }
}

static uint32_t keep_time(Stream *st, uint32_t want)
{
    if (st->state != O2N_S2AUDIO_STARTED) {
        return 0;
    }
    return o2n_s2audio_clock_drop(&st->clock, st->ring.queued, want);
}

static unsigned long frames_ms(uint64_t frames)
{
    return (unsigned long)(frames * 1000u / O2N_S2AUDIO_RATE);
}

static void report(Stream *st, uint64_t now)
{
    if (st->state != O2N_S2AUDIO_STARTED || armTicksToNs(now - st->w_tick) < REPORT_NS) {
        return;
    }
    uint64_t span = ticks_to_frames(now - st->w_tick);
    uint64_t wrote = (st->frames_in - st->w_frames) * 1000u / span;
    uint64_t out = (played(st) - st->w_played) * 1000u / span;
    uint64_t sent = st->clock.sent - st->w_sent;
    uint64_t wait = sent ? (st->clock.waited - st->w_waited) * 10000u / O2N_S2AUDIO_RATE / sent : 0;
    O2N_INFO("nn::audio output stream %u, last %lu ms: the game wrote %lu.%lu%% of the time, "
             "AudioOut played %lu.%lu%%; %u writes found AudioOut empty, %u to %u slots queued, "
             "a slot sent waited %lu.%lu ms to play on average; AudioOut ran dry %lu ms; %lu ms "
             "behind the clock, %lu ms dropped and %lu ms let go in all (uptime %lu ms)",
             (uint32_t)(st - g_st), frames_ms(span), (unsigned long)(wrote / 10u),
             (unsigned long)(wrote % 10u), (unsigned long)(out / 10u), (unsigned long)(out % 10u),
             st->w_empty, st->w_qmin, st->w_qmax, (unsigned long)(wait / 10u),
             (unsigned long)(wait % 10u), frames_ms(st->clock.silent - st->w_silent),
             frames_ms(st->clock.owed), frames_ms(st->clock.dropped), frames_ms(st->clock.moved),
             (unsigned long)(armTicksToNs(now) / 1000000u));
    window_start(st, now);
}

static uint32_t open_stream(void *s, void *event, const uint32_t *format, int frames,
                            uint32_t flags)
{
    if (!g_sdk_ok) {
        ONCE("nn::audio::OpenOutputStream: the game's SDK lacks AudioOut; answered 0x%x",
             RC_UNAVAILABLE);
        return RC_UNAVAILABLE;
    }
    if (!s || !format || !o2n_s2audio_format_ok(format[0], format[1], format[2])) {
        O2N_INFO("nn::audio::OpenOutputStream: format %u, %u channel(s), %u Hz is not one the "
                 "runtime plays (16-bit or float, 1 to %u channels, %u Hz); answered 0x%x",
                 format ? format[0] : 0, format ? format[1] : 0, format ? format[2] : 0,
                 O2N_S2AUDIO_CHANNELS_MAX, O2N_S2AUDIO_RATE, RC_UNAVAILABLE);
        return RC_UNAVAILABLE;
    }
    uint32_t i = 0;
    while (i < O2N_S2AUDIO_STREAMS && g_st[i].owner) {
        i++;
    }
    if (i == O2N_S2AUDIO_STREAMS) {
        O2N_INFO("nn::audio::OpenOutputStream: %u streams are open already; answered 0x%x",
                 O2N_S2AUDIO_STREAMS, RC_UNAVAILABLE);
        return RC_UNAVAILABLE;
    }
    Stream *st = &g_st[i];
    o2n_memset(st, 0, sizeof(*st));
    if (event && ((volatile uint8_t *)event)[EVENT_STATE]) {
        SDK(EventFn, SDK_DESTROY_EVENT)(event);
        ONCE("nn::audio::OpenOutputStream: the game's event was set up by an earlier stream; "
             "destroyed so AudioOut can attach its own");
    }
    uint32_t param[4] = {0};
    SDK(ParamFn, SDK_PARAM)(param);
    param[0] = O2N_S2AUDIO_RATE;
    param[1] = (param[1] & 0xffff0000u) | 2u;
    uint32_t rc = event ? SDK(OpenEventFn, SDK_OPEN_EVENT)(st->out, event, param)
                        : SDK(OpenFn, SDK_OPEN)(st->out, param);
    if (rc) {
        O2N_ERR("nn::audio::OpenOutputStream: AudioOut did not open (0x%x)", rc);
        return rc;
    }
    uint32_t got_format = SDK(GetFn, SDK_FORMAT)(st->out);
    uint32_t got_channels = SDK(GetFn, SDK_CHANNELS)(st->out);
    uint32_t got_rate = SDK(GetFn, SDK_RATE)(st->out);
    if (got_format != O2N_S2AUDIO_FMT_S16 || got_channels != 2 || got_rate != O2N_S2AUDIO_RATE) {
        SDK(OutFn, SDK_CLOSE)(st->out);
        O2N_ERR("nn::audio::OpenOutputStream: AudioOut opened as format %u, %u channel(s), %u Hz, "
                "not 16-bit stereo at %u Hz; closed, answered 0x%x",
                got_format, got_channels, got_rate, O2N_S2AUDIO_RATE, RC_UNAVAILABLE);
        return RC_UNAVAILABLE;
    }
    o2n_s2audio_ring_init(&st->ring, frames);
    st->channels = format[1];
    st->format = format[0];
    st->gain = 1.0f;
    st->state = O2N_S2AUDIO_STOPPED;
    st->owner = s;
    *(volatile uint64_t *)s = (uint64_t)MARK << 32 | i;
    O2N_INFO("nn::audio::OpenOutputStream: stream %u (%s, %u channel(s), %u frames, flags 0x%x%s) "
             "plays through AudioOut as 16-bit stereo at %u Hz, %u slots of %u frames",
             i, st->format == O2N_S2AUDIO_FMT_FLOAT ? "float" : "16-bit", st->channels, frames,
             flags, event ? ", with its event" : "", O2N_S2AUDIO_RATE, st->ring.slots,
             O2N_S2AUDIO_SLOT_FRAMES);
    return 0;
}

uint32_t o2n_s2audio_open_event_flags(void *s, void *event, void *buf, size_t size,
                                      const void *device, const uint32_t *format, int frames,
                                      int threshold, uint32_t flags)
{
    (void)buf;
    (void)size;
    (void)device;
    (void)threshold;
    return open_stream(s, event, format, frames, flags);
}

uint32_t o2n_s2audio_open_event(void *s, void *event, void *buf, size_t size, const void *device,
                                const uint32_t *format, int frames, int threshold)
{
    (void)buf;
    (void)size;
    (void)device;
    (void)threshold;
    return open_stream(s, event, format, frames, 0);
}

uint32_t o2n_s2audio_open_flags(void *s, void *buf, size_t size, const void *device,
                                const uint32_t *format, int frames, uint32_t flags)
{
    (void)buf;
    (void)size;
    (void)device;
    return open_stream(s, NULL, format, frames, flags);
}

uint32_t o2n_s2audio_open(void *s, void *buf, size_t size, const void *device,
                          const uint32_t *format, int frames)
{
    (void)buf;
    (void)size;
    (void)device;
    return open_stream(s, NULL, format, frames, 0);
}

uint32_t o2n_s2audio_start(void *s)
{
    Stream *st = find(s);
    if (!st) {
        return 0;
    }
    uint32_t rc = SDK(StartFn, SDK_START)(st->out);
    if (rc) {
        O2N_ERR("nn::audio::StartOutputStream: AudioOut did not start (0x%x)", rc);
        return 0;
    }
    st->state = O2N_S2AUDIO_STARTED;
    st->t0 = armGetSystemTick();
    st->back0 = st->slots_back;
    o2n_s2audio_clock_init(&st->clock);
    st->onset.quiet = 0;
    window_start(st, st->t0);
    ONCE("nn::audio::StartOutputStream: AudioOut started");
    return 0;
}

uint32_t o2n_s2audio_stop(void *s)
{
    Stream *st = find(s);
    if (st && st->state == O2N_S2AUDIO_STARTED) {
        SDK(OutFn, SDK_STOP)(st->out);
        st->state = O2N_S2AUDIO_STOPPED;
    }
    return 0;
}

uint32_t o2n_s2audio_purge(void *s)
{
    Stream *st = find(s);
    if (st) {
        reap(st, armGetSystemTick());
        st->ring.fill = 0;
    }
    return 0;
}

void o2n_s2audio_close(void *s)
{
    Stream *st = find(s);
    if (!st) {
        return;
    }
    SDK(OutFn, SDK_CLOSE)(st->out);
    O2N_INFO("nn::audio::CloseOutputStream: stream %u closed: %lu frames written, %lu slots "
             "sent, %lu given back, %u not taken by AudioOut; AudioOut ran dry %lu ms, %lu ms "
             "dropped in %u catch-ups and %lu ms let go (%u pauses) to keep the sound on the clock",
             (uint32_t)(st - g_st), (unsigned long)st->frames_in, (unsigned long)st->slots_out,
             (unsigned long)st->slots_back, st->append_failed, frames_ms(st->clock.silent),
             frames_ms(st->clock.dropped), st->clock.drops, frames_ms(st->clock.moved),
             st->clock.pauses);
    *(volatile uint64_t *)s = 0;
    st->owner = NULL;
}

static void heard(Stream *st, uint64_t now, uint32_t at)
{
    if (st->state != O2N_S2AUDIO_STARTED || st->onsets >= ONSETS_SHOWN) {
        return;
    }
    st->onsets++;
    uint64_t w = wall(st, now);
    uint64_t start = st->clock.running && st->clock.end > w ? st->clock.end : w;
    O2N_INFO("nn::audio output stream %u: sound after %lu ms of quiet, written at uptime %lu ms, "
             "plays at about %lu ms",
             (uint32_t)(st - g_st), frames_ms(st->onset.gap),
             (unsigned long)(armTicksToNs(now) / 1000000u),
             (unsigned long)(armTicksToNs(st->t0) / 1000000u) + frames_ms(start + at));
}

int o2n_s2audio_write(void *s, const void *data, int frames)
{
    Stream *st = find(s);
    if (!st || !data || frames <= 0) {
        return 0;
    }
    uint64_t now = armGetSystemTick();
    reap(st, now);
    note_write(st);
    uint32_t skip = keep_time(st, (uint32_t)frames);
    st->frames_in += skip;
    uint32_t bytes = st->format == O2N_S2AUDIO_FMT_FLOAT ? 4u : 2u;
    uint32_t done = skip, i = (uint32_t)(st - g_st);
    while (done < (uint32_t)frames) {
        uint32_t n = o2n_s2audio_ring_room(&st->ring, (uint32_t)frames - done);
        if (!n) {
            break;
        }
        int16_t *dst = g_pcm[i][st->ring.head] + st->ring.fill * 2;
        o2n_s2audio_to_s16(dst, (const uint8_t *)data + (size_t)done * st->channels * bytes, n,
                           st->channels, st->format, st->gain);
        uint32_t hit = o2n_s2audio_onset(&st->onset, dst, n);
        if (hit) {
            heard(st, now, st->ring.fill + hit - 1);
        }
        done += n;
        st->frames_in += n;
        uint32_t slot;
        if (!o2n_s2audio_ring_commit(&st->ring, n, &slot)) {
            continue;
        }
        SDK(InfoFn, SDK_INFO)(st->hdr[slot], g_pcm[i][slot], SLOT_BYTES, SLOT_BYTES);
        if (SDK(AppendFn, SDK_APPEND)(st->out, st->hdr[slot])) {
            st->slots_out++;
            if (st->state == O2N_S2AUDIO_STARTED) {
                o2n_s2audio_clock_sent(&st->clock, wall(st, now), st->ring.queued - 1,
                                       O2N_S2AUDIO_SLOT_FRAMES);
            }
            ONCE("nn::audio::WriteOutputStream: the first slot went to AudioOut");
        } else {
            o2n_s2audio_ring_release(&st->ring);
            if (st->append_failed++ == 0) {
                O2N_INFO("nn::audio::WriteOutputStream: AudioOut took no more buffers; the "
                         "slot was dropped");
            }
        }
    }
    report(st, now);
    return (int)done;
}

int o2n_s2audio_free_frames(const void *s)
{
    Stream *st = find(s);
    if (!st) {
        return 0;
    }
    reap(st, armGetSystemTick());
    return (int)o2n_s2audio_ring_free(&st->ring);
}

uint32_t o2n_s2audio_state(const void *s)
{
    Stream *st = find(s);
    return st ? st->state : 0;
}

void o2n_s2audio_set_gain(void *s, float gain, int64_t fade)
{
    (void)fade;
    Stream *st = find(s);
    if (st) {
        st->gain = gain > 0.0f ? gain : 0.0f;
    }
}

O2nS2StreamStats o2n_s2audio_statistics(void *s, bool reset)
{
    (void)s;
    (void)reset;
    O2nS2StreamStats z = {{0, 0, 0}};
    return z;
}
