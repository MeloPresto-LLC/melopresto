// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import DeclaredAgeRange
import MeloPrestoJammerShared
import SwiftUI
import UIKit

/// Shows Jammer only after the first-run age gate. Until then none of Jammer's
/// own views, sound or connections exist.
struct JammerAgeGatedView<Content: View>: View {
    private let content: Content
    @State private var ageGate: IosAgeGate
    @State private var passed: Bool

    init(@ViewBuilder content: () -> Content) {
        self.content = content()
        #if DEBUG
        if ProcessInfo.processInfo.environment["MELO_IOS_AGE_GATE_RESET"] == "1" {
            UserDefaults.standard.removeObject(forKey: "jammer.ios.ageGate")
        }
        // Interface tests open Jammer on simulators that have no age range to share.
        let testPass = ProcessInfo.processInfo.environment["MELO_IOS_AGE_GATE_PASSED"] == "1"
        #else
        let testPass = false
        #endif
        let ageGate = IosAgeGate()
        _ageGate = State(initialValue: ageGate)
        _passed = State(initialValue: ageGate.isPassed || testPass)
    }

    var body: some View {
        if passed {
            content
        } else {
            JammerAgeGateScreen(ageGate: ageGate) { passed = true }
        }
    }
}

private struct JammerAgeGateScreen: UIViewControllerRepresentable {
    let ageGate: IosAgeGate
    let onPassed: () -> Void

    func makeUIViewController(context: Context) -> JammerAgeGateController {
        JammerAgeGateController(ageGate: ageGate, onPassed: onPassed)
    }

    func updateUIViewController(_ controller: JammerAgeGateController, context: Context) {}
}

private final class JammerAgeGateController: UIViewController {
    private let ageGate: IosAgeGate
    private let screen: UIViewController
    private var requested = false

    init(ageGate: IosAgeGate, onPassed: @escaping () -> Void) {
        self.ageGate = ageGate
        screen = UIHostingController(
            rootView: JammerAgeGatePages(model: JammerAgeGateModel(ageGate: ageGate, onPassed: onPassed))
        )
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = jammerPlateColor
        addChild(screen)
        screen.view.backgroundColor = .clear
        screen.view.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(screen.view)
        NSLayoutConstraint.activate([
            screen.view.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            screen.view.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            screen.view.topAnchor.constraint(equalTo: view.topAnchor),
            screen.view.bottomAnchor.constraint(equalTo: view.bottomAnchor),
        ])
        screen.didMove(toParent: self)
    }

    /// The system presents its sharing sheet over this controller, which must be on screen first.
    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        guard !requested, ageGate.awaitsSignal else { return }
        requested = true
        guard #available(iOS 26.0, *) else {
            ageGate.ageRangeUnavailable()
            return
        }
        Task { @MainActor in await requestAgeRange() }
    }

    /// Passes the answer straight to the gate. The range is neither kept nor logged.
    @available(iOS 26.0, *)
    private func requestAgeRange() async {
        do {
            switch try await AgeRangeService.shared.requestAgeRange(ageGates: 18, in: self) {
            case .sharing(let range):
                ageGate.ageRangeShared(
                    lower: range.lowerBound.map { KotlinInt(int: Int32($0)) },
                    upper: range.upperBound.map { KotlinInt(int: Int32($0)) }
                )
            case .declinedSharing:
                ageGate.ageRangeDeclined()
            @unknown default:
                ageGate.ageRangeUnavailable()
            }
        } catch {
            ageGate.ageRangeUnavailable()
        }
    }
}
