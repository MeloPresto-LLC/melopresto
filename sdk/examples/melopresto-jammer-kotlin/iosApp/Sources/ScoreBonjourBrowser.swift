// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import Foundation
import Network

/// Browses the exact service type advertised by Score. The browser exposes
/// only display metadata; the pinned TLS invitation remains authoritative.
@MainActor
final class ScoreBonjourBrowser {
    struct Service: Equatable {
        let id: String
        let name: String
        let protocolVersion: Int?
        let pairingCode: String?
    }

    var onUpdate: (([Service], String) -> Void)?
    private(set) var services: [Service] = []
    private var browser: NWBrowser?

    func start() {
        guard browser == nil else { return }
        let browser = NWBrowser(for: .bonjourWithTXTRecord(type: "_melopresto-score._tcp", domain: nil), using: .tcp)
        browser.stateUpdateHandler = { [weak self] state in
            Task { @MainActor in
                guard let self else { return }
                switch state {
                case .ready: self.publish(ScoreLinkStrings.discoveryLooking)
                case .failed: self.publish(ScoreLinkStrings.discoveryUnavailable)
                case let .waiting(error):
                    // iOS reports a refused Local Network permission as a DNS
                    // policy denial while the browser waits.
                    if case let .dns(code) = error, code == kDNSServiceErr_PolicyDenied {
                        self.publish(ScoreLinkStrings.discoveryLocalNetworkDenied)
                    } else {
                        self.publish(ScoreLinkStrings.discoveryWaiting)
                    }
                default: break
                }
            }
        }
        browser.browseResultsChangedHandler = { [weak self] results, _ in
            Task { @MainActor in self?.replace(results) }
        }
        self.browser = browser
        browser.start(queue: .main)
    }

    func stop() {
        browser?.cancel()
        browser = nil
        services = []
    }

    private func replace(_ results: Set<NWBrowser.Result>) {
        services = results.compactMap { result in
            guard case let .service(name, _, _, _) = result.endpoint else { return nil }
            var version: Int?
            var code: String?
            if case let .bonjour(record) = result.metadata {
                version = record.dictionary["pv"].flatMap(Int.init)
                let candidate = record.dictionary["pc"]
                if let candidate, candidate.range(of: "^\\d{6}$", options: .regularExpression) != nil {
                    code = candidate
                }
            }
            return Service(id: name, name: name, protocolVersion: version, pairingCode: code)
        }
        .sorted { $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending }
        publish(services.isEmpty ? ScoreLinkStrings.discoveryNone : ScoreLinkStrings.discoveryFound)
    }

    private func publish(_ status: String) {
        let incompatible = services.contains { $0.protocolVersion != nil && $0.protocolVersion != 1 }
        onUpdate?(services, incompatible ? ScoreLinkStrings.tooOldComputer : status)
    }

    deinit { browser?.cancel() }
}
