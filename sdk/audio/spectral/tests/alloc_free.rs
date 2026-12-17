// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

mod support;

use melo_audio_spectral::model::NoteModel;
use melo_audio_spectral::target::{DtTuningTargets, TargetMap, TargetScratch};
use melo_audio_spectral::{Config, Insert, Mode, NoteOn, TuningState};
use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};

struct CountingAllocator;

// Per-thread arming and per-thread counting: cargo runs tests on parallel
// threads, and the libtest harness thread stays live alongside them, so a global
// flag and a global counter charge other threads' allocations to the code under
// test. Const-initialised, Drop-free cells lower to plain thread-local statics,
// so reading them from inside the allocator never allocates or recurses.
thread_local! {
    static ARMED: Cell<bool> = const { Cell::new(false) };
    static ALLOCATIONS: Cell<usize> = const { Cell::new(0) };
}

fn record_allocation() {
    // `try_with`, not `with`: allocations still arrive on a thread whose
    // thread-locals are already being torn down, and `with` panics there.
    if ARMED.try_with(|armed| armed.get()).unwrap_or(false) {
        let _ = ALLOCATIONS.try_with(|count| count.set(count.get() + 1));
    }
}

fn arm() {
    ALLOCATIONS.with(|count| count.set(0));
    ARMED.with(|armed| armed.set(true));
}

fn disarm() -> usize {
    ARMED.with(|armed| armed.set(false));
    ALLOCATIONS.with(|count| count.get())
}

unsafe impl GlobalAlloc for CountingAllocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record_allocation();
        unsafe { System.alloc(layout) }
    }

    unsafe fn dealloc(&self, pointer: *mut u8, layout: Layout) {
        unsafe { System.dealloc(pointer, layout) }
    }

    unsafe fn realloc(&self, pointer: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        record_allocation();
        unsafe { System.realloc(pointer, layout, new_size) }
    }
}

#[global_allocator]
static GLOBAL: CountingAllocator = CountingAllocator;

fn verify_tuning_target_lookup_does_not_allocate_after_prepare() {
    let temperament = support::stacked_temperament(&[]);
    let state = support::dt_state(100.0, &temperament);
    let note = NoteModel::new(1, 220.0, 1.0, Some((0, 0))).unwrap();
    let mut targets = DtTuningTargets::new(state.clone(), support::partials()).unwrap();
    let mut scratch = TargetScratch::new(41);
    let _ = targets.fill_targets(&note, 20, 48_000.0, &mut scratch);
    targets.set_state(&state).unwrap();

    arm();
    for _ in 0..32 {
        let result = targets.fill_targets(&note, 20, 48_000.0, &mut scratch);
        std::hint::black_box(result);
    }
    let allocations = disarm();
    assert_eq!(allocations, 0);
}

#[test]
fn complete_realtime_surface_does_not_allocate_after_prepare() {
    verify_tuning_target_lookup_does_not_allocate_after_prepare();
    let template_tuning = TuningState::Ntet {
        divisions: 19,
        period_ratio: 2.0,
    };
    let sieve_tuning = TuningState::Sieve {
        root_hz: 220.0,
        period_ratio: 2.0,
        divisions: 19,
    };
    let partials = support::partials();
    let mut template = Insert::new(Config {
        partials,
        ..Config::default()
    })
    .unwrap();
    let mut sieve = Insert::new(Config {
        mode: Mode::Sieve,
        partials,
        ..Config::default()
    })
    .unwrap();
    let mut template_scratch = template.make_tuning_scratch();
    let mut sieve_scratch = sieve.make_tuning_scratch();
    template
        .set_tuning(&template_tuning, &mut template_scratch)
        .unwrap();
    sieve.set_tuning(&sieve_tuning, &mut sieve_scratch).unwrap();

    let input_left = [0.0_f32; 256];
    let input_right = [0.0_f32; 256];
    let mut output_left = [0.0_f32; 256];
    let mut output_right = [0.0_f32; 256];
    let note = NoteOn {
        id: 1,
        f0_hz: 220.0,
        velocity: 0.1,
        lattice: Some((0, 0)),
    };

    arm();
    template
        .set_tuning(&template_tuning, &mut template_scratch)
        .unwrap();
    template.note_on(note).unwrap();
    template.set_expression(1, 0.5, 0.0, 0.25, 0.25);
    for _ in 0..20 {
        template
            .process(
                &input_left,
                &input_right,
                &mut output_left,
                &mut output_right,
            )
            .unwrap();
    }
    let mut frequencies = [(0.0_f32, 0.0_f32); 41];
    let mut assignments = [(0_u64, 0_usize); 41];
    std::hint::black_box(template.active_frequencies(&mut frequencies));
    std::hint::black_box(template.active_assignments(&mut assignments));
    template.note_off(1).unwrap();
    sieve.set_tuning(&sieve_tuning, &mut sieve_scratch).unwrap();
    for _ in 0..20 {
        sieve
            .process(
                &input_left,
                &input_right,
                &mut output_left,
                &mut output_right,
            )
            .unwrap();
    }
    std::hint::black_box(sieve.latency_samples());
    let allocations = disarm();

    assert_eq!(allocations, 0);
}

// Regression lock for the CI flake diagnosed on 2026-08-21: with a process-wide
// counter, allocations made by any other live thread — the libtest harness
// thread, or a sibling test — were charged to the code under test, so this file
// failed intermittently with a small, timing-dependent count. Reproduces that
// leak deterministically.
#[test]
fn allocations_on_other_threads_are_not_counted() {
    static START: AtomicBool = AtomicBool::new(false);
    static ALLOCATED: AtomicUsize = AtomicUsize::new(0);

    // Spawn and join outside the window: both allocate on the calling thread,
    // and this thread must stay allocation-free while it is armed. Hand off with
    // plain atomics and a spin, which do not allocate either.
    let other = std::thread::spawn(|| {
        while !START.load(Ordering::Acquire) {
            std::hint::spin_loop();
        }
        let mut sink: Vec<Box<u64>> = Vec::new();
        for value in 0..64 {
            sink.push(Box::new(value));
        }
        ALLOCATED.store(sink.len(), Ordering::Release);
    });

    arm();
    START.store(true, Ordering::Release);
    while ALLOCATED.load(Ordering::Acquire) == 0 {
        std::hint::spin_loop();
    }
    let allocations = disarm();

    other.join().unwrap();
    assert_eq!(ALLOCATED.load(Ordering::Relaxed), 64);
    assert_eq!(allocations, 0);
}
