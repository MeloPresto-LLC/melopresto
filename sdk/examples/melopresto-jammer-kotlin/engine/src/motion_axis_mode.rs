// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! The user-assignable mode of the jammer's bipolar Roll motion axis
//! (`Libraries/melo/MotionSensing.md` §5.2, `Specs/MeloPresto_Jammer_Spec.md`
//! §7.3). Roll stays the one symmetric, gravity-referenced, drift-free
//! motion range; this module decides what its position `t` in `[-1, +1]`
//! does to the sound. It has no JNI or platform dependency, so ordinary Mac
//! Rust tests exercise every mode.

#![cfg_attr(not(target_os = "android"), allow(dead_code))]

/// The three modes the jammist may assign to the Roll motion axis.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum MotionAxisMode {
    /// Unchanged out of the box: Roll drives the kernel's Blue Axis
    /// (`blue.axis`), bending only the three blue notes (Me, Te, Fi) along
    /// their just-intonation trajectories. The default.
    BlueAxis,
    /// Roll bends every currently sounding note, symmetrically up and down,
    /// by up to [`MotionAxisConfig::pitch_bend_range_cents`] (a guitar-string
    /// bend range; `±M2`, 200 cents, by default).
    PitchBend,
    /// Roll bends the tuning itself: every sounding note's frequency is
    /// recomputed at a continuously varying generator width (a `DtTuning`'s
    /// `generator_cents`) between two bounds.
    TuningBend,
}

impl Default for MotionAxisMode {
    fn default() -> Self {
        Self::BlueAxis
    }
}

/// Named Pitch Bend range presets, in cents, matching MeloPresto interval
/// names, never a banned 12-edo-ism (see `Nomenclature.md`'s 12-edo-isms
/// table). `±M2` is the owner-confirmed default (issue #10, "Pitch Bend
/// Range Confirmed").
pub(crate) const PITCH_BEND_RANGE_PRESETS_CENTS: &[(&str, f32)] = &[
    ("m2", 100.0),
    ("M2", 200.0),
    ("m3", 300.0),
    ("P4", 500.0),
    ("P5", 700.0),
    ("P8", 1200.0),
];

pub(crate) const DEFAULT_M5_CENTS: f32 = 700.0;
pub(crate) const DEFAULT_PITCH_BEND_RANGE_CENTS: f32 = 200.0;

/// The kernel's diatonic Valid Tuning Range (generator cents), read once:
/// the default full continuum Tuning Bend sweeps, and the safety clamp for
/// a jammist's custom bounds. A tuning control derives its bounds from the
/// kernel and never hardcodes them (`melo_api::
/// melo_staff_generator_range_v1_json`'s own contract).
fn full_tuning_continuum_cents() -> (f32, f32) {
    static RANGE: std::sync::OnceLock<(f32, f32)> = std::sync::OnceLock::new();
    *RANGE.get_or_init(|| {
        let json = melo_api::melo_staff_generator_range_v1_json();
        let value: serde_json::Value = serde_json::from_str(&json).unwrap_or_default();
        let min = value.get("min_cents").and_then(serde_json::Value::as_f64);
        let max = value.get("max_cents").and_then(serde_json::Value::as_f64);
        match (min, max) {
            (Some(min), Some(max)) => (min as f32, max as f32),
            // The kernel's own diatonic VTR (7-edo to 5-edo); only reached
            // if the schema above ever changes shape underneath this parse.
            _ => (1200.0 * 4.0 / 7.0, 1200.0 * 3.0 / 5.0),
        }
    })
}

/// The jammist's whole choice of what the Roll motion axis does: the mode,
/// the Pitch Bend range it bends by, and the Tuning Bend set-points it
/// travels between. `Default` is the out-of-the-box Blue Axis behavior with
/// every other number at its owner-confirmed default, so a jammist who never
/// opens this control gets identical behavior to before this feature.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct MotionAxisConfig {
    pub mode: MotionAxisMode,
    pub pitch_bend_range_cents: f32,
    /// `None`: Tuning Bend sweeps the full continuum. `Some((at_left,
    /// at_right))`: Tuning Bend travels only between these two generator-cents
    /// set-points, `at_left` at Roll `t = -1` and `at_right` at `t = +1`.
    pub tuning_bend_bounds: Option<(f32, f32)>,
    /// M5 at rest, independent of the distances to the two tilt extremes.
    pub center_fifth_cents: f32,
}

impl Default for MotionAxisConfig {
    fn default() -> Self {
        Self {
            mode: MotionAxisMode::BlueAxis,
            pitch_bend_range_cents: DEFAULT_PITCH_BEND_RANGE_CENTS,
            tuning_bend_bounds: None,
            center_fifth_cents: DEFAULT_M5_CENTS,
        }
    }
}

impl MotionAxisConfig {
    pub(crate) fn with_mode(self, mode: MotionAxisMode) -> Self {
        Self { mode, ..self }
    }

    /// `cents` held to a sane, finite, positive range; a non-finite or
    /// non-positive value is refused in favor of the owner-confirmed default,
    /// so a bad value from a debug bridge or a UI slider can never silence or
    /// invert the bend.
    pub(crate) fn with_pitch_bend_range_cents(self, cents: f32) -> Self {
        let clamped = if cents.is_finite() && cents > 0.0 { cents.clamp(1.0, 2400.0) } else { DEFAULT_PITCH_BEND_RANGE_CENTS };
        Self { pitch_bend_range_cents: clamped, ..self }
    }

    /// Each bound clamped into the kernel's diatonic Valid Tuning Range; a
    /// non-finite bound is held at the range's near edge. `None` restores the
    /// full-continuum default.
    pub(crate) fn with_tuning_bend_bounds(self, bounds: Option<(f32, f32)>) -> Self {
        let (min, max) = full_tuning_continuum_cents();
        let clamp_point = |value: f32| if value.is_finite() { value.clamp(min, max) } else { min };
        let tuning_bend_bounds = bounds.map(|(left, right)| (clamp_point(left), clamp_point(right)));
        let (left, right) = tuning_bend_bounds.unwrap_or((min, max));
        // A caller may assign the wider M5 to left tilt.
        let center = if self.center_fifth_cents.is_finite() { self.center_fifth_cents } else { DEFAULT_M5_CENTS };
        Self {
            tuning_bend_bounds,
            center_fifth_cents: center.clamp(left.min(right), left.max(right)),
            ..self
        }
    }

    /// What Roll axis position `axis_t` (clamped to `[-1, +1]`; `0` = rest)
    /// currently means for sound: the Blue Axis position to feed the note's
    /// expression snapshot, the uniform Pitch Bend cents offset for every
    /// sounding voice, and the Tuning Bend generator-cents override, if any.
    /// Exactly one of the three is nonzero/`Some`, matching the mode; the
    /// other two are their neutral values, so switching modes mid-performance
    /// cannot leave a stale bend behind.
    pub(crate) fn resolve(&self, axis_t: f32) -> (f32, f32, Option<f32>) {
        let t = axis_t.clamp(-1.0, 1.0);
        match self.mode {
            MotionAxisMode::BlueAxis => (t, 0.0, None),
            MotionAxisMode::PitchBend => (0.0, t * self.pitch_bend_range_cents, None),
            MotionAxisMode::TuningBend => {
                let (default_at_left, default_at_right) = full_tuning_continuum_cents();
                let (at_left, at_right) = self.tuning_bend_bounds.unwrap_or((default_at_left, default_at_right));
                let target = if t < 0.0 { at_left } else { at_right };
                let generator_cents = self.center_fifth_cents + t.abs() * (target - self.center_fifth_cents);
                (0.0, 0.0, Some(generator_cents))
            }
        }
    }
}

/// The four equal divisions and two ratio-based fifths in ascending order.
fn notable_tuning_landmarks() -> [(&'static str, f64); 6] {
    use melo_api::edo_generator_cents;
    [
        ("7-edo", edo_generator_cents(7)),
        ("19-edo", edo_generator_cents(19)),
        // Four fifths span two octaves and a pure 5:4 major third.
        ("¼-comma meantone", 300.0 * 5.0_f64.log2()),
        ("12-edo", edo_generator_cents(12)),
        ("Pythagorean", 1200.0 * 1.5_f64.log2()),
        ("5-edo", edo_generator_cents(5)),
    ]
}

/// Send both platforms the same slider limits and unrounded tick positions.
pub(crate) fn full_tuning_continuum_cents_json() -> String {
    let (min, max) = full_tuning_continuum_cents();
    let landmarks = notable_tuning_landmarks().map(|(name, cents)| serde_json::json!({
        "name": name,
        "cents": cents,
    }));
    serde_json::json!({"min_cents": min, "max_cents": max, "landmarks": landmarks}).to_string()
}

/// Parses a UI control's whole choice from JSON:
/// `{"mode":"blue_axis"}`, `{"mode":"pitch_bend","pitch_bend_range_cents":200.0}`,
/// or `{"mode":"tuning_bend","center_fifth_cents":700,"tuning_bend_bounds_cents":[694.74,720.0]}` (the
/// bounds array omitted or `null` sweeps the full continuum). Every number is
/// clamped by [`MotionAxisConfig::with_pitch_bend_range_cents`] /
/// [`MotionAxisConfig::with_tuning_bend_bounds`]; only a missing or unknown
/// `"mode"`, or malformed JSON, is refused.
pub(crate) fn parse_motion_axis_config_json(json: &str) -> Result<MotionAxisConfig, String> {
    let value: serde_json::Value = serde_json::from_str(json).map_err(|error| error.to_string())?;
    let mode_name = value.get("mode").and_then(serde_json::Value::as_str).ok_or("motion axis config needs a \"mode\"")?;
    let mode = match mode_name {
        "blue_axis" => MotionAxisMode::BlueAxis,
        "pitch_bend" => MotionAxisMode::PitchBend,
        "tuning_bend" => MotionAxisMode::TuningBend,
        other => return Err(format!("unknown motion axis mode \"{other}\"")),
    };
    let mut config = MotionAxisConfig::default().with_mode(mode);
    if let Some(cents) = value.get("pitch_bend_range_cents").and_then(serde_json::Value::as_f64) {
        config = config.with_pitch_bend_range_cents(cents as f32);
    }
    let bounds = value.get("tuning_bend_bounds_cents").and_then(serde_json::Value::as_array).and_then(|points| {
        match points.as_slice() {
            [at_left, at_right] => Some((at_left.as_f64()? as f32, at_right.as_f64()? as f32)),
            _ => None,
        }
    });
    if let Some(center) = value.get("center_fifth_cents").and_then(serde_json::Value::as_f64) {
        config.center_fifth_cents = center as f32;
    }
    Ok(config.with_tuning_bend_bounds(bounds))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_default_config_is_blue_axis_with_the_owner_confirmed_pitch_bend_range() {
        let config = MotionAxisConfig::default();
        assert_eq!(config.mode, MotionAxisMode::BlueAxis);
        assert_eq!(config.pitch_bend_range_cents, 200.0);
        assert_eq!(config.tuning_bend_bounds, None);
    }

    #[test]
    fn blue_axis_mode_passes_the_roll_value_through_unchanged_and_bends_nothing_else() {
        let config = MotionAxisConfig::default();
        assert_eq!(config.resolve(0.0), (0.0, 0.0, None));
        assert_eq!(config.resolve(0.5), (0.5, 0.0, None));
        assert_eq!(config.resolve(-0.5), (-0.5, 0.0, None));
        // Out-of-range inputs are clamped, never allowed to invert or escape.
        assert_eq!(config.resolve(3.0), (1.0, 0.0, None));
        assert_eq!(config.resolve(-3.0), (-1.0, 0.0, None));
    }

    #[test]
    fn pitch_bend_mode_bends_symmetrically_up_and_down_by_the_configured_range_and_touches_no_blue_axis() {
        let config = MotionAxisConfig::default().with_mode(MotionAxisMode::PitchBend);
        assert_eq!(config.resolve(1.0), (0.0, 200.0, None));
        assert_eq!(config.resolve(-1.0), (0.0, -200.0, None));
        assert_eq!(config.resolve(0.0), (0.0, 0.0, None));
        let (blue_axis, cents, override_) = config.resolve(0.5);
        assert_eq!(blue_axis, 0.0);
        assert_eq!(override_, None);
        assert!((cents - 100.0).abs() < 1e-6);
    }

    #[test]
    fn pitch_bend_mode_honors_a_configured_named_range() {
        let m3_cents = PITCH_BEND_RANGE_PRESETS_CENTS.iter().find(|(name, _)| *name == "m3").unwrap().1;
        let config = MotionAxisConfig::default().with_mode(MotionAxisMode::PitchBend).with_pitch_bend_range_cents(m3_cents);
        assert_eq!(config.resolve(1.0).1, 300.0);
        assert_eq!(config.resolve(-1.0).1, -300.0);
    }

    #[test]
    fn pitch_bend_range_refuses_non_finite_or_non_positive_values_in_favor_of_the_default() {
        let config = MotionAxisConfig::default().with_mode(MotionAxisMode::PitchBend);
        assert_eq!(config.with_pitch_bend_range_cents(f32::NAN).pitch_bend_range_cents, DEFAULT_PITCH_BEND_RANGE_CENTS);
        assert_eq!(config.with_pitch_bend_range_cents(0.0).pitch_bend_range_cents, DEFAULT_PITCH_BEND_RANGE_CENTS);
        assert_eq!(config.with_pitch_bend_range_cents(-50.0).pitch_bend_range_cents, DEFAULT_PITCH_BEND_RANGE_CENTS);
    }

    #[test]
    fn tuning_bend_mode_sweeps_the_full_continuum_by_default_and_touches_no_blue_axis_or_pitch_bend() {
        let config = MotionAxisConfig::default().with_mode(MotionAxisMode::TuningBend);
        let (default_at_left, default_at_right) = full_tuning_continuum_cents();
        let (blue_axis, pitch_bend_cents, override_left) = config.resolve(-1.0);
        assert_eq!((blue_axis, pitch_bend_cents), (0.0, 0.0));
        assert_eq!(override_left, Some(default_at_left));
        let (_, _, override_right) = config.resolve(1.0);
        assert_eq!(override_right, Some(default_at_right));
        let (_, _, override_center) = config.resolve(0.0);
        assert_eq!(override_center, Some(700.0));
    }

    #[test]
    fn tuning_bend_keeps_the_last_m5_until_a_handle_crosses_it() {
        let mut config = MotionAxisConfig::default().with_mode(MotionAxisMode::TuningBend);
        for (left, right, expected) in [
            (690.0, 720.0, 700.0),
            (690.0, 710.0, 700.0),
            (703.0, 710.0, 703.0),
            (690.0, 710.0, 703.0),
            (690.0, 697.0, 697.0),
            (697.0, 697.0, 697.0),
        ] {
            config = config.with_tuning_bend_bounds(Some((left, right)));
            assert_eq!(config.center_fifth_cents, expected);
            assert_eq!(config.resolve(0.0).2, Some(expected));
        }
        assert_eq!(config.with_tuning_bend_bounds(None).resolve(0.0).2, Some(697.0));
    }

    #[test]
    fn tuning_bend_interpolates_each_side_of_the_configured_m5() {
        let config = parse_motion_axis_config_json(
            r#"{"mode":"tuning_bend","center_fifth_cents":702,"tuning_bend_bounds_cents":[690,710]}"#,
        ).unwrap();
        for (tilt, expected) in [(-1.0, 690.0), (-0.5, 696.0), (0.0, 702.0), (0.5, 706.0), (1.0, 710.0)] {
            assert_eq!(config.resolve(tilt), (0.0, 0.0, Some(expected)));
        }
        let legacy = parse_motion_axis_config_json(r#"{"mode":"tuning_bend","tuning_bend_bounds_cents":[710,703]}"#).unwrap();
        assert_eq!(legacy.resolve(0.0).2, Some(703.0));
    }

    #[test]
    fn tuning_bend_mode_honors_custom_bounds_in_the_order_given() {
        let five_edo = melo_api::edo_generator_cents(5) as f32;
        let nineteen_edo = melo_api::edo_generator_cents(19) as f32;
        let config = MotionAxisConfig::default()
            .with_mode(MotionAxisMode::TuningBend)
            .with_tuning_bend_bounds(Some((five_edo, nineteen_edo)));
        assert_eq!(config.resolve(-1.0).2, Some(five_edo));
        assert_eq!(config.resolve(1.0).2, Some(nineteen_edo));
    }

    #[test]
    fn tuning_bend_custom_bounds_are_clamped_into_the_kernel_valid_tuning_range() {
        let (min, max) = full_tuning_continuum_cents();
        let config = MotionAxisConfig::default()
            .with_mode(MotionAxisMode::TuningBend)
            .with_tuning_bend_bounds(Some((min - 500.0, max + 500.0)));
        assert_eq!(config.resolve(-1.0).2, Some(min));
        assert_eq!(config.resolve(1.0).2, Some(max));
    }

    #[test]
    fn switching_modes_leaves_no_stale_bend() {
        // Bend hard with each mode, then switch to Blue Axis: the other two
        // numbers must be back at their neutral values, not merely unread.
        let bent = MotionAxisConfig::default().with_mode(MotionAxisMode::PitchBend);
        assert_ne!(bent.resolve(1.0).1, 0.0);
        let back_to_blue_axis = bent.with_mode(MotionAxisMode::BlueAxis);
        assert_eq!(back_to_blue_axis.resolve(1.0), (1.0, 0.0, None));
    }

    #[test]
    fn full_tuning_continuum_cents_json_matches_the_kernels_diatonic_valid_tuning_range() {
        let json = full_tuning_continuum_cents_json();
        let value: serde_json::Value = serde_json::from_str(&json).unwrap();
        let (min, max) = full_tuning_continuum_cents();
        assert_eq!(value["min_cents"].as_f64().unwrap() as f32, min);
        assert_eq!(value["max_cents"].as_f64().unwrap() as f32, max);
    }

    #[test]
    fn parse_motion_axis_config_json_reads_each_mode() {
        assert_eq!(parse_motion_axis_config_json(r#"{"mode":"blue_axis"}"#).unwrap().mode, MotionAxisMode::BlueAxis);

        let pitch_bend = parse_motion_axis_config_json(r#"{"mode":"pitch_bend","pitch_bend_range_cents":300.0}"#).unwrap();
        assert_eq!(pitch_bend.mode, MotionAxisMode::PitchBend);
        assert_eq!(pitch_bend.pitch_bend_range_cents, 300.0);

        let tuning_bend_full = parse_motion_axis_config_json(r#"{"mode":"tuning_bend"}"#).unwrap();
        assert_eq!(tuning_bend_full.mode, MotionAxisMode::TuningBend);
        assert_eq!(tuning_bend_full.tuning_bend_bounds, None);

        let five_edo = melo_api::edo_generator_cents(5) as f32;
        let nineteen_edo = melo_api::edo_generator_cents(19) as f32;
        let tuning_bend_bounded = parse_motion_axis_config_json(&format!(
            r#"{{"mode":"tuning_bend","tuning_bend_bounds_cents":[{five_edo},{nineteen_edo}]}}"#
        ))
        .unwrap();
        assert_eq!(tuning_bend_bounded.tuning_bend_bounds, Some((five_edo, nineteen_edo)));
    }

    #[test]
    fn parse_motion_axis_config_json_refuses_malformed_or_unknown_input() {
        assert!(parse_motion_axis_config_json("not json").is_err());
        assert!(parse_motion_axis_config_json(r#"{"mode":"sideways"}"#).is_err());
        assert!(parse_motion_axis_config_json(r#"{}"#).is_err());
    }
}
