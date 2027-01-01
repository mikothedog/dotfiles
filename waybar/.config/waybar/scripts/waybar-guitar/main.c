// One PipeWire loop handles registry, capture, hold deadline and shutdown.
#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <sound/asound.h>
#include <sys/ioctl.h>
#include <limits.h>
#include <math.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/file.h>
#include <unistd.h>
#include <pipewire/pipewire.h>
#include <spa/param/audio/format-utils.h>

enum state { UNKNOWN, DISCONNECTED, IDLE, PLAYING };
static const char *const json[] = {
    [DISCONNECTED] = "{\"text\":\"\",\"class\":\"disconnected\"}",
    [IDLE] = "{\"text\":\" \",\"class\":\"idle\"}",
    [PLAYING] = "{\"text\":\" \",\"class\":\"playing\"}",
};

static const char *device;
static float threshold;
static int hold_ms = 40;
static bool stopped;

struct session {
    struct pw_loop *loop;
    struct spa_source *control;
    char *target;
    uint32_t channel;
    struct pw_core *core;
    struct pw_stream *stream;
    struct spa_hook stream_hook;
    uint32_t source;
    int sync;
    bool ready, failed;
    int64_t until;
};

static int64_t now_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static void publish(enum state state)
{
    static enum state last;
    if (last == state) return;
    last = state;
    if (puts(json[state]) == EOF || fflush(stdout) == EOF) stopped = true;
}

// No RT_PROCESS flag: all callbacks run serially on the main loop.
static void process(void *data)
{
    struct session *s = data;
    struct pw_buffer *b;
    while ((b = pw_stream_dequeue_buffer(s->stream))) {
        const struct spa_data *d = &b->buffer->datas[0];
        if (d->data && d->chunk->offset < d->maxsize &&
            !(d->chunk->flags & (SPA_CHUNK_FLAG_EMPTY | SPA_CHUNK_FLAG_CORRUPTED))) {
            const float *p = SPA_PTROFF(d->data, d->chunk->offset, const float);
            size_t bytes = SPA_MIN(d->chunk->size, d->maxsize - d->chunk->offset);
            for (size_t i = 0; i < bytes / sizeof(float); i++) {
                if (fabsf(p[i]) > threshold) {
                    s->until = now_ms() + hold_ms;
                    break;
                }
            }
        }
        pw_stream_queue_buffer(s->stream, b);
    }
}

static void stream_state(void *data, enum pw_stream_state old,
                         enum pw_stream_state state, const char *error)
{
    struct session *s = data;
    if (state == PW_STREAM_STATE_ERROR ||
        (state == PW_STREAM_STATE_UNCONNECTED && old != state)) {
        if (error) fprintf(stderr, "waybar-guitar: %s\n", error);
        s->failed = true;
    }
}

static const struct pw_stream_events stream_events = {
    .version = PW_VERSION_STREAM_EVENTS, .state_changed = stream_state, .process = process,
};

static bool matches(const char *name)
{
    if (device) return strcmp(name, device) == 0;
    // Solo 4th Gen UCM calls the dedicated instrument input Mic1.
    // Mic2 is the XLR input and Line2/3/4 are loopback sources.
    return spa_strstartswith(name, "alsa_input.usb-Focusrite_Scarlett_Solo_4th_Gen_") &&
           (spa_strendswith(name, "__Mic1__source") ||
            spa_strendswith(name, ".analog-stereo") ||
            spa_strendswith(name, ".analog-surround-40") ||
            spa_strendswith(name, ".pro-input-0"));
}

static void stop_capture(struct session *s)
{
    if (!s->stream) return;
    spa_hook_remove(&s->stream_hook);
    pw_stream_destroy(s->stream);
    s->stream = NULL;
    s->until = 0;
}

static void read_mode(struct session *s, int fd)
{
    // Scarlett Solo 4th Gen mixer enum: 0 = Line, 1 = Inst.
    struct snd_ctl_elem_value level = {
        .id = { .iface = SNDRV_CTL_ELEM_IFACE_MIXER, .name = "Line In 1 Level Capture Enum" }
    };
    if (ioctl(fd, SNDRV_CTL_IOCTL_ELEM_READ, &level) < 0) {
        s->failed = true;
        return;
    }
    if (level.value.enumerated.item[0] != 1) {
        stop_capture(s);
        return;
    }
    if (s->stream) return;

    struct pw_properties *pr = pw_properties_new(
        PW_KEY_MEDIA_TYPE, "Audio", PW_KEY_MEDIA_CATEGORY, "Capture",
        PW_KEY_TARGET_OBJECT, s->target,
        PW_KEY_NODE_LATENCY, "128/48000", PW_KEY_STREAM_DONT_REMIX, "true",
        "node.dont-fallback", "true", "node.dont-move", "true", NULL);
    s->stream = pw_stream_new(s->core, "Waybar Guitar", pr);
    if (!s->stream) {
        s->failed = true;
        return;
    }
    pw_stream_add_listener(s->stream, &s->stream_hook, &stream_events, s);
    uint8_t buf[512];
    struct spa_pod_builder builder = SPA_POD_BUILDER_INIT(buf, sizeof(buf));
    const struct spa_pod *format = spa_format_audio_raw_build(&builder,
        SPA_PARAM_EnumFormat, &SPA_AUDIO_INFO_RAW_INIT(
            .format = SPA_AUDIO_FORMAT_F32, .rate = 48000,
            .channels = 1, .position = { s->channel }));
    if (pw_stream_connect(s->stream, PW_DIRECTION_INPUT, PW_ID_ANY,
            PW_STREAM_FLAG_AUTOCONNECT | PW_STREAM_FLAG_MAP_BUFFERS |
            PW_STREAM_FLAG_DONT_RECONNECT, &format, 1) < 0)
        s->failed = true;
}

static void mode_event(void *data, int fd, uint32_t mask)
{
    struct session *s = data;
    if (mask & (SPA_IO_HUP | SPA_IO_ERR)) {
        s->failed = true;
        return;
    }
    struct snd_ctl_event ev;
    bool changed = false;
    while (read(fd, &ev, sizeof(ev)) == sizeof(ev)) {
        if (ev.type == SNDRV_CTL_EVENT_ELEM &&
            !strcmp((char *)ev.data.elem.id.name, "Line In 1 Level Capture Enum"))
            changed = true;
    }
    if (changed) read_mode(s, fd);
}

// Only subscribe to the mixer. PipeWire owns the audio device.
static int open_control(void)
{
    glob_t cards = {0};
    int fd = -1;
    glob("/proc/asound/card[0-9]*/usbid", 0, NULL, &cards);
    for (size_t i = 0; i < cards.gl_pathc; i++) {
        unsigned card;
        if (sscanf(cards.gl_pathv[i], "/proc/asound/card%u/usbid", &card) != 1) continue;
        FILE *file = fopen(cards.gl_pathv[i], "r");
        if (!file) continue;
        char id[16];
        bool solo = fscanf(file, "%15s", id) == 1 && !strcmp(id, "1235:8218");
        fclose(file);
        if (!solo) continue;
        char path[64];
        snprintf(path, sizeof(path), "/dev/snd/controlC%u", card);
        fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
        int enable = 1;
        if (fd >= 0 && ioctl(fd, SNDRV_CTL_IOCTL_SUBSCRIBE_EVENTS, &enable) < 0) {
            close(fd);
            fd = -1;
        }
        break;
    }
    globfree(&cards);
    return fd;
}

static void added(void *data, uint32_t id, uint32_t permissions, const char *type,
                  uint32_t version, const struct spa_dict *props)
{
    (void)permissions;
    (void)version;
    struct session *s = data;
    if (s->control || !props || strcmp(type, PW_TYPE_INTERFACE_Node)) return;
    const char *kind = spa_dict_lookup(props, PW_KEY_MEDIA_CLASS);
    const char *name = spa_dict_lookup(props, PW_KEY_NODE_NAME);
    if (!kind || strcmp(kind, "Audio/Source") || !name || !matches(name)) return;

    s->source = id;
    const char *serial = spa_dict_lookup(props, PW_KEY_OBJECT_SERIAL);
    s->target = strdup(serial ? serial : name);
    s->channel = SPA_AUDIO_CHANNEL_MONO;
    if (strstr(name, ".analog-")) s->channel = SPA_AUDIO_CHANNEL_FL;
    if (strstr(name, ".pro-input-")) s->channel = SPA_AUDIO_CHANNEL_AUX0;
    int fd = open_control();
    if (fd >= 0)
        s->control = pw_loop_add_io(s->loop, fd, SPA_IO_IN | SPA_IO_HUP | SPA_IO_ERR,
                                    true, mode_event, s);
    if (!s->control) {
        if (fd >= 0) close(fd);
        s->failed = true;
        return;
    }
    read_mode(s, fd);
}

static void removed(void *data, uint32_t id)
{
    struct session *s = data;
    if (id != s->source) return;
    stop_capture(s);
    if (s->control) pw_loop_destroy_source(s->loop, s->control);
    s->control = NULL;
    free(s->target);
    s->target = NULL;
}

static void done(void *data, uint32_t id, int seq)
{
    struct session *s = data;
    if (id == PW_ID_CORE && seq == s->sync) s->ready = true;
}

static void core_error(void *data, uint32_t id, int seq, int res, const char *message)
{
    (void)seq;
    struct session *s = data;
    if (id == PW_ID_CORE || res == -EPIPE) {
        fprintf(stderr, "waybar-guitar: %s\n", message);
        s->failed = true;
    }
}

static const struct pw_core_events core_events = {
    .version = PW_VERSION_CORE_EVENTS, .done = done, .error = core_error,
};
static const struct pw_registry_events registry_events = {
    .version = PW_VERSION_REGISTRY_EVENTS, .global = added, .global_remove = removed,
};

static void watch(struct pw_context *ctx, struct pw_loop *loop)
{
    struct session s = { .loop = loop, .core = pw_context_connect(ctx, NULL, 0) };
    if (!s.core) return;
    struct spa_hook core_hook, registry_hook;
    pw_core_add_listener(s.core, &core_hook, &core_events, &s);
    struct pw_registry *registry = pw_core_get_registry(s.core, PW_VERSION_REGISTRY, 0);
    if (registry) {
        pw_registry_add_listener(registry, &registry_hook, &registry_events, &s);
        s.sync = pw_core_sync(s.core, PW_ID_CORE, 0);
        while (!stopped && !s.failed && s.sync >= 0) {
            int64_t left = s.until - now_ms();
            if (s.ready)
                publish(!s.stream ? DISCONNECTED : left > 0 ? PLAYING : IDLE);
            int timeout = left > 0 ? (int)left : -1;
            if (stopped) break;
            int rc = pw_loop_iterate(loop, timeout);
            if (rc < 0 && rc != -EINTR) break;
        }
        removed(&s, s.source);
        pw_proxy_destroy((struct pw_proxy *)registry);
    }
    pw_core_disconnect(s.core);
}

static void stop(void *data, int sig)
{
    (void)data;
    (void)sig;
    stopped = true;
}

static void pipe_closed(void *data, int fd, uint32_t mask)
{
    (void)mask;
    stop(data, fd);
}

static int usage(FILE *out)
{
    fprintf(out, "waybar-guitar [--threshold DBFS (-45)] [--hold-ms MS (40)] "
                 "[--device EXACT_SOURCE_NAME]\n");
    return out == stdout ? 0 : 2;
}

int main(int argc, char **argv)
{
    double db = -45;
    for (int i = 1; i < argc; i++) {
        const char *option = argv[i];
        if (!strcmp(option, "--help")) return usage(stdout);
        if (++i == argc || !*argv[i]) return usage(stderr);
        if (!strcmp(option, "--device")) {
            device = argv[i];
            continue;
        }
        char *end;
        double n = strtod(argv[i], &end);
        if (*end || !isfinite(n)) return usage(stderr);
        if (!strcmp(option, "--threshold") && n >= -120 && n <= 0) db = n;
        else if (!strcmp(option, "--hold-ms") && n >= 1 && n <= INT_MAX && n == (int)n)
            hold_ms = (int)n;
        else return usage(stderr);
    }
    threshold = pow(10, db / 20);
    // Waybar starts a command per monitor. Only one may own capture.
    int lock = open("/proc/self/exe", O_RDONLY | O_CLOEXEC);
    if (lock < 0 || flock(lock, LOCK_EX | LOCK_NB) < 0) {
        if (errno == EWOULDBLOCK) return 0;
        perror("waybar-guitar: lock");
        return 1;
    }
    signal(SIGPIPE, SIG_IGN);
    pw_init(NULL, NULL);
    struct pw_loop *loop = pw_loop_new(NULL);
    if (!loop) return 1;
    pw_loop_add_signal(loop, SIGINT, stop, NULL);
    pw_loop_add_signal(loop, SIGTERM, stop, NULL);
    pw_loop_add_io(loop, STDOUT_FILENO, SPA_IO_ERR | SPA_IO_HUP, false, pipe_closed, NULL);
    // Only native protocol, client nodes and the audio adapter are needed.
    struct pw_context *ctx = pw_context_new(loop, pw_properties_new(
        "module.rt", "false", "module.client-device", "false",
        "module.metadata", "false", "module.session-manager", "false", NULL), 0);
    if (!ctx) return 1;
    pw_loop_enter(loop);
    while (!stopped) {
        watch(ctx, loop);
        if (!stopped) {
            publish(DISCONNECTED);
            // Retry only when PipeWire itself goes away or capture fails.
            int64_t retry = now_ms() + 2000, left;
            while (!stopped && (left = retry - now_ms()) > 0)
                pw_loop_iterate(loop, (int)left);
        }
    }
    pw_loop_leave(loop);
    pw_context_destroy(ctx);
    pw_loop_destroy(loop);
    pw_deinit();
    close(lock);
    return 0;
}
