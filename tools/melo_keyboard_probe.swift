// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// melo_keyboard_probe.swift — MeloPresto keyboard detector for macOS (FOSS, public domain / CC0).
//
// Prints, as JSON, the built-in keyboard's PHYSICAL pattern (ANSI / ISO / JIS) and the
// CURRENT alphanumeric mapping (each physical key's symbol under the active input source).
// Paste the output into the MeloPresto keyboard prototype's "Use my Mac's exact keyboard" box
// for an authoritative, layout-correct display.
//
// Run (no compile needed):   swift melo_keyboard_probe.swift
// Or compile:                 swiftc -O melo_keyboard_probe.swift -o melo_probe && ./melo_probe
//
// APIs: KBGetLayoutType(LMGetKbdType())  -> physical type (Carbon/HIToolbox)
//       TIS + UCKeyTranslate             -> per-key character for the active layout

import Foundation
import Carbon

// macOS virtual keycode -> W3C KeyboardEvent.code (main typing block only)
let KEYCODE_TO_W3C: [(Int, String)] = [
    (0, "KeyA"), (1, "KeyS"), (2, "KeyD"), (3, "KeyF"), (4, "KeyH"), (5, "KeyG"),
    (6, "KeyZ"), (7, "KeyX"), (8, "KeyC"), (9, "KeyV"), (11, "KeyB"), (12, "KeyQ"),
    (13, "KeyW"), (14, "KeyE"), (15, "KeyR"), (16, "KeyY"), (17, "KeyT"),
    (31, "KeyO"), (32, "KeyU"), (34, "KeyI"), (35, "KeyP"), (37, "KeyL"),
    (38, "KeyJ"), (40, "KeyK"), (45, "KeyN"), (46, "KeyM"),
    (18, "Digit1"), (19, "Digit2"), (20, "Digit3"), (21, "Digit4"), (23, "Digit5"),
    (22, "Digit6"), (26, "Digit7"), (28, "Digit8"), (25, "Digit9"), (29, "Digit0"),
    (27, "Minus"), (24, "Equal"), (33, "BracketLeft"), (30, "BracketRight"),
    (42, "Backslash"), (41, "Semicolon"), (39, "Quote"), (50, "Backquote"),
    (43, "Comma"), (47, "Period"), (44, "Slash"), (10, "IntlBackslash"),
]

func physicalType() -> String {
    switch Int(KBGetLayoutType(Int16(LMGetKbdType()))) {
    case Int(kKeyboardANSI): return "ANSI"
    case Int(kKeyboardISO):  return "ISO"
    case Int(kKeyboardJIS):  return "JIS"
    default:                 return "ANSI"
    }
}

func currentSymbols() -> [String: String] {
    var out: [String: String] = [:]
    guard let source = TISCopyCurrentKeyboardLayoutInputSource()?.takeRetainedValue(),
          let layoutPtr = TISGetInputSourceProperty(source, kTISPropertyUnicodeKeyLayoutData)
    else { return out }
    let layoutData = Unmanaged<CFData>.fromOpaque(layoutPtr).takeUnretainedValue() as Data
    let kbdType = UInt32(LMGetKbdType())

    for (keycode, w3c) in KEYCODE_TO_W3C {
        var deadKeyState: UInt32 = 0
        var chars = [UniChar](repeating: 0, count: 8)
        var length = 0
        let status = layoutData.withUnsafeBytes { raw -> OSStatus in
            let layout = raw.bindMemory(to: UCKeyboardLayout.self).baseAddress!
            return UCKeyTranslate(
                layout, UInt16(keycode), UInt16(kUCKeyActionDisplay), 0, kbdType,
                OptionBits(kUCKeyTranslateNoDeadKeysBit), &deadKeyState,
                chars.count, &length, &chars)
        }
        if status == noErr, length > 0 {
            out[w3c] = String(utf16CodeUnits: chars, count: length)
        }
    }
    return out
}

let payload: [String: Any] = ["physical": physicalType(), "map": currentSymbols()]
let json = try JSONSerialization.data(withJSONObject: payload, options: [.sortedKeys])
print(String(data: json, encoding: .utf8)!)
