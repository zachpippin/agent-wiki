import SwiftUI

struct RootView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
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
        .safeAreaInset(edge: .bottom, spacing: 0) {
            tabBar
        }
        .paperScreen()
        .task {
            if model.shelf == nil {
                await model.loadShelf()
            }
            await applyUITestScreen()
        }
    }

    private var tabBar: some View {
        GeometryReader { geo in
            HStack(spacing: 0) {
                ForEach(AppModel.Tab.allCases, id: \.self) { tab in
                    Text(tab.rawValue.uppercased())
                        .font(Theme.mono(12, medium: true))
                        .tracking(1.4)
                        .foregroundStyle(model.selectedTab == tab ? Theme.panel : Theme.ink)
                        .frame(width: geo.size.width / CGFloat(AppModel.Tab.allCases.count), height: 48)
                        .background(model.selectedTab == tab ? Theme.ink : Theme.paper2)
                        .contentShape(Rectangle())
                        .onTapGesture { model.selectedTab = tab }
                        .accessibilityAddTraits(.isButton)
                        .accessibilityIdentifier("tab.\(tab.rawValue.lowercased())")
                }
            }
        }
        .frame(height: 48)
        .background(Theme.paper2)
        .overlay(alignment: .top) {
            Rectangle()
                .fill(Theme.ink)
                .frame(height: 1)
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
