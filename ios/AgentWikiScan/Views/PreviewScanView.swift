import SwiftUI

struct PreviewScanView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Masthead(
                    kicker: "Step 3 · Preview",
                    title: "Check the scan.",
                    subtitle: "Measured envelope from the USDZ, plus a local score estimate."
                )

                if let url = model.modelURL {
                    ModelPreview(url: url)
                        .frame(height: 280)
                        .overlay(Rectangle().stroke(Theme.ink, lineWidth: 1))
                }

                if let dims = model.measuredDims {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Measured real-world size")
                            .font(Theme.display(22))
                        DimReadout(dims: dims)
                        MetaLine(text: "From the reconstructed mesh bounding box, converted to millimeters.")
                    }
                }

                if let estimate = model.scoreEstimate {
                    Panel {
                        VStack(alignment: .leading, spacing: 10) {
                            HStack {
                                Badge(text: "Estimate", kind: .warn)
                                Spacer()
                                Text("\(estimate.estimatedPoints) pts")
                                    .font(Theme.display(28))
                            }
                            Text(estimate.wouldBeatBest ? "Likely beats the current best" : "Unlikely to beat the current best")
                                .font(Theme.sans(17, weight: .medium))
                                .foregroundStyle(Theme.ink)
                            MetaLine(text: String(format: "Estimated automated score %.2f", estimate.estimatedAutomatedScore))
                            if let best = estimate.currentBestScore {
                                MetaLine(text: String(format: "Current best automated score %.2f · %@", best, estimate.currentBestID ?? ""))
                            }
                            Text(estimate.explanation)
                                .font(Theme.sans(15))
                                .foregroundStyle(Theme.muted)
                            NoteBanner(text: estimate.disclaimer)
                        }
                    }
                    .accessibilityElement(children: .contain)
                    .accessibilityIdentifier("preview.estimate")
                }

                AccentButton(title: "Continue to submit") {
                    model.step = .submit
                }
                .accessibilityIdentifier("preview.continue")

                InkButton(title: "Rescan", filled: false) {
                    model.step = .scan
                }
            }
            .padding(20)
        }
        .accessibilityIdentifier("screen.preview")
        .onAppear { model.refreshEstimate() }
        .onChange(of: model.shelf?.catalog.parts.count) { _, _ in
            model.refreshEstimate()
        }
    }
}
