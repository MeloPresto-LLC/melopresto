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
        try XCTUnwrap(try ti0(in: app), "Ti₀ is not on the field.").tap()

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

    /// The field's note-buttons are not in the UIKit accessibility tree, so read Ti₀ from the screen.
    /// Text recognition reads the subscript zero as a digit or as the letter O.
    private func ti0(in app: XCUIApplication) throws -> XCUICoordinate? {
        let request = VNRecognizeTextRequest()
        request.usesLanguageCorrection = false
        request.minimumTextHeight = 0.006
        let image = try XCTUnwrap(app.screenshot().image.cgImage)
        try VNImageRequestHandler(cgImage: image).perform([request])
        let read = request.results ?? []
        let found = read.first { ["ti0", "tio", "ti₀"].contains($0.topCandidates(1).first?.string.lowercased() ?? "") }
        guard let found else {
            XCTContext.runActivity(named: "Read: \(read.compactMap { $0.topCandidates(1).first?.string })") { _ in }
            return nil
        }
        return app.coordinate(withNormalizedOffset: CGVector(
            dx: found.boundingBox.midX, dy: 1 - found.boundingBox.midY))
    }

    private func keep(_ app: XCUIApplication, _ name: String) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
