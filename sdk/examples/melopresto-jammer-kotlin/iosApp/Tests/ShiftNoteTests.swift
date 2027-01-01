// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import XCTest
import Vision

/// The one-time note that says how to get back from the button-field.
final class ShiftNoteTests: XCTestCase {
    private let words = "To leave the button-field, turn SHIFT on, then tap Ti₀. Assign Toggle Jammer SHIFT to your Action button. Without an Action button, use Back Tap or say: Toggle SHIFT in MeloPresto Jammer."

    func testNoteShowsBeforeTheFirstPlayOnly() throws {
        // "NO" stands in for a first run, whatever an earlier test stored.
        var app = launch(["-jammer.ios.shiftNoteSeen", "NO"])
        try tapPlay(in: app)
        let note = app.alerts.firstMatch
        XCTAssertTrue(note.waitForExistence(timeout: 10))
        XCTAssertTrue(note.staticTexts.matching(NSPredicate(format: "label == %@", words)).firstMatch.exists)
        XCTAssertFalse(app.descendants(matching: .any)["jammer.touchSoundProbe"].exists, "Play began before OK.")
        save("First Play")
        note.buttons["OK"].tap()
        XCTAssertTrue(app.descendants(matching: .any)["jammer.touchSoundProbe"].waitForExistence(timeout: 15))
        app.terminate()

        app = launch([])
        try tapPlay(in: app)
        XCTAssertTrue(app.descendants(matching: .any)["jammer.touchSoundProbe"].waitForExistence(timeout: 15))
        XCTAssertFalse(app.alerts.firstMatch.exists)
    }

    func testNoteCanBeDismissedAtTheLargestTextSize() throws {
        let app = launch(["-jammer.ios.shiftNoteSeen", "NO",
                          "-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityXXXL"])
        try tapPlay(in: app)
        let note = app.alerts.firstMatch
        XCTAssertTrue(note.waitForExistence(timeout: 10))
        XCTAssertTrue(note.staticTexts.matching(NSPredicate(format: "label == %@", words)).firstMatch.exists)
        XCTAssertTrue(note.buttons["OK"].isHittable)
        save("Largest text")
        note.buttons["OK"].tap()
        XCTAssertTrue(app.descendants(matching: .any)["jammer.touchSoundProbe"].waitForExistence(timeout: 15))
    }

    private func launch(_ arguments: [String]) -> XCUIApplication {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchEnvironment["MELO_IOS_AGE_GATE_PASSED"] = "1"
        app.launchEnvironment["MELO_IOS_TOUCH_SOUND_PROBE"] = "1"
        app.launchArguments = arguments
        #if !DEBUG
        app.launchArguments += ["-jammer.ios.ageGate", "passed"]
        #endif
        app.launch()
        XCUIDevice.shared.orientation = .portrait
        return app
    }

    /// Home is Compose; find the button by its visible label.
    private func tapPlay(in app: XCUIApplication) throws {
        let deadline = Date().addingTimeInterval(15)
        while Date() < deadline {
            let request = VNRecognizeTextRequest()
            let image = try XCTUnwrap(app.screenshot().image.cgImage)
            try VNImageRequestHandler(cgImage: image).perform([request])
            if let button = request.menuButton("Play") {
                app.coordinate(withNormalizedOffset: CGVector(dx: button.boundingBox.midX, dy: 1 - button.boundingBox.midY)).tap()
                return
            }
            Thread.sleep(forTimeInterval: 0.2)
        }
        XCTFail("Jammer did not show Play.")
    }

    private func save(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
