// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Fixed-capacity, decision-rate template tracking.

use crate::analysis::Peak;
use crate::model::Template;
use crate::target::TargetMap;

#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct Contributor {
    pub note_id: u64,
    pub partial_index: usize,
    pub expected_hz: f32,
}

#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct Track {
    pub active: bool,
    pub frequency_hz: f32,
    pub magnitude: f32,
    pub phase: f32,
    pub hold_frames: usize,
    pub contributors: [Contributor; 2],
    pub contributor_count: usize,
}

pub struct TemplateTracker {
    tracks: Vec<Track>,
    hold_frames: usize,
    smoothing: f32,
}

impl TemplateTracker {
    pub fn new(capacity: usize, hold_frames: usize, smoothing: f32) -> Self {
        assert!(capacity > 0);
        assert!((0.0..=1.0).contains(&smoothing));
        Self {
            tracks: vec![Track::default(); capacity],
            hold_frames,
            smoothing,
        }
    }

    pub fn tracks(&self) -> &[Track] {
        &self.tracks
    }

    pub fn assign<T: TargetMap>(
        &mut self,
        peaks: &[Peak],
        templates: &[Template],
        target_map: &T,
    ) -> &[Track] {
        for track in &mut self.tracks {
            if track.active {
                if track.hold_frames == 0 {
                    track.active = false;
                } else {
                    track.hold_frames -= 1;
                }
            }
        }
        let mut write = 0;
        for peak in peaks {
            if write == self.tracks.len() {
                break;
            }
            let mut best: Option<(f32, Contributor, usize, usize)> = None;
            for (template_index, template) in templates.iter().enumerate() {
                for (partial_position, partial) in template.partials().iter().enumerate() {
                    let distance = cents_distance(peak.freq_hz, partial.expected_hz);
                    if distance <= template.assignment_window_cents()
                        && best.map(|candidate| distance < candidate.0).unwrap_or(true)
                    {
                        best = Some((
                            distance,
                            Contributor {
                                note_id: template.note().id,
                                partial_index: partial.partial_index,
                                expected_hz: partial.expected_hz,
                            },
                            template_index,
                            partial_position,
                        ));
                    }
                }
            }
            let Some((_, primary, primary_template, primary_position)) = best else {
                continue;
            };
            let mut contributors = [Contributor::default(); 2];
            contributors[0] = primary;
            let mut contributor_count = 1;
            for (template_index, template) in templates.iter().enumerate() {
                if contributor_count == contributors.len() {
                    break;
                }
                for (partial_position, partial) in template.partials().iter().enumerate() {
                    if template_index == primary_template && partial_position == primary_position {
                        continue;
                    }
                    if cents_distance(peak.freq_hz, partial.expected_hz)
                        <= template.assignment_window_cents()
                        && target_map.coincident(
                            &templates[primary_template].note(),
                            primary.partial_index,
                            &template.note(),
                            partial.partial_index,
                            f64::from(template.assignment_window_cents()),
                        )
                    {
                        contributors[contributor_count] = Contributor {
                            note_id: template.note().id,
                            partial_index: partial.partial_index,
                            expected_hz: partial.expected_hz,
                        };
                        contributor_count += 1;
                        break;
                    }
                }
            }
            let prior = self.tracks[write];
            let frequency_hz = if prior.active && prior.contributors[0] == primary {
                prior.frequency_hz * self.smoothing + peak.freq_hz * (1.0 - self.smoothing)
            } else {
                peak.freq_hz
            };
            self.tracks[write] = Track {
                active: true,
                frequency_hz,
                magnitude: peak.magnitude,
                phase: peak.phase,
                hold_frames: self.hold_frames,
                contributors,
                contributor_count,
            };
            write += 1;
        }
        &self.tracks
    }
}

fn cents_distance(left_hz: f32, right_hz: f32) -> f32 {
    (1200.0 * (left_hz / right_hz).log2()).abs()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::NoteModel;
    use crate::target::NtetTargets;

    #[test]
    fn tracker_assigns_nearest_source_template() {
        let partials = crate::partials::partials_for_tests();
        let note = NoteModel::new(1, 220.0, 1.0, None).unwrap();
        let template = Template::new(note, &partials, 5, 35.0).unwrap();
        let peak = Peak {
            freq_hz: 659.0,
            magnitude: 1.0,
            bin: 1,
            phase: 0.0,
        };
        let target = NtetTargets::new(19, 2.0, partials).unwrap();
        let mut tracker = TemplateTracker::new(8, 4, 0.5);
        let tracks = tracker.assign(&[peak], &[template], &target);
        assert_eq!(tracks[0].contributors[0].partial_index, 3);
    }
}
