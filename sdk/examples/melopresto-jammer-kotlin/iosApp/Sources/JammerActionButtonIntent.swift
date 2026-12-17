// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import AppIntents
import Foundation

#if !DEBUG
@available(iOS 17.0, *)
struct ToggleJammerShiftIntent: AppIntent {
    static let title: LocalizedStringResource = "Toggle Jammer SHIFT"
    static let description = IntentDescription("Toggle SHIFT on the MeloPresto Jammer playing surface.")
    static let openAppWhenRun = true

    @MainActor
    func perform() async throws -> some IntentResult {
        NotificationCenter.default.post(name: .jammerToggleShift, object: nil)
        return .result()
    }
}

@available(iOS 17.0, *)
struct JammerAppShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(
            intent: ToggleJammerShiftIntent(),
            phrases: ["Toggle SHIFT in \(.applicationName)"],
            shortTitle: "Toggle Jammer SHIFT",
            systemImageName: "shift"
        )
    }
}

extension Notification.Name {
    static let jammerToggleShift = Notification.Name("org.melopresto.jammer.toggleShift")
}
#endif
