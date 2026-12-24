import SwiftUI

struct RootView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        VStack(spacing: 0) {
            Group {
                switch model.selectedTab {
                case .shelf:
                    BrowseView()
                case .scan:
                    ScanFlowView()
                case .you:
                    ProfileView()
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)

            HStack(spacing: 0) {
                ForEach(AppModel.Tab.allCases, id: \.self) { tab in
                    Button {
                        model.selectedTab = tab
                    } label: {
                        Text(tab.rawValue.uppercased())
                            .font(Theme.mono(12, medium: true))
                            .tracking(1.4)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 16)
                            .foregroundStyle(model.selectedTab == tab ? Theme.panel : Theme.ink)
                            .background(model.selectedTab == tab ? Theme.ink : Theme.paper2)
                    }
                    .buttonStyle(.plain)
                    .accessibilityIdentifier("tab.\(tab.rawValue.lowercased())")
                }
            }
            .overlay(Rectangle().stroke(Theme.ink, lineWidth: 1))
        }
        .paperScreen()
        .task {
            if model.shelf == nil {
                await model.loadShelf()
            }
            await applyUITestScreen()
        }
    }

    @MainActor
    private func applyUITestScreen() async {
        guard AppConfig.isUITesting, let screen = AppConfig.uiTestScreen else { return }
        if model.shelf == nil {
            await model.loadShelf()
        }
        switch screen {
        case "identify":
            model.selectedTab = .scan
            model.resetScan()
            model.loadSampleNameplate()
            await model.runOCR()
        case "scan":
            model.selectedTab = .scan
            model.resetScan()
            model.loadSampleNameplate()
            await model.runOCR()
            model.step = .scan
        case "preview":
            model.selectedTab = .scan
            model.resetScan()
            model.loadSampleNameplate()
            await model.runOCR()
            model.loadSampleScan()
        case "submit":
            model.selectedTab = .scan
            model.resetScan()
            model.loadSampleNameplate()
            await model.runOCR()
            model.loadSampleScan()
            model.step = .submit
        case "profile":
            model.selectedTab = .you
        default:
            model.selectedTab = .shelf
        }
    }
}
