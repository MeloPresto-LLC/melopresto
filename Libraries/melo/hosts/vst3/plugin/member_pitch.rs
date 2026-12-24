// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Desktop-only MIDI to VST3 wire conversions, shared by both instruments.
//! No allocation, global state or library dependencies on the audio thread.

/// A lower-zone MPE member has a ±48-semitone range. The normalized
/// 14-bit pitch wheel is centred at 8192, not 8191.5.
#[no_mangle]
pub extern "C" fn member_bend_cents(normalized: f64) -> f64 {
    ((normalized * 16383.0).round() - 8192.0) * (4800.0 / 8192.0)
}

/// MeloSinger receives a held voice's new absolute pitch in hertz.
#[no_mangle]
pub extern "C" fn member_frequency(key: i32, cents: f64) -> f64 {
    440.0 * ((f64::from(key - 69) + cents / 100.0) / 12.0).exp2()
}

#[test]
fn wheel_and_key_transport() {
    assert_eq!(member_bend_cents(0.5), 0.0);
    assert_eq!(member_bend_cents(8151.0 / 16383.0), -24.0234375);
    assert_eq!(member_bend_cents(8221.0 / 16383.0), 16.9921875);
    assert_eq!(member_frequency(69, 0.0), 440.0);
}
