// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import CoreMIDI
import Foundation

@main
struct Smoke {
    @MainActor static func verifyScoreRouting() {
        let suite = "jammer.score-routing-test.\(UUID().uuidString)"
        let preferences = UserDefaults(suiteName: suite)!
        defer { preferences.removePersistentDomain(forName: suite) }
        var opened: [String] = []
        var connected = false
        func router() -> MeloPrestoMidiRouting {
            MeloPrestoMidiRouting(
                profilesJson: "[]", output: MeloPrestoMidiOutput(), preferences: preferences,
                routesJson: { _, _, _, _, _ in preconditionFailure("Unexpected conventional MIDI route") },
                openPort: { _, _, _, _, _, _ in preconditionFailure("Unexpected conventional MIDI output") },
                takePackets: { preconditionFailure("Score was drained as a conventional port") },
                closePort: { preconditionFailure("Unexpected conventional MIDI release") },
                openScore: { address in
                    opened.append(address)
                    if address == "bad:port" { return #"{"state":"error","message":"Invalid port."}"# }
                    connected = true
                    return #"{"state":"connecting","message":"Connecting."}"#
                },
                scoreStatus: { connected ? #"{"state":"ready","message":"Ready."}"# : #"{"state":"closed","message":"Closed."}"# },
                closeScore: { connected = false }
            )
        }
        let route = router()
        route.chooseDestination(MeloPrestoMidiRouting.scoreDestination)
        precondition(route.snapshot.scoreAddress == "" && opened.isEmpty)
        route.connectScore("bad:port")
        RunLoop.main.run(until: Date().addingTimeInterval(0.6))
        precondition(route.snapshot.status == "Invalid port.", "Opening error must remain visible until a retry")
        route.connectScore("score.example.test:5504")
        route.drain()
        RunLoop.main.run(until: Date().addingTimeInterval(0.6))
        precondition(route.snapshot.status == "Ready." && connected)
        route.suspend()
        precondition(!connected && route.snapshot.selectedDestination == MeloPrestoMidiRouting.scoreDestination)
        route.resume()
        precondition(connected && opened.suffix(2) == ["score.example.test:5504", "score.example.test:5504"])
        route.close()
        precondition(!connected)
        let restored = router()
        precondition(!connected && restored.snapshot.selectedDestination == nil)
        restored.chooseDestination(nil)
        precondition(!connected && restored.snapshot.scoreAddress == nil)
    }

    @MainActor static func verifyPairedScoreRouting() {
        let suite = "jammer.score-pairing-test.\(UUID().uuidString)"
        let preferences = UserDefaults(suiteName: suite)!
        defer { preferences.removePersistentDomain(forName: suite) }
        preferences.set(MeloPrestoMidiRouting.scoreDestination, forKey: "jammer.ios.midi.destination")
        var paired: [String] = []
        let fixture = #"{"version":1,"host":"127.0.0.1:1","certificate_der":[1,2],"pairing_secret":[],"pairing_code":"782398","staff_tuning":{"generator_cents":694.736842,"period_cents":1200,"reference_frequency_hz":301.25}}"#
        let token = Data(fixture.utf8).base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
        let route = MeloPrestoMidiRouting(
            profilesJson: "[]", output: MeloPrestoMidiOutput(), preferences: preferences,
            routesJson: { _, _, _, _, _ in preconditionFailure("Unexpected conventional route") },
            openPort: { _, _, _, _, _, _ in preconditionFailure("Unexpected conventional port") },
            takePackets: { preconditionFailure("Score was drained as a conventional port") },
            closePort: { preconditionFailure("Unexpected conventional release") },
            openScore: { _ in preconditionFailure("Paired Score must never fall back to an address") },
            pairedScore: true,
            pairScore: {
                paired.append($0)
                return #"{"state":"connecting","message":"Pairing."}"#
            },
            scoreStatus: { #"{"state":"ready","message":"Paired."}"# },
            closeScore: {}
        )
        precondition(route.snapshot.destinations.contains { $0.id == MeloPrestoMidiRouting.scoreDestination })
        precondition(route.snapshot.selectedDestination == nil && route.snapshot.scoreAddress == nil)
        route.connectScore(token)
        precondition(paired.isEmpty)
        route.chooseDestination(MeloPrestoMidiRouting.scoreDestination)
        route.connectScore("bad:token")
        precondition(paired.isEmpty)
        precondition(route.snapshot.scoreUsesInvitation)
        route.connectScore(token)
        precondition(paired == [fixture])
        precondition(route.snapshot.scoreAddress == "")
        precondition(preferences.string(forKey: "jammer.ios.score.address") == nil)
        precondition(!route.snapshotJson().contains(token))
        route.suspend()
        route.resume()
        precondition(paired.count == 1, "Do not reuse an invitation on resume")
        precondition(route.snapshot.status == ScoreLinkStrings.invitationNeeded)
        route.close()
    }

    @MainActor static func verifyUsbScoreRouting() {
        let suite = "jammer.score-usb-test.\(UUID().uuidString)"
        let preferences = UserDefaults(suiteName: suite)!
        defer { preferences.removePersistentDomain(forName: suite) }
        var listenCalls = 0
        var closeCalls = 0
        var usbReady = false
        let route = MeloPrestoMidiRouting(
            profilesJson: "[]", output: MeloPrestoMidiOutput(), preferences: preferences,
            routesJson: { _, _, _, _, _ in preconditionFailure("Unexpected conventional route") },
            openPort: { _, _, _, _, _, _ in preconditionFailure("Unexpected conventional port") },
            takePackets: { preconditionFailure("Score was drained as a conventional port") },
            closePort: { preconditionFailure("Unexpected conventional release") },
            openScore: { _ in preconditionFailure("USB must never open a Wi-Fi address") },
            pairedScore: true,
            pairScore: { _ in preconditionFailure("USB must never invoke Wi-Fi pairing") },
            listenScoreUsb: {
                listenCalls += 1
                return #"{"state":"connecting","message":"Waiting for MeloPresto Score over USB."}"#
            },
            scoreStatus: {
                usbReady
                    ? #"{"state":"ready","message":"Connected to MeloPresto Score over USB."}"#
                    : #"{"state":"connecting","message":"Waiting for MeloPresto Score over USB."}"#
            },
            closeScore: { closeCalls += 1 }
        )
        // Starting USB must work with no prior Wi-Fi invitation and expose
        // scoreMessage in snapshot.status even while scoreSelected is false.
        route.connectScoreUsb()
        precondition(listenCalls == 1)
        precondition(route.snapshot.selectedDestination == nil)
        precondition(route.snapshot.status == "Waiting for MeloPresto Score over USB.")
        usbReady = true
        RunLoop.main.run(until: Date().addingTimeInterval(0.6))
        precondition(route.snapshot.status == "Connected to MeloPresto Score over USB.")
        // Retrying USB closes the previous listener before re-arming.
        route.connectScoreUsb()
        precondition(listenCalls == 2 && closeCalls >= 2)
        route.closeScoreUsb()
        precondition(route.snapshot.status == "No MIDI destination is chosen.")
        route.close()
    }

    @MainActor static func main() {
        precondition(MeloPrestoMidiRouting.permitsNativeScore)
        #if DEBUG
        verifyScoreRouting()
        #endif
        verifyPairedScoreRouting()
        verifyUsbScoreRouting()
        var received: [UInt32] = []
        var secondWords: [UInt32] = []
        var wordCounts: [UInt32] = []
        var stamps: [MIDITimeStamp] = []
        var client: MIDIClientRef = 0
        var destination: MIDIEndpointRef = 0
        let clientStatus = MIDIClientCreate("Melo MIDI Smoke" as CFString, nil, nil, &client)
        precondition(clientStatus == noErr)
        let receive: MIDIReceiveBlock = { list, _ in
            withUnsafePointer(to: list.pointee.packet) { first in
                var packet = first
                for _ in 0..<list.pointee.numPackets {
                    let words = packet.pointee.words
                    // Core MIDI may put MIDI 1.0 messages that share a timestamp into one packet.
                    // Each is one word (message type 2), so count the words, not the packets.
                    let messages = words.0 >> 28 == 2
                        ? Array([words.0, words.1, words.2].prefix(Int(packet.pointee.wordCount)))
                        : [words.0]
                    for message in messages {
                        stamps.append(packet.pointee.timeStamp)
                        received.append(message)
                        secondWords.append(words.1)
                        wordCounts.append(packet.pointee.wordCount)
                    }
                    packet = UnsafePointer(MIDIEventPacketNext(packet))
                }
            }
        }
        let destinationStatus = MIDIDestinationCreateWithProtocol(
            client, "Melo Virtual Receive" as CFString, ._1_0, &destination, receive
        )
        precondition(destinationStatus == noErr)
        let output = MeloPrestoMidiOutput()
        output.refresh()
        guard let choice = output.destinations.first(where: { $0.name.contains("Melo Virtual Receive") }) else {
            fatalError("Virtual destination was not discovered")
        }
        precondition(choice.transport == .midi1Bytes)
        precondition(output.select(choice))
        precondition(output.send([
            .midi1([0x90, 69, 102]),
            .midi1([0xE0, 0, 64], afterNoteOn: true),
            .midi1([0x80, 69, 0]),
        ]))
        let deadline = Date().addingTimeInterval(2)
        while received.count < 3 && Date() < deadline {
            RunLoop.current.run(until: Date().addingTimeInterval(0.01))
        }
        precondition(received.count == 3, "Only \(received.count) MIDI messages delivered")
        precondition(received[0] == 0x20904566)
        precondition(received[1] == 0x20E00040)
        precondition(received[2] == 0x20804500)
        precondition(stamps[1] > stamps[0])
        received.removeAll()
        secondWords.removeAll()
        wordCounts.removeAll()
        stamps.removeAll()
        var midi2Destination: MIDIEndpointRef = 0
        let midi2Status = MIDIDestinationCreateWithProtocol(
            client, "Melo Virtual MIDI 2 Receive" as CFString, ._2_0, &midi2Destination, receive
        )
        precondition(midi2Status == noErr)
        output.refresh()
        guard let midi2Choice = output.destinations.first(where: { $0.name.contains("Melo Virtual MIDI 2 Receive") }) else {
            fatalError("Virtual MIDI 2.0 destination was not discovered")
        }
        precondition(midi2Choice.transport == .ump)
        precondition(output.select(midi2Choice))
        precondition(output.send([
            .ump([0x40904500, 0xFFFF0000]),
            .ump([0x40804500, 0x00000000], afterNoteOn: true),
        ]))
        let midi2Deadline = Date().addingTimeInterval(2)
        while received.count < 2 && Date() < midi2Deadline {
            RunLoop.current.run(until: Date().addingTimeInterval(0.01))
        }
        precondition(received == [0x40904500, 0x40804500], "MIDI 2 words \(received)")
        precondition(secondWords == [0xFFFF0000, 0x00000000])
        precondition(wordCounts == [2, 2])
        precondition(stamps[1] > stamps[0])
        MIDIEndpointDispose(midi2Destination)
        MIDIEndpointDispose(destination)
        MIDIClientDispose(client)
        print("Core MIDI transport smoke passed: MIDI 1.0 and MIDI 2.0 projected packet order and marked timing")
    }
}
