// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import AppKit
#if canImport(DeclaredAgeRange)
import DeclaredAgeRange
#endif

/// Receives an outcome, then the lower and upper ages of a shared range. A bound that is not stated is -1.
public typealias AgeRangeAnswer = @convention(c) (Int32, Int32, Int32) -> Void

private let shared: Int32 = 0
private let declined: Int32 = 1
private let unavailable: Int32 = 2

/// Asks macOS for the person's age range, with one age gate of 18, over the
/// NSWindow at `window`. Calls `answer` once, on the main thread. A system
/// without the Declared Age Range API, an app without its entitlement and every
/// error count as unavailable. The range is neither kept nor logged.
@_cdecl("melo_request_age_range")
public func meloRequestAgeRange(_ window: UnsafeRawPointer?, _ answer: @escaping AgeRangeAnswer) {
    // A plain integer, so that the address is only ever compared and never followed.
    let address = UInt(bitPattern: window)
    DispatchQueue.main.async {
        #if canImport(DeclaredAgeRange)
        if #available(macOS 26.0, *),
           let window = NSApp?.windows.first(where: { UInt(bitPattern: Unmanaged.passUnretained($0).toOpaque()) == address }) {
            Task { @MainActor in
                do {
                    switch try await AgeRangeService.shared.requestAgeRange(ageGates: 18, in: window) {
                    case .sharing(let range):
                        answer(shared, range.lowerBound.map(Int32.init) ?? -1, range.upperBound.map(Int32.init) ?? -1)
                    case .declinedSharing:
                        answer(declined, -1, -1)
                    @unknown default:
                        answer(unavailable, -1, -1)
                    }
                } catch {
                    answer(unavailable, -1, -1)
                }
            }
            return
        }
        #endif
        answer(unavailable, -1, -1)
    }
}
