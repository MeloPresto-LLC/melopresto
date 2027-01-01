// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import Vision
import XCTest

/// Regression test for issue #87: Jammer aborted when the age gate's Month drop-down
/// closed, more often while the accessibility tree was being read.
///
/// Runs on a Simulator and on a device. It needs a Debug build, which honors
/// `MELO_IOS_AGE_GATE_RESET`; on a device it leaves the gate passed.
final class AgeGateMonthMenuTests: XCTestCase {
    private let trials = 40
    // The choices that show without scrolling the drop-down.
    private let months = ["January", "February", "March", "April"]

    override func setUpWithError() throws {
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
    }

    func testTheMonthMenuOpensAndClosesRepeatedlyThenTheGatePasses() throws {
        let app = XCUIApplication()
        app.launchEnvironment["MELO_IOS_AGE_GATE_RESET"] = "1"
        app.launchArguments = ["-AppleLocale", "en_US"]
        app.launch()

        let month = element("ageGate.month", in: app)
        XCTAssertTrue(month.waitForExistence(timeout: 30), "The age gate did not show.")

        for trial in 1...trials {
            let name = months[(trial - 1) % months.count]
            month.tap()
            let choice = labelled(name, in: app)
            XCTAssertTrue(choice.waitForExistence(timeout: 10), "Trial \(trial): no \(name) in the menu.")
            // Read the whole tree while the menu is open, then choose.
            XCTAssertTrue(app.debugDescription.contains(name), "Trial \(trial): \(name) is not in the tree.")
            choice.tap()
            // Read it again while the menu closes, when the crash happened.
            _ = app.debugDescription
            _ = app.descendants(matching: .any).allElementsBoundByIndex.map(\.label)
            Thread.sleep(forTimeInterval: 0.6)
            XCTAssertEqual(app.state, .runningForeground, "Trial \(trial): Jammer stopped.")
            XCTAssertTrue(app.debugDescription.contains(name), "Trial \(trial): \(name) was not chosen.")
            print("MONTH_TRIAL \(trial) \(name) ok")
        }

        choose("2000", from: element("ageGate.year", in: app), in: app)
        chooseShowing("California", from: element("ageGate.state", in: app), in: app)
        element("ageGate.continue", in: app).tap()
        let accept = element("ageGate.accept", in: app)
        XCTAssertTrue(accept.waitForExistence(timeout: 10), "The terms did not show.")
        accept.tap()
        XCTAssertTrue(try shows("Stage Play", in: app), "Jammer did not open.")
        XCTAssertEqual(app.state, .runningForeground)
    }

    /// The crash was most frequent on the first Month choice after a launch.
    func testTheFirstMonthChoiceAfterEachFreshLaunch() {
        let app = XCUIApplication()
        app.launchEnvironment["MELO_IOS_AGE_GATE_RESET"] = "1"
        app.launchArguments = ["-AppleLocale", "en_US"]

        for trial in 1...trials {
            let name = months[(trial - 1) % months.count]
            app.launch()
            let month = element("ageGate.month", in: app)
            XCTAssertTrue(month.waitForExistence(timeout: 30), "Trial \(trial): the age gate did not show.")
            month.tap()
            let choice = labelled(name, in: app)
            XCTAssertTrue(choice.waitForExistence(timeout: 10), "Trial \(trial): no \(name) in the menu.")
            choice.tap()
            _ = app.debugDescription
            Thread.sleep(forTimeInterval: 2)
            XCTAssertEqual(app.state, .runningForeground, "Trial \(trial): Jammer stopped.")
            XCTAssertTrue(app.debugDescription.contains(name), "Trial \(trial): \(name) was not chosen.")
            print("LAUNCH_TRIAL \(trial) \(name) ok")
            app.terminate()
        }
    }

    /// Home is Compose; read its words from the screen.
    private func shows(_ text: String, in app: XCUIApplication) throws -> Bool {
        let end = Date().addingTimeInterval(30)
        repeat {
            let request = VNRecognizeTextRequest()
            try VNImageRequestHandler(cgImage: XCTUnwrap(app.screenshot().image.cgImage)).perform([request])
            if (request.results ?? []).contains(where: { $0.topCandidates(1).first?.string.contains(text) == true }) { return true }
            Thread.sleep(forTimeInterval: 0.3)
        } while Date() < end
        return false
    }

    private func element(_ identifier: String, in app: XCUIApplication) -> XCUIElement {
        app.descendants(matching: .any)[identifier]
    }

    private func labelled(_ label: String, in app: XCUIApplication) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label == %@", label)).firstMatch
    }

    /// Opens a drop-down and drags it until a later value can be tapped, then chooses it.
    private func choose(_ value: String, from field: XCUIElement, in app: XCUIApplication) {
        field.tap()
        let choice = labelled(value, in: app)
        XCTAssertTrue(choice.waitForExistence(timeout: 10), "No \(value) in the menu.")
        // A choice scrolled out of the menu cannot be tapped: drag up inside the list, which
        // opens below its field, until it can. The wanted choices are further down.
        let origin = app.coordinate(withNormalizedOffset: .zero)
        for _ in 0..<40 where !choice.isHittable {
            let top = field.frame.maxY
            let from = origin.withOffset(CGVector(dx: app.frame.midX, dy: top + 180))
            let to = origin.withOffset(CGVector(dx: app.frame.midX, dy: top + 40))
            from.press(forDuration: 0.05, thenDragTo: to, withVelocity: .slow, thenHoldForDuration: 0.15)
        }
        choice.tap()
        Thread.sleep(forTimeInterval: 0.6)
        XCTAssertTrue(app.debugDescription.contains(value), "\(value) was not chosen.")
    }

    /// Chooses a value that shows as soon as its drop-down opens.
    private func chooseShowing(_ value: String, from field: XCUIElement, in app: XCUIApplication) {
        field.tap()
        let choice = labelled(value, in: app)
        XCTAssertTrue(choice.waitForExistence(timeout: 10), "No \(value) in the menu.")
        choice.tap()
        Thread.sleep(forTimeInterval: 0.6)
        XCTAssertTrue(app.debugDescription.contains(value), "\(value) was not chosen.")
    }
}
