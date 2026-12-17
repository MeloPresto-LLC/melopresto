// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

#include <jack/jack.h>
#include <jack/midiport.h>
#include <sndfile.h>

#include <errno.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {
    jack_nframes_t frame;
    size_t length;
    uint8_t bytes[256];
} ScheduledEvent;

typedef struct {
    jack_client_t *client;
    jack_port_t *midi_out;
    jack_port_t *audio_left;
    jack_port_t *audio_right;
    ScheduledEvent *events;
    size_t event_count;
    size_t next_event;
    float *capture;
    jack_nframes_t capacity;
    jack_nframes_t captured;
    atomic_bool armed;
    atomic_bool done;
} Capture;

static int process(jack_nframes_t nframes, void *opaque) {
    Capture *capture = opaque;
    void *midi = jack_port_get_buffer(capture->midi_out, nframes);
    jack_midi_clear_buffer(midi);
    if (!atomic_load_explicit(&capture->armed, memory_order_acquire)) {
        return 0;
    }
    jack_nframes_t start = capture->captured;
    jack_nframes_t end = start + nframes;
    while (capture->next_event < capture->event_count) {
        const ScheduledEvent *event = &capture->events[capture->next_event];
        if (event->frame >= end) {
            break;
        }
        if (event->frame >= start) {
            jack_midi_event_write(midi, event->frame - start, event->bytes, event->length);
        }
        capture->next_event += 1;
    }

    const float *left = jack_port_get_buffer(capture->audio_left, nframes);
    const float *right = jack_port_get_buffer(capture->audio_right, nframes);
    jack_nframes_t available = capture->capacity - capture->captured;
    jack_nframes_t copy_frames = nframes < available ? nframes : available;
    for (jack_nframes_t frame = 0; frame < copy_frames; frame += 1) {
        capture->capture[2 * (capture->captured + frame)] = left[frame];
        capture->capture[2 * (capture->captured + frame) + 1] = right[frame];
    }
    capture->captured += copy_frames;
    if (capture->captured >= capture->capacity) {
        atomic_store_explicit(&capture->done, true, memory_order_release);
    }
    return 0;
}

static int parse_hex_byte(const char *text, uint8_t *value) {
    char *end = NULL;
    errno = 0;
    unsigned long parsed = strtoul(text, &end, 16);
    if (errno != 0 || end == text || *end != '\0' || parsed > 255) {
        return -1;
    }
    *value = (uint8_t)parsed;
    return 0;
}

static int load_schedule(const char *path, ScheduledEvent **events, size_t *count) {
    FILE *file = fopen(path, "r");
    if (file == NULL) {
        perror("fopen schedule");
        return -1;
    }
    size_t capacity = 64;
    ScheduledEvent *loaded = calloc(capacity, sizeof(*loaded));
    if (loaded == NULL) {
        fclose(file);
        return -1;
    }
    char line[2048];
    size_t used = 0;
    while (fgets(line, sizeof(line), file) != NULL) {
        if (line[0] == '#' || line[0] == '\n') {
            continue;
        }
        if (used == capacity) {
            capacity *= 2;
            ScheduledEvent *grown = realloc(loaded, capacity * sizeof(*loaded));
            if (grown == NULL) {
                free(loaded);
                fclose(file);
                return -1;
            }
            loaded = grown;
        }
        char *save = NULL;
        char *token = strtok_r(line, " \t\r\n", &save);
        if (token == NULL) {
            continue;
        }
        char *end = NULL;
        errno = 0;
        unsigned long frame = strtoul(token, &end, 10);
        if (errno != 0 || end == token || *end != '\0') {
            fprintf(stderr, "invalid frame in schedule: %s\n", token);
            free(loaded);
            fclose(file);
            return -1;
        }
        loaded[used].frame = (jack_nframes_t)frame;
        while ((token = strtok_r(NULL, " \t\r\n", &save)) != NULL) {
            if (loaded[used].length == sizeof(loaded[used].bytes)
                || parse_hex_byte(token, &loaded[used].bytes[loaded[used].length]) != 0) {
                fprintf(stderr, "invalid MIDI bytes in schedule\n");
                free(loaded);
                fclose(file);
                return -1;
            }
            loaded[used].length += 1;
        }
        if (loaded[used].length == 0 || (used > 0 && loaded[used - 1].frame > loaded[used].frame)) {
            fprintf(stderr, "schedule is empty or not frame-sorted\n");
            free(loaded);
            fclose(file);
            return -1;
        }
        used += 1;
    }
    fclose(file);
    *events = loaded;
    *count = used;
    return 0;
}

static const char *find_port(jack_client_t *client, const char *needle, const char *type,
                             unsigned long flags) {
    const char **ports = jack_get_ports(client, NULL, type, flags);
    if (ports == NULL) {
        return NULL;
    }
    const char *match = NULL;
    for (size_t index = 0; ports[index] != NULL; index += 1) {
        if (strstr(ports[index], needle) != NULL) {
            match = strdup(ports[index]);
            break;
        }
    }
    jack_free(ports);
    return match;
}

static void list_ports(jack_client_t *client) {
    const char **ports = jack_get_ports(client, NULL, NULL, 0);
    if (ports == NULL) {
        return;
    }
    for (size_t index = 0; ports[index] != NULL; index += 1) {
        jack_port_t *port = jack_port_by_name(client, ports[index]);
        printf("%s\t%s\t%d\n", ports[index], jack_port_type(port), jack_port_flags(port));
    }
    jack_free(ports);
}

static int write_wave(const char *path, const float *samples, jack_nframes_t frames, int sample_rate) {
    SF_INFO info = {.frames = frames, .samplerate = sample_rate, .channels = 2,
                    .format = SF_FORMAT_WAV | SF_FORMAT_FLOAT};
    SNDFILE *file = sf_open(path, SFM_WRITE, &info);
    if (file == NULL) {
        fprintf(stderr, "cannot open output wave: %s\n", sf_strerror(NULL));
        return -1;
    }
    sf_count_t written = sf_writef_float(file, samples, frames);
    int close_status = sf_close(file);
    return written == frames && close_status == 0 ? 0 : -1;
}

int main(int argc, char **argv) {
    jack_status_t status = 0;
    Capture capture = {0};
    capture.client = jack_client_open("melo_interop_capture", JackNoStartServer, &status);
    if (capture.client == NULL) {
        fprintf(stderr, "cannot connect to JACK (status %u)\n", status);
        return 2;
    }
    if (argc == 2 && strcmp(argv[1], "--list") == 0) {
        list_ports(capture.client);
        jack_client_close(capture.client);
        return 0;
    }
    if (argc != 6) {
        fprintf(stderr, "usage: %s PORT_SUBSTRING SCHEDULE OUTPUT_WAV SECONDS STARTUP_MS\n", argv[0]);
        jack_client_close(capture.client);
        return 2;
    }
    const char *target = argv[1];
    if (load_schedule(argv[2], &capture.events, &capture.event_count) != 0) {
        jack_client_close(capture.client);
        return 2;
    }
    double seconds = strtod(argv[4], NULL);
    unsigned long startup_ms = strtoul(argv[5], NULL, 10);
    int sample_rate = (int)jack_get_sample_rate(capture.client);
    capture.capacity = (jack_nframes_t)(seconds * sample_rate);
    capture.capture = calloc(2 * capture.capacity, sizeof(*capture.capture));
    if (seconds <= 0 || capture.capture == NULL) {
        fprintf(stderr, "invalid duration or allocation failure\n");
        return 2;
    }
    capture.midi_out = jack_port_register(capture.client, "midi_out", JACK_DEFAULT_MIDI_TYPE,
                                          JackPortIsOutput, 0);
    capture.audio_left = jack_port_register(capture.client, "audio_left", JACK_DEFAULT_AUDIO_TYPE,
                                            JackPortIsInput, 0);
    capture.audio_right = jack_port_register(capture.client, "audio_right", JACK_DEFAULT_AUDIO_TYPE,
                                             JackPortIsInput, 0);
    jack_set_process_callback(capture.client, process, &capture);
    if (jack_activate(capture.client) != 0) {
        fprintf(stderr, "cannot activate capture client\n");
        return 2;
    }
    const char *midi_input = find_port(capture.client, target, JACK_DEFAULT_MIDI_TYPE,
                                       JackPortIsInput | JackPortIsPhysical);
    if (midi_input == NULL) {
        midi_input = find_port(capture.client, target, JACK_DEFAULT_MIDI_TYPE, JackPortIsInput);
    }
    const char *audio_output = find_port(capture.client, target, JACK_DEFAULT_AUDIO_TYPE,
                                         JackPortIsOutput | JackPortIsPhysical);
    if (audio_output == NULL) {
        audio_output = find_port(capture.client, target, JACK_DEFAULT_AUDIO_TYPE, JackPortIsOutput);
    }
    if (midi_input == NULL || audio_output == NULL) {
        fprintf(stderr, "could not find MIDI input and audio output containing '%s'\n", target);
        list_ports(capture.client);
        return 2;
    }
    if (jack_connect(capture.client, jack_port_name(capture.midi_out), midi_input) != 0
        || jack_connect(capture.client, audio_output, jack_port_name(capture.audio_left)) != 0) {
        fprintf(stderr, "could not connect JACK ports\n");
        return 2;
    }
    const char *second_audio = NULL;
    const char **outputs = jack_get_ports(capture.client, target, JACK_DEFAULT_AUDIO_TYPE,
                                          JackPortIsOutput);
    if (outputs != NULL && outputs[0] != NULL && outputs[1] != NULL) {
        second_audio = strdup(outputs[1]);
    }
    jack_free(outputs);
    if (second_audio != NULL) {
        jack_connect(capture.client, second_audio, jack_port_name(capture.audio_right));
    } else {
        jack_connect(capture.client, audio_output, jack_port_name(capture.audio_right));
    }
    printf("sample_rate=%d midi_input=%s audio_left=%s audio_right=%s events=%zu\n",
           sample_rate, midi_input, audio_output,
           second_audio == NULL ? audio_output : second_audio, capture.event_count);
    struct timespec sleep_time = {.tv_sec = 0, .tv_nsec = 1000000L * startup_ms};
    nanosleep(&sleep_time, NULL);
    atomic_store_explicit(&capture.armed, true, memory_order_release);
    while (!atomic_load_explicit(&capture.done, memory_order_acquire)) {
        struct timespec poll_time = {.tv_sec = 0, .tv_nsec = 10000000L};
        nanosleep(&poll_time, NULL);
    }
    jack_deactivate(capture.client);
    int result = write_wave(argv[3], capture.capture, capture.captured, sample_rate);
    jack_client_close(capture.client);
    free((void *)midi_input);
    free((void *)audio_output);
    free((void *)second_audio);
    free(capture.events);
    free(capture.capture);
    return result == 0 ? 0 : 2;
}
