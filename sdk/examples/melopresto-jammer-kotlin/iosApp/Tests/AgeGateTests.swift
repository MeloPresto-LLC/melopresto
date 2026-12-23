// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import Vision
import XCTest

/// Walks the first-run age gate. A Simulator with no Apple Account has no age range to share,
/// so the gate asks for the birth month (and state of residence in the United States).
/// Simulator only: a lockout would stay on a person's phone.
final class AgeGateTests: XCTestCase {
    override func setUpWithError() throws {
        #if !targetEnvironment(simulator)
        throw XCTSkip("The age gate's outcome would stay on this device.")
        #else
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
        #endif
    }

    func testAnAdultReachesJammerThroughTheBirthMonthStateAndTerms() throws {
        let app = openFreshInstall(locale: "en_US")
        let birth = try wait(for: "Your date of birth and state", in: app)
        XCTAssertFalse(birth.contains("18"), "The birth screen must not name an age.")
        XCTAssertFalse(birth.contains("Connecticut"), "The birth screen must not name an unavailable state.")
        let monthPicker = app.descendants(matching: .any)["ageGate.month"]
        let yearPicker = app.descendants(matching: .any)["ageGate.year"]
        let statePicker = app.descendants(matching: .any)["ageGate.state"]
        let continueButton = app.descendants(matching: .any)["ageGate.continue"]
        XCTAssertTrue(monthPicker.waitForExistence(timeout: 10), "Month picker must be accessible.")
        XCTAssertTrue(yearPicker.exists, "Year picker must be accessible.")
        XCTAssertTrue(statePicker.exists, "State picker must be accessible.")
        XCTAssertTrue(continueButton.exists, "Continue button must be accessible.")
        keep(app, "ios_birth_empty")

        monthPicker.tap()
        Thread.sleep(forTimeInterval: 0.6)
        keep(app, "ios_birth_month_menu")
        try tap("May", in: app, anchor: monthPicker)

        yearPicker.tap()
        Thread.sleep(forTimeInterval: 0.6)
        keep(app, "ios_birth_year_menu")
        try tap("1990", in: app, scrolling: true, anchor: yearPicker)

        statePicker.tap()
        Thread.sleep(forTimeInterval: 0.6)
        keep(app, "ios_birth_state_menu")
        try tap("California", in: app, anchor: statePicker)
        keep(app, "ios_birth_chosen")

        continueButton.tap()
        let terms = try wait(for: "Terms for adults", in: app)
        XCTAssertTrue(terms.contains("Connecticut"), "Terms must mention Connecticut confirmation.")
        XCTAssertTrue(terms.contains("15 days"), "Terms must mention 15-day deletion.")
        let acceptButton = app.descendants(matching: .any)["ageGate.accept"]
        XCTAssertTrue(acceptButton.waitForExistence(timeout: 10), "Accept button must be accessible.")
        keep(app, "ios_terms")

        acceptButton.tap()
        try wait(for: "Stage Play", in: app)
    }

    func testConnecticutShowsUnavailableAndStoresNothing() throws {
        var app = openFreshInstall(locale: "en_US")
        try wait(for: "Your date of birth and state", in: app)
        let monthPicker = app.descendants(matching: .any)["ageGate.month"]
        let yearPicker = app.descendants(matching: .any)["ageGate.year"]
        let statePicker = app.descendants(matching: .any)["ageGate.state"]
        let continueButton = app.descendants(matching: .any)["ageGate.continue"]
        XCTAssertTrue(monthPicker.waitForExistence(timeout: 10))
        monthPicker.tap()
        try tap("May", in: app, anchor: monthPicker)
        yearPicker.tap()
        try tap("1990", in: app, scrolling: true, anchor: yearPicker)
        statePicker.tap()
        try tap("Connecticut", in: app, anchor: statePicker)
        continueButton.tap()
        let unavailable = try wait(for: "isn't available in your state yet.", in: app)
        XCTAssertTrue(unavailable.contains("You can close the app now."), "Unexpected state unavailable text: \(unavailable)")
        keep(app, "ios_state_unavailable")

        // Reopen without resetting defaults: Connecticut stores nothing, so the gate appears again (no account created).
        app.terminate()
        app = XCUIApplication()
        app.launchArguments = ["-AppleLocale", "en_US"]
        app.launch()
        try wait(for: "Your date of birth and state", in: app)
    }

    func testNonUsRegionSkipsStatePicker() throws {
        let app = openFreshInstall(locale: "en_GB")
        try wait(for: "Your date of birth", in: app)
        XCTAssertTrue(app.descendants(matching: .any)["ageGate.month"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.descendants(matching: .any)["ageGate.year"].exists)
        XCTAssertFalse(app.descendants(matching: .any)["ageGate.state"].exists, "Non-US must skip the state picker.")
    }

    func testAnUnder18IsBlockedAfterReopeningToo() throws {
        var app = openFreshInstall(locale: "en_US")
        try wait(for: "Your date of birth and state", in: app)
        let monthPicker = app.descendants(matching: .any)["ageGate.month"]
        let yearPicker = app.descendants(matching: .any)["ageGate.year"]
        let statePicker = app.descendants(matching: .any)["ageGate.state"]
        let continueButton = app.descendants(matching: .any)["ageGate.continue"]
        XCTAssertTrue(monthPicker.waitForExistence(timeout: 10))
        monthPicker.tap()
        try tap("May", in: app, anchor: monthPicker)
        yearPicker.tap()
        try tap("2024", in: app, anchor: yearPicker)
        statePicker.tap()
        try tap("California", in: app, anchor: statePicker)
        continueButton.tap()
        let blocked = try wait(for: "You can close the app now.", in: app)
        XCTAssertTrue(blocked.contains("Jammer is not available"), "Unexpected blocked screen text: \(blocked)")
        keep(app, "ios_blocked")

        app.terminate()
        app = XCUIApplication()
        app.launchArguments = ["-AppleLocale", "en_US"]
        app.launch()
        let reopened = try wait(for: "You can close the app now.", in: app)
        XCTAssertTrue(reopened.contains("Jammer is not available"), "Unexpected reopened blocked text: \(reopened)")
    }

    /// Clears any outcome stored by an earlier test before launching the app.
    private func openFreshInstall(locale: String) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchEnvironment["MELO_IOS_AGE_GATE_RESET"] = "1"
        app.launchArguments = ["-AppleLocale", locale]
        app.launch()
        return app
    }

    private enum Occurrence { case first, last }

    private func lines(in app: XCUIApplication) throws -> [(text: String, box: CGRect)] {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = true
        try VNImageRequestHandler(cgImage: XCTUnwrap(app.screenshot().image.cgImage)).perform([request])
        return (request.results ?? []).compactMap { line in line.topCandidates(1).first.map { ($0.string, line.boundingBox) } }
    }

    @discardableResult
    private func wait(for text: String, in app: XCUIApplication) throws -> String {
        let end = Date().addingTimeInterval(30)
        var shown = ""
        repeat {
            shown = try lines(in: app).map(\.text).joined(separator: " ")
            if shown.contains(text) { return shown }
            Thread.sleep(forTimeInterval: 0.3)
        } while Date() < end
        keep(app, "Missing " + text)
        XCTFail("Jammer did not show \(text), but \(shown)")
        return shown
    }

    private func tap(
        _ text: String,
        in app: XCUIApplication,
        occurrence: Occurrence = .last,
        scrolling: Bool = false,
        anchor: XCUIElement? = nil
    ) throws {
        let targetYear = scrolling ? Int(text) : nil
        let screenHeight = app.frame.height
        let menuTop = anchor.map { $0.frame.maxY / screenHeight } ?? 0.55
        let menuBottom = min(0.95, menuTop + 216.0 / screenHeight)
        let maxTapY = anchor != nil ? menuBottom - 0.025 : 0.96
        let iterations = (scrolling || anchor != nil) ? 40 : 10
        for _ in 0..<iterations {
            Thread.sleep(forTimeInterval: 0.5)
            let recognized = try lines(in: app)
            let matches = recognized.filter { $0.text == text }
            // Vision uses a bottom-left origin; sort top-to-bottom so .first picks the upper field.
            let sorted = matches.sorted { $0.box.midY > $1.box.midY }
            if let line = (occurrence == .first ? sorted.first : sorted.last) {
                let tapY = 1 - line.box.midY
                if tapY > menuTop && tapY < maxTapY {
                    app.coordinate(withNormalizedOffset: CGVector(dx: line.box.midX, dy: tapY)).tap()
                    Thread.sleep(forTimeInterval: 0.6)
                    return
                }
            }
            if scrolling {
                let years = recognized.compactMap { line -> (year: Int, box: CGRect)? in
                    guard line.text.count == 4, let year = Int(line.text) else { return nil }
                    return (year, line.box)
                }
                let lowest = try XCTUnwrap(years.min { $0.box.midY < $1.box.midY })
                let highest = try XCTUnwrap(years.max { $0.box.midY < $1.box.midY })
                let scrollUp = targetYear.map { $0 > highest.year } ?? false
                let start = scrollUp ? highest.box : lowest.box
                let end = scrollUp ? lowest.box : highest.box
                app.coordinate(withNormalizedOffset: CGVector(dx: start.midX, dy: 1 - start.midY)).press(
                    forDuration: 0.1,
                    thenDragTo: app.coordinate(withNormalizedOffset: CGVector(dx: start.midX, dy: 1 - end.midY)),
                    withVelocity: .default,
                    thenHoldForDuration: 0.15
                )
                Thread.sleep(forTimeInterval: 0.4)
            } else if anchor != nil {
                // Scroll gently downward inside the open dropdown menu without momentum overshoot.
                let startY = min(menuBottom - 0.04, menuTop + 0.15)
                let endY = max(menuTop + 0.03, startY - 0.08)
                app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: startY)).press(
                    forDuration: 0.1,
                    thenDragTo: app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: endY)),
                    withVelocity: .slow,
                    thenHoldForDuration: 0.15
                )
                Thread.sleep(forTimeInterval: 0.4)
            }
        }
        keep(app, "Missing " + text)
        XCTFail("Jammer did not show " + text)
    }

    private func keep(_ app: XCUIApplication, _ name: String) {
        let picture = XCTAttachment(screenshot: app.screenshot())
        let tree = XCTAttachment(string: app.debugDescription)
        picture.name = name
        tree.name = name + "_tree"
        for attachment in [picture, tree] {
            attachment.lifetime = .keepAlways
            add(attachment)
        }
    }
}
