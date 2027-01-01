// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import CoreMIDI
import Vision
import XCTest

/// The listed network MIDI destination must accept a computer's invitation while it is chosen,
/// and refuse or ignore one otherwise.
///
/// Simulator only: the test invites the session over the loopback address, as a computer would.
final class NetworkMidiSessionTests: XCTestCase {
    private let destination = "Network Session 1, MIDI 1.0"

    func testTheNetworkSessionAcceptsAnInvitationOnlyWhileItIsTheChosenDestination() throws {
        #if !targetEnvironment(simulator)
        throw XCTSkip("Invites the session over the loopback address.")
        #else
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
        let app = XCUIApplication()
        app.launchArguments = ["-jammer.ios.shiftNoteSeen", "YES", "-jammer.ios.ageGate", "passed",
                               "-jammer.ios.midi.destination", ""]
        app.launchEnvironment["MELO_IOS_AGE_GATE_PASSED"] = "1"
        app.launch()
        XCTAssertFalse(invitationAccepted(), "The session was open before the player chose it.")

        try tap("Connect", in: app)
        try tap("None", in: app)
        try tap(destination, in: app)
        XCTAssertTrue(waitUntil { invitationAccepted() }, "The chosen network session refused an invitation.")

        try tap(destination, in: app)
        try tap("None", in: app)
        XCTAssertTrue(waitUntil { !invitationAccepted() }, "The session stayed open after the player left it.")
        #endif
    }

    /// Jammer always lists the network session, which must not count as a connected device.
    func testAFreshInstallStillShowsTheConnectionHint() throws {
        #if !targetEnvironment(simulator)
        throw XCTSkip("Needs a device with no MIDI destination of its own.")
        #else
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
        let app = XCUIApplication()
        app.launchArguments = ["-jammer.ios.shiftNoteSeen", "YES", "-jammer.ios.ageGate", "passed",
                               "-jammer.ios.midi.destination", ""]
        app.launchEnvironment["MELO_IOS_AGE_GATE_PASSED"] = "1"
        app.launch()

        try tap("Connect", in: app)
        for expected in ["Connect a USB-C or Lightning MIDI", "Built-in and installed synthesizers"] {
            var shown = false
            for attempt in 0..<6 where !shown {
                shown = try screenLines(app).contains { $0.text.localizedCaseInsensitiveContains(expected) }
                if !shown && attempt < 5 { app.swipeUp() }
            }
            add(XCTAttachment(screenshot: app.screenshot()))
            XCTAssertTrue(shown, "A fresh install does not show: \(expected)")
        }
        #endif
    }

    /// The Kotlin menu publishes no accessibility tree to XCTest, so read the screen.
    private func screenLines(_ app: XCUIApplication) throws -> [(text: String, box: CGRect)] {
        Thread.sleep(forTimeInterval: 0.8)
        let image = try XCTUnwrap(app.screenshot().image.cgImage)
        let request = VNRecognizeTextRequest()
        request.usesLanguageCorrection = false
        try VNImageRequestHandler(cgImage: image).perform([request])
        return request.results?.compactMap { item in
            item.topCandidates(1).first.map { (text: $0.string, box: item.boundingBox) }
        } ?? []
    }

    private func tap(_ label: String, in app: XCUIApplication) throws {
        for attempt in 0..<6 {
            let lines = try screenLines(app)
            if let line = lines.first(where: { $0.text.localizedCaseInsensitiveCompare(label) == .orderedSame })
                ?? lines.first(where: { $0.text.localizedCaseInsensitiveContains(label) }) {
                app.coordinate(withNormalizedOffset: CGVector(dx: line.box.midX, dy: 1 - line.box.midY)).tap()
                return
            }
            if attempt < 5 { app.swipeUp() }
        }
        add(XCTAttachment(screenshot: app.screenshot()))
        XCTFail("No \(label) on the screen.")
    }

    private func waitUntil(_ condition: () -> Bool) -> Bool {
        let end = Date().addingTimeInterval(15)
        repeat {
            if condition() { return true }
            Thread.sleep(forTimeInterval: 0.5)
        } while Date() < end
        return false
    }

    /// Sends one AppleMIDI (RTP-MIDI) invitation, and ends the session again if it is accepted.
    private func invitationAccepted() -> Bool {
        let port = UInt16(MIDINetworkSession.default().networkPort)
        guard port != 0 else { return false }
        let socketHandle = socket(AF_INET, SOCK_DGRAM, 0)
        XCTAssertGreaterThanOrEqual(socketHandle, 0)
        defer { close(socketHandle) }
        var timeout = timeval(tv_sec: 1, tv_usec: 0)
        setsockopt(socketHandle, SOL_SOCKET, SO_RCVTIMEO, &timeout, socklen_t(MemoryLayout<timeval>.size))
        var address = sockaddr_in()
        address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
        address.sin_family = sa_family_t(AF_INET)
        address.sin_port = port.bigEndian
        address.sin_addr.s_addr = inet_addr("127.0.0.1")
        let token = (0..<8).map { _ in UInt8.random(in: 0...255) }   // initiator token and sender id
        func send(_ command: String, name: [UInt8] = []) {
            let packet: [UInt8] = [0xFF, 0xFF] + Array(command.utf8) + [0, 0, 0, 2] + token + name
            _ = withUnsafePointer(to: &address) { pointer in
                pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                    sendto(socketHandle, packet, packet.count, 0, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
                }
            }
        }
        send("IN", name: Array("jammer-test\0".utf8))
        var reply = [UInt8](repeating: 0, count: 512)
        let length = recv(socketHandle, &reply, reply.count, 0)
        guard length >= 4, Array(reply[2..<4]) == Array("OK".utf8) else { return false }
        send("BY")
        return true
    }
}
