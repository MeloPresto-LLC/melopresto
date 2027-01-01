// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

import MeloPrestoJammerShared
import SwiftUI

// The iOS drawing of the age gate's pages. The words match the shared `AgeGateScreen`,
// and the shared `AgeGate` decides everything. A drop-down opens as a list inside the
// page, with no popup layer above it.

private let appName = "Jammer"
private let yearsOffered = 120
private let monthNames = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

private let ink = Color(red: 0x4A / 255, green: 0x22 / 255, blue: 0x20 / 255)
private let bone = Color(red: 0xF6 / 255, green: 0xEF / 255, blue: 0xE2 / 255)

final class JammerAgeGateModel: ObservableObject {
    let ageGate: IosAgeGate
    @Published private(set) var step: String

    init(ageGate: IosAgeGate, onPassed: @escaping () -> Void) {
        self.ageGate = ageGate
        step = ageGate.stepName
        ageGate.onStepChange = { [weak self] step in
            self?.step = step
            if step == "Passed" { onPassed() }
        }
    }
}

struct JammerAgeGatePages: View {
    @ObservedObject var model: JammerAgeGateModel

    var body: some View {
        Group {
            switch model.step {
            case "AwaitingSignal":
                ProgressView()
                    .tint(ink)
                    .accessibilityLabel("Loading")
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .task {
                        // How long a system that gives no answer can hold up the first screen.
                        guard (try? await Task.sleep(nanoseconds: 10_000_000_000)) != nil else { return }
                        model.ageGate.stopWaiting()
                    }
            case "BirthDate":
                BirthDatePage(ageGate: model.ageGate)
            case "StateOfResidence":
                StateOfResidencePage(ageGate: model.ageGate)
            case "Terms":
                TermsPage(onAccept: model.ageGate.acceptTerms)
            case "Blocked":
                GatePage(title: "\(appName) is not available for you.") { _ in PageText("You can close the app now.") }
            case "StateUnavailable":
                GatePage(title: "\(appName) isn't available in your state yet.") { _ in PageText("You can close the app now.") }
            default:
                EmptyView()
            }
        }
        .foregroundStyle(ink)
    }
}

private struct BirthDatePage: View {
    let ageGate: IosAgeGate
    @State private var month: String?
    @State private var year: String?
    @State private var state: String?
    @State private var open: String?

    var body: some View {
        let asksState = ageGate.requiresUsState
        let latest = Int(ageGate.currentYear)
        GatePage(
            title: asksState ? "Your date of birth and state" : "Your date of birth",
            onBackgroundTap: { open = nil }
        ) { scroll in
            PageText(
                asksState
                    ? "Choose the month and year you were born and your state of residence. They are not saved or sent anywhere."
                    : "Choose the month and year you were born. They are not saved or sent anywhere."
            )
            OptionPicker(label: "Month", tag: "ageGate.month", options: monthNames, chosen: $month, open: $open, scroll: scroll)
            OptionPicker(
                label: "Year", tag: "ageGate.year",
                options: (0...yearsOffered).map { String(latest - $0) }, chosen: $year, open: $open, scroll: scroll
            )
            if asksState {
                OptionPicker(
                    label: "State of residence", tag: "ageGate.state",
                    options: ageGate.stateNames, chosen: $state, open: $open, scroll: scroll
                )
            }
            GateButton(
                label: "Continue", tag: "ageGate.continue",
                enabled: month != nil && year != nil && (!asksState || state != nil)
            ) {
                guard let month, let index = monthNames.firstIndex(of: month), let year, let number = Int32(year) else { return }
                ageGate.submitBirthDate(year: number, month: Int32(index + 1), stateName: state)
            }
        }
    }
}

private struct StateOfResidencePage: View {
    let ageGate: IosAgeGate
    @State private var state: String?
    @State private var open: String?

    var body: some View {
        GatePage(title: "Your state of residence", onBackgroundTap: { open = nil }) { scroll in
            PageText("Choose your state of residence. It is not saved or sent anywhere.")
            OptionPicker(
                label: "State of residence", tag: "ageGate.state",
                options: ageGate.stateNames, chosen: $state, open: $open, scroll: scroll
            )
            GateButton(label: "Continue", tag: "ageGate.continue", enabled: state != nil) {
                if let state { ageGate.submitState(stateName: state) }
            }
        }
    }
}

private struct TermsPage: View {
    let onAccept: () -> Void

    var body: some View {
        GatePage(title: "Terms for adults") { _ in
            PageText("\(appName) is for adults aged 18 and over, and is not offered to residents of Connecticut. No child accounts are available.")
            PageText("By choosing I accept, you confirm that you are using \(appName) yourself, are not setting it up for anyone under 18, and are not a Connecticut resident.")
            PageText("If we later learn that you are a Connecticut resident, we will delete your account and its data within 15 days.")
            GateButton(label: "I accept", tag: "ageGate.accept", enabled: true, action: onAccept)
        }
    }
}

private struct GatePage<Content: View>: View {
    let title: String
    var onBackgroundTap: () -> Void = {}
    @ViewBuilder let content: (ScrollViewProxy) -> Content

    var body: some View {
        ScrollViewReader { scroll in
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Text(title)
                        .font(.system(size: 28))
                        .accessibilityAddTraits(.isHeader)
                    content(scroll)
                }
                .padding(24)
                .frame(maxWidth: 520, alignment: .leading)
                .frame(maxWidth: .infinity)
                .contentShape(Rectangle())
                .onTapGesture(perform: onBackgroundTap)
            }
        }
    }
}

private struct PageText: View {
    let text: String

    init(_ text: String) { self.text = text }

    var body: some View {
        Text(text)
            .font(.system(size: 16))
            .fixedSize(horizontal: false, vertical: true)
    }
}

private struct GateButton: View {
    let label: String
    let tag: String
    let enabled: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(label)
                .font(.system(size: 16, weight: .medium))
                .foregroundStyle(enabled ? bone : ink.opacity(0.72))
                .frame(minWidth: 160, minHeight: 48)
                .background(enabled ? ink : bone, in: Capsule())
                .overlay(Capsule().stroke(ink.opacity(enabled ? 0 : 0.8), lineWidth: 1))
        }
        .buttonStyle(.plain)
        .disabled(!enabled)
        .accessibilityIdentifier(tag)
    }
}

/// An outlined field that shows its choices as a short scrolling list below it.
private struct OptionPicker: View {
    let label: String
    let tag: String
    let options: [String]
    @Binding var chosen: String?
    @Binding var open: String?
    let scroll: ScrollViewProxy

    var body: some View {
        let expanded = open == tag
        VStack(spacing: 0) {
            Button {
                open = expanded ? nil : tag
                // Brings a list that would open below the screen into view.
                if !expanded { DispatchQueue.main.async { scroll.scrollTo(tag + ".list") } }
            } label: {
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(label).font(.system(size: 12))
                        Text(chosen ?? "Choose")
                            .font(.system(size: 16, weight: chosen == nil ? .regular : .medium))
                            .italic(chosen == nil)
                    }
                    Spacer()
                    Image(systemName: expanded ? "chevron.up" : "chevron.down")
                }
                .padding(.horizontal, 16)
                .frame(minHeight: 56)
                .contentShape(Rectangle())
                .overlay(RoundedRectangle(cornerRadius: 4).stroke(ink, lineWidth: expanded ? 2 : 1))
            }
            .buttonStyle(.plain)
            .accessibilityElement(children: .ignore)
            .accessibilityAddTraits(.isButton)
            .accessibilityLabel(label)
            .accessibilityValue(chosen ?? "Choose")
            .accessibilityHint(expanded ? "Expanded" : "Collapsed")
            .accessibilityIdentifier(tag)
            if expanded { list.id(tag + ".list") }
        }
    }

    private func choose(_ option: String) {
        chosen = option
        open = nil
    }

    private var list: some View {
        ScrollView {
            VStack(spacing: 0) {
                ForEach(options, id: \.self) { option in
                    let selected = option == chosen
                    // Not a Button: a Button can still fire after a drag that was meant to scroll.
                    HStack {
                        Text(option).font(.system(size: 16, weight: selected ? .semibold : .regular))
                        Spacer()
                        if selected { Text("✓") }
                    }
                    .padding(.leading, 12)
                    .padding(.trailing, 24)
                    .frame(minHeight: 48)
                    .background(selected ? ink.opacity(0.14) : Color.clear)
                    .contentShape(Rectangle())
                    .onTapGesture { choose(option) }
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(option)
                    .accessibilityAddTraits(selected ? [.isButton, .isSelected] : .isButton)
                    .accessibilityAction { choose(option) }
                }
            }
        }
        // A fifth choice shows cut off, which says there is more to scroll to.
        .scrollIndicators(.visible)
        .frame(height: min(224, CGFloat(options.count) * 48))
        .background(bone, in: RoundedRectangle(cornerRadius: 4))
        .overlay(RoundedRectangle(cornerRadius: 4).stroke(ink.opacity(0.8), lineWidth: 1))
    }
}
