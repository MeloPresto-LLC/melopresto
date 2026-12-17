// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

use super::{new_staff_tuning, AudioSharedControl, JammerAudioCore};
use crate::reference_identity::ReferencePosition;
#[cfg(any(test, target_os = "android"))]
use crate::{sound_library::JammerLibrary, stated_tuning::StatedTuning};
use melo_api::DtTuningDto;
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering::SeqCst};

/// The three values checked by native_score_match_staff, projected exactly
/// as the instrument holds them. Older invitations describe a new staff only.
#[derive(Clone, Copy, Debug)]
pub(super) struct StaffTuning {
    generator: f32,
    period: f32,
    reference: f32,
}

impl StaffTuning {
    pub(super) fn from_invitation(value: Option<&serde_json::Value>) -> Result<Self, String> {
        let Some(value) = value else {
            return Self::standard();
        };
        let invalid = crate::score_link_strings::INVALID_INVITATION;
        if value.as_object().map(|object| object.len()) != Some(3) {
            return Err(invalid.into());
        }
        let number = |key: &str| value[key].as_f64().ok_or(invalid);
        let tuning = crate::stated_tuning::binary32_tuning(DtTuningDto {
            generator_cents: number("generator_cents")?,
            period_cents: number("period_cents")?,
            reference_tone_hz: number("reference_frequency_hz")?,
            tone_diamond_x: 0.0,
            tone_diamond_y: 0.0,
        })
        .map_err(|_| invalid)?;
        melo_api::DtTuning::try_from(tuning).map_err(|_| invalid)?;
        Ok(Self {
            generator: tuning.generator_cents as f32,
            period: tuning.period_cents as f32,
            reference: tuning.reference_tone_hz as f32,
        })
    }

    pub(super) fn standard() -> Result<Self, String> {
        let (generator, period, reference) = new_staff_tuning()?;
        Ok(Self {
            generator,
            period,
            reference,
        })
    }

    pub(super) fn apply(self, live: DtTuningDto) -> DtTuningDto {
        DtTuningDto {
            generator_cents: self.generator.into(),
            period_cents: self.period.into(),
            reference_tone_hz: self.reference.into(),
            ..live
        }
    }
}

/// The joined Score worker is the only writer. Odd generations request a
/// session, even ones release it. A rapid reconnect cannot mix two targets.
#[derive(Default)]
pub(super) struct StaffRequest {
    generation: AtomicU64,
    values: [AtomicU32; 3],
    applied: AtomicU64,
}

impl StaffRequest {
    pub(super) fn begin(&self, staff: StaffTuning) {
        for (slot, value) in
            self.values
                .iter()
                .zip([staff.generator, staff.period, staff.reference])
        {
            slot.store(value.to_bits(), SeqCst);
        }
        self.generation.fetch_add(1, SeqCst);
    }

    pub(super) fn end(&self) {
        if self.generation.load(SeqCst) % 2 == 1 {
            self.generation.fetch_add(1, SeqCst);
        }
    }

    pub(super) fn applied(&self) -> bool {
        self.applied.load(SeqCst) == self.generation.load(SeqCst)
    }
}

#[derive(Default)]
pub(super) struct Session {
    generation: u64,
    original: Option<(DtTuningDto, Option<ReferencePosition>)>,
}

impl JammerAudioCore {
    /// Both mobile platforms apply and restore on the owner of the playing
    /// state. No I/O, allocation, locking or retries in the callback.
    pub(super) fn update_score_tuning(&mut self, control: &AudioSharedControl) {
        let request = &control.staff_request;
        let generation = request.generation.load(SeqCst);
        if generation == self.score_session.generation {
            return;
        }
        let target = if generation % 2 == 1 {
            let [generator, period, reference] = request
                .values
                .each_ref()
                .map(|v| f32::from_bits(v.load(SeqCst)));
            if generation != request.generation.load(SeqCst) {
                return;
            }
            Some(StaffTuning {
                generator,
                period,
                reference,
            })
        } else {
            None
        };
        let live = self.stated.state().tuning;
        let (original, position) = self
            .score_session
            .original
            .take()
            .unwrap_or_else(|| (live, control.reference.position()));
        let tuning = match target {
            Some(staff) => {
                self.score_session.original = Some((original, position));
                staff.apply(original)
            }
            None => original,
        };
        if tuning != live {
            self.change_tuning(control, tuning, crate::hosted_audio::now_ns(), None, None);
            control
                .performance_tuning
                .hold_sequence(self.performance_sequence);
        }
        if tuning.reference_tone_hz == original.reference_tone_hz {
            control
                .reference
                .restore_position(position, original.reference_tone_hz as f32);
        } else {
            control
                .reference
                .staff_pitch(tuning.reference_tone_hz as f32);
        }
        self.score_session.generation = generation;
        request.applied.store(generation, SeqCst);
    }
}

#[cfg(any(test, target_os = "android"))]
pub(super) fn android_factory_state(
    library: &JammerLibrary,
) -> Result<melo_api::DtSnapshotDto, String> {
    let mut state = StatedTuning::free_play(library)?.state().clone();
    state.tuning = StaffTuning::standard()?.apply(state.tuning);
    Ok(state)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::sound_library::test_library;

    #[test]
    fn android_default_publishes_concert_d4_to_score() {
        let library = test_library();
        let snapshot = android_factory_state(library).unwrap();
        let control = super::super::AudioSharedControl::new();
        let (mut core, name) =
            super::super::stream_core(48_000.0, library, Some(&snapshot), &[], &control).unwrap();
        core.process_controls(&control);
        let (_, live) = control.continuous.read_stated().unwrap();
        // Score accepts the exact staff frequency or its binary32 projection.
        let d4 = 293.664_767_917_407_6_f64 as f32;
        assert_eq!(live.tuning.reference_tone_hz, f64::from(d4));
        assert_eq!(name, Some(d4));
        assert_eq!(snapshot.tuning, live.tuning);
    }

    #[test]
    fn prepared_bank_and_reference_survive_an_immediate_reconnect_and_restart() {
        let library = test_library();
        let control = AudioSharedControl::new();
        let base = android_factory_state(library).unwrap();
        let preset = DtTuningDto {
            reference_tone_hz: 315.0,
            generator_cents: 697.0,
            tone_diamond_x: 0.1,
            ..base.tuning
        };
        let mut core =
            JammerAudioCore::new_prepared_bank(48_000.0, library, Some(&base), &[preset]).unwrap();
        control.enqueue_tuning_preset_at(0, 1);
        core.process_controls(&control);
        assert_eq!(core.stated.state().tuning, preset);
        let position = control.reference.position();
        let standard = StaffTuning::from_invitation(None).unwrap();
        control.staff_request.begin(standard);
        core.process_controls(&control);
        assert_eq!(
            control.continuous.read().unwrap().tuning,
            standard.apply(preset)
        );
        assert_eq!(
            control.reference.note_pitch_labels(&[(0, 0)])[0].as_deref(),
            Some("D4")
        );
        control.staff_request.end();
        // No intervening callback between ending one session and starting another.
        let target = StaffTuning::from_invitation(Some(&serde_json::json!({
            "generator_cents":702.0, "period_cents":1201.0, "reference_frequency_hz":300.0
        })))
        .unwrap();
        control.staff_request.begin(target);
        core.process_controls(&control);
        assert_eq!(
            control.continuous.read().unwrap().tuning,
            target.apply(preset)
        );
        assert!(control.reference.position().is_none());
        control.staff_request.end();
        core.update_score_tuning(&control);
        let (mut resumed, _) =
            super::super::stream_core(44_100.0, library, Some(&base), &[preset], &control).unwrap();
        resumed.process_controls(&control);
        assert_eq!(control.continuous.read().unwrap().tuning, preset);
        assert_eq!(control.reference.position(), position);
        assert_eq!(resumed.stated.prepared_tuning(0), Some(preset));
    }

    #[test]
    fn an_already_matching_staff_does_not_issue_a_tuning_change() {
        let library = test_library();
        let control = AudioSharedControl::new();
        let base = android_factory_state(library).unwrap();
        let mut core = JammerAudioCore::new_prepared(48_000.0, library, Some(&base)).unwrap();
        control
            .staff_request
            .begin(StaffTuning::standard().unwrap());
        core.process_controls(&control);
        assert!(control.staff_request.applied());
        control.staff_request.end();
        core.process_controls(&control);
        assert_eq!(core.stated.state().tuning, base.tuning);
        assert!(control.performance.pop().is_none());
    }
}
