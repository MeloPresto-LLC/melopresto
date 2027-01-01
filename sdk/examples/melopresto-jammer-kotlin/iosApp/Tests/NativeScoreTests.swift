// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import Vision
import XCTest

final class NativeScoreTests: XCTestCase {
    /// Run with Score in metronome real-time entry on a fresh, matching MeloPresto staff.
    func testRealFieldPreservesTwoNamesForOnePitch() throws {
        guard let host = ProcessInfo.processInfo.environment["MELO_QA_NATIVE_SCORE_HOST"], !host.isEmpty else {
            throw XCTSkip("Requires Score ready to receive and MELO_QA_NATIVE_SCORE_HOST.")
        }
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-jammer.ios.shiftNoteSeen", "YES"]
        app.launchEnvironment["MELO_IOS_AGE_GATE_PASSED"] = "1"
        app.launch()
        XCUIDevice.shared.orientation = .portrait
        let visibleAddress = try visibleText("MeloPresto Score on your computer", in: app)
        if !app.descendants(matching: .any)["score.address"].exists && visibleAddress == nil {
            try tapVisible("Pair with Score", in: app)
        }
        let tagged = app.descendants(matching: .any)["score.address"].firstMatch
        let address = tagged.exists ? tagged : app.textFields.firstMatch
        if try visibleText(host, in: app) == nil {
            if address.exists {
                address.tap()
                if let previous = address.value as? String, !previous.isEmpty {
                    address.press(forDuration: 1.0)
                    if app.menuItems["Select All"].exists { app.menuItems["Select All"].tap() }
                    else if app.buttons["Select All"].exists { app.buttons["Select All"].tap() }
                    else { app.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: previous.count)) }
                }
            } else { try tapVisible("MeloPresto Score on your computer", in: app) }
            app.typeText(host + "\n")
        }
        if try visibleText("staff is ready", in: app) == nil {
            try tapVisible("Connect to Score", in: app)
        }
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let deadline = Date().addingTimeInterval(30)
        var ready = false
        repeat {
            let permission = springboard.alerts.firstMatch
            if permission.exists,
               permission.label.localizedCaseInsensitiveContains("MeloPresto Jammer"),
               permission.label.localizedCaseInsensitiveContains("local network"),
               permission.buttons["Allow"].exists {
                permission.buttons["Allow"].tap()
            }
            let value = try recognizedText(in: app).map { $0.0 }.joined(separator: " ").lowercased()
            ready = value.contains("ready") && !value.contains("not ready")
            if !ready { Thread.sleep(forTimeInterval: 0.4) }
        } while !ready && Date() < deadline
        attach(app.screenshot(), "Native Score connection")
        XCTAssertTrue(ready, "The selected Mac staff did not acknowledge the native Score session.")
        app.swipeDown()
        try tapVisible("Play", in: app)
        XCUIDevice.shared.orientation = .landscapeLeft
        Thread.sleep(forTimeInterval: 0.6)
        attach(app.screenshot(), "Native Score physical button field")
        // Normalized centers measured from the Kernel's 18 mm right-handed field on an iPhone 13 Pro Max.
        XCTAssertEqual(app.frame.size.width / app.frame.size.height, 2778.0 / 1284.0, accuracy: 0.015)
        let centers = [CGVector(dx: 0.5000, dy: 0.4766), CGVector(dx: 0.9149, dy: 0.6421),
                       CGVector(dx: 0.2036, dy: 0.3112)]
        for center in centers {
            app.coordinate(withNormalizedOffset: center).press(forDuration: 1.6)
            Thread.sleep(forTimeInterval: 0.85)
        }
    }

    /// Run against the opt-in simulator development build. Never puts a
    /// real invitation into XCTest logs or artifacts.
    func testPairedMenuRejectsInvalidInvitation() throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-jammer.ios.shiftNoteSeen", "YES"]
        app.launchEnvironment["MELO_IOS_AGE_GATE_PASSED"] = "1"
        app.launch()
        XCUIDevice.shared.orientation = .portrait
        if try visibleText("Pairing invitation from your computer", in: app) == nil {
            try tapVisible("Pair with Score", in: app)
        }
        try tapVisible("Paste invitation", in: app)
        XCTAssertTrue(
            app.descendants(matching: .any)["score.invitation.paste"].firstMatch.waitForExistence(timeout: 5),
            "The Score pairing sheet must expose the platform Paste control."
        )
        app.buttons["Cancel"].tap()
        // The expanded field can start below the fold on the phone.
        try tapVisible("Pairing invitation from your computer", in: app)
        // New simulators can show the first-use keyboard tutorial.
        if let next = try visibleText("Continue", in: app) { next.tap() }
        app.typeText("bad:token")
        if let next = try visibleText("Continue", in: app) { next.tap() }
        app.typeText("\n")
        let end = Date().addingTimeInterval(10)
        var rejected = false
        repeat {
            // Vision can split the rejection message across two lines on a phone.
            let message = try recognizedText(in: app).map { $0.0 }.joined(separator: " ")
            rejected = message.localizedCaseInsensitiveContains("Copy a fresh invitation")
            if !rejected { Thread.sleep(forTimeInterval: 0.25) }
        } while !rejected && Date() < end
        XCTAssertTrue(rejected, "The pairing UI must reject malformed invitations without using the legacy route.")
    }

    /// Captures the USB | Wi-Fi segmented control and transport pill in both
    /// selected states on the Connect tab's MeloPresto Score section, for
    /// the UX review's screenshot evidence. Takes no real USB cable or
    /// Score pairing invitation: selecting a segment is enough to move the
    /// shown state, matching what a jammist sees before either resolves.
    func testUsbTransportSegmentedControlShowsBothSelectedStates() throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-jammer.ios.shiftNoteSeen", "YES"]
        app.launchEnvironment["MELO_IOS_AGE_GATE_PASSED"] = "1"
        app.launch()
        XCUIDevice.shared.orientation = .portrait
        try tapVisible("Play", in: app)
        attach(app.screenshot(), "USB transport - not connected")
        try tapVisible("Connect", in: app)
        try tapVisible("USB", in: app)
        Thread.sleep(forTimeInterval: 0.6)
        attach(app.screenshot(), "USB transport - USB selected")
        try tapVisible("Wi-Fi", in: app)
        Thread.sleep(forTimeInterval: 0.6)
        attach(app.screenshot(), "USB transport - Wi-Fi selected")
    }

    private func recognizedText(in app: XCUIApplication) throws -> [(String, XCUICoordinate)] {
        let image = try XCTUnwrap(app.screenshot().image.cgImage)
        let request = VNRecognizeTextRequest()
        try VNImageRequestHandler(cgImage: image).perform([request])
        return request.results?.compactMap { item in
            guard let text = item.topCandidates(1).first?.string else { return nil }
            return (text, app.coordinate(withNormalizedOffset: CGVector(dx: item.boundingBox.midX, dy: 1 - item.boundingBox.midY)))
        } ?? []
    }

    private func visibleText(_ title: String, in app: XCUIApplication) throws -> XCUICoordinate? {
        try recognizedText(in: app).first(where: { $0.0.localizedCaseInsensitiveContains(title) })?.1
    }

    private func tapVisible(_ title: String, in app: XCUIApplication) throws {
        let accessible = app.descendants(matching: .any).matching(NSPredicate(format: "label == %@", title)).firstMatch
        if accessible.exists && accessible.isHittable { accessible.tap(); return }
        for attempt in 0..<4 {
            if let coordinate = try visibleText(title, in: app) { coordinate.tap(); return }
            if attempt < 3 { app.swipeUp() }
        }
        // The control may live on a different top tab (issue #11): try each.
        for tab in ["Play", "Motion", "Connect", "About"] {
            guard let tabCoordinate = try visibleText(tab, in: app) else { continue }
            tabCoordinate.tap()
            if let coordinate = try visibleText(title, in: app) { coordinate.tap(); return }
        }
        attach(app.screenshot(), "Missing " + title)
        XCTFail("Jammer did not show " + title)
    }

    private func attach(_ screenshot: XCUIScreenshot, _ name: String) {
        let attachment = XCTAttachment(screenshot: screenshot)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
