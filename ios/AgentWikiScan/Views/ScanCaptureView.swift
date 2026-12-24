import RealityKit
import SwiftUI
import _RealityKit_SwiftUI

struct ScanCaptureView: View {
    @Environment(AppModel.self) private var model
    @StateObject private var capture = CaptureController()

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Masthead(
                kicker: "Step 2 · Scan",
                title: "Capture the object.",
                subtitle: "LiDAR Object Capture reconstructs a USDZ on this iPhone. Walk a full orbit and keep the product alone in frame."
            )
            .padding(.horizontal, 20)
            .padding(.top, 20)

            if CaptureSupport.isObjectCaptureSupported, let session = capture.session {
                ObjectCaptureView(session: session)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .overlay(alignment: .bottom) {
                        captureChrome
                    }
            } else {
                fallback
            }
        }
        .paperScreen()
        .accessibilityIdentifier("screen.scan")
        .onAppear {
            if CaptureSupport.isObjectCaptureSupported {
                capture.start()
            }
        }
        .onDisappear {
            capture.cancel()
        }
    }

    private var fallback: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Panel {
                    VStack(alignment: .leading, spacing: 10) {
                        Badge(text: "Unsupported device", kind: .warn)
                        Text("Object Capture needs a LiDAR iPhone or iPad.")
                            .font(Theme.display(24))
                            .foregroundStyle(Theme.ink)
                        Text("This device cannot run RealityKit ObjectCaptureSession, so on-device reconstruction to USDZ is unavailable. Use a LiDAR iPhone to scan. The rest of Agent Wiki Scan still works for browsing, identifying a part, and reviewing the shelf.")
                            .font(Theme.sans(15))
                            .foregroundStyle(Theme.muted)
                    }
                }
                .accessibilityIdentifier("scan.fallback")

                if AppConfig.isUITesting {
                    NoteBanner(text: "UI tests load a catalog USDZ so preview and submit can be exercised on the simulator.")
                    InkButton(title: "Load sample scan") {
                        model.loadSampleScan()
                    }
                    .accessibilityIdentifier("scan.sample")
                }

                InkButton(title: "Back to identify", filled: false) {
                    model.step = .identify
                }
            }
            .padding(20)
        }
    }

    private var captureChrome: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(capture.stateLabel.uppercased())
                .font(Theme.mono(12, medium: true))
                .foregroundStyle(Theme.panel)
            Text("Shots \(capture.shotCount)")
                .font(Theme.mono(12))
                .foregroundStyle(Theme.panel)
            if !capture.feedbackText.isEmpty {
                Text(capture.feedbackText)
                    .font(Theme.sans(13))
                    .foregroundStyle(Theme.panel)
            }
            HStack {
                Button("Detect") { capture.beginDetecting() }
                Button("Capture") { capture.beginCapturing() }
                Button("Shot") { capture.captureShot() }
                Button("Finish") {
                    capture.finishCapture()
                    Task { await reconstruct() }
                }
            }
            .font(Theme.mono(12, medium: true))
            .foregroundStyle(Theme.ink)
            .padding(10)
            .background(Theme.panel)

            if capture.isReconstructing {
                ProgressView(value: capture.reconstructionProgress)
                    .tint(Theme.accent)
                Text("Reconstructing USDZ on device…")
                    .font(Theme.mono(12))
                    .foregroundStyle(Theme.panel)
            }
            if let error = capture.errorMessage {
                Text(error)
                    .font(Theme.sans(13))
                    .foregroundStyle(Theme.panel)
            }
        }
        .padding(16)
        .background(Theme.ink.opacity(0.82))
    }

    private func reconstruct() async {
        do {
            let url = try await capture.reconstructUSDZ()
            model.acceptModel(url: url, method: "object_capture")
        } catch {
            capture.errorMessage = error.localizedDescription
        }
    }
}
