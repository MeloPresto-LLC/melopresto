// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import Vision
import XCTest

/// A distribution build has no volume-button SHIFT, so the field must offer its own way Home.
/// Run with `-configuration Release`; a Debug build skips.
final class ReleaseShiftExitTests: XCTestCase {
    func testOnScreenShiftThenTi0ReturnsHome() throws {
        #if DEBUG
        throw XCTSkip("Debug builds use the volume buttons.")
        #else
        continueAfterFailure = false
        let app = XCUIApplication()
        // A launch argument overrides the stored age-gate word, in Release builds too.
        app.launchArguments = ["-jammer.ios.ageGate", "passed", "-AppleLocale", "en_US"]
        app.launch()
        XCUIDevice.shared.orientation = .portrait
        try XCTUnwrap(try playButton(in: app), "Jammer did not show Play.").tap()

        let shift = app.buttons["jammer.shift"]
        XCTAssertTrue(shift.waitForExistence(timeout: 15), "The field offers no SHIFT control.")
        keep(app, "release_field")
        shift.tap()
        XCTAssertTrue(shift.isSelected)
        keep(app, "release_field_shift")
        let ti0 = app.descendants(matching: .any)
            .matching(NSPredicate(format: "label BEGINSWITH %@", "Ti₀ note center")).firstMatch
        XCTAssertTrue(ti0.waitForExistence(timeout: 5), "Ti₀ is not on the field.")
        ti0.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()

        XCTAssertTrue(shift.waitForNonExistence(timeout: 10), "SHIFT then Ti₀ did not leave the field.")
        XCTAssertNotNil(try playButton(in: app), "Jammer did not return to Home.")
        keep(app, "release_home_again")
        #endif
    }

    /// The Compose menu is read from the screen; the Play button sits below the tab of the same name.
    private func playButton(in app: XCUIApplication) throws -> XCUICoordinate? {
        let deadline = Date().addingTimeInterval(15)
        repeat {
            let request = VNRecognizeTextRequest()
            let image = try XCTUnwrap(app.screenshot().image.cgImage)
            try VNImageRequestHandler(cgImage: image).perform([request])
            if let button = request.menuButton("Play") {
                return app.coordinate(withNormalizedOffset: CGVector(
                    dx: button.boundingBox.midX, dy: 1 - button.boundingBox.midY))
            }
            Thread.sleep(forTimeInterval: 0.3)
        } while Date() < deadline
        return nil
    }

    private func keep(_ app: XCUIApplication, _ name: String) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
