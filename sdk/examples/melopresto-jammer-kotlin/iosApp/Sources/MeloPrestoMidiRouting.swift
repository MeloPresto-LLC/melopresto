// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

#if MELO_APP_STORE && DEBUG
#error("A store archive must not enable debug controls.")
#endif

import Combine
import CoreMIDI
import Foundation

/// Chooses a Core MIDI endpoint, then asks the shared Rust projector how to address its receiver.
/// The closures are the Kotlin/Native `IosAudioOutput` MIDI methods; no pitch or protocol policy is copied here.
@MainActor
final class MeloPrestoMidiRouting: ObservableObject {
    static let scoreDestination = "melo-native-score"

    static let permitsNativeScore = true

    struct Choice: Equatable {
        let id: String
        let label: String
    }

    struct Route: Equatable {
        let receiver: String
        let label: String
        let profile: String?
        let synth: String?
        let recommended: Bool
    }

    struct Snapshot: Equatable {
        var destinations: [Choice] = []
        var selectedDestination: String?
        var receivingSynths: [Choice] = []
        var selectedReceivingSynth: String?
        var routes: [Choice] = []
        var selectedRoute: String?
        var status = "No MIDI destination is chosen."
        var notice: String?
        var scoreAddress: String?
        var scoreUsesInvitation = false
        var scoreComputers: [Choice] = []
        var selectedScoreComputer: String?
        var scorePairingCode: String?
        var scoreDiscoveryStatus: String?
    }

    @Published private(set) var snapshot = Snapshot()

    private let output: MeloPrestoMidiOutput
    private let preferences: UserDefaults
    private let profilesJson: String
    private let routesJson: (String, String, String, String, String) -> String
    private let openPort: (String, String, String, String, String, String) -> String
    private let takePackets: () -> String
    private let closePort: () -> String
    private let openScore: (String) -> String
    private let pairedScore: Bool
    private let pairScore: (String) -> String
    private let listenScoreUsb: () -> String
    private let scoreStatus: () -> String
    private let closeScore: () -> Void
    private var scoreSelected = false
    private var scoreMessage = ""
    private var scoreUsbSelected = false
    private var networkSelected = false
    private var networkComputers: Set<String> = []
    private var networkObservation: AnyCancellable?
    private var scoreAddress: String { pairedScore ? "" : preferences.string(forKey: "jammer.ios.score.address") ?? "" }
    private var observation: AnyCancellable?
    private var selected: MeloPrestoMidiOutput.Destination?
    private var allRoutes: [Route] = []
    private var currentRoute: Route?
    private var currentSelection: [String: Any]?
    private var suspended = false
    private var update: (() -> Void)?
    private var pump: Timer?
    private let scoreBrowser = ScoreBonjourBrowser()
    private var scoreServices: [ScoreBonjourBrowser.Service] = []
    private var selectedScoreComputer: String?
    private var scoreDiscoveryStatus: String?

    init(
        profilesJson: String,
        output: MeloPrestoMidiOutput,
        preferences: UserDefaults = .standard,
        routesJson: @escaping (String, String, String, String, String) -> String,
        openPort: @escaping (String, String, String, String, String, String) -> String,
        takePackets: @escaping () -> String,
        closePort: @escaping () -> String,
        openScore: @escaping (String) -> String,
        pairedScore: Bool = false,
        pairScore: @escaping (String) -> String = { _ in "{}" },
        pairScoreUsb: @escaping (String) -> String = { _ in "{}" },
        listenScoreUsb: (() -> String)? = nil,
        scoreStatus: @escaping () -> String,
        closeScore: @escaping () -> Void
    ) {
        self.preferences = preferences
        self.profilesJson = profilesJson
        self.output = output
        self.routesJson = routesJson
        self.openPort = openPort
        self.takePackets = takePackets
        self.closePort = closePort
        self.openScore = openScore
        #if DEBUG
        self.pairedScore = pairedScore
        #else
        // Never use a saved address or the unpaired prototype in a distribution build.
        self.pairedScore = true
        #endif
        self.pairScore = pairScore
        self.listenScoreUsb = listenScoreUsb ?? { pairScoreUsb("") }
        self.scoreStatus = scoreStatus
        self.closeScore = closeScore
        scoreBrowser.onUpdate = { [weak self] services, status in
            guard let self else { return }
            self.scoreServices = services
            self.scoreDiscoveryStatus = status
            if self.selectedScoreComputer == nil || !services.contains(where: { $0.id == self.selectedScoreComputer }) {
                self.selectedScoreComputer = services.first?.id
            }
            self.publish(notice: nil)
        }
        // A session left open by an earlier launch must not outlast the choice that opened it.
        JammerNetworkMidi.close()
        networkObservation = NotificationCenter.default
            .publisher(for: Notification.Name(MIDINetworkNotificationSessionDidChange))
            .sink { [weak self] _ in
                Task { @MainActor [weak self] in self?.networkComputersChanged() }
            }
        observation = output.$destinations.dropFirst().sink { [weak self] _ in
            Task { @MainActor [weak self] in self?.destinationsChanged() }
        }
        destinationsChanged()
        restoreSelection()
    }

    deinit {
        pump?.invalidate()
    }

    func onUpdate(_ update: @escaping () -> Void) {
        self.update = update
        update()
    }

    func refresh() {
        output.refresh()
        destinationsChanged()
    }

    func chooseDestination(_ id: String?) {
        guard id != Self.scoreDestination || Self.permitsNativeScore else { return }
        closeCurrent()
        scoreUsbSelected = false
        scoreSelected = id == Self.scoreDestination
        let network = id == JammerNetworkMidi.destinationID
        if network {
            JammerNetworkMidi.open()
            networkSelected = true
            output.refresh()
        } else {
            leaveNetworkSession()
        }
        if scoreSelected {
            scoreBrowser.start()
            _ = output.select(nil)
            selected = nil
            allRoutes = []
            preferences.removeObject(forKey: "jammer.ios.midi.destination")
            connectScore(scoreAddress)
            return
        }
        scoreBrowser.stop()
        scoreServices = []
        selectedScoreComputer = nil
        scoreDiscoveryStatus = nil
        // Core MIDI may list a newly opened session a moment later; destinationsChanged() selects it then.
        let destination = output.destinations.first { network ? $0.isNetworkSession : $0.routeID == id }
        guard output.select(destination) else {
            publish(notice: output.errorMessage)
            return
        }
        selected = destination
        // The network session is never restored at launch: opening it needs a fresh choice.
        preferences.set(network ? nil : destination?.routeID, forKey: "jammer.ios.midi.destination")
        readRoutes()
        if destination != nil { openSelected(preferred: savedReceiver()) }
        else { publish(notice: nil) }
    }

    func connectScore(_ address: String) {
        guard scoreSelected else { return }
        pump?.invalidate()
        pump = nil
        closeScore()
        if !pairedScore {
            preferences.set(address, forKey: "jammer.ios.score.address")
        }
        guard !address.isEmpty, !suspended else {
            scoreMessage = suspended ? ScoreLinkStrings.connectionPaused
                : pairedScore ? ScoreLinkStrings.invitationNeeded
                : ScoreLinkStrings.manualAddressNeeded
            publish(notice: nil)
            return
        }
        let report: String
        if pairedScore {
            guard let invitation = Self.decodeInvitation(address) else {
                scoreMessage = ScoreLinkStrings.invalidInvitation
                publish(notice: nil)
                return
            }
            if let code = snapshot.scorePairingCode,
               Self.jsonObject(invitation)?["pairing_code"] as? String != code {
                scoreMessage = ScoreLinkStrings.pairingCodeMismatch
                publish(notice: nil)
                return
            }
            report = pairScore(invitation)
        } else {
            report = openScore(address)
        }
        guard updateScoreStatus(report) else { return }
        // Notes travel straight from the Rust performance engine to its network worker.
        // Poll only the user-facing connection status here.
        let timer = Timer(timeInterval: 0.5, repeats: true) { [weak self] _ in
            Task { @MainActor [weak self] in
                guard let self, self.scoreSelected, !self.suspended else { return }
                if !self.updateScoreStatus(self.scoreStatus()) {
                    self.pump?.invalidate()
                    self.pump = nil
                }
            }
        }
        pump = timer
        RunLoop.main.add(timer, forMode: .common)
    }

    func chooseScoreComputer(_ id: String) {
        guard scoreSelected, scoreServices.contains(where: { $0.id == id }) else { return }
        selectedScoreComputer = id
        publish(notice: nil)
    }

    /// Starts (or restarts) the `usbmuxd` loopback listener on
    /// `127.0.0.1:49283` immediately without requiring any prior Wi-Fi
    /// invitation. Score delivers its freshly generated USB invitation in the
    /// preamble over the tunnelled stream before the TLS 1.3 handshake. Never
    /// opens a Wi-Fi socket, honoring the zero-silent-fallback contract.
    func connectScoreUsb() {
        pump?.invalidate()
        pump = nil
        if currentSelection != nil { _ = sendPacketJson(closePort()) }
        currentSelection = nil
        currentRoute = nil
        if selected != nil {
            _ = output.select(nil)
            selected = nil
            allRoutes = []
        }
        if scoreSelected {
            scoreBrowser.stop()
            scoreServices = []
            selectedScoreComputer = nil
            scoreDiscoveryStatus = nil
            scoreSelected = false
        }
        scoreUsbSelected = true
        leaveNetworkSession()
        closeScore()
        guard !suspended else {
            scoreMessage = ScoreLinkStrings.connectionPaused
            publish(notice: nil)
            return
        }
        guard updateScoreStatus(listenScoreUsb()) else { return }
        let timer = Timer(timeInterval: 0.5, repeats: true) { [weak self] _ in
            Task { @MainActor [weak self] in
                guard let self, self.scoreUsbSelected, !self.suspended else { return }
                if !self.updateScoreStatus(self.scoreStatus()) {
                    self.pump?.invalidate()
                    self.pump = nil
                }
            }
        }
        pump = timer
        RunLoop.main.add(timer, forMode: .common)
    }

    /// Stops the `usbmuxd` loopback listener; called when the jammist switches
    /// the segmented control back to Wi-Fi.
    func closeScoreUsb() {
        guard scoreUsbSelected else { return }
        scoreUsbSelected = false
        pump?.invalidate()
        pump = nil
        closeScore()
        scoreMessage = ""
        publish(notice: nil)
    }

    static func decodeInvitation(_ text: String) -> String? {
        let token = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard (4...26_668).contains(token.utf8.count),
              token.utf8.allSatisfy({
                  (65...90).contains($0) || (97...122).contains($0)
                      || (48...57).contains($0) || $0 == 45 || $0 == 95
              }) else { return nil }
        let base64 = token.replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
        let padding = String(repeating: "=", count: (4 - base64.utf8.count % 4) % 4)
        guard let bytes = Data(base64Encoded: base64 + padding), bytes.count <= 20_000 else { return nil }
        return String(data: bytes, encoding: .utf8)
    }

    private func updateScoreStatus(_ json: String) -> Bool {
        let report = Self.jsonObject(json)
        let message = report?["message"] as? String ?? report?["error"] as? String
            ?? ScoreLinkStrings.statusUnavailable
        let expectedAddress = scoreSelected ? scoreAddress : nil
        if scoreMessage != message || snapshot.status != message || snapshot.scoreAddress != expectedAddress {
            scoreMessage = message
            publish(notice: nil)
        }
        switch report?["state"] as? String {
        case "connecting", "waiting_for_staff", "ready": return true
        default: return false
        }
    }

    func chooseReceivingSynth(_ profile: String) {
        guard selected != nil else { return }
        let matching = allRoutes.filter { ($0.profile ?? "") == profile }
        guard let route = matching.first(where: { $0.recommended }) ?? matching.first else { return }
        chooseRoute(route.receiver)
    }

    func chooseRoute(_ receiver: String) {
        guard selected != nil, allRoutes.contains(where: { $0.receiver == receiver }) else { return }
        guard currentRoute?.receiver != receiver || currentSelection == nil else { return }
        closeCurrent()
        preferences.set(receiver, forKey: receiverStoreKey())
        openSelected(preferred: receiver)
    }

    /// Drain immediately after the Rust core receives an input event. Packets retain Rust order.
    func drain() {
        guard selected != nil, currentSelection != nil, !suspended else { return }
        guard sendPacketJson(takePackets()) else {
            let reason = output.errorMessage ?? "The MIDI destination stopped accepting packets."
            closeCurrent()
            publish(notice: reason)
            return
        }
    }

    /// Foreground transitions release every held note while keeping the chosen endpoint.
    func suspend() {
        guard !suspended else { return }
        suspended = true
        closeCurrent()
        publish(notice: nil)
    }

    func resume() {
        guard suspended else { return }
        suspended = false
        refresh()
        if scoreUsbSelected { connectScoreUsb() }
        else if scoreSelected { connectScore(scoreAddress) }
        else if selected != nil { openSelected(preferred: savedReceiver()) }
    }

    func close() {
        closeCurrent()
        scoreBrowser.stop()
        scoreServices = []
        selectedScoreComputer = nil
        scoreDiscoveryStatus = nil
        scoreSelected = false
        scoreUsbSelected = false
        selected = nil
        _ = output.select(nil)
        leaveNetworkSession()
        publish(notice: nil)
    }

    private func leaveNetworkSession() {
        guard networkSelected else { return }
        networkSelected = false
        networkComputers = []
        Task { @MainActor [weak self] in
            // Let the note releases already handed to Core MIDI reach the network first.
            try? await Task.sleep(nanoseconds: 200_000_000)
            if self?.networkSelected != true { JammerNetworkMidi.close() }
        }
    }

    /// A computer can join only after the player has chosen the network session, so the
    /// receiver's setup sent at that choice never reached it. Send it again.
    private func networkComputersChanged() {
        let computers = JammerNetworkMidi.computers()
        let joined = !computers.isSubset(of: networkComputers)
        networkComputers = computers
        guard joined, networkSelected else { return }
        Task { @MainActor [weak self] in
            // iOS reports the connection before the computer has finished synchronizing, and
            // packets sent then are lost (measured: lost after 1 s, received after 3 s). The
            // second send is for a computer or network that is slower still.
            for _ in 0..<2 {
                try? await Task.sleep(nanoseconds: 3_000_000_000)
                guard let self, self.networkSelected, !self.suspended,
                      let setup = self.currentSelection?["setup"] as? [[String: Any]] else { return }
                _ = self.sendPackets(setup)
            }
        }
    }

    private func restoreSelection() {
        guard let id = preferences.string(forKey: "jammer.ios.midi.destination") else { return }
        // Older builds saved this choice. Discovery always requires a fresh user action.
        guard id != Self.scoreDestination else { return }
        guard let destination = output.destinations.first(where: { $0.routeID == id }) else { return }
        guard output.select(destination) else { return }
        selected = destination
        readRoutes()
        openSelected(preferred: savedReceiver())
    }

    private func destinationsChanged() {
        if let previous = selected,
           !output.destinations.contains(where: { $0.routeID == previous.routeID }) {
            closeCurrent()
            selected = nil
            preferences.removeObject(forKey: "jammer.ios.midi.destination")
            allRoutes = []
            leaveNetworkSession()
            publish(notice: "\(previous.name) was removed. No MIDI destination is chosen.")
        } else if networkSelected, selected == nil,
                  let session = output.destinations.first(where: { $0.isNetworkSession }),
                  output.select(session) {
            selected = session
            readRoutes()
            openSelected(preferred: savedReceiver())
        } else {
            if let selected { self.selected = output.destinations.first { $0.routeID == selected.routeID } }
            publish(notice: snapshot.notice)
        }
    }

    private func readRoutes() {
        guard let destination = selected else { allRoutes = []; return }
        let json = routesJson(destination.name, "", destination.routeID,
                              destination.transport.rawValue, profilesJson)
        guard let entries = Self.jsonArray(json) else {
            allRoutes = []
            publish(notice: "The routes for \(destination.name) cannot be listed.")
            return
        }
        allRoutes = entries.compactMap { entry in
            guard let receiver = entry["receiver"] as? String,
                  let label = entry["label"] as? String else { return nil }
            return Route(receiver: receiver, label: label,
                         profile: entry["profile"] as? String,
                         synth: entry["synth"] as? String,
                         recommended: entry["recommended"] as? Bool ?? false)
        }
    }

    private func openSelected(preferred: String?) {
        guard !suspended, let destination = selected else { publish(notice: nil); return }
        let route = allRoutes.first { $0.receiver == preferred }
            ?? allRoutes.first { $0.recommended }
            ?? allRoutes.first
        let statement = route?.receiver ?? ""
        let json = openPort(destination.name, "", destination.routeID,
                            destination.transport.rawValue, profilesJson, statement)
        guard let selection = Self.jsonObject(json), selection["error"] == nil else {
            currentSelection = nil
            currentRoute = route
            let reason = Self.jsonObject(json)?["error"] as? String ?? "The receiver route could not be opened."
            publish(notice: "\(destination.name) is selected but is not sending (\(reason)).")
            return
        }
        currentSelection = selection
        currentRoute = route
        if let setup = selection["setup"] as? [[String: Any]], !sendPackets(setup) {
            closeCurrent()
            publish(notice: output.errorMessage ?? "The receiver setup could not be sent.")
            return
        }
        startPump()
        let storedWarning = selection["stored_receiver_not_used"] as? String
        publish(notice: storedWarning.map { "The stored receiver was not used (\($0))." })
    }

    private func closeCurrent() {
        pump?.invalidate()
        pump = nil
        if scoreSelected || scoreUsbSelected {
            closeScore()
            scoreMessage = ScoreLinkStrings.connectionPaused
        }
        // Rust returns queued packets and held-note releases before the old Core MIDI endpoint changes.
        if currentSelection != nil { _ = sendPacketJson(closePort()) }
        currentSelection = nil
        currentRoute = nil
    }

    private func startPump() {
        guard pump == nil else { return }
        let timer = Timer(timeInterval: 0.001, repeats: true) { [weak self] _ in
            Task { @MainActor [weak self] in self?.drain() }
        }
        RunLoop.main.add(timer, forMode: .common)
        pump = timer
    }

    private func sendPacketJson(_ json: String) -> Bool {
        guard let packets = Self.jsonArray(json) else { return false }
        return sendPackets(packets)
    }

    private func sendPackets(_ packets: [[String: Any]]) -> Bool {
        guard let destination = selected else { return packets.isEmpty }
        var converted: [MeloPrestoMidiOutput.Packet] = []
        converted.reserveCapacity(packets.count)
        for packet in packets {
            guard let byteValues = packet["bytes"] as? [Int],
                  byteValues.allSatisfy({ (0...255).contains($0) }) else { return false }
            let bytes = byteValues.map(UInt8.init)
            let after = packet["after_note_on"] as? Bool ?? false
            if destination.transport == .midi1Bytes {
                converted.append(.midi1(bytes, afterNoteOn: after))
                continue
            }
            guard !bytes.isEmpty, bytes.count % 4 == 0 else { return false }
            var words: [UInt32] = []
            words.reserveCapacity(bytes.count / 4)
            for index in stride(from: 0, to: bytes.count, by: 4) {
                words.append(UInt32(bytes[index]) << 24 | UInt32(bytes[index + 1]) << 16 |
                             UInt32(bytes[index + 2]) << 8 | UInt32(bytes[index + 3]))
            }
            converted.append(.ump(words, afterNoteOn: after))
        }
        return output.send(converted)
    }

    private func publish(notice: String?) {
        let profile = currentRoute?.profile ?? allRoutes.first(where: { $0.recommended })?.profile
        let relevant = allRoutes.filter { $0.profile == profile }
        var seen = Set<String>()
        let synths = allRoutes.compactMap { route -> Choice? in
            let id = route.profile ?? ""
            guard seen.insert(id).inserted else { return nil }
            return Choice(id: id, label: route.synth ?? (id.isEmpty ? "Unidentified receiver" : id))
        }
        let selection = currentSelection
        let routeName = selection?["route"] as? String
        let profileName = selection?["profile"] as? String
        var status: String
        if let selected, let routeName {
            if let reason = selection?["reason"] as? String {
                NSLog("MeloPresto MIDI route: %@ route=%@ profile=%@ reason=%@",
                      selected.name, routeName, profileName ?? "", reason)
            }
            switch routeName {
            case "mpe": status = "\(selected.name) receives per-note pitch (MPE)."
            case "midi2_absolute_pitch": status = "\(selected.name) receives per-note pitch (MIDI 2.0)."
            case "key_number_only": status = "\(selected.name) receives 12-edo key numbers only."
            default: status = "\(selected.name) is connected."
            }
        } else if let selected {
            status = "\(selected.name) is selected but is not sending."
        } else {
            status = "No MIDI destination is chosen."
        }
        // Core MIDI lists the network session only while it is open, so Jammer offers it itself.
        var destinations = output.destinations.filter { !$0.isNetworkSession }.map {
            Choice(id: $0.routeID, label: "\($0.name), \($0.transport == .ump ? "MIDI 2.0" : "MIDI 1.0")")
        }
        destinations.append(Choice(id: JammerNetworkMidi.destinationID, label: JammerNetworkMidi.destinationLabel))
        if Self.permitsNativeScore {
            destinations.append(Choice(id: Self.scoreDestination, label: ScoreLinkStrings.destinationLabel))
        }
        snapshot = Snapshot(
            destinations: destinations,
            selectedDestination: scoreSelected ? Self.scoreDestination
                : networkSelected ? JammerNetworkMidi.destinationID : selected?.routeID,
            receivingSynths: synths,
            selectedReceivingSynth: profile,
            routes: relevant.map { Choice(id: $0.receiver, label: $0.label) },
            selectedRoute: currentRoute?.receiver,
            status: (scoreSelected || scoreUsbSelected) ? scoreMessage : status,
            notice: notice,
            scoreAddress: scoreSelected ? scoreAddress : nil,
            scoreUsesInvitation: scoreSelected && pairedScore,
            scoreComputers: scoreSelected ? scoreServices.map { Choice(id: $0.id, label: $0.name) } : [],
            selectedScoreComputer: scoreSelected ? selectedScoreComputer : nil,
            scorePairingCode: scoreSelected ? scoreServices.first(where: { $0.id == selectedScoreComputer })?.pairingCode : nil,
            scoreDiscoveryStatus: scoreSelected ? scoreDiscoveryStatus : nil
        )
        update?()
    }

    private func savedReceiver() -> String? {
        preferences.string(forKey: receiverStoreKey())
    }

    private func receiverStoreKey() -> String {
        "jammer.ios.midi.receiver.\(selected?.routeID ?? "")"
    }

    private static func jsonArray(_ text: String) -> [[String: Any]]? {
        guard let data = text.data(using: .utf8),
              let value = try? JSONSerialization.jsonObject(with: data) else { return nil }
        return value as? [[String: Any]]
    }

    private static func jsonObject(_ text: String) -> [String: Any]? {
        guard let data = text.data(using: .utf8),
              let value = try? JSONSerialization.jsonObject(with: data) else { return nil }
        return value as? [String: Any]
    }

    func snapshotJson() -> String {
        let object: [String: Any] = [
            "destinations": snapshot.destinations.map { ["id": $0.id, "label": $0.label] },
            "selectedDestination": (snapshot.selectedDestination as Any?) ?? NSNull(),
            "receivingSynths": snapshot.receivingSynths.map { ["id": $0.id, "label": $0.label] },
            "selectedReceivingSynth": (snapshot.selectedReceivingSynth as Any?) ?? NSNull(),
            "routes": snapshot.routes.map { ["id": $0.id, "label": $0.label] },
            "selectedRoute": (snapshot.selectedRoute as Any?) ?? NSNull(),
            "status": snapshot.status,
            "scoreAddress": (snapshot.scoreAddress as Any?) ?? NSNull(),
            "scoreUsesInvitation": snapshot.scoreUsesInvitation,
            "scoreComputers": snapshot.scoreComputers.map { ["id": $0.id, "label": $0.label] },
            "selectedScoreComputer": (snapshot.selectedScoreComputer as Any?) ?? NSNull(),
            "scorePairingCode": (snapshot.scorePairingCode as Any?) ?? NSNull(),
            "scoreDiscoveryStatus": (snapshot.scoreDiscoveryStatus as Any?) ?? NSNull(),
            "notice": (snapshot.notice as Any?) ?? NSNull(),
        ]
        guard JSONSerialization.isValidJSONObject(object),
              let data = try? JSONSerialization.data(withJSONObject: object),
              let result = String(data: data, encoding: .utf8) else { return "{}" }
        return result
    }
}
